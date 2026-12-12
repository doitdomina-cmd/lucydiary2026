"""매일 장 마감 후 실행: 종목 목록을 훑어 '며칠 보유 스윙' 후보를 골라 picks.json 으로 저장.
  python make_picks.py          # 실제 시세(yfinance)로 생성
  python make_picks.py --demo   # 가짜 데이터로 예시 생성(연결 시험용)
규칙(일봉): 상승추세(EMA20>EMA60, 종가>EMA60) 중 눌림 뒤 EMA20 재돌파, RSI 45~65, 거래량 평균 이상.
손절=ATR*1.5 아래, 1차=+1R(절반 익절·손절 본전), 2차=+2.5R. 최대 10거래일 보유."""
import json, sys, datetime as dt
import numpy as np
import pandas as pd

UNIVERSE = {
    "005930.KS": "삼성전자", "000660.KS": "SK하이닉스", "373220.KS": "LG에너지솔루션", "207940.KS": "삼성바이오로직스",
    "005380.KS": "현대차", "000270.KS": "기아", "068270.KS": "셀트리온", "035420.KS": "NAVER", "035720.KS": "카카오",
    "005490.KS": "POSCO홀딩스", "051910.KS": "LG화학", "006400.KS": "삼성SDI", "105560.KS": "KB금융", "055550.KS": "신한지주",
    "086790.KS": "하나금융지주", "316140.KS": "우리금융지주", "012330.KS": "현대모비스", "028260.KS": "삼성물산",
    "066570.KS": "LG전자", "003550.KS": "LG", "034730.KS": "SK", "017670.KS": "SK텔레콤", "030200.KS": "KT",
    "015760.KS": "한국전력", "032830.KS": "삼성생명", "000810.KS": "삼성화재", "011200.KS": "HMM", "009150.KS": "삼성전기",
    "010130.KS": "고려아연", "329180.KS": "HD현대중공업", "042660.KS": "한화오션", "012450.KS": "한화에어로스페이스",
    "096770.KS": "SK이노베이션", "003670.KS": "포스코퓨처엠", "352820.KS": "하이브", "259960.KS": "크래프톤",
    "036570.KS": "엔씨소프트", "090430.KS": "아모레퍼시픽", "097950.KS": "CJ제일제당", "033780.KS": "KT&G",
    "018260.KS": "삼성에스디에스", "267260.KS": "HD현대일렉트릭", "034020.KS": "두산에너빌리티", "009540.KS": "HD한국조선해양",
    "011070.KS": "LG이노텍", "000100.KS": "유한양행", "024110.KS": "기업은행", "138040.KS": "메리츠금융지주",
    "247540.KQ": "에코프로비엠", "086520.KQ": "에코프로", "196170.KQ": "알테오젠", "028300.KQ": "HLB",
    "263750.KQ": "펄어비스", "035900.KQ": "JYP Ent.", "041510.KQ": "에스엠",
}
STOP_ATR, TP1_R, TP2_R, MAX_HOLD, COST = 1.5, 1.0, 2.5, 10, 0.003  # COST: 왕복 수수료+세금 대략


