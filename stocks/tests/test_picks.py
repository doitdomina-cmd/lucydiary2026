import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import make_picks as m


def test_levels():
    stop, tp1, tp2, risk = m.levels(100, 2)
    assert (stop, tp1, tp2, risk) == (97, 103, 107.5, 3)


def test_analyze_demo_shape():
    res = m.analyze(m.demo())
    assert res["stats"]["n"] > 0 and len(res["picks"]) <= 5
    for p in res["picks"]:
        assert p["stop"] < p["entry"] < p["tp1"] < p["tp2"]
