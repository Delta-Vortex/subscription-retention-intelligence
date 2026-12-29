-- One row per different transaction, typed and checked. Nothing is deleted: unusable rows get an issue.
CREATE UNLOGGED TABLE core.customer_key AS
SELECT (row_number() OVER (ORDER BY msno))::int AS customer_id, msno
FROM (SELECT msno FROM staging.transactions UNION SELECT msno FROM staging.transactions_v2) AS u;
CREATE UNIQUE INDEX ON core.customer_key (msno);
ANALYZE core.customer_key;

CREATE UNLOGGED TABLE core.txn AS
WITH combined AS (
    SELECT * FROM staging.transactions
    UNION ALL
    SELECT * FROM staging.transactions_v2
),
typed AS (
    SELECT k.customer_id,
           to_date(c.transaction_date::text, 'YYYYMMDD')       AS txn_date,
           to_date(c.membership_expire_date::text, 'YYYYMMDD') AS expiry_date,
           c.payment_plan_days  AS plan_days,
           c.plan_list_price    AS list_price,
           c.actual_amount_paid AS amount_paid,
           c.payment_method_id,
           c.is_auto_renew = 1  AS auto_renew,
           c.is_cancel = 1      AS is_cancel,
           count(*)::int        AS copies
    FROM combined AS c
    JOIN core.customer_key AS k USING (msno)
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
)
SELECT t.*,
       CASE
           WHEN t.txn_date NOT BETWEEN g.history_start AND g.cutoff THEN 'Transaction outside the observed period'
           WHEN t.expiry_date < g.history_start                     THEN 'Impossible expiry date'
           WHEN NOT t.is_cancel AND t.expiry_date < t.txn_date      THEN 'Purchase that expires before it starts'
           WHEN t.amount_paid < 0 OR t.plan_days < 0                THEN 'Negative amount or duration'
       END AS issue
FROM typed AS t CROSS JOIN core.config AS g;
ANALYZE core.txn;
