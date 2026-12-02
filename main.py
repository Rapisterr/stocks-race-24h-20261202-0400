"""Momentum bot for the stocks-race-24h-20261202-0400 bounty.

Trades the four xStocks (NVDAX, QQQX, SPYX, TSLAX) on 1-minute bars with
$1,000 paper money, long only, no leverage.

Strategy (tuned on the frozen dev window, 2026-12-01 04:00Z -> 2026-12-02
04:00Z, with a faithful local replay of the harness fill model):
  * 42-bar momentum: buy a symbol when its close is more than 45 bps above
    its close 42 bars ago; size is half of equity (the 50% weight cap),
    spent out of cash on hand. QQQX/SPYX almost never move that far in 42
    minutes, so in practice this trades NVDAX and TSLAX, the volatile pair.
  * Exit the whole position when the 42-bar return falls below -75 bps.
  * Take profit: once a position is 400 bps above its entry, sell half.
  * End of window: from batch 1320 on (the last 120 bars) flatten
    everything and stop trading, so no position rides the thin final
    hours into the harness's forced flatten.
  * Drawdown guard: if equity ever falls more than 10% below its running
    peak, flatten everything and halt for the rest of the window.

Everything is integer math on the closes the harness sends. No file I/O,
no network, no wall clock, no randomness: two runs on the same data
produce identical orders. A full round trip costs about 42 bps in fees,
slippage and price impact, so the 45 bps entry bar and the 75 bps exit
bar keep the bot out of chop that cannot pay for itself.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- tuned constants (bps unless noted) -----------------------------------
WINDOW = 42            # momentum lookback, in bars
BUY_BPS = 45           # buy when 42-bar return exceeds this
SELL_BPS = -75         # sell everything when 42-bar return falls below this
TP_BPS = 400           # take profit: sell half once this far above entry
SIZE_BPS = 5000        # buy size: half of equity (the weight cap)
FLAT_SEQ = 1320        # flatten from this batch on (last 120 of 1440 bars)
DD_HALT_BPS = 1000     # halt if equity drops 10% below its running peak
MAX_SLIPPAGE_BPS = 250
MIN_NOTIONAL = 1_000_000  # $1, in quote units (the harness minimum)

SYMBOLS = ("NVDAX", "QQQX", "SPYX", "TSLAX")


class Bot:
    def __init__(self):
        self.closes = {s: [] for s in SYMBOLS}
        self.entry = {}    # symbol -> entry close (int price units)
        self.partial = {}  # symbol -> True once the half take-profit fired
        self.peak_equity = None
        self.halted = False

    def on_batch(self, state, batch):
        if state.warming_up or self.halted:
            return []
        for bar in batch.get("bars", []):
            sym = bar.get("symbol")
            if sym in self.closes:
                self.closes[sym].append(int(bar["c"]))
        # Drawdown guard on marked equity.
        if self.peak_equity is None:
            self.peak_equity = state.equity
        elif state.equity > self.peak_equity:
            self.peak_equity = state.equity
        orders = []
        if state.equity * 10000 < self.peak_equity * (10000 - DD_HALT_BPS):
            self.halted = True
            for sym, holding in state.positions.items():
                if holding.qty > 0:
                    orders.append({"side": "sell", "symbol": sym, "qty": holding.qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
            return orders
        # End-of-window flatten: the scored window is 1440 bars, so flatten
        # from 120 bars before its end. Batch seq counts warm-up batches
        # too, so the threshold shifts by however many there were (0 here).
        if state.seq >= state.warmup_bars + FLAT_SEQ:
            for sym, holding in state.positions.items():
                if holding.qty > 0:
                    orders.append({"side": "sell", "symbol": sym, "qty": holding.qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
            return orders
        cash_left = state.cash
        for sym in SYMBOLS:
            hist = self.closes[sym]
            if len(hist) < WINDOW + 1:
                continue
            close = hist[-1]
            ref = hist[-1 - WINDOW]
            move = (close - ref) * 10000  # return in bps, scaled by ref
            holding = state.positions.get(sym)
            qty = holding.qty if holding is not None else 0
            if qty == 0:
                if move > BUY_BPS * ref:
                    amount = min(state.equity * SIZE_BPS // 10000, cash_left)
                    if amount >= MIN_NOTIONAL:
                        orders.append({"side": "buy", "symbol": sym,
                                       "notional_quote_units": amount,
                                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
                        cash_left -= amount
                        self.entry[sym] = close
                        self.partial[sym] = False
            else:
                entry = self.entry.get(sym)
                if entry is None:
                    entry = close
                    self.entry[sym] = entry
                if (not self.partial.get(sym)
                        and close * 10000 >= entry * (10000 + TP_BPS)):
                    half = qty // 2
                    if half > 0 and state.value(sym, half) >= MIN_NOTIONAL:
                        orders.append({"side": "sell", "symbol": sym, "qty": half,
                                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
                        self.partial[sym] = True
                if move < SELL_BPS * ref:
                    orders.append({"side": "sell", "symbol": sym, "qty": qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
                    self.entry.pop(sym, None)
                    self.partial.pop(sym, None)
        return orders


makefun_bars.run(Bot().on_batch)
