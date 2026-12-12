"""지표 계산 (pandas). 모두 '닫힌 봉' 기준."""
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, float("nan"))
    return (100 - 100 / (1 + rs)).fillna(50)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def orderbook_imbalance(bids, asks, depth: int = 10):
    """호가 흐름: (매수잔량-매도잔량)/(합). +1에 가까울수록 매수벽 우세. bids/asks = [[price, qty], ...]"""
    b = sum(q for _, q in bids[:depth])
    a = sum(q for _, q in asks[:depth])
    return 0.0 if b + a == 0 else (b - a) / (b + a)


def add_indicators(df: pd.DataFrame, fast=20, slow=60) -> pd.DataFrame:
    df = df.copy()
    df["ema_f"] = ema(df["close"], fast)
    df["ema_s"] = ema(df["close"], slow)
    df["rsi"] = rsi(df["close"])
    df["atr"] = atr(df)
    # 백테스트용 호가흐름 대용치: 봉 안에서 종가가 고저 범위 어디에 닫혔나(-1~+1)
    rng = (df["high"] - df["low"]).replace(0, float("nan"))
    df["flow"] = ((df["close"] - df["low"]) / rng * 2 - 1).fillna(0).rolling(3).mean()
    return df
