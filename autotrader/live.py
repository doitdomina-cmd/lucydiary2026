"""실시간(데모) 루프. ccxt로 거래소 testnet/demo의 5분봉 + 호가를 읽고 페이퍼 브로커로 모의매매.
주문은 거래소로 보내지 않음(가상 체결) → 로직 검증용. 실거래 연결은 의도적으로 안 넣음."""
import os, time
import pandas as pd
from indicators import add_indicators, orderbook_imbalance
from strategy import Params, signal
from broker import PaperBroker
from notify import make_notifier


def run(exchange="bybit", symbol="BTC/USDT:USDT", tf="5m", equity=10_000.0):
    import ccxt
    ex = getattr(ccxt, exchange)({"enableRateLimit": True})
    if os.getenv("USE_TESTNET", "1") == "1":
        ex.set_sandbox_mode(True)
    p, notify = Params(), make_notifier()
    b = PaperBroker(equity, p, notify)
    notify(f"봇 시작(모의) {exchange} {symbol} {tf}")
    last_ts, wait = None, 0
    while True:
        try:
            raw = ex.fetch_ohlcv(symbol, tf, limit=200)[:-1]          # 마지막은 진행중 봉 → 제외
            if raw[-1][0] != last_ts:
                last_ts = raw[-1][0]
                df = add_indicators(pd.DataFrame(raw, columns=["ts", "open", "high", "low", "close", "volume"]), p.fast, p.slow)
                c, had = df.iloc[-1], b.pos is not None
                b.on_candle(c, c["ts"])
                if had and b.pos is None:
                    wait = p.cooldown
                if b.pos is None:
                    if wait > 0:
                        wait -= 1
                    else:
                        ob = ex.fetch_order_book(symbol, 20)
                        s = signal(df, len(df) - 1, p, orderbook_imbalance(ob["bids"], ob["asks"]))
                        if s:
                            b.open(s, c["close"], c["atr"], c["ts"])
        except Exception as e:                                        # 네트워크 오류 등: 알리고 계속
            notify(f"⚠️ 오류: {e}")
        time.sleep(20)
