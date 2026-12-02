# SUBMISSION.md — stocks-race-24h-20261202-0400, Builder A (momentum/trend)

## Strategy summary

Long-only trend follower on the four xStocks. Enter only when EMA(30) is
above EMA(120), the close breaks the prior 30-bar high, the trailing
24-bar return exceeds +0.5%, and the cross-asset average 60-bar return is
positive (regime filter — no entries into a falling board). Size 8% of
equity per step, pyramid into continuing breakouts up to the 50% cap.
Exit on a 1% trailing stop from the peak close since entry, or a 2% hard
stop below the quantity-weighted entry price. 60-bar cooldown after an
exit. All integer arithmetic; deterministic; stdlib only.

## Final dev grade (official `grade-local`, process driver, kit dataset)

- **Net PnL: +$19.18 (+1.92%)** — dev gate PASSED (>$0)
- **Trades: 24** (guardrail ≥ 20 met)
- **Win rate: 66.7%**
- **Max drawdown: 1.15%** (guardrail ≤ 25% met)
- **Fees: $3.05**
- **Buy-and-hold on the same window: +$1.96 (official grade) — beaten by $17.22**
- Per-symbol: NVDAX +$16.58 (8 trades), TSLAX +$5.18 (9), QQQX −$2.58 (7),
  SPYX $0 (0 trades)
- Half split (same logic, offline replay): first half +$23.53 in-run,
  second half −$4.28 in-run; standalone second half −$2.00
- **Action log SHA-256: `3ff75d758db7ea147a793834307a2ea53807cb65e5b428b9c72a99249872e266`**
  — identical across two separate grader invocations (deterministic)

## House baselines for reference (same grader)

- momentum (house): −$36.40, 75 trades, max DD 3.8%
- This entry beats the house momentum bot by ~$55.60 on the dev window.

## Notes for the bundle step

- Repo root: `~/workspace/stocks-race-24h-20261202-0400-a/`
- Entrypoint `main.py` (Python 3.13, stdlib only); `vendor/makefun_bars.py`
  is a byte-identical copy of the kit's Python shim.
- `.makefun/owner.json` names wallet
  `3D189efmGgTWxjh8QSpDaLuDsLjSBNMKopTteFyvcPyd`.
- NOT submitted, NOT bundled by this builder — parent handles that.
- Local grading note: this machine has no Python 3.13 or Docker, so
  `grade-local --driver process` was run with a `python3.13` shim pointing
  at the system Python 3.12 (`~/workspace/bin/python3.13`); the entry
  itself uses nothing version-specific.
