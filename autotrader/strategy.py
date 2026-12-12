"""매매 규칙. AI가 판단하는 게 아니라 아래 규칙대로만 신호를 냄."""
from dataclasses import dataclass


@dataclass
class Params:
    fast: int = 20
    slow: int = 60
    flow_min: float = 0.15      # 호가/체결 흐름 최소 강도
    rsi_long: tuple = (50, 70)
    rsi_short: tuple = (30, 50)
    stop_atr: float = 1.5       # 손절 거리 = ATR * 1.5 (칼손절)
    tp1_r: float = 1.0          # 1R에서 절반 익절 후 손절을 본전으로
    tp2_r: float = 2.5          # 2.5R에서 나머지 익절
    tp1_frac: float = 0.5
    risk_pct: float = 0.01      # 한 번 질 때 계좌의 1%만 잃도록 수량 계산
    max_leverage: float = 5.0
    fee: float = 0.00055        # 편도 수수료
    slippage: float = 0.0002
    cooldown: int = 3           # 청산 후 N봉 쉬기


def signal(df, i: int, p: Params, obi=None):
    """i번째(닫힌) 봉에서 'long' / 'short' / None. obi가 있으면(실시간) 호가 불균형 사용, 없으면 flow."""
    if i < p.slow + 2:
        return None
    r, q = df.iloc[i], df.iloc[i - 1]
    flow = obi if obi is not None else r["flow"]
    up = r["ema_f"] > r["ema_s"] and r["close"] > r["ema_s"]
    dn = r["ema_f"] < r["ema_s"] and r["close"] < r["ema_s"]
    # 눌림 후 단기선 재돌파 = 추세 방향 진입
    if up and q["close"] <= q["ema_f"] < r["close"] and p.rsi_long[0] <= r["rsi"] <= p.rsi_long[1] and flow >= p.flow_min:
        return "long"
    if dn and q["close"] >= q["ema_f"] > r["close"] and p.rsi_short[0] <= r["rsi"] <= p.rsi_short[1] and flow <= -p.flow_min:
        return "short"
    return None
