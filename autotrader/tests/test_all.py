import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import pandas as pd
from broker import PaperBroker
from strategy import Params
import backtest


def mk(**k):
    return Params(slippage=0, fee=0, **k)


def test_long_stop():
    b = PaperBroker(10_000, mk(), lambda *_: None)
    b.open("long", 100, 2, 0)                       # 손절거리 3 → 97
    b.on_candle({"high": 101, "low": 96}, 1)
    assert b.pos is None and b.trades[-1].reason == "손절"
    assert abs(b.equity - 9900) < 1e-6              # 정확히 계좌의 1% 손실


def test_short_partial_then_breakeven():
    b = PaperBroker(10_000, mk(), lambda *_: None)
    b.open("short", 100, 2, 0)                       # 손절 103, 1차 97, 2차 92.5
    b.on_candle({"high": 100, "low": 96.5}, 1)
    assert b.pos.tp1_done and b.pos.stop == 100
    b.on_candle({"high": 100.5, "low": 99}, 2)       # 본전 손절
    assert b.pos is None and b.trades[-1].reason == "본전손절"
    assert b.equity > 10_000                         # 1차 익절분만큼 이익


def test_stop_wins_same_candle():
    b = PaperBroker(10_000, mk(), lambda *_: None)
    b.open("long", 100, 2, 0)
    b.on_candle({"high": 110, "low": 90}, 1)
    assert b.trades[-1].reason == "손절"


def test_backtest_runs():
    b, s = backtest.run(backtest.synthetic())
    assert s["청산횟수"] > 0
