-- Customer attributes and the acquisition class of the first observed subscription.
CREATE UNLOGGED TABLE core.customer AS
WITH first_event AS (
    SELECT DISTINCT ON (customer_id) customer_id, txn_date, covered_until, plan_days, is_purchase
    FROM core.event
    ORDER BY customer_id, event_no
),
first_purchase AS (
    SELECT DISTINCT ON (customer_id) customer_id, txn_date AS first_purchase_date,
           plan_days, payment_method_id, auto_renew, amount_paid
    FROM core.event
    WHERE is_purchase
    ORDER BY customer_id, event_no
),
member AS (
    SELECT k.customer_id, m.registered_via, m.bd,
           to_date(m.registration_init_time::text, 'YYYYMMDD') AS registration_date
    FROM core.customer_key AS k
    JOIN (SELECT DISTINCT ON (msno) * FROM staging.members ORDER BY msno, registration_init_time) AS m USING (msno)
)
SELECT f.customer_id,
       m.registration_date,
       COALESCE('Channel ' || m.registered_via, 'Unknown') AS registration_channel,
       CASE WHEN m.bd BETWEEN 10 AND 19 THEN '10-19'
            WHEN m.bd BETWEEN 20 AND 29 THEN '20-29'
            WHEN m.bd BETWEEN 30 AND 39 THEN '30-39'
            WHEN m.bd BETWEEN 40 AND 49 THEN '40-49'
            WHEN m.bd BETWEEN 50 AND 80 THEN '50-80'
            ELSE 'Unknown' END AS age_band,
       f.txn_date AS first_observed_date,
       p.first_purchase_date,
       p.plan_days AS first_plan_days, p.payment_method_id AS first_payment_method_id,
       p.auto_renew AS first_auto_renew, p.amount_paid AS first_amount_paid,
       CASE
           -- Registered at most 30 days before the first observed purchase, inside the observed period.
           WHEN f.is_purchase AND m.registration_date >= g.history_start
                AND f.txn_date - m.registration_date BETWEEN 0 AND 30 THEN 'Likely new'
           -- Evidence of an earlier subscription.
           WHEN NOT f.is_purchase                                  -- history opens with a cancellation
                OR (f.plan_days > 0 AND f.covered_until > f.txn_date + f.plan_days + 5)  -- adds to earlier coverage
                OR (m.registration_date < g.history_start AND f.txn_date < g.history_start + 45) THEN 'Existing'
           ELSE 'Unknown history'
       END AS acquisition_class
FROM first_event AS f
CROSS JOIN core.config AS g
LEFT JOIN first_purchase AS p USING (customer_id)
LEFT JOIN member AS m USING (customer_id);
CREATE UNIQUE INDEX ON core.customer (customer_id);
ANALYZE core.customer;
