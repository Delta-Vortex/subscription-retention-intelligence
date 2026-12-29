"""Statistical analysis of churn: intervals, group differences, a confounding check and retention curves.

Descriptive statistics only. Nothing here predicts churn, and a difference between groups is not shown to be a cause.
"""
import argparse
from math import exp, log, sqrt
from statistics import NormalDist

import pandas as pd

import db

Z = NormalDist().inv_cdf(0.975)
MIN_GROUP = 100          # smaller groups are not reported
DIMENSIONS = {"Renewal type": "renewal_type", "Plan length": "plan_group", "Payment method": "payment_method_id",
              "Payment status": "payment_status", "Observed tenure": "tenure_band", "Cancellation": "cancellation",
              "Acquisition class": "acquisition_class", "Registration channel": "registration_channel", "Age band": "age_band"}


def wilson(churned: int, n: int) -> tuple:
    """95% Wilson interval for a proportion. Works for small groups and rates near 0 or 1."""
    p, z2 = churned / n, Z * Z
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z * sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return centre - half, centre + half


def difference(a: int, n: int, b: int, m: int) -> tuple:
    """Difference a/n - b/m with a Newcombe interval."""
    p, q = a / n, b / m
    (l1, u1), (l2, u2) = wilson(a, n), wilson(b, m)
    d = p - q
    return d, d - sqrt((p - l1) ** 2 + (u2 - q) ** 2), d + sqrt((u1 - p) ** 2 + (q - l2) ** 2)


def relative_risk(a: int, n: int, b: int, m: int) -> tuple:
    """Ratio of a/n to b/m with a log interval. Empty when a group has no churn."""
    if not a or not b:
        return None, None, None
    rr, se = (a / n) / (b / m), sqrt(1 / a - 1 / n + 1 / b - 1 / m)
    return rr, rr * exp(-Z * se), rr * exp(Z * se)


def segments(data: pd.DataFrame) -> pd.DataFrame:
    """Churn per group. Each group is compared with all other customers in the same month."""
    rows, total, total_churned = [], len(data), int(data.churned.sum())
    for name, column in DIMENSIONS.items():
        order = "band_order" if column == "tenure_band" else None
        groups = data.groupby(column).agg(n=("churned", "size"), a=("churned", "sum"), o=("band_order", "min"))
        groups = groups[groups.n >= MIN_GROUP]
        groups = groups.sort_values("o") if order else groups.assign(r=groups.a / groups.n).sort_values("r", ascending=False)
        for i, (segment, g) in enumerate(groups.iterrows(), 1):
            n, a = int(g.n), int(g.a)
            label = f"Method {segment}" if column == "payment_method_id" else segment
            rest_n, rest_a = total - n, total_churned - a
            compared = (*difference(a, n, rest_a, rest_n), *relative_risk(a, n, rest_a, rest_n)) if rest_n else (None,) * 6
            rows.append((name, label, i, n, a, a / n, *wilson(a, n), "All other customers", *compared))
    return pd.DataFrame(rows)


def adjusted(data: pd.DataFrame, columns: list) -> tuple:
    """Mantel-Haenszel risk difference and risk ratio, automatic against manual renewal, within strata.

    Only strata that contain both groups can be compared, so the result describes the compared customers and nobody else.
    The rates shown are standardised to all compared customers.
    """
    t = data.groupby([*columns, "renewal_type"]).churned.agg(["size", "sum"]).unstack("renewal_type", fill_value=0)
    a, n = t["sum"]["Automatic"].astype(float), t["size"]["Automatic"].astype(float)
    b, m = t["sum"]["Manual"].astype(float), t["size"]["Manual"].astype(float)
    keep = (n > 0) & (m > 0)
    a, n, b, m = a[keep], n[keep], b[keep], m[keep]
    size = n + m
    if not len(size):
        return (0, 0.0) + (None,) * 9
    share = float(size.sum()) / len(data)
    crude = float(a.sum() / n.sum() - b.sum() / m.sum())    # the gap before matching, for the same customers
    weight = n * m / size
    d = float((weight * (a / n - b / m)).sum() / weight.sum())
    # Sato variance for the risk difference
    p = (n ** 2 * b - m ** 2 * a + n * m * (m - n) / 2) / size ** 2
    q = (a * (m - b) + b * (n - a)) / (2 * size)
    se = sqrt(max(float((d * p.sum() + q.sum()) / weight.sum() ** 2), 0))
    r, s = float((a * m / size).sum()), float((b * n / size).sum())
    rr, low, high = None, None, None
    if r and s:
        # Greenland-Robins variance for the risk ratio
        v = float(((n * m * (a + b) - a * b * size) / size ** 2).sum()) / (r * s)
        rr = r / s
        low, high = rr * exp(-Z * sqrt(v)), rr * exp(Z * sqrt(v))
    manual, automatic = float((size * b / m).sum() / size.sum()), float((size * a / n).sum() / size.sum())
    return int(size.sum()), share, crude, manual, automatic, d, d - Z * se, d + Z * se, rr, low, high


