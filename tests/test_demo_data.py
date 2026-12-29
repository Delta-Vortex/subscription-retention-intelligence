"""Data quality and reporting rules on the synthetic database."""
import db
import reconcile
import validate


def value(con, sql):
    return con.execute(sql).fetchone()[0]


def test_independent_calculation_matches(demo):
    result = validate.validate(db.DATABASES["demo"], db.DATA["demo"])
    assert (result.figures == result.matching).all(), result.to_string()


def test_source_labels_match(demo):
    wrong = value(demo, """SELECT count(*) FROM staging.train AS t JOIN core.customer_key USING (msno) JOIN core.expiry AS x USING (customer_id)
                           WHERE x.expiry_month = DATE '2017-02-01' AND (t.is_churn = 1) <> (x.outcome = 'Churned')""")
    assert wrong / value(demo, "SELECT count(*) FROM staging.train") < 0.005


def test_every_source_row_is_accounted_for(demo):
    assert value(demo, "SELECT sum(copies) FROM core.txn") == value(
        demo, "SELECT (SELECT count(*) FROM staging.transactions) + (SELECT count(*) FROM staging.transactions_v2)")


def test_planted_defects_are_found(demo):
    found = dict(demo.execute("SELECT check_name, row_count FROM rpt.data_quality").fetchall())
    for name in ("Exact repeated rows", "Impossible expiry date", "Purchase that expires before it starts",
                 "Plan with a length of 0 days", "Customers without a member record"):
        assert found[name] > 0, name


def test_one_expiry_per_customer_and_month(demo):
    assert value(demo, "SELECT count(*) - count(DISTINCT (customer_id, expiry_month)) FROM core.expiry") == 0


def test_no_churn_after_the_last_measurable_month(demo):
    assert value(demo, "SELECT sum(churned) FROM rpt.fact_expiry WHERE month_key > 201702") == 0
    assert value(demo, "SELECT sum(not_yet_known) FROM rpt.fact_expiry WHERE month_key <= 201702") == 0


def test_outcomes_add_up(demo):
    assert value(demo, "SELECT sum(expiring - renewed - churned - not_yet_known) FROM rpt.fact_expiry") == 0


def test_cancellation_and_churn_differ(demo):
    renewed_after_cancel, churned_without_cancel = demo.execute(
        "SELECT sum(cancelled - cancelled_churned), sum(churned - cancelled_churned) FROM rpt.fact_expiry WHERE month_key <= 201702").fetchone()
    assert renewed_after_cancel > 0 and churned_without_cancel > 0


def test_payments_match_the_cleaned_transactions(demo):
    assert value(demo, "SELECT sum(amount) FROM rpt.fact_payment") == value(
        demo, "SELECT sum(amount_paid) FROM core.txn WHERE issue IS NULL AND NOT is_cancel")


def test_retention_never_rises(demo):
    assert value(demo, """SELECT count(*) FROM (
        SELECT sum(retained) - lag(sum(retained)) OVER (PARTITION BY month_key ORDER BY cohort_age) AS change
        FROM rpt.fact_cohort GROUP BY month_key, cohort_age) AS c WHERE change > 0""") == 0


def test_cohort_cells_cover_the_whole_cohort(demo):
    assert value(demo, """SELECT count(*) FROM (SELECT month_key, count(DISTINCT size) AS sizes FROM (
        SELECT month_key, cohort_age, sum(cohort_size) AS size FROM rpt.fact_cohort GROUP BY 1, 2) AS a GROUP BY 1) AS b WHERE sizes > 1""") == 0


def test_reporting_tables_hold_no_customer_identifiers(demo):
    assert value(demo, """SELECT count(*) FROM information_schema.columns
                          WHERE table_schema = 'rpt' AND column_name IN ('msno', 'customer_id')""") == 0


def test_first_month_is_left_out_of_rates(demo):
    assert value(demo, "SELECT count(*) FROM rpt.dim_month WHERE is_measurable") == 25
    assert value(demo, "SELECT is_measurable FROM rpt.dim_month WHERE month_key = 201501") is False


def test_no_rows_are_lost_in_the_reporting_tables(demo):
    assert value(demo, "SELECT sum(expiring) FROM rpt.fact_expiry") == value(demo, "SELECT count(*) FROM core.expiry WHERE outcome <> 'Not yet due'")
    assert value(demo, "SELECT sum(cohort_size) FROM rpt.fact_cohort WHERE cohort_age = 0") == value(
        demo, "SELECT count(*) FROM core.customer WHERE first_purchase_date IS NOT NULL")


def test_report_is_labelled_as_synthetic(demo):
    synthetic, label = demo.execute("SELECT is_synthetic, label FROM rpt.data_source").fetchone()
    assert synthetic and label.startswith("SYNTHETIC DATA")


def test_reconciliation_uses_the_same_months_in_both_years(demo):
    data = reconcile.Data(demo)
    months = data.months[data.months.year == "2016"]
    result = reconcile.measures(data, months, {})
    now, before = (demo.execute("SELECT sum(churned)::float8 / sum(expiring) FROM rpt.fact_expiry WHERE month_key BETWEEN %s AND %s",
                                (y * 100 + 2, y * 100 + 12)).fetchone()[0] for y in (2016, 2015))
    assert abs(result["Churn Rate Change"] - (now - before)) < 1e-12
