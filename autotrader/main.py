"""사용법:
  python main.py backtest [파일.csv]   # CSV(open,high,low,close,volume) 없으면 가짜 데이터로 시험
  python main.py live                  # 거래소 데모(testnet)에서 실시간 모의매매 (pip install ccxt)
"""
import sys

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    if mode == "live":
        import live
        live.run()
    else:
        import pandas as pd, backtest
        df = pd.read_csv(sys.argv[2]) if len(sys.argv) > 2 else backtest.synthetic()
        b, s = backtest.run(df)
        print(s)
