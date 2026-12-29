"""Rebuild subscription histories and KPIs in plain Python and compare them with PostgreSQL.

The calculation reads the CSV files directly and walks through each customer's transactions one by one.
It shares no code with the SQL, which works with window functions on whole tables.
"""
import argparse
import csv
import datetime as dt
import sys
import zlib
from collections import defaultdict
from functools import lru_cache

import pandas as pd

import db

START, CUTOFF, CHURN_DAYS = dt.date(2015, 1, 1), dt.date(2017, 3, 31), 30
MONTHS = [(y, m) for y in (2015, 2016, 2017) for m in range(1, 13) if (y, m) <= (2017, 3)]
LAST_MEASURABLE = (2017, 2)
DAY = dt.timedelta(days=1)


@lru_cache(maxsize=None)
def date(value: str) -> dt.date:
    return dt.date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def month_end(y, m):
    return dt.date(y + m // 12, m % 12 + 1, 1) - DAY


def read_histories(folder, share: int) -> dict:
    """Usable, different transactions per customer. share = percentage of customers, chosen by a hash of the id."""
    histories = defaultdict(set)
    for name in ("transactions.csv", "transactions_v2.csv"):
        with open(folder / name, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)
            for msno, method, plan, price, paid, auto, day, end, cancel in reader:
                if share < 100 and zlib.crc32(msno.encode()) % 100 >= share:
                    continue
                histories[msno].add((date(day), date(end), int(plan), int(price), int(paid), int(method), auto == "1", cancel == "1"))
    return histories


def usable(t) -> bool:
    day, end, plan, _, paid, _, _, cancel = t
    return START <= day <= CUTOFF and end >= START and (cancel or end >= day) and paid >= 0 and plan >= 0


def days_of(transactions):
    """Settle each day: (day, end, cancelled, bought, plan, method, auto, paid)."""
    by_day = defaultdict(list)
    for t in transactions:
        by_day[t[0]].append(t)
    for day in sorted(by_day):
        rows = by_day[day]
        cancelled_plans = {(t[2], t[3], t[5]) for t in rows if t[7]}
        standing = [t for t in rows if not t[7] and (t[2], t[3], t[5]) not in cancelled_plans]
        if standing:
            t = sorted(standing, key=lambda t: (-t[1].toordinal(), -t[4], -t[2], -t[3], t[5], t[6]))[0]
            yield day, t[1], False, True, t[2], t[5], t[6], t[4]
        else:
            t = sorted((t for t in rows if t[7]), key=lambda t: (t[1], -t[4], -t[2], -t[3], t[5], t[6]))[0]
            twins = [u[4] for u in rows if not u[7] and (u[2], u[3], u[5]) == (t[2], t[3], t[5])]
            bought = any(not u[7] for u in rows) and t[1] > day
            yield day, t[1], True, bought, t[2], t[5], t[6], max(twins, default=0)


def walk(transactions):
    """Follow one customer in time. Returns the expiries, the covered periods, returns and first purchase."""
    expiries, periods, returns = {}, [], []
    end = last_day = spell_start = first_purchase = raw_end = None
    plan = None                       # plan, method, auto, paid of the current purchase
    paid_total = 0
    current = None                    # the expiry that is waiting for an outcome
    for day, new_end, cancelled, bought, *attributes in days_of(transactions):
        if not bought and raw_end is not None and day > raw_end:
            raw_end, last_day = new_end, day
            continue                  # cancellation after the subscription had ended
        raw_previous_day, raw_end = last_day, new_end
        if end is None or day > end + CHURN_DAYS * DAY:
            if end is not None:
                returns.append(day)
            spell_start, paid_total = day, 0
        if bought:
            if current:
                current["next"] = day
                current["next_paid"] = attributes[3]
                for open_expiry in expiries.values():
                    if open_expiry["next"] is None:
                        open_expiry["next"], open_expiry["next_paid"] = day, attributes[3]
            paid_total += attributes[3]
            plan = attributes
            first_purchase = first_purchase or day
        elif current:                 # an active cancellation moves the current expiry
            if current.get("replaced") is not None:
                expiries[current["key"]] = current["replaced"]
            else:
                expiries.pop(current["key"], None)
        if periods:
            periods[-1][1] = min(periods[-1][1], day - DAY)
        if cancelled:
            end = new_end if bought else max(new_end, raw_previous_day or new_end)
        else:
            end = max(new_end, end) if end else new_end
        periods.append([day, end])
        key = (end.year, end.month)
        used = plan or attributes
        current = {"key": key, "end": end, "cancelled": cancelled, "plan": used[0], "method": used[1], "auto": used[2],
                   "paid": used[3], "paid_total": paid_total, "tenure": max((end - spell_start).days, 0),
                   "next": None, "next_paid": None, "replaced": expiries.get(key)}
        if key not in expiries or expiries[key]["end"] <= end:
            expiries[key] = current
        last_day = day
    return expiries, periods, returns, first_purchase


def outcome(e) -> str:
    if e["end"] > CUTOFF:
        return "Not yet due"
    if e["next"] and (e["next"] - e["end"]).days <= CHURN_DAYS:
        return "Renewed"
    return "Churned" if e["key"] <= LAST_MEASURABLE else "Not yet known"


def calculate(folder, share: int):
    rows, kpi, cohort = [], defaultdict(float), defaultdict(int)
    histories = read_histories(folder, share)
    for msno, all_rows in histories.items():
        good = [t for t in all_rows if usable(t)]
        if not good:
            continue
        paid_months = set()
        for t in good:
            if not t[7] and t[4] > 0:
                ym = (t[0].year, t[0].month)
                kpi["payments amount", ym] += t[4]
                paid_months.add(ym)
        for ym in paid_months:
            kpi["paying subscribers", ym] += 1
        expiries, periods, returns, first = walk(good)
        churn_dates = []
        for ym, e in expiries.items():
            result = outcome(e)
            rows.append((msno, e["end"], result, e["cancelled"], e["plan"], e["method"], e["auto"], e["paid"], e["paid_total"], e["tenure"]))
            if result == "Not yet due":
                continue
            kpi["expiring", ym] += 1
            kpi[result.lower(), ym] += 1
            if result == "Churned":
                churn_dates.append(e["end"])
                if e["paid"] > 0 and e["plan"] > 0:
                    kpi["churned exposure", ym] += e["paid"] / e["plan"] * 30
        active = {ym for ym in MONTHS if any(a <= month_end(*ym) <= b for a, b in periods)}
        for ym in active:
            kpi["active", ym] += 1
        for ym, e in expiries.items():
            if outcome(e) == "Churned" and (ym[0] - (ym[1] == 1), (ym[1] - 2) % 12 + 1) in active:
                kpi["churned from opening base", ym] += 1
        for ym in {(d.year, d.month) for d in returns}:
            kpi["reactivated", ym] += 1
        if first:
            ym = (first.year, first.month)
            kpi["new observed", ym] += 1
            left = min(churn_dates, default=None)
            for age in range(25):
                if age and month_end(*ym) + dt.timedelta(age * 30 + 15 + CHURN_DAYS) > CUTOFF:
                    break
                cohort[ym, age, "size"] += 1
                cohort[ym, age, "retained"] += int(age == 0 or left is None or left >= first + dt.timedelta(age * 30 + 15))
    return rows, kpi, cohort, [(m,) for m in histories]


COLUMNS = ["msno", "expiry_date", "outcome", "was_cancelled", "plan_days", "payment_method_id", "auto_renew", "amount_paid", "paid_in_spell", "tenure_days"]
KPI_SQL = """
SELECT m.month_key, 'expiring' AS kpi, sum(expiring)::float8 AS value FROM rpt.fact_expiry JOIN rpt.dim_month m USING (month_key) GROUP BY 1
UNION ALL SELECT month_key, 'renewed', sum(renewed) FROM rpt.fact_expiry GROUP BY 1
UNION ALL SELECT month_key, 'churned', sum(churned) FROM rpt.fact_expiry GROUP BY 1
UNION ALL SELECT month_key, 'not yet known', sum(not_yet_known) FROM rpt.fact_expiry GROUP BY 1
UNION ALL SELECT month_key, 'churned exposure', sum(churned_exposure) FROM rpt.fact_expiry GROUP BY 1
UNION ALL SELECT month_key, 'churned from opening base', sum(churned_from_opening_base) FROM rpt.fact_expiry GROUP BY 1
UNION ALL SELECT month_key, 'active', sum(active) FROM rpt.fact_active GROUP BY 1
UNION ALL SELECT month_key, 'new observed', sum(new_observed) FROM rpt.fact_start GROUP BY 1
UNION ALL SELECT month_key, 'reactivated', sum(reactivated) FROM rpt.fact_start GROUP BY 1
UNION ALL SELECT month_key, 'payments amount', sum(amount) FROM rpt.fact_payment GROUP BY 1
UNION ALL SELECT month_key, 'paying subscribers', sum(payers) FROM rpt.fact_payment GROUP BY 1
"""


def compare(expected: dict, actual: dict, name: str, tolerance=0.01) -> tuple:
    keys = {k for k, v in expected.items() if v} | {k for k, v in actual.items() if v}
    wrong = [k for k in keys if abs(expected.get(k, 0) - actual.get(k, 0)) > tolerance]
    for k in sorted(wrong, key=str)[:10]:
        print(f"  different: {name} {k}: Python {expected.get(k, 0)}, SQL {actual.get(k, 0)}")
    return name, len(keys), len(keys) - len(wrong)


def validate(database: str, folder, share: int = 100) -> pd.DataFrame:
    rows, kpi, cohort, customers = calculate(folder, share)
    results = []
    with db.connect(database) as con:
        chosen = ""
        if share < 100:
            con.execute("CREATE TEMP TABLE chosen (msno text PRIMARY KEY)")
            with con.cursor() as cur, cur.copy("COPY chosen FROM STDIN") as copy:
                for (msno,) in customers:
                    copy.write_row((msno,))
            chosen = "JOIN chosen USING (msno)"
        sql = db.query(con, f"SELECT {', '.join(COLUMNS)} FROM core.expiry JOIN core.customer_key USING (customer_id) {chosen}")
        mine = {(r[0], r[1].year, r[1].month): r[1:] for r in rows}
        theirs = {(r[0], r[1].year, r[1].month): r[1:] for r in sql.itertuples(index=False, name=None)}
        same = sum(mine.get(k) == v for k, v in theirs.items())
        shown = 0
        for k in mine.keys() | theirs.keys():
            if mine.get(k) != theirs.get(k) and shown < 5:
                print("  different:", k, "Python", mine.get(k), "SQL", theirs.get(k))
                shown += 1
        results.append(("Customer expiries, all attributes", len(mine.keys() | theirs.keys()), same))
        if share == 100:
            k = db.query(con, KPI_SQL)
            actual = {(n, divmod(m, 100)): v for m, n, v in k.itertuples(index=False, name=None)}
            results.append(compare(dict(kpi), actual, "Monthly KPIs"))
            c = db.query(con, "SELECT month_key, cohort_age, sum(cohort_size)::int, sum(retained)::int FROM rpt.fact_cohort GROUP BY 1, 2")
            actual = {}
            for m, age, size, kept in c.itertuples(index=False, name=None):
                actual[divmod(m, 100), age, "size"], actual[divmod(m, 100), age, "retained"] = size, kept
            results.append(compare(dict(cohort), actual, "Cohort sizes and retention"))
    return pd.DataFrame(results, columns=["comparison", "figures", "matching"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    parser.add_argument("--share", type=int, default=100, help="percentage of customers to check (KPIs and cohorts need 100)")
    args = parser.parse_args()
    result = validate(db.DATABASES[args.profile], db.DATA[args.profile], args.share)
    folder = db.RESULTS[args.profile]
    folder.mkdir(parents=True, exist_ok=True)
    result.to_csv(folder / "independent_validation.csv", index=False, lineterminator="\n")
    print(result.to_string(index=False))
    if (result.figures != result.matching).any():
        sys.exit("DIFFERENCES FOUND")
    print("ALL FIGURES MATCH")


if __name__ == "__main__":
    main()
