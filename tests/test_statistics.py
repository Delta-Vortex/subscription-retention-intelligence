"""Statistical formulas against published or hand-calculated values."""
import pandas as pd
import pytest

import retention_statistics as rs


def test_wilson_interval():
    # 10 of 100: 5.52% to 17.44%
    assert rs.wilson(10, 100) == pytest.approx((0.05523, 0.17437), abs=1e-4)
    assert rs.wilson(0, 50)[0] == pytest.approx(0)


def test_newcombe_difference():
    # Newcombe (1998), 56/70 against 48/80: 0.2000 (0.0524 to 0.3339)
    assert rs.difference(56, 70, 48, 80) == pytest.approx((0.2, 0.0524, 0.3339), abs=1e-4)


def test_relative_risk():
    rr, low, high = rs.relative_risk(20, 100, 10, 100)
    assert (rr, low, high) == pytest.approx((2.0, 0.9866, 4.0545), abs=1e-3)


def test_adjustment_removes_a_pure_mix_effect():
    # Within each plan both renewal types churn equally. Only the mix differs.
    rows = []
    for plan, rate, manual, automatic in (("A", 0.5, 800, 200), ("B", 0.1, 200, 800)):
        for kind, n in (("Manual", manual), ("Automatic", automatic)):
            rows += [(plan, kind, int(i < n * rate)) for i in range(n)]
    data = pd.DataFrame(rows, columns=["plan", "renewal_type", "churned"])
    data["everyone"] = 1
    assert rs.adjusted(data, ["everyone"])[5] == pytest.approx(-0.24)
    assert rs.adjusted(data, ["plan"])[5] == pytest.approx(0)
    assert rs.adjusted(data, ["plan"])[8] == pytest.approx(1)


def test_retention_curve_with_censoring():
    # 300 customers: 50 leave on day 30, 50 are censored on day 40, 50 of the remaining 200 leave on day 60
    times = pd.DataFrame({"days": [30] * 50 + [40] * 50 + [60] * 50 + [90] * 150, "churned": [1] * 50 + [0] * 50 + [1] * 50 + [0] * 150})
    curve = rs.curve("test", times).set_index(1)[4]
    assert curve[30] == pytest.approx(250 / 300)
    assert curve[60] == pytest.approx(250 / 300 * 150 / 200)


def test_adjustment_reports_the_customers_it_covers():
    # Plan B has only automatic renewal, so its customers cannot be compared
    rows = [("A", "Manual", int(i < 30)) for i in range(100)] + [("A", "Automatic", int(i < 10)) for i in range(100)]
    rows += [("B", "Automatic", 0) for _ in range(800)]
    data = pd.DataFrame(rows, columns=["plan", "renewal_type", "churned"])
    customers, share, crude, *_ , = rs.adjusted(data, ["plan"])
    assert (customers, share) == (200, 0.2)
    assert crude == pytest.approx(-0.2)
