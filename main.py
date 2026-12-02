"""Momentum / trend-following bot for stocks-race-24h-20261202-0400.

Long-only trend following across the four xStocks (NVDAX, QQQX, SPYX, TSLAX),
one-minute bars, $1,000 paper start.

Idea
----
Stocks trend in multi-hour waves and chop in between. The bot only trades when
a real trend is under way, then rides it with a trailing stop:

* Trend: EMA(30) of closes above EMA(120) of closes.
* Breakout: the close above the highest close of the prior 30 bars
  (Donchian channel), i.e. the asset is making new highs, not just drifting.
* Strength: the trailing 24-bar return above +0.5% -- a breakout that has
  actually moved, not a flat-bar flicker.
* Regime: the cross-asset average 60-bar return above zero -- when the whole
  board is falling, no new entries (long-only has no edge in a downtrend).
* Sizing: 8% of equity per step, pyramiding into a continuing breakout up to
  the 50% of equity per-position cap. Small steps keep every loss small and
  generate enough trades to clear the 20-trade guardrail.
* Exit: trailing stop 1% below the peak close since entry, or a hard stop 2%
  below the (quantity-weighted) entry price. No exit on EMA cross-back: a
  cross-back in a choppy tape would cut winners early; the trailing stop
  already does the job, and it only ever tightens.
* Cooldown: 60 bars after an exit before the same asset can be re-entered,
  so a stopped-out asset cannot be bought straight back into the same chop.

All arithmetic is integer (prices are u64 ints at price_scale 7; EMAs are
fixed-point ints). No floats, no clock, no environment, no randomness: the
same bars always produce the same orders, byte for byte.

Costs: a full round trip pays ~42 bps (10 bps fee + 5 bps slippage + price
impact), so the 0.5% momentum filter and the 1% trailing stop are both sized
well above the cost of trading.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

# --- strategy parameters (tuned on the first half of the dev window,
# validated on the second half; the plateau is flat, these sit mid-plateau) ---
EMA_FAST = 30
EMA_SLOW = 120
DONCHIAN_BARS = 30
MOMENTUM_BARS = 24
MOMENTUM_MIN_NUM = 5      # 24-bar return must exceed 5/1000 = 0.5%
MOMENTUM_MIN_DEN = 1000
REGIME_BARS = 60
STEP_BPS = 800            # 8% of equity per buy step
TRAIL_NUM = 1             # trailing stop: exit if close * 100 < peak * 99
TRAIL_DEN = 100
STOP_NUM = 2              # hard stop: exit if close * 100 < entry * 98
STOP_DEN = 100
COOLDOWN_BARS = 60
MAX_SLIPPAGE_BPS = 200    # 2%: far above any 1-minute move in the dev window
MIN_HISTORY = max(EMA_SLOW, DONCHIAN_BARS) + 2

SYMBOLS = ["NVDAX", "QQQX", "SPYX", "TSLAX"]


class TrendBot:
    def __init__(self):
        self.closes = {s: [] for s in SYMBOLS}
        self.ema_fast = {}
        self.ema_slow = {}
        # symbol -> (entry_price_int, peak_close_int); entry is the
        # quantity-weighted average fill price of the position.
        self.track = {}
        self.cool_until = {s: -1 for s in SYMBOLS}

    def _note_bar(self, symbol, close):
        hist = self.closes[symbol]
        hist.append(close)
        if symbol not in self.ema_fast:
            self.ema_fast[symbol] = close
            self.ema_slow[symbol] = close
        else:
            self.ema_fast[symbol] += (close - self.ema_fast[symbol]) * 2 // (EMA_FAST + 1)
            self.ema_slow[symbol] += (close - self.ema_slow[symbol]) * 2 // (EMA_SLOW + 1)

    def _apply_fills(self, state, batch):
        for fill in batch.get("fills", []):
            if fill.get("status") != "filled":
                continue
            symbol = fill["symbol"]
            price = int(fill["price"])
            qty = int(fill["qty"])
            if fill["side"] == "buy":
                old = self.track.get(symbol)
                if old is None:
                    self.track[symbol] = (price, price)
                else:
                    held = state.positions.get(symbol)
                    old_qty = (held.qty - qty) if held is not None else 0
                    if old_qty <= 0:
                        self.track[symbol] = (price, price)
                    else:
                        entry = (old_qty * old[0] + qty * price) // (old_qty + qty)
                        self.track[symbol] = (entry, max(old[1], price))
            else:  # sell filled: position closed
                self.track.pop(symbol, None)
                self.cool_until[symbol] = state.seq + COOLDOWN_BARS

    def _regime_ok(self):
        total_bps = 0
        n = 0
        for symbol in SYMBOLS:
            hist = self.closes[symbol]
            if len(hist) >= REGIME_BARS + 1:
                then = hist[-REGIME_BARS - 1]
                total_bps += (hist[-1] - then) * 10000 // then
                n += 1
        if n == 0:
            return False
        return total_bps > 0

    def _donchian_high(self, symbol):
        hist = self.closes[symbol]
        return max(hist[-DONCHIAN_BARS - 1:-1])

    def on_batch(self, state, batch):
        for symbol in SYMBOLS:
            close = state.close(symbol)
            if close is not None:
                self._note_bar(symbol, close)
        self._apply_fills(state, batch)

        if state.warming_up:
            return []

        # Keep peaks current for held positions.
        for symbol in list(self.track):
            close = state.close(symbol)
            if close is not None:
                entry, peak = self.track[symbol]
                if close > peak:
                    self.track[symbol] = (entry, close)

        regime_ok = self._regime_ok()
        orders = []
        planned_spend = 0
        planned_new = 0
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])

        for symbol in SYMBOLS:
            close = state.close(symbol)
            if close is None:
                continue
            held = state.positions.get(symbol)
            hist = self.closes[symbol]
            if len(hist) < MIN_HISTORY:
                continue

            if held is not None:
                entry, peak = self.track.get(symbol, (close, close))
                if (close * TRAIL_DEN < peak * (TRAIL_DEN - TRAIL_NUM)
                        or close * STOP_DEN < entry * (STOP_DEN - STOP_NUM)):
                    orders.append({
                        "side": "sell", "symbol": symbol, "qty": held.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                elif (self.ema_fast[symbol] > self.ema_slow[symbol]
                        and close > self._donchian_high(symbol)):
                    # Pyramid: trend still breaking out, add one more step.
                    room = state.weight_room(symbol)
                    step = state.equity * STEP_BPS // 10000
                    notional = min(step, room, state.cash - planned_spend)
                    if notional >= min_notional:
                        orders.append({
                            "side": "buy", "symbol": symbol,
                            "notional_quote_units": notional,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        })
                        planned_spend += notional
                continue

            # Flat: consider a fresh entry.
            if state.seq < self.cool_until[symbol]:
                continue
            if not regime_ok:
                continue
            if self.ema_fast[symbol] <= self.ema_slow[symbol]:
                continue
            if close <= self._donchian_high(symbol):
                continue
            if close * MOMENTUM_MIN_DEN <= hist[-MOMENTUM_BARS] * (MOMENTUM_MIN_DEN + MOMENTUM_MIN_NUM):
                continue
            if len(state.positions) + planned_new >= 4:
                continue
            step = state.equity * STEP_BPS // 10000
            room = state.weight_room(symbol)
            notional = min(step, room, state.cash - planned_spend)
            if notional < min_notional:
                continue
            orders.append({
                "side": "buy", "symbol": symbol,
                "notional_quote_units": notional,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            planned_spend += notional
            planned_new += 1

        return orders


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