def prep(df):
    d = df.copy()
    c = d["close"]
    d["ema20"], d["ema60"] = c.ewm(span=20, adjust=False).mean(), c.ewm(span=60, adjust=False).mean()
    dl = c.diff()
    up, dn = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(), (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    d["rsi"] = (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50)
    pc = c.shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()
    d["volx"] = d["volume"] / d["volume"].rolling(20).mean()
    return d


def is_signal(d, i):
    if i < 62:
        return False
    r, q = d.iloc[i], d.iloc[i - 1]
    return bool(r.ema20 > r.ema60 and r.close > r.ema60 and q.close <= q.ema20 < r.close
                and 45 <= r.rsi <= 65 and r.volx >= 1.0)


def levels(entry, atr):
    risk = atr * STOP_ATR
    return entry - risk, entry + risk * TP1_R, entry + risk * TP2_R, risk


def simulate(d, i):
    """i일 신호 → 다음날 시가 진입. 결과를 R(손절폭 배수)로. 같은 날 손절·익절 겹치면 손절 우선."""
    if i + 1 >= len(d):
        return None
    entry = d.iloc[i + 1].open
    stop, tp1, tp2, risk = levels(entry, d.iloc[i].atr)
    r, left, hit1 = 0.0, 1.0, False
    for k in range(i + 1, min(i + 1 + MAX_HOLD, len(d))):
        row = d.iloc[k]
        if row.low <= stop:
            return r + left * (stop - entry) / risk - COST * entry / risk
        if not hit1 and row.high >= tp1:
            r, left, hit1, stop = 0.5 * TP1_R, 0.5, True, entry
        if hit1 and row.high >= tp2:
            return r + left * TP2_R - COST * entry / risk
    return r + left * (d.iloc[min(i + MAX_HOLD, len(d) - 1)].close - entry) / risk - COST * entry / risk


def analyze(data):
    """data: {코드: 일봉 DataFrame} → picks.json 내용"""
    picks, rs = [], []
    for code, df in data.items():
        if len(df) < 120:
            continue
        d = prep(df.reset_index(drop=True))
        for i in range(62, len(d) - 1 - MAX_HOLD):          # 과거 성적(결과가 확정된 신호만)
            if is_signal(d, i):
                x = simulate(d, i)
                if x is not None:
                    rs.append(x)
        n = len(d) - 1
        if is_signal(d, n):
            r = d.iloc[n]
            stop, tp1, tp2, risk = levels(r.close, r.atr)
            score = r.volx * 2 + (65 - abs(r.rsi - 55)) / 10 + (r.ema20 / r.ema60 - 1) * 100
            picks.append(dict(code=code.split(".")[0], name=UNIVERSE.get(code, code), close=round(r.close), entry=round(r.close),
                              stop=round(stop), tp1=round(tp1), tp2=round(tp2), stop_pct=round(-risk / r.close * 100, 1),
                              rsi=round(r.rsi), volx=round(r.volx, 1), score=round(float(score), 2),
                              hold="3~10 거래일"))
    picks.sort(key=lambda p: -p["score"])
    a = np.array(rs)
    stats = dict(n=int(len(a)), win=round(float((a > 0).mean() * 100), 1) if len(a) else None,
                 avg_r=round(float(a.mean()), 2) if len(a) else None,
                 worst_r=round(float(a.min()), 2) if len(a) else None)
    return dict(updated=dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
                universe=len(data), picks=picks[:5], stats=stats)


def fetch():
    import yfinance as yf
    out = {}
    for code in UNIVERSE:
        try:
            h = yf.Ticker(code).history(period="3y", auto_adjust=True)
            h = h.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
            h = h[h.volume > 0]
            if len(h):
                out[code] = h
        except Exception as e:
            print("건너뜀", code, e)
    return out


def demo():
    r = np.random.default_rng(17)
    out = {}
    for k, code in enumerate(list(UNIVERSE)[:30]):
        n = 700
        c = 50000 * np.exp(np.cumsum(0.0004 * np.sin(np.arange(n) / 90 + k) + r.normal(0, 0.017, n)))
        o = np.r_[c[0], c[:-1]]
        out[code] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * (1 + abs(r.normal(0, .007, n))),
                                  "low": np.minimum(o, c) * (1 - abs(r.normal(0, .007, n))), "close": c,
                                  "volume": r.uniform(1e5, 3e5, n)})
    return out


if __name__ == "__main__":
    is_demo = "--demo" in sys.argv
    res = analyze(demo() if is_demo else fetch())
    res["demo"] = is_demo
    json.dump(res, open(__file__.rsplit("/", 1)[0] + "/picks.json" if "/" in __file__ else "picks.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res["stats"], ensure_ascii=False), "후보", len(res["picks"]), "개")
