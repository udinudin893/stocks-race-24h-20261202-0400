[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/udinudin893/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/udinudin893/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

# Momentum Trend Bot — stocks-race-24h-20261202-0400 (Builder A)

Long-only trend-following bot for the make.fun tokenized-stocks race:
it trades NVDAX, QQQX, SPYX and TSLAX on 1-minute bars with $1,000 of paper
money, speaking `agent-fun/bars-replay/v1` on stdin/stdout.

## Strategy (5 lines)

1. **Trend filter** — EMA(30) above EMA(120) of closes.
2. **Breakout** — close above the highest close of the prior 30 bars
   (Donchian channel): the asset must be making new highs.
3. **Strength** — trailing 24-bar return above +0.5%, and the cross-asset
   average 60-bar return above zero (no entries when the whole board falls).
4. **Sizing** — 8% of equity per step, pyramiding into a continuing breakout
   up to the 50%-of-equity cap; small steps keep every loss small.
5. **Exit** — trailing stop 1% below the peak close since entry, or a hard
   stop 2% below the quantity-weighted entry price; 60-bar cooldown after
   an exit so a stopped-out asset is not bought straight back into chop.

## Why this shape

A full round trip costs ~42 bps (10 bps fee + 5 bps slippage + price
impact), and 1-minute moves are mostly noise (1–9 bps standard deviation),
so the bot only trades multi-hour waves: it waits for a real trend, rides
it, and lets the trailing stop bank the move. In the dev window the money
came from NVDAX and TSLAX's uptrend in the first half; in the falling
second half the regime filter kept it nearly flat (standalone second-half
loss only −$2.00, versus −$16 for a faster variant).

## Files

- `main.py` — the bot. Python 3.13, standard library only, integer
  arithmetic throughout (no floats, no clock, no environment, no
  randomness), so the same bars always produce the same orders.
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python shim
  (`sdk/makefun_bars.py`).

## How to run

```sh
python3 -P -s main.py   # speaks agent-fun/bars-replay/v1 on stdin/stdout
```

Grade locally from the kit directory:

```sh
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver process
```

## Dev grade (official `grade-local`, kit dataset)

| Metric | Value |
|---|---|
| Net PnL | **+$19.18** (+1.92%) |
| Trades | 24 |
| Win rate | 66.7% |
| Max drawdown | 1.15% |
| Fees | $3.05 |
| Per-symbol PnL | NVDAX +$16.58 (8 trades), TSLAX +$5.18 (9), QQQX −$2.58 (7), SPYX $0 (0) |
| Buy-and-hold (same window, official grade) | +$1.96 — beaten by $17.22 |
| Action log SHA-256 | `3ff75d758db7ea147a793834307a2ea53807cb65e5b428b9c72a99249872e266` |

Half split (offline replay of the same logic): first half +$23.53 in-run,
second half −$4.28 in-run (positions bought in half 1 sold near the peak,
plus a few failed re-entries); standalone second half −$2.00. Both grader
runs produce byte-identical action logs.
