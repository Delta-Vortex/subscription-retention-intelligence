"""Compare calculated outcomes with the churn labels supplied with the source (train.csv, February 2017 expiries)."""
import argparse

import db

SQL = """
WITH label AS (SELECT msno, max(is_churn) AS is_churn FROM staging.train GROUP BY msno),
mine AS (
    SELECT k.msno, x.outcome, x.renewed_before_month
    FROM core.expiry AS x JOIN core.customer_key AS k USING (customer_id)
    WHERE x.expiry_month = DATE '2017-02-01'
)
SELECT CASE WHEN l.msno IS NULL THEN 'Only calculated here'
            WHEN m.msno IS NULL THEN 'Only in the source labels'
            WHEN (l.is_churn = 1) = (m.outcome = 'Churned') THEN 'Same outcome'
            WHEN l.is_churn = 1 THEN 'Source: churned, here: renewed'
            ELSE 'Source: renewed, here: churned' END AS result,
       count(*) AS customers,
       count(*) FILTER (WHERE m.renewed_before_month) AS renewed_before_february
FROM label AS l FULL JOIN mine AS m USING (msno)
GROUP BY 1 ORDER BY 2 DESC
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    args = parser.parse_args()
    with db.connect(db.DATABASES[args.profile]) as con:
        result = db.query(con, SQL)
    folder = db.RESULTS[args.profile]
    folder.mkdir(parents=True, exist_ok=True)
    result.to_csv(folder / "label_comparison.csv", index=False, lineterminator="\n")
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
