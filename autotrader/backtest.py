"""캔들 DataFrame(open/high/low/close/volume)으로 전략을 통째로 돌려보기."""
import numpy as np
import pandas as pd
from indicators import add_indicators
from strategy import Params, signal
from broker import PaperBroker


def run(df: pd.DataFrame, p: Params = None, equity=10_000.0, notify=lambda *_: None):
    p = p or Params()
    df = add_indicators(df, p.fast, p.slow).reset_index(drop=True)
    b = PaperBroker(equity, p, notify)
    wait = 0
    for i in range(len(df)):
        c = df.iloc[i]
        had = b.pos is not None
        b.on_candle(c, i)
        if had and b.pos is None:
            wait = p.cooldown
        if b.pos is None:
            if wait > 0:
                wait -= 1
            else:
                s = signal(df, i, p)
                if s:
                    b.open(s, c["close"], c["atr"], i)
    return b, summary(b, equity)


def summary(b, start):
    t = pd.DataFrame([x.__dict__ for x in b.trades])
    if t.empty:
        return {"거래수": 0, "최종잔고": round(b.equity, 2), "수익률%": 0.0}
    eq = t["equity"]
    return {"청산횟수": len(t), "승률%": float(round((t["pnl"] > 0).mean() * 100, 1)),
            "최종잔고": round(b.equity, 2), "수익률%": round((b.equity / start - 1) * 100, 2),
            "최대낙폭%": float(round(((eq / eq.cummax()) - 1).min() * 100, 2))}


def synthetic(n=5000, seed=1):
    """테스트용 가짜 5분봉(추세+횡보 섞임)."""
    r = np.random.default_rng(seed)
    drift = np.sign(np.sin(np.arange(n) / 400)) * 0.00012
    close = 30000 * np.exp(np.cumsum(drift + r.normal(0, 0.0014, n)))
    op = np.r_[close[0], close[:-1]]
    hi = np.maximum(op, close) * (1 + np.abs(r.normal(0, 0.0006, n)))
    lo = np.minimum(op, close) * (1 - np.abs(r.normal(0, 0.0006, n)))
    return pd.DataFrame({"open": op, "high": hi, "low": lo, "close": close, "volume": r.uniform(1, 10, n)})
