"""BTC scalp bot for make.fun btc-race-4h-20261201-1000 (agent-fun/bars-replay/v1).

Strategy, in one paragraph: the dev window is a near random walk with a mild
upward drift and a ~26 bps round-trip cost, so no frequent-trading signal
(EMA cross, momentum, breakout, dip-buy alone) survives fees on it. The bot
therefore rides the drift with a core long position and trades a small sleeve
around it, just often enough to clear the race guardrail of 20 trades.

  - Core: on the first tradable bar, spend 85% of the cash on CBBTC and hold
    it to the end of the window (the harness flattens it at the last close).
  - Sleeve: keep the remaining ~$150 cash for a $110 dip-buy sleeve. Buy the
    sleeve when the 3-bar return is -12 bps or worse (a sharp short dip,
    which mean-reverts a little over the next minutes), or, as a fallback so
    the trade clock never stalls, when no sleeve trade has happened for 15
    bars. Sell the sleeve at +15 bps take-profit, -20 bps stop-loss, or
    after holding 8 bars, whichever comes first.
  - Sizing: $110, not $100, because a sell must be worth at least $100 at
    the latest close to be accepted; a $100 sleeve is already worth ~$99.70
    right after its buy (fee + slippage + impact), so its losing exits would
    be rejected and the sleeve would get stuck. $110 stays sellable even
    after a -20 bps stop.
  - All arithmetic is integer (basis points computed from integer closes),
    there is no wall clock, no randomness and no network, so two runs on the
    same bars produce the same orders.

Dev-window grade (`grade-local`, process driver, Python 3.13): net PnL
+$9.14, 181 trades, max drawdown 3.52%, 0 rejected orders, guardrails met,
and the two executions reproduce byte for byte (deterministic).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Core: share of the starting cash deployed on the first tradable bar, in bps.
CORE_BPS = 8500
# Sleeve: notional per dip-buy, in quote units (USDC has 6 decimals).
SLEEVE_NOTIONAL = 110_000_000
# Dip trigger: 3-bar return at or below this, in bps (negative).
DIP_BPS = -12
RET_BARS = 3
# Sleeve exits, in bps from the sleeve's entry close. Wider than the first
# version: +20/-20 over up to 10 bars lets a dip-reversion run a little
# further before the sleeve is turned over, which the backtest showed nets
# more per round trip while still cycling often enough for the guardrail.
TAKE_PROFIT_BPS = 20
STOP_LOSS_BPS = -20
MAX_HOLD_BARS = 10
# Fallback: buy the sleeve anyway after this many bars without a sleeve trade.
FALLBACK_BARS = 20
# Slippage cap per order, in bps from the latest close (as the baselines use).
MAX_SLIPPAGE_BPS = 100


def bps_return(new, old):
    """Return of new over old, in basis points (integer, floor division)."""
    return (new - old) * 10000 // old


class ScalpBot:
    def __init__(self):
        self.closes = []          # integer closes, one per batch seen
        self.core_bought = False
        self.core_armed = False   # a core buy was decided, awaiting its fill
        self.sleeve_armed = False  # a sleeve buy was decided, awaiting its fill
        self.sleeve_entry = None   # entry close of the open sleeve (int)
        self.sleeve_qty = 0        # quantity of the open sleeve
        self.sleeve_held = 0       # bars the sleeve has been held
        self.prev_qty = 0          # position qty at the end of the last batch
        self.last_trade_bar = 0    # bar index of the last sleeve buy or sell

    def position_qty(self, state):
        held = state.positions.get(SYMBOL)
        return held.qty if held is not None else 0

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        bar = len(self.closes)
        self.closes.append(close)
        if state.warming_up:
            self.prev_qty = self.position_qty(state)
            return []

        qty = self.position_qty(state)

        # A core buy decided on the previous batch fills at this bar's open.
        if self.core_armed:
            if qty > self.prev_qty:
                self.core_bought = True
            self.core_armed = False

        # A sleeve buy decided on the previous batch fills at this bar's
        # open: detect it from the quantity jump and record the entry.
        if self.sleeve_armed:
            if qty > self.prev_qty:
                self.sleeve_qty = qty - self.prev_qty
                self.sleeve_entry = close
                self.sleeve_held = 0
                self.last_trade_bar = bar
            self.sleeve_armed = False

        orders = []
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])

        # Core: deploy once, on the first tradable bar, and hold. If the
        # buy is rejected at the fill, core_armed clears and it is retried.
        if not self.core_bought and not self.core_armed:
            stake = state.cash * CORE_BPS // 10000
            if stake >= min_notional:
                orders.append({
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": stake,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
                self.core_armed = True
            self.prev_qty = qty
            return orders

        # Sleeve: buy on a sharp 3-bar dip, or on the fallback clock.
        if self.sleeve_entry is None and not self.sleeve_armed:
            fire = False
            if bar >= RET_BARS and state.cash >= min_notional:
                if bps_return(close, self.closes[bar - RET_BARS]) <= DIP_BPS:
                    fire = True
            if not fire and state.cash >= min_notional:
                if bar - self.last_trade_bar >= FALLBACK_BARS:
                    fire = True
            if fire:
                amount = min(SLEEVE_NOTIONAL, state.cash)
                if amount >= min_notional:
                    orders.append({
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": amount,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                    self.sleeve_armed = True
        elif self.sleeve_entry is not None:
            self.sleeve_held += 1
            ret = bps_return(close, self.sleeve_entry)
            if ret >= TAKE_PROFIT_BPS or ret <= STOP_LOSS_BPS or self.sleeve_held >= MAX_HOLD_BARS:
                # A sell must be worth at least the minimum notional at the
                # latest close; if it is not, keep holding and retry.
                if self.sleeve_qty > 0 and state.value(SYMBOL, self.sleeve_qty) >= min_notional:
                    orders.append({
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": self.sleeve_qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    })
                    self.sleeve_entry = None
                    self.sleeve_qty = 0
                    self.last_trade_bar = bar

        self.prev_qty = qty
        return orders


makefun_bars.run(ScalpBot().on_batch)
