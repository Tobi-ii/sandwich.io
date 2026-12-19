import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
from metrics import cost_coverage_pct, gross_profit, net_profit, cost_status, cost_coverage_detail, pnl_breakdown


def _df(coverage):
    # Build a tiny sales df with given cost coverage
    rows = []
    # costed rows
    n_costed = int(round(coverage * 1000))
    for i in range(1000):
        rows.append({"date": "2024-01-01", "receipt_key": "r1", "item_name": "A",
                     "qty": 1, "unit_price": 10, "line_total": 10,
                     "unit_cost": 5 if i < n_costed else None,
                     "category": "Food", "dish": "A", "payment": "Cash",
                     "daypart": "Lunch", "month_label": "Jan", "month_start": "2024-01-01"})
    return pd.DataFrame(rows)


def test_coverage_boundary():
    for cov_target in (0.0, 0.4, 0.949, 0.95, 1.0):
        df = _df(cov_target)
        cc = cost_coverage_pct(df)
        assert abs(cc - cov_target) < 1e-9 or cov_target in (0.0,)
        gp = gross_profit(df)
        if cov_target < 0.95:
            assert gp is None
        else:
            assert gp is not None
        np_ = net_profit(df)
        if cov_target < 0.95:
            assert np_ is None


def test_net_profit_filter_context():
    from dataclasses import dataclass

    @dataclass
    class FC:
        categories: list = None
        payments: list = None
        dayparts: list = None
        def blocks_net_profit(self):
            return bool(self.categories or self.payments or self.dayparts)

    df = _df(1.0)
    # unfiltered -> value
    assert net_profit(df, filter_context=FC()) is not None
    # month-only (no cat/pay/dp) -> value
    assert net_profit(df, filter_context=FC(categories=[], payments=[], dayparts=[])) is not None
    # each prohibited dimension -> None
    for kw in ("categories", "payments", "dayparts"):
        fc = FC(**{kw: ["x"]})
        assert net_profit(df, filter_context=fc) is None, kw


def test_cost_status_precision():
    df = _df(0.949)
    s = cost_status(df)
    assert "94.90%" in s or "94.9" in s
    assert s != "Cost data incomplete: 95% of revenue costed"


def test_cost_coverage_detail():
    df = _df(0.5)
    d = cost_coverage_detail(df)
    assert "coverage" in d and "uncosted_items" in d and "unlocked" in d
    assert d["unlocked"] is False


def test_pnl_breakdown_gating_and_filter_blank():
    # Below 95% coverage the whole ladder is gated.
    assert pnl_breakdown(_df(0.5)) is None

    df = _df(1.0)
    pl = pnl_breakdown(df)
    assert pl is not None
    assert pl["Net Profit"] is not None
    assert abs(pl["Revenue"] - 10000.0) < 1e-9
    assert abs(pl["COGS"] - 5000.0) < 1e-9
    assert abs(pl["Gross Profit"] - 5000.0) < 1e-9

    # A prohibited filter blanks Net Profit but leaves gross measures intact.
    from dataclasses import dataclass

    @dataclass
    class FC:
        payments: list = None

        def blocks_net_profit(self):
            return bool(self.payments)

    filtered = pnl_breakdown(df, filter_context=FC(payments=["Cash"]))
    assert filtered is not None
    assert "Net Profit" not in filtered
    assert filtered["Gross Profit"] is not None


def test_demo_data_unlocks_profit_and_is_deterministic():
    from demo_data import build_demo_data
    from metrics import all_measures

    df1, ex1 = build_demo_data()
    df2, _ = build_demo_data()
    assert len(df1) == len(df2) and df1["line_total"].sum() == df2["line_total"].sum()
    assert len(df1) == 4437
    m = all_measures(df1, ex1)
    assert abs(m["Revenue"] - 19440100.0) < 1e-6
    assert m["Cost Coverage %"] >= 0.95
    assert m["Net Profit"] is not None
