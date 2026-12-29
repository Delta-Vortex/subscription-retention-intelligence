"""Compare every exported Power BI figure with PostgreSQL.

The export is the copied result of the DAX query "Reconciliation export". The expected values start from the
reporting tables in PostgreSQL, and the logic of each measure is written again here in Python, so an error in a
DAX measure or a relationship shows up as a difference. scripts/validate.py checks the reporting tables themselves.
"""
import argparse
import sys

import pandas as pd

import db

SEGMENT = {"Acquisition class": "acquisition_class", "Paid or free": "payment_status", "Plan length": "plan_group",
           "Payment method": "method", "Renewal type": "renewal_type", "Registration channel": "registration_channel", "Age band": "age_band"}
FACTS = ["fact_expiry", "fact_active", "fact_start", "fact_payment", "fact_cohort", "fact_return"]


def ratio(a, b):
    return a / b if b else None


class Data:
    def __init__(self, con):
        self.months = db.query(con, "SELECT * FROM rpt.dim_month ORDER BY month_key")
        self.months["label"] = [d.strftime("%b %Y") for d in self.months.month_start]
        self.months["year"] = [str(d.year) for d in self.months.month_start]
        self.months["position"] = range(len(self.months))
        segment = db.query(con, "SELECT *, 'Method ' || payment_method_id AS method FROM rpt.dim_segment")
        tenure = db.query(con, "SELECT tenure_month, tenure_band FROM rpt.dim_tenure")
        self.facts = {f: db.query(con, f"SELECT * FROM rpt.{f}").merge(segment, on="segment_key") for f in FACTS}
        self.facts["fact_expiry"] = self.facts["fact_expiry"].merge(tenure, on="tenure_month")
        for frame in self.facts.values():
            for column in [*SEGMENT.values(), "tenure_band"]:
                if column in frame:
                    frame[column] = frame[column].astype("category")
        # A tenure band filters only the expiry table, so its other tables stay complete.

    def select(self, fact, filters):
        rows = self.facts[fact]
        for column, value in filters.items():
            if column in rows:
                rows = rows[rows[column] == value]
        return rows


def measures(data: Data, months: pd.DataFrame, filters: dict) -> dict:
    keys = set(months.month_key)
    complete = set(months[months.is_measurable].month_key)
    rows = {f: data.select(f, filters) for f in FACTS}
    in_months = {f: r[r.month_key.isin(keys)] for f, r in rows.items()}
    e = in_months["fact_expiry"]
    c = e[e.month_key.isin(complete)]
    out = {}

    def total(name, frame, column):
        out[name] = float(frame[column].sum()) if len(frame) else None
        return out[name] or 0

    expiring = total("Expiring Subscribers", c, "expiring")
    churned = total("Churned Subscribers", c, "churned")
    renewed = total("Renewed Subscribers", c, "renewed")
    out["Churn Rate"], out["Renewal Rate"] = ratio(churned, expiring), ratio(renewed, expiring)
    position = data.months.set_index("month_key").position
    before = [data.months.month_key.iloc[position[k] - 1] for k in complete if position[k] > 0]
    a = rows["fact_active"]
    opening_rows = [a[a.month_key == k] for k in before]
    opening = float(sum(r.active.sum() for r in opening_rows))
    out["Opening Subscribers"] = opening if any(len(r) for r in opening_rows) else None
    # Tenure exists only for expiries, so measures that combine tables ignore a tenure filter.
    no_tenure = data.select("fact_expiry", {x: v for x, v in filters.items() if x != "tenure_band"})
    base = no_tenure[no_tenure.month_key.isin(complete) & (no_tenure.month_key > 201501)]
    left = total("Churned Opening Subscribers", base, "churned_from_opening_base")
    out["Subscriber Retention Rate"] = 1 - left / opening if opening else None
    total("Not Yet Known Subscribers", e, "not_yet_known")
    out["Churn Rate Without Prepaid"] = ratio(churned, expiring - float(c.renewed_before_month.sum()))
    every_complete = set(data.months[data.months.is_measurable].month_key)
    pairs = {k: data.months.month_key.iloc[position[k] - 12] for k in complete if position[k] >= 12}
    pairs = {k: before for k, before in pairs.items() if before in every_complete}
    earlier = list(pairs.values())
    p = rows["fact_expiry"]
    p = p[p.month_key.isin(earlier)]
    out["Churn Rate Same Month Last Year"] = ratio(float(p.churned.sum()), float(p.expiring.sum()))
    same_months = c[c.month_key.isin(pairs)]
    now, then = ratio(float(same_months.churned.sum()), float(same_months.expiring.sum())), out["Churn Rate Same Month Last Year"]
    out["Churn Rate Change"] = now - then if now is not None and then is not None else None

    last = max(keys)
    total("Active Subscribers", a[a.month_key == last], "active")
    s = in_months["fact_start"]
    total("New Observed Subscribers", s, "new_observed")
    total("Likely New Subscribers", s[s.acquisition_class == "Likely new"], "new_observed")
    total("Reactivated Subscribers", s, "reactivated")

    cancelled = total("Cancelled Expiries", c, "cancelled")
    cancelled_churned = float(c.cancelled_churned.sum())
    out["Churn Rate After Cancellation"] = ratio(cancelled_churned, cancelled)
    out["Churn Without Cancellation %"] = ratio(churned - cancelled_churned, churned)
    out["Average Observed Tenure"] = ratio(float(c.tenure_days.sum()), expiring * 30)
    free = c[c.payment_status == "Free"]
    out["Free To Paid Rate"] = ratio(float(free.free_to_paid.sum()), float(free.expiring.sum()))
    out["Returned Within 180 Days"] = returned(data, {**rows, "fact_expiry": no_tenure}, months, 180)

    k = in_months["fact_cohort"]
    total("Cohort Size", k[k.cohort_age == 0], "cohort_size")
    for n in (1, 3, 6, 12):
        g = k[k.cohort_age == n]
        out[f"Month {n} Retention"] = ratio(float(g.retained.sum()), float(g.cohort_size.sum()))

    f = in_months["fact_payment"]
    received = total("Payments Received", f, "amount")
    out["Average Payment per Subscriber"] = ratio(received, float(f.payers.sum()))
    total("Customer Revenue to Date", rows["fact_payment"][rows["fact_payment"].month_key <= last], "amount")
    exposure = total("Revenue Exposure", c, "churned_exposure")
    out["Exposure per Churned Subscriber"] = ratio(exposure, float(c.churned_with_exposure.sum()))
    total("Past Payments of Churned", c, "churned_paid_in_spell")
    # The references keep the month and tenure selection, but no segment.
    every = data.select("fact_expiry", {x: v for x, v in filters.items() if x == "tenure_band"})
    every = every[every.month_key.isin(complete)]
    out["Share of Exposure"] = ratio(exposure, float(every.churned_exposure.sum())) if len(c) else None
    if out["Churn Rate"] is not None:
        out["Churn Above Average"] = churned - expiring * ratio(float(every.churned.sum()), float(every.expiring.sum()))
    out["Illustrative Exposure Retained"] = exposure * 0.1 if len(c) else None
    return out


