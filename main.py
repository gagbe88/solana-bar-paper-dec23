"""Solana 1H Bar Paper Sprint entry: breadth scaled trend rotation, long only.

The bot reads hourly bars of the seven asset universe and keeps its own close history. Every
six bars it measures two things: how much of the universe trades above its 24 bar average
(market breadth), and how strongly each asset that is above its average and up over 12 bars
scores on risk adjusted momentum (12 bar return over 24 bar realised volatility). It then holds
the best three of those assets, sized inversely to volatility, with a total budget of 75 percent
of equity times breadth. In a broad downtrend that budget collapses and the book sits in cash.

Risk exits run every bar: a 10 percent loss from entry, a 12 percent drawdown from the peak
close, a tightened 6 percent trail once the position is 8 percent up, and a full exit at 30
percent up. Sells settle at the next open, so buys follow on the bar after the sells.

Speaks agent-fun/bars-replay/v1 through the kit's Python shim in vendor/.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

TREND_BARS = 24
MOMENTUM_BARS = 12
VOL_BARS = 24
TOP_N = 3
REBALANCE_BARS = 6
EXPOSURE = 0.75
STOP_LOSS = 0.10
TRAILING_STOP = 0.12
TIGHT_TRAILING_STOP = 0.06
RATCHET_GAIN = 0.08
TAKE_PROFIT = 0.30
MIN_BUDGET = 0.05
MAX_SLIPPAGE_BPS = 10000

closes = {}
entry_price = {}
peak_price = {}
next_rebalance = TREND_BARS
pending = None


def sma(xs, n):
    return sum(xs[-n:]) / n if len(xs) >= n else None


def momentum(xs, n):
    return xs[-1] / xs[-1 - n] - 1.0 if len(xs) > n else None


def realised_vol(xs, n):
    if len(xs) <= n:
        return None
    rets = [xs[i] / xs[i - 1] - 1.0 for i in range(len(xs) - n, len(xs))]
    avg = sum(rets) / len(rets)
    return math.sqrt(sum((r - avg) ** 2 for r in rets) / (len(rets) - 1))


def update_history(state):
    for symbol, seen in closes.items():
        bar = state.latest.get(symbol)
        if bar is None:
            continue
        price = int(bar["c"])
        if not seen or seen[-1] != price:
            seen.append(price)


def forget(symbols):
    for symbol in symbols:
        entry_price.pop(symbol, None)
        peak_price.pop(symbol, None)


def risk_exits(state):
    global pending
    leaving = []
    for symbol in list(state.positions):
        xs = closes[symbol]
        if symbol not in entry_price:
            entry_price[symbol] = xs[-1]
            peak_price[symbol] = xs[-1]
        peak_price[symbol] = max(peak_price[symbol], xs[-1])
        gain = xs[-1] / entry_price[symbol] - 1.0
        trail = TIGHT_TRAILING_STOP if gain >= RATCHET_GAIN else TRAILING_STOP
        if (
            xs[-1] <= entry_price[symbol] * (1.0 - STOP_LOSS)
            or xs[-1] <= peak_price[symbol] * (1.0 - trail)
            or gain >= TAKE_PROFIT
        ):
            leaving.append(symbol)
    if leaving:
        pending = None
        forget(leaving)
    return leaving


def sells(state, symbols):
    return [
        {"side": "sell", "symbol": s, "qty": state.positions[s].qty, "max_slippage_bps": MAX_SLIPPAGE_BPS}
        for s in symbols
        if s in state.positions
    ]


def buys(state, wanted):
    cash = state.cash
    weight_cap = int(state.hello["caps"]["max_weight_bps"]) / 10000
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    orders = []
    for symbol, weight in wanted:
        if symbol in state.positions or state.close(symbol) is None:
            continue
        notional = min(int(state.equity * weight), int(state.equity * weight_cap), cash)
        if notional < min_notional:
            continue
        orders.append({"side": "buy", "symbol": symbol, "notional_quote_units": notional, "max_slippage_bps": MAX_SLIPPAGE_BPS})
        cash -= notional
    return orders


def screen():
    ranked = []
    above = 0
    counted = 0
    for symbol, xs in closes.items():
        trend = sma(xs, TREND_BARS)
        if trend is None:
            continue
        counted += 1
        if xs[-1] > trend:
            above += 1
        mom = momentum(xs, MOMENTUM_BARS)
        vol = realised_vol(xs, VOL_BARS)
        if xs[-1] > trend and mom is not None and mom > 0 and vol and vol > 0:
            ranked.append((mom / vol, symbol, vol))
    breadth = above / counted if counted else 0.0
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return ranked[:TOP_N], EXPOSURE * breadth


def on_batch(state, batch):
    global pending, next_rebalance
    update_history(state)

    leaving = risk_exits(state)
    if leaving:
        return sells(state, leaving)

    if pending is not None:
        wanted = pending
        pending = None
        return buys(state, wanted)

    if batch["seq"] < next_rebalance:
        return []
    next_rebalance = batch["seq"] + REBALANCE_BARS

    ranked, budget = screen()
    if not ranked or budget < MIN_BUDGET:
        if state.positions:
            pending = []
            held = list(state.positions)
            forget(held)
            return sells(state, held)
        return []

    inv = [(symbol, 1.0 / math.sqrt(vol)) for _, symbol, vol in ranked]
    total = sum(weight for _, weight in inv)
    wanted = [(symbol, budget * weight / total) for symbol, weight in inv]

    dropped = [s for s in state.positions if s not in {symbol for symbol, _ in wanted}]
    if dropped:
        pending = wanted
        forget(dropped)
        return sells(state, dropped)
    return buys(state, wanted)


def on_hello(state):
    global next_rebalance
    for symbol in state.symbols:
        closes[symbol] = []
    next_rebalance = max(TREND_BARS, state.warmup_bars)


makefun_bars.run(on_batch, on_hello=on_hello)
