-- What happened at each expiry. One row per customer and expiry month, so that early renewals,
-- repeated transactions and several short plans cannot inflate the denominator.
CREATE UNLOGGED TABLE core.expiry AS
WITH purchase_attributes AS (
    -- Cancellation rows take the plan of the purchase before them.
    SELECT e.*, count(*) FILTER (WHERE is_purchase) OVER (PARTITION BY customer_id ORDER BY event_no) AS purchase_no
    FROM core.event AS e
),
filled AS (
    SELECT a.*,
           first_value(plan_days)         OVER w AS f_plan_days,
           first_value(payment_method_id) OVER w AS f_payment_method_id,
           first_value(auto_renew)        OVER w AS f_auto_renew,
           first_value(amount_paid)       OVER w AS f_amount_paid,
           sum(CASE WHEN is_purchase THEN amount_paid END) OVER (PARTITION BY customer_id, spell_no ORDER BY event_no) AS paid_in_spell
    FROM purchase_attributes AS a
    WINDOW w AS (PARTITION BY customer_id, purchase_no ORDER BY event_no)
),
due AS (
    SELECT DISTINCT ON (customer_id, date_trunc('month', covered_until)) *
    FROM filled
    WHERE next_is_cancellation IS NOT TRUE        -- the cancellation moved this expiry
    ORDER BY customer_id, date_trunc('month', covered_until), covered_until DESC, event_no DESC
)
SELECT d.customer_id, d.event_no, d.spell_no, d.spell_start, d.txn_date,
       d.covered_until AS expiry_date,
       date_trunc('month', d.covered_until)::date AS expiry_month,
       d.is_cancel AS was_cancelled,
       d.f_plan_days AS plan_days, d.f_payment_method_id AS payment_method_id,
       d.f_auto_renew AS auto_renew, d.f_amount_paid AS amount_paid,
       COALESCE(d.paid_in_spell, 0) AS paid_in_spell,
       GREATEST(d.covered_until - d.spell_start, 0) AS tenure_days,
       d.next_purchase_date,
       n.amount_paid AS next_amount_paid,
       CASE WHEN d.covered_until > g.cutoff                                      THEN 'Not yet due'
            WHEN d.next_purchase_date <= d.covered_until + g.churn_days          THEN 'Renewed'
            WHEN date_trunc('month', d.covered_until) > g.last_measurable_month  THEN 'Not yet known'
            ELSE 'Churned' END AS outcome,
       COALESCE(d.next_purchase_date < date_trunc('month', d.covered_until), false) AS renewed_before_month
FROM due AS d
CROSS JOIN core.config AS g
LEFT JOIN core.event AS n ON n.customer_id = d.customer_id AND n.txn_date = d.next_purchase_date;
CREATE INDEX ON core.expiry (customer_id);
ANALYZE core.expiry;

-- First confirmed churn of each customer, used for cohorts and retention curves.
CREATE UNLOGGED TABLE core.first_churn AS
SELECT customer_id, min(expiry_date) AS first_churn_date
FROM core.expiry
WHERE outcome = 'Churned'
GROUP BY customer_id;
CREATE UNIQUE INDEX ON core.first_churn (customer_id);
ANALYZE core.first_churn;
