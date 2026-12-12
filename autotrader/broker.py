"""가상(페이퍼) 브로커: 롱/숏, 칼손절, 분할익절, 수수료/슬리피지 반영."""
from dataclasses import dataclass, field


@dataclass
class Position:
    side: str
    entry: float
    qty: float
    stop: float
    tp1: float
    tp2: float
    risk: float                  # 1R 금액(가격 거리)
    tp1_done: bool = False
    init_qty: float = 0.0
    pnl: float = 0.0             # 누적 실현손익(수수료 포함)


@dataclass
class Trade:
    time: object
    side: str
    reason: str
    price: float
    qty: float
    pnl: float
    equity: float


class PaperBroker:
    def __init__(self, equity=10_000.0, params=None, notify=print):
        from strategy import Params
        self.p = params or Params()
        self.equity = equity
        self.pos = None
        self.trades: list[Trade] = []
        self.notify = notify

    def _sign(self, side):
        return 1 if side == "long" else -1

    def open(self, side, price, atr, t):
        p = self.p
        px = price * (1 + p.slippage * self._sign(side))
        dist = atr * p.stop_atr
        qty = min(self.equity * p.risk_pct / dist, self.equity * p.max_leverage / px)
        s = self._sign(side)
        fee = px * qty * p.fee
        self.equity -= fee
        self.pos = Position(side, px, qty, px - s * dist, px + s * dist * p.tp1_r, px + s * dist * p.tp2_r,
                            dist, init_qty=qty, pnl=-fee)
        self.notify(f"[진입] {side.upper()} {qty:.4f} @ {px:.2f} | 손절 {self.pos.stop:.2f} | 1차 {self.pos.tp1:.2f} | 2차 {self.pos.tp2:.2f}")

    def _close(self, qty, price, reason, t):
        pos, p = self.pos, self.p
        s = self._sign(pos.side)
        px = price * (1 - p.slippage * s)
        pnl = (px - pos.entry) * s * qty - px * qty * p.fee
        self.equity += pnl
        pos.pnl += pnl
        pos.qty -= qty
        self.trades.append(Trade(t, pos.side, reason, px, qty, pnl, self.equity))
        self.notify(f"[{reason}] {pos.side.upper()} {qty:.4f} @ {px:.2f} | 손익 {pnl:+.2f} | 잔고 {self.equity:.2f}")
        if pos.qty <= 1e-12:
            self.pos = None

    def on_candle(self, c, t):
        """봉 하나 처리. 같은 봉에서 손절/익절 둘 다 닿으면 손절 우선(보수적)."""
        pos = self.pos
        if not pos:
            return
        s = self._sign(pos.side)
        hit = lambda lvl: (c["low"] <= lvl) if pos.side == "long" else (c["high"] >= lvl)
        reach = lambda lvl: (c["high"] >= lvl) if pos.side == "long" else (c["low"] <= lvl)
        if hit(pos.stop):
            self._close(pos.qty, pos.stop, "본전손절" if pos.tp1_done else "손절", t)
            return
        if not pos.tp1_done and reach(pos.tp1):
            self._close(pos.init_qty * self.p.tp1_frac, pos.tp1, "분할익절", t)
            pos.tp1_done = True
            pos.stop = pos.entry   # 남은 물량은 본전 보호
        if self.pos and reach(pos.tp2):
            self._close(pos.qty, pos.tp2, "목표익절", t)
