"""Write the findings and recommendations shown in the report, calculated from the loaded data.

The numbers and directions come from the reporting tables. Every line states what kind of evidence it has.
Run after scripts/retention_statistics.py.
"""
import argparse

import db

FACT, ASSOCIATION, HYPOTHESIS = "Established in this data", "Association, not shown to be a cause", "Hypothesis to test"


def pct(v, digits=1):
    return f"{v * 100:.{digits}f}%"


def points(v):
    return f"{abs(v) * 100:.1f} points"


def money(v):
    return f"NTD {v / 1e6:,.1f}M" if v >= 1e6 else f"NTD {v:,.0f}"


def build(con) -> list:
    one = lambda sql: con.execute(sql).fetchone()  # noqa: E731
    base = "rpt.fact_expiry JOIN rpt.dim_month AS m USING (month_key) JOIN rpt.dim_segment AS s USING (segment_key) JOIN rpt.dim_tenure AS t USING (tenure_month) WHERE m.is_measurable"
    rate = "sum(churned)::float8 / sum(expiring)"
    findings, actions = [], []

    y15, y16 = (one(f"SELECT {rate} FROM {base} AND s.payment_status = 'Paid' AND m.month_key BETWEEN {y}02 AND {y}12")[0] for y in (2015, 2016))
    paid, free, free_expiring, free_churned = one(f"""SELECT sum(churned) FILTER (WHERE payment_status = 'Paid')::float8 / sum(expiring) FILTER (WHERE payment_status = 'Paid'),
        sum(churned) FILTER (WHERE payment_status = 'Free')::float8 / sum(expiring) FILTER (WHERE payment_status = 'Free'),
        sum(expiring) FILTER (WHERE payment_status = 'Free')::float8 / sum(expiring), sum(churned) FILTER (WHERE payment_status = 'Free')::float8 / sum(churned) FROM {base}""")
    overall, exposure = one(f"SELECT {rate}, sum(churned_exposure) FROM {base}")
    change = (f"was stable: {pct(y15)} in February to December 2015 and {pct(y16)}" if abs(y16 - y15) < 0.0025
              else f"{'fell' if y16 < y15 else 'rose'} from {pct(y15)} in February to December 2015 to {pct(y16)}")
    findings.append((f"Churn of paid subscriptions {change} in the same months of 2016.", FACT))
    findings.append((f"Free periods must be read apart: {pct(free)} churn, against {pct(paid)} for paid subscriptions. They are {pct(free_expiring)} of expiries but {pct(free_churned, 0)} of churn, which lifts the overall rate to {pct(overall)}.", FACT))

    first, late, first_share = one(f"""SELECT sum(churned) FILTER (WHERE band_order = 1)::float8 / sum(expiring) FILTER (WHERE band_order = 1),
        sum(churned) FILTER (WHERE band_order = 5)::float8 / sum(expiring) FILTER (WHERE band_order = 5),
        sum(churned) FILTER (WHERE band_order = 1)::float8 / sum(churned) FROM {base} AND s.acquisition_class = 'Likely new'""")
    findings.append((f"Among likely new customers, free periods included, churn is {pct(first)} at the end of the first month and {pct(late)} after a year. The first month holds {pct(first_share, 0)} of their churn.", FACT))

    raw = one("SELECT manual_rate, automatic_rate, difference FROM rpt.stat_adjusted WHERE sort_order = 1")
    share, crude, gap, *limits = one("""SELECT share_of_customers, crude_difference, difference, diff_low, diff_high
        FROM rpt.stat_adjusted ORDER BY sort_order DESC LIMIT 1""")
    low, high = sorted(abs(v) * 100 for v in limits)
    findings.append((f"In the last complete month, churn was {pct(raw[0])} with manual and {pct(raw[1])} with automatic renewal, a gap of {points(raw[2])}.", ASSOCIATION))
    findings.append((f"Only {pct(share, 0)} of those customers can be compared with similar customers of the other renewal type. In this group the gap is {points(crude)} before "
                     f"and {points(gap)} after matching (95% interval {low:.1f} to {high:.1f}). It says nothing about the other {pct(1 - share, 0)}.", ASSOCIATION))

    method, m_rate, m_share, m_exp = one(f"""SELECT payment_method_id, {rate}, sum(churned)::float8 / sum(sum(churned)) OVER (), sum(expiring)::float8 / sum(sum(expiring)) OVER ()
        FROM {base} AND s.payment_status = 'Paid' GROUP BY 1 ORDER BY (sum(churned) - sum(expiring) * {paid}) DESC LIMIT 1""")
    findings.append((f"Among paid subscriptions, payment method {method} has the most churn above average: {pct(m_exp, 0)} of expiries but {pct(m_share, 0)} of churn, at a rate of {pct(m_rate)}.", ASSOCIATION))

    silent, after = one(f"SELECT 1 - sum(cancelled_churned)::float8 / sum(churned), sum(cancelled_churned)::float8 / NULLIF(sum(cancelled), 0) FROM {base}")
    findings.append((f"{pct(silent, 0)} of churned subscribers never cancelled: they simply did not renew. Of those who did cancel, {pct(1 - after, 0)} subscribed again within 30 days.", FACT))

    back = one("""WITH known AS (SELECT month_key FROM rpt.dim_month WHERE is_measurable AND month_end + 180 <= (SELECT max(month_end) FROM rpt.dim_month))
        SELECT (SELECT sum(returned) FROM rpt.fact_return JOIN known USING (month_key) WHERE return_step <= 6)::float8
             / (SELECT sum(churned) FROM rpt.fact_expiry JOIN known USING (month_key))""")[0]
    findings.append((f"{pct(back, 0)} of churned subscribers came back within 180 days of expiry.", FACT))

    top = one(f"""SELECT plan_group, renewal_type, sum(churned_exposure) / {exposure}, {rate}, sum(expiring)::float8 / sum(sum(expiring)) OVER ()
        FROM {base} AND s.payment_status = 'Paid' GROUP BY 1, 2 ORDER BY sum(churned_exposure) DESC LIMIT 1""")
    name = f"{top[0]} plans with {top[1].lower()} renewal"
    findings.append((f"{name} make up {pct(top[2], 0)} of the 30-day revenue exposure of churned subscribers, {money(exposure)} in total.", FACT))

    focus = one(f"""SELECT plan_group, renewal_type, {rate}, sum(churned_exposure) / {exposure}, sum(expiring)::float8 / sum(sum(expiring)) OVER ()
        FROM {base} AND s.payment_status = 'Paid' AND plan_group <> 'Unknown length' GROUP BY 1, 2
        ORDER BY (sum(churned) - sum(expiring) * {overall}) * sum(churned_exposure) / NULLIF(sum(churned), 0) DESC NULLS LAST LIMIT 1""")
    name = f"{focus[0][0].lower() + focus[0][1:]} plans with {focus[1].lower()} renewal"
    actions.append((f"Start with paid {name}. They combine high churn ({pct(focus[2])}) with high exposure: {pct(focus[4], 0)} of paid expiring subscriptions but {pct(focus[3], 0)} of exposure.",
                    "Priority based on established figures"))
    actions.append((f"Contact new customers before their first renewal, where {pct(first_share, 0)} of new customer churn happens. Test the message on a random half.", f"Timing established. Effect: {HYPOTHESIS.lower()}"))
    actions.append(("Offer automatic renewal to manual payers in a controlled, randomised experiment. The observed gaps are associations and do not show what the offer would achieve.", HYPOTHESIS))
    actions.append((f"Send a reminder and a simple way to pay when a subscription expires, because {pct(silent, 0)} of churn happens without a cancellation.", f"Pattern established. Effect: {HYPOTHESIS.lower()}"))
    actions.append((f"Review payment method {method} for failed payments and expired vouchers or contracts. The data does not contain the reason.", HYPOTHESIS))
    actions.append((f"Plan win-back offers with natural returns in mind. {pct(back, 0)} come back without any known campaign, so measure against a control group.", f"Return rate established. Effect: {HYPOTHESIS.lower()}"))
    return [(i, section, f"{i - offset}. {body}", basis) for offset, section, rows in ((0, "Finding", findings), (len(findings), "Recommendation", actions))
            for i, (body, basis) in enumerate(rows, offset + 1)]


def run(database: str) -> list:
    with db.connect(database) as con:
        rows = build(con)
        con.execute("TRUNCATE rpt.finding")
        with con.cursor() as cur:
            cur.executemany("INSERT INTO rpt.finding VALUES (%s, %s, %s, %s)", rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    args = parser.parse_args()
    rows = run(db.DATABASES[args.profile])
    text = "\n".join(f"{body}  [{basis}]" for _, _, body, basis in rows)
    (db.RESULTS[args.profile] / "findings.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
