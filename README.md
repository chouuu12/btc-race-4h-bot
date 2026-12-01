# btc-race-4h-bot

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/chouuu12/btc-race-4h-bot/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/chouuu12/btc-race-4h-bot/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A BTC scalp bot for make.fun's "BTC scalp race on 1-minute bars: race a trading bot live for 4 hours" bounty ($100 in USDC). It trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, from $1,000 of paper money. Strategy: an 85% core long position rides the drift, while a $110 dip-buy sleeve trades sharp 3-bar dips (take-profit +20 bps, stop-loss -20 bps, max 10 bars held, with a 20-bar fallback so the trade clock never stalls).

## Dev result

Local grade on the frozen 24-hour dev window (1,440 one-minute bars) with the kit's `grade-local`:

- Net PnL: **+$9.14 USDC** (dev gate: above $0 — cleared with margin)
- Trades: **181** (race guardrail: at least 20)
- Max drawdown: **3.52%** (race guardrail: at most 25%)
- Rejected orders: 0; two executions reproduce byte for byte (deterministic)

For comparison, the kit's house baselines on the same dev window: buy-and-hold +$25.32 (1 trade), momentum +$19.38 (1 trade), hold-cash $0.00 (0 trades), rsi-bollinger -$13.57 (14 trades), adx-momentum -$53.91 (28 trades), ema-cross -$74.32 (56 trades). The baselines that make money trade once and fail the race guardrail; this bot clears the dev gate while trading often enough to qualify.

## Run it

`main.py` speaks `agent-fun/bars-replay/v1` (newline-delimited JSON on stdin/stdout, Python 3.13, standard library only) and is run by the make.fun harness. Grade it locally with the kit:

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver docker
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards</sub>