def returned(data, rows, months, days):
    cutoff = data.months.month_end.max()
    known = {m.month_key for m in months.itertuples() if m.is_measurable and (cutoff - m.month_end).days >= days}
    e, r = rows["fact_expiry"], rows["fact_return"]
    churned = float(e[e.month_key.isin(known)].churned.sum())
    back = float(r[r.month_key.isin(known) & (r.return_step * 30 <= days)].returned.sum())
    return ratio(back, churned)


def expected(data: Data) -> dict:
    out = {}

    def add(context, key1, key2, months, filters):
        for item, value in measures(data, months, filters).items():
            if value is not None:
                out[context, key1, key2, item] = value

    every = data.months
    by_month = [(m.label, every[every.month_key == m.month_key]) for m in every.itertuples()]
    by_year = [(y, every[every.year == y]) for y in sorted(set(every.year))]
    values = {name: sorted(set(v for f in data.facts.values() for v in f[column])) for name, column in SEGMENT.items()}
    add("All", "-", "-", every, {})
    for label, m in by_month:
        add("Month", label, "-", m, {})
        for v in values["Renewal type"]:
            add("Month and renewal type", label, v, m, {"renewal_type": v})
        for v in values["Acquisition class"]:
            add("Month and acquisition class", label, v, m, {"acquisition_class": v})
    for label, m in by_year:
        add("Year", label, "-", m, {})
        for v in values["Plan length"]:
            add("Year and plan length", label, v, m, {"plan_group": v})
    for name, column in SEGMENT.items():
        for v in values[name]:
            add(name, v, "-", every, {column: v})
    for v in values["Plan length"]:
        for w in values["Renewal type"]:
            add("Plan length and renewal type", v, w, every, {"plan_group": v, "renewal_type": w})
    for v in sorted(set(data.facts["fact_expiry"].tenure_band)):
        add("Tenure band", v, "-", every, {"tenure_band": v})
    cohort = data.facts["fact_cohort"].merge(every[["month_key", "label"]], on="month_key")
    for (label, age), g in cohort.groupby(["label", "cohort_age"]):
        out["Cohort", label, str(age), "Cohort Retention"] = float(g.retained.sum()) / float(g.cohort_size.sum())
    for days in range(60, 721, 30):
        value = returned(data, data.facts, every, days)
        if value is not None:
            out["Return", str(days), "-", "Returned Within Period"] = value
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    args = parser.parse_args()
    folder = db.RESULTS[args.profile]
    export = pd.read_csv(folder / "powerbi_export.tsv", sep="\t", dtype=str, keep_default_na=False)
    export.columns = [c.strip().strip("[]") for c in export.columns]
    actual = {(r.Context, r.Key1, r.Key2, r.Item): float(r.Value) for r in export.itertuples() if r.Value}
    with db.connect(db.DATABASES[args.profile]) as con:
        wanted = expected(Data(con))
    rows, shown = [], 0
    for key in sorted(wanted.keys() | actual.keys()):
        a, b = wanted.get(key), actual.get(key)
        # A blank and a zero are the same result.
        same = abs((a or 0) - (b or 0)) <= max(1e-6, abs(a or 0) * 1e-9)
        rows.append((key[0], same))
        if not same and shown < 25:
            print("different:", key, "PostgreSQL", a, "Power BI", b)
            shown += 1
    summary = pd.DataFrame(rows, columns=["context", "matching"]).groupby("context").matching.agg(figures="size", matching="sum").reset_index()
    summary.to_csv(folder / "reconciliation.csv", index=False, lineterminator="\n")
    print(summary.to_string(index=False))
    print(f"Total: {summary.matching.sum():,} of {summary.figures.sum():,} figures match")
    if summary.matching.sum() != summary.figures.sum():
        sys.exit("DIFFERENCES FOUND")
    print("ALL FIGURES MATCH")


if __name__ == "__main__":
    main()