def curve(name: str, times: pd.DataFrame) -> pd.DataFrame:
    """Kaplan-Meier retention curve with a log-log interval, reported every 30 days."""
    t = times.groupby("days").churned.agg(["size", "sum"]).sort_index()
    at_risk = t["size"][::-1].cumsum()[::-1]
    survival, variance, rows, step = 1.0, 0.0, [], 0
    last = int(t.index.max())
    records = list(zip(t.index, at_risk, t["sum"]))
    i = 0
    while step <= last and len(rows) <= 24:
        churned = 0
        while i < len(records) and records[i][0] < step:
            _, n, d = records[i]
            if d and n > d:
                survival *= 1 - d / n
                variance += d / (n * (n - d))
            elif d:
                survival = 0.0
            churned += int(d)
            i += 1
        remaining = int(records[i][1]) if i < len(records) else 0
        if remaining < MIN_GROUP:
            break
        low, high = survival, survival
        if 0 < survival < 1:
            width = Z * sqrt(variance) / log(survival)
            low, high = survival ** exp(-width), survival ** exp(width)
            low, high = min(low, high), max(low, high)
        rows.append((name, 0 if step == 0 else step - 15, remaining, churned, survival, low, high))
        step = 45 if step == 0 else step + 30
    return pd.DataFrame(rows)


def save(con, table: str, frame: pd.DataFrame, folder) -> None:
    columns = [r[0] for r in con.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'rpt' AND table_name = %s ORDER BY ordinal_position", (table,))]
    frame.columns = columns
    with con.cursor() as cur, cur.copy(f"COPY rpt.{table} FROM STDIN") as copy:
        for row in frame.astype(object).where(frame.notna(), None).itertuples(index=False, name=None):
            copy.write_row(row)
    frame.to_csv(folder / f"{table}.csv", index=False, lineterminator="\n", float_format="%.6f")


def run(database: str, folder) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    with db.connect(database) as con:
        con.execute((db.ROOT / "sql" / "07_statistics_input.sql").read_text(encoding="utf-8"))
        data = db.query(con, "SELECT * FROM core.cross_section")
        times = db.query(con, "SELECT renewal_type, days, churned FROM core.survival")
        plans = ["plan_group", "payment_status"]
        steps = [("No adjustment", []), ("Same plan length and payment status", plans),
                 ("... and same tenure band", [*plans, "tenure_band"]),
                 ("... and same payment method", [*plans, "tenure_band", "payment_method_id"]),
                 ("... and same acquisition class", [*plans, "tenure_band", "payment_method_id", "acquisition_class"])]
        data["everyone"] = 1
        effect = pd.DataFrame([(i, name, *adjusted(data, columns or ["everyone"])) for i, (name, columns) in enumerate(steps, 1)])
        strata = data.pivot_table(index=["plan_group", "tenure_band", "band_order"], columns="renewal_type", values="churned", aggfunc=["size", "mean"])
        strata = pd.DataFrame({"mn": strata["size"]["Manual"], "mr": strata["mean"]["Manual"],
                               "an": strata["size"]["Automatic"], "ar": strata["mean"]["Automatic"]}).dropna()
        strata = strata[(strata.mn >= MIN_GROUP) & (strata.an >= MIN_GROUP)].astype({"mn": int, "an": int})
        strata["d"] = strata.ar - strata.mr
        curves = pd.concat([curve("All likely new", times)] + [curve(f"{k} renewal at start", g) for k, g in times.groupby("renewal_type")])
        frames = {"stat_segment": segments(data), "stat_adjusted": effect, "stat_strata": strata.reset_index(), "stat_curve": curves}
        for table, frame in frames.items():
            save(con, table, frame, folder)
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    args = parser.parse_args()
    for table, frame in run(db.DATABASES[args.profile], db.RESULTS[args.profile]).items():
        print(f"\n{table}\n{frame.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
