"""Stocks race bot: sliced equal-weight hold with per-asset trailing stop and take-profit.

Strategy (chosen from backtests on the frozen dev window; see README):
- Enter each of the four xStocks (NVDAX, QQQX, SPYX, TSLAX) in 8 equal slices of
  $31.25 every 18 bars, starting at the first scored batch, for $250 (25%) per asset.
  Slicing (a TWAP-style entry) keeps the round-trip cost near buy-and-hold while
  clearing the 20-trade guardrail on its own.
- Per asset, track the peak close since entry. If the close falls 2% (200 bps) below
  that peak, sell the whole position and stay out of that asset for the rest of the
  window (no re-entry: re-entry on new highs lost money in backtests).
- Take-profit: once per asset, if the close rises 3% (300 bps) above the entry close,
  sell half the position and let the rest ride under the trailing stop.
- No shorts, no leverage, no market timing on the downside beyond the trailing stop:
  the 1-minute trend signals the house bots use (EMA cross, ADX momentum, RSI/Bollinger)
  all lost $30-$65 on the dev window; the drift is captured by holding, and the stop
  caps sharp drops.

Everything is integer math, deterministic, seeded by nothing but the bars: no wall
clock, no environment reads, no randomness. The bot answers every batch with exactly
one reply echoing its seq, using the kit's vendored SDK shim (vendor/makefun_bars.py).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- strategy parameters (bps unless noted) ---
SLICES = 8                # entry slices per asset
EVERY = 18                # bars between slices
SLICE_NOTIONAL = 31_250_000   # quote units per slice ($31.25; 8 slices = $250 = 25% / asset)
TRAIL_BPS = 200           # trailing stop: sell all if close <= peak * (1 - 2%)
TAKE_BPS = 300            # take-profit: sell half if close >= entry * (1 + 3%)
MAX_SLIP_BPS = 300        # max slippage vs latest close (1-min moves are < 0.8%)

SYMBOLS = ("NVDAX", "QQQX", "SPYX", "TSLAX")


class AssetState:
    __slots__ = ("peak", "entry", "slices", "out", "took")

    def __init__(self):
        self.peak = 0      # highest close seen while holding
        self.entry = None  # close at the first entry slice decision
        self.slices = 0    # entry slices sent
        self.out = False   # stopped out (trailing stop fired)
        self.took = False  # take-profit already taken


STATE = {s: AssetState() for s in SYMBOLS}


def on_batch(state, batch):
    # Trade index: batches before the scored window (warm-up) build history only.
    t = state.seq - state.warmup_bars
    if t < 0:
        return []
    orders = []
    # Cash guard: the buys of one reply may together spend at most the cash held
    # when deciding (a sell's proceeds never fund a buy of the same reply), so
    # only send a slice when the reply's total buy spend still fits in cash.
    # This keeps the action log free of insufficient_cash rejections if an
    # earlier fill was ever missed (e.g. an asset with no bar at the fill open).
    buy_spend = 0
    for sym in SYMBOLS:
        close = state.close(sym)
        if close is None:
            continue
        st = STATE[sym]
        holding = state.positions.get(sym)
        qty = holding.qty if holding is not None else 0
        # Entry slices: equal slices on a fixed bar schedule, no re-entry after a stop.
        if t < SLICES * EVERY and t % EVERY == 0 and not st.out and st.slices < SLICES:
            if buy_spend + SLICE_NOTIONAL <= state.cash:
                orders.append({"side": "buy", "symbol": sym,
                               "notional_quote_units": SLICE_NOTIONAL,
                               "max_slippage_bps": MAX_SLIP_BPS})
                buy_spend += SLICE_NOTIONAL
                st.slices += 1
                if st.entry is None:
                    st.entry = close
        if qty > 0:
            if close > st.peak:
                st.peak = close
            half = qty // 2
            if (not st.took and st.entry is not None
                    and close * 10000 >= st.entry * (10000 + TAKE_BPS)
                    # a sell must be worth at least $1 unless it empties the
                    # position; skip a dust half-sell instead of being rejected
                    and state.value(sym, half, close) >= 1_000_000):
                orders.append({"side": "sell", "symbol": sym, "qty": half,
                               "max_slippage_bps": MAX_SLIP_BPS})
                st.took = True
            elif close * 10000 <= st.peak * (10000 - TRAIL_BPS):
                orders.append({"side": "sell", "symbol": sym, "qty": qty,
                               "max_slippage_bps": MAX_SLIP_BPS})
                st.out = True
                st.peak = 0
    return orders


makefun_bars.run(on_batch)
