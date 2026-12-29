"""Subscription lifecycle rules on hand-written cases."""
import datetime as dt

import pytest

import validate


def expiries(con, name):
    rows = con.execute("""SELECT expiry_date, outcome FROM core.expiry JOIN core.customer_key USING (customer_id)
                          WHERE msno = %s ORDER BY expiry_date""", (name,)).fetchall()
    return [(d.isoformat(), o) for d, o in rows]


def field(con, name, column, table="core.expiry"):
    return [r[0] for r in con.execute(f"""SELECT {column} FROM {table} JOIN core.customer_key USING (customer_id)
                                          WHERE msno = %s ORDER BY 1""", (name,)).fetchall()]


@pytest.mark.parametrize("name, expected", [
    ("doc_churned", [("2017-02-28", "Renewed"), ("2017-03-15", "Not yet known")]),
    ("doc_plan_change", [("2016-02-28", "Renewed"), ("2016-03-16", "Renewed"), ("2016-06-30", "Churned")]),
    ("doc_not_in_scope", [("2016-02-28", "Renewed"), ("2016-03-16", "Renewed"), ("2016-04-02", "Churned")]),
    ("back_on_day_30", [("2016-01-31", "Renewed"), ("2016-03-31", "Churned")]),
    ("back_on_day_31", [("2016-01-31", "Churned"), ("2016-04-01", "Churned")]),
    ("expires_feb_2017", [("2017-02-28", "Churned")]),
    ("expires_mar_2017", [("2017-03-01", "Not yet known")]),
    ("expires_later", [("2017-04-14", "Not yet due")]),
    ("renewed_mar_2017", [("2017-03-03", "Renewed"), ("2017-04-02", "Not yet due")]),
    ("cancel_then_leave", [("2016-01-31", "Churned")]),
    ("cancel_ends_early", [("2016-01-10", "Churned")]),
    ("late_cancel", [("2016-01-31", "Churned")]),
    ("repeated_row", [("2016-01-31", "Churned")]),
    ("early_renewals", [("2016-01-31", "Renewed"), ("2016-03-31", "Churned")]),
    ("same_day_change", [("2016-01-31", "Renewed"), ("2016-04-14", "Churned")]),
    ("same_day_reversal", [("2016-01-31", "Churned")]),
    ("shorter_overlap", [("2016-06-30", "Churned")]),
    ("short_plans", [("2016-03-15", "Churned")]),
    ("bad_expiry", [("2016-01-31", "Churned")]),
    ("ends_before_start", [("2016-01-31", "Churned")]),
    ("zero_length", [("2016-01-31", "Churned")]),
    ("returns_twice", [("2015-03-03", "Churned"), ("2015-07-31", "Churned"), ("2016-01-31", "Churned")]),
    ("trial_converts", [("2016-01-08", "Renewed"), ("2016-02-07", "Churned")]),
])
def test_expiries_and_outcomes(cases, name, expected):
    assert expiries(cases, name) == expected


@pytest.mark.parametrize("name, expected", [
    ("new_customer", "Likely new"),
    ("old_registration", "Unknown history"),
    ("no_member_record", "Unknown history"),
    ("existing_customer", "Existing"),
    ("opens_with_cancel", "Existing"),
    ("adds_to_coverage", "Existing"),
])
def test_acquisition_class(cases, name, expected):
    assert field(cases, name, "acquisition_class", "core.customer") == [expected]


def test_impossible_age_is_unknown(cases):
    assert field(cases, "old_registration", "age_band", "core.customer") == ["Unknown"]


def test_tenure_restarts_after_churn(cases):
    # 30 days, then 60 days in the second period, then 30 days in the third
    assert field(cases, "returns_twice", "tenure_days") == [30, 30, 60]


def test_cancellation_rows_are_not_payments(cases):
    assert field(cases, "cancel_then_leave", "paid_in_spell") == [100]


def test_zero_length_plan_has_no_exposure(cases):
    n, exposure = cases.execute("""SELECT sum(churned_with_exposure), sum(churned_exposure) FROM rpt.fact_expiry
                                   JOIN rpt.dim_segment USING (segment_key) WHERE plan_group = 'Unknown length'""").fetchone()
    assert (n, exposure) == (0, 0)


def test_exposure_is_the_last_payment_for_30_days(cases):
    # 280 for 90 days
    exposure = cases.execute("""SELECT sum(churned_exposure) FROM rpt.fact_expiry JOIN rpt.dim_segment USING (segment_key)
                                WHERE plan_group = '2-3 months' AND month_key = 201604""").fetchone()[0]
    assert exposure == pytest.approx(280 / 90 * 30)


def test_observation_settings(cases):
    assert cases.execute("SELECT cutoff, last_measurable_month FROM core.config").fetchone() == (dt.date(2017, 3, 31), dt.date(2017, 2, 1))


def test_python_agrees_on_the_cases(cases, case_folder):
    result = validate.validate("retention_test", case_folder)
    assert (result.figures == result.matching).all(), result.to_string()
