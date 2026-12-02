[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/Rapisterr/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/Rapisterr/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

# stocks-race-24h-20261202-0400

A momentum trading bot for the [make.fun bounty](https://make.fun/bounty/stocks-race-24h-20261202-0400): it trades four tokenized US stocks (NVDAx, QQQx, SPYx, TSLAx) on 1-minute bars from their Raydium CLMM pools on Solana, starting with $1,000 of paper money.

## Strategy

42-bar momentum, tuned on the frozen dev window with a faithful local replay
of the harness fill model (10 bps fee, 5 bps slippage, constant-product
price impact):

- **Buy** a symbol when its close is more than 45 bps above its close 42
  bars ago, sizing to half of equity (the 50% weight cap).
- **Sell everything** when the 42-bar return falls below −75 bps.
- **Take profit**: once a position is 400 bps above its entry, sell half.
- **End of window**: from batch 1320 on (the last 120 bars) flatten
  everything and stop trading.
- **Drawdown guard**: halt if equity falls more than 10% below its peak.

On the dev window this scores about **+$16 net PnL, 21 trades, 1.1% max
drawdown** — above the $0 dev gate, above the 20-trade bar, far under the
25% drawdown cap. Neighbouring parameter choices (window 38–44, entry
40–55 bps) all stay profitable on the dev window, so the result is a
plateau, not a single tuned point.

## Files

- `main.py` — the bot (Python 3.13, standard library only). Reads
  newline-delimited JSON batches on stdin, writes one reply per batch on
  stdout. Pure integer math, no file I/O, no network, no clock, no
  randomness: two runs on the same data produce identical orders.
- `vendor/makefun_bars.py` — the kit's bars-replay protocol shim, copied
  byte for byte.
- `prompt.txt` — the bounty instruction this entry was built from.
