# Solana 1H Bar Paper Sprint Dec 23

A paper trading entry for the make.fun contest `u-bryanphan-solana-1h-bar-paper-fa2d5333`, run on the house `solana-bars-1h` template. The bot is long only and keeps its own close history: every six bars it ranks the seven assets by risk adjusted momentum and holds the best three that trade above their 24 bar average, sized inversely to volatility, with a total budget of 75 percent of equity times market breadth so a broad downtrend parks the book in cash. Stops, a tightened trailing stop and a take profit guard each position. On the kit's dev window it finished at minus 144.78 USDC net (max drawdown 1.68 percent, 25 trades) against buy and hold at minus 869.34 USDC.

[![make.fun contest](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![contest rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/gagbe88/solana-bar-paper-dec23/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![contest reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/gagbe88/solana-bar-paper-dec23/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
