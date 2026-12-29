-- Aggregated tables for Power BI. No customer identifiers leave the core schema.
CREATE FUNCTION rpt.plan_group(days int) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN days IS NULL OR days = 0 THEN 'Unknown length'
                WHEN days < 28   THEN 'Under 28 days'
                WHEN days <= 31  THEN 'Monthly'
                WHEN days <= 100 THEN '2-3 months'
                WHEN days <= 200 THEN '4-6 months'
                ELSE 'Over 6 months' END $$;

-- One text for a combination of segment values, so that tables can be joined on a single column.
CREATE FUNCTION rpt.segment_code(a text, b text, c text, d int, e text, f text, g text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT a || '|' || b || '|' || c || '|' || d::text || '|' || e || '|' || f || '|' || g $$;

CREATE TABLE rpt.dim_month AS
SELECT (extract(year FROM m) * 100 + extract(month FROM m))::int AS month_key,
       m::date AS month_start,
       (m + interval '1 month' - interval '1 day')::date AS month_end,
       -- The first month is left out of rates: only subscriptions bought within it are visible, mostly short ones.
       m::date > g.history_start AND m::date <= g.last_measurable_month AS is_measurable
FROM core.config AS g,
     generate_series(date_trunc('month', g.history_start), g.cutoff, interval '1 month') AS m;
ALTER TABLE rpt.dim_month ADD PRIMARY KEY (month_key);

-- Working tables with segment values, before they are replaced by keys.
CREATE TEMP TABLE w_expiry AS
SELECT x.*, c.acquisition_class, c.registration_channel, c.age_band,
       CASE WHEN x.amount_paid > 0 THEN 'Paid' ELSE 'Free' END AS payment_status,
       rpt.plan_group(x.plan_days) AS plan_group,
       CASE WHEN x.auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type,
       CASE WHEN x.amount_paid > 0 AND x.plan_days > 0 THEN x.amount_paid::numeric / x.plan_days * 30 END AS exposure_30d
FROM core.expiry AS x JOIN core.customer AS c USING (customer_id)
WHERE x.outcome <> 'Not yet due';

-- Subscribers covered on the last day of each month: the state after their latest event.
CREATE TEMP TABLE w_active AS
SELECT m.month_key, e.customer_id, c.acquisition_class, c.registration_channel, c.age_band,
       CASE WHEN e.amount_paid > 0 THEN 'Paid' ELSE 'Free' END AS payment_status,
       rpt.plan_group(e.plan_days) AS plan_group, e.payment_method_id,
       CASE WHEN e.auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type
FROM core.event AS e
JOIN core.customer AS c USING (customer_id)
JOIN rpt.dim_month AS m
  ON m.month_end >= e.txn_date AND m.month_end <= e.covered_until
 AND (e.next_event_date IS NULL OR m.month_end < e.next_event_date);

-- First observed purchases, and purchases that follow a confirmed break.
CREATE TEMP TABLE w_start AS
SELECT (extract(year FROM e.txn_date) * 100 + extract(month FROM e.txn_date))::int AS month_key,
       e.customer_id, e.txn_date = c.first_purchase_date AS is_first,
       e.covered_before IS NOT NULL AND e.txn_date > e.covered_before + g.churn_days AS is_return,
       c.acquisition_class, c.registration_channel, c.age_band,
       CASE WHEN e.amount_paid > 0 THEN 'Paid' ELSE 'Free' END AS payment_status,
       rpt.plan_group(e.plan_days) AS plan_group, e.payment_method_id,
       CASE WHEN e.auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type
FROM core.event AS e JOIN core.customer AS c USING (customer_id) CROSS JOIN core.config AS g
WHERE e.is_purchase
  AND (e.txn_date = c.first_purchase_date OR e.txn_date > e.covered_before + g.churn_days);

-- Payments per customer and month, in the segment of the last payment that month.
CREATE TEMP TABLE w_payment AS
SELECT DISTINCT ON (t.customer_id, date_trunc('month', t.txn_date))
       (extract(year FROM t.txn_date) * 100 + extract(month FROM t.txn_date))::int AS month_key,
       t.customer_id,
       sum(t.amount_paid) OVER p AS amount,
       count(*) OVER p AS payments,
       c.acquisition_class, c.registration_channel, c.age_band, 'Paid'::text AS payment_status,
       rpt.plan_group(t.plan_days) AS plan_group, t.payment_method_id,
       CASE WHEN t.auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type
FROM core.txn AS t JOIN core.customer AS c USING (customer_id)
WHERE t.issue IS NULL AND NOT t.is_cancel AND t.amount_paid > 0
WINDOW p AS (PARTITION BY t.customer_id, date_trunc('month', t.txn_date))
ORDER BY t.customer_id, date_trunc('month', t.txn_date), t.txn_date DESC, t.expiry_date DESC,
         t.amount_paid DESC, t.plan_days DESC, t.list_price DESC, t.payment_method_id, t.auto_renew;

CREATE TEMP TABLE w_cohort AS
SELECT c.customer_id, c.first_purchase_date, f.first_churn_date,
       date_trunc('month', c.first_purchase_date)::date AS cohort_month,
       c.acquisition_class, c.registration_channel, c.age_band,
       CASE WHEN c.first_amount_paid > 0 THEN 'Paid' ELSE 'Free' END AS payment_status,
       rpt.plan_group(c.first_plan_days) AS plan_group, c.first_payment_method_id AS payment_method_id,
       CASE WHEN c.first_auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type
FROM core.customer AS c LEFT JOIN core.first_churn AS f USING (customer_id)
WHERE c.first_purchase_date IS NOT NULL;

ANALYZE w_expiry; ANALYZE w_active; ANALYZE w_start; ANALYZE w_payment; ANALYZE w_cohort;

CREATE TABLE rpt.dim_segment AS
SELECT (row_number() OVER (ORDER BY acquisition_class, payment_status, plan_group, payment_method_id,
                                    renewal_type, registration_channel, age_band))::int AS segment_key,
       rpt.segment_code(acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band) AS segment_code, s.*
FROM (
    SELECT DISTINCT acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band FROM w_expiry
    UNION SELECT DISTINCT acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band FROM w_active
    UNION SELECT DISTINCT acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band FROM w_start
    UNION SELECT DISTINCT acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band FROM w_payment
    UNION SELECT DISTINCT acquisition_class, payment_status, plan_group, payment_method_id, renewal_type, registration_channel, age_band FROM w_cohort
) AS s;
ALTER TABLE rpt.dim_segment ADD PRIMARY KEY (segment_key);
ANALYZE rpt.dim_segment;

CREATE TABLE rpt.dim_tenure AS
SELECT n AS tenure_month,
       CASE WHEN n = 1 THEN 'Month 1' WHEN n <= 3 THEN 'Months 2-3' WHEN n <= 6 THEN 'Months 4-6'
            WHEN n <= 12 THEN 'Months 7-12' ELSE 'Month 13 and later' END AS tenure_band,
       CASE WHEN n = 1 THEN 1 WHEN n <= 3 THEN 2 WHEN n <= 6 THEN 3 WHEN n <= 12 THEN 4 ELSE 5 END AS band_order
FROM generate_series(1, 60) AS n;
ALTER TABLE rpt.dim_tenure ADD PRIMARY KEY (tenure_month);

CREATE TABLE rpt.fact_expiry AS
SELECT m.month_key, s.segment_key,
       -- month 1 ends with the first monthly expiry, which can be 31 days after the start
       LEAST(GREATEST(ceil((w.tenure_days - 5) / 30.0), 1), 60)::int AS tenure_month,
       count(*)::int                                              AS expiring,
       count(*) FILTER (WHERE w.outcome = 'Renewed')::int           AS renewed,
       count(*) FILTER (WHERE w.outcome = 'Churned')::int           AS churned,
       count(*) FILTER (WHERE w.outcome = 'Not yet known')::int     AS not_yet_known,
       count(*) FILTER (WHERE w.was_cancelled)::int                 AS cancelled,
       count(*) FILTER (WHERE w.was_cancelled AND w.outcome = 'Churned')::int AS cancelled_churned,
       count(*) FILTER (WHERE w.renewed_before_month)::int          AS renewed_before_month,
       count(*) FILTER (WHERE w.outcome = 'Renewed' AND w.payment_status = 'Free' AND next_amount_paid > 0)::int AS free_to_paid,
       count(*) FILTER (WHERE w.outcome = 'Churned' AND next_purchase_date IS NOT NULL)::int AS later_returned,
       sum(tenure_days)::bigint                                   AS tenure_days,
       COALESCE(sum(exposure_30d) FILTER (WHERE w.outcome = 'Churned'), 0)::float8 AS churned_exposure,
       count(exposure_30d) FILTER (WHERE w.outcome = 'Churned')::int AS churned_with_exposure,
       -- payments during the subscription that ended, so a customer who leaves twice is not counted double
       COALESCE(sum(paid_in_spell) FILTER (WHERE w.outcome = 'Churned'), 0)::bigint AS churned_paid_in_spell,
       count(*) FILTER (WHERE w.outcome = 'Churned' AND b.customer_id IS NOT NULL)::int AS churned_from_opening_base
FROM w_expiry AS w
LEFT JOIN w_active AS b ON b.customer_id = w.customer_id
     AND b.month_key = (extract(year FROM w.expiry_month - 1) * 100 + extract(month FROM w.expiry_month - 1))::int
JOIN rpt.dim_month AS m ON m.month_start = w.expiry_month
JOIN rpt.dim_segment AS s
  ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
GROUP BY 1, 2, 3;

CREATE TABLE rpt.fact_active AS
SELECT w.month_key, s.segment_key, count(*)::int AS active
FROM w_active AS w
JOIN rpt.dim_segment AS s ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
GROUP BY 1, 2;

CREATE TABLE rpt.fact_start AS
SELECT w.month_key, s.segment_key,
       count(*) FILTER (WHERE is_first)::int AS new_observed,
       count(DISTINCT customer_id) FILTER (WHERE is_return)::int AS reactivated
FROM w_start AS w
JOIN rpt.dim_segment AS s ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
GROUP BY 1, 2;

CREATE TABLE rpt.fact_payment AS
SELECT w.month_key, s.segment_key, sum(amount)::bigint AS amount, sum(payments)::int AS payments, count(*)::int AS payers
FROM w_payment AS w
JOIN rpt.dim_segment AS s ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
GROUP BY 1, 2;

-- Cohort retention. Month n is measured 30n + 15 days after the first observed purchase, in the middle of a
-- monthly cycle, so that a payment one day late does not matter. A cell exists only if the whole cohort is measurable.
CREATE TABLE rpt.dim_cohort_age AS SELECT n AS cohort_age FROM generate_series(0, 24) AS n;
ALTER TABLE rpt.dim_cohort_age ADD PRIMARY KEY (cohort_age);

CREATE TABLE rpt.fact_cohort AS
WITH cohort AS (
    SELECT w.*, s.segment_key, m.month_key, m.month_end
    FROM w_cohort AS w
    JOIN rpt.dim_month AS m ON m.month_start = w.cohort_month
    JOIN rpt.dim_segment AS s ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
)
SELECT c.month_key, c.segment_key, a.cohort_age,
       count(*)::int AS cohort_size,
       count(*) FILTER (WHERE a.cohort_age = 0 OR c.first_churn_date IS NULL
                           OR c.first_churn_date >= c.first_purchase_date + a.cohort_age * 30 + 15)::int AS retained
FROM cohort AS c
CROSS JOIN rpt.dim_cohort_age AS a
CROSS JOIN core.config AS g
WHERE a.cohort_age = 0 OR c.month_end + a.cohort_age * 30 + 15 + g.churn_days <= g.cutoff
GROUP BY 1, 2, 3;

-- Returns after confirmed churn, by 30-day step since expiry.
CREATE TABLE rpt.dim_return_step AS SELECT n AS return_step, n * 30 AS days_since_expiry FROM generate_series(2, 24) AS n;
ALTER TABLE rpt.dim_return_step ADD PRIMARY KEY (return_step);

CREATE TABLE rpt.fact_return AS
SELECT m.month_key, s.segment_key, ceil((next_purchase_date - expiry_date) / 30.0)::int AS return_step, count(*)::int AS returned
FROM w_expiry AS w
JOIN rpt.dim_month AS m ON m.month_start = w.expiry_month
JOIN rpt.dim_segment AS s ON s.segment_code = rpt.segment_code(w.acquisition_class, w.payment_status, w.plan_group, w.payment_method_id, w.renewal_type, w.registration_channel, w.age_band)
WHERE outcome = 'Churned' AND next_purchase_date <= expiry_date + 720
GROUP BY 1, 2, 3;

-- What was found in the source and how it is treated.
CREATE TABLE rpt.data_quality AS
WITH raw_rows AS (SELECT (SELECT count(*) FROM staging.transactions) + (SELECT count(*) FROM staging.transactions_v2) AS n)
SELECT 1 AS sort_order, 'Transaction rows in the source files' AS check_name, n AS row_count, 'Loaded without changes' AS treatment FROM raw_rows
UNION ALL SELECT 2, 'Exact repeated rows', (SELECT sum(copies - 1) FROM core.txn), 'One copy is kept'
UNION ALL SELECT 3, 'Transaction outside the observed period', (SELECT count(*) FROM core.txn WHERE issue = 'Transaction outside the observed period'), 'Not used'
UNION ALL SELECT 4, 'Impossible expiry date', (SELECT count(*) FROM core.txn WHERE issue = 'Impossible expiry date'), 'Not used'
UNION ALL SELECT 5, 'Purchase that expires before it starts', (SELECT count(*) FROM core.txn WHERE issue = 'Purchase that expires before it starts'), 'Not used'
UNION ALL SELECT 6, 'Negative amount or duration', (SELECT count(*) FROM core.txn WHERE issue = 'Negative amount or duration'), 'Not used'
UNION ALL SELECT 7, 'Plan with a length of 0 days', (SELECT count(*) FROM core.txn WHERE issue IS NULL AND plan_days = 0), 'Expiry date used, no revenue exposure'
UNION ALL SELECT 8, 'Cancellation rows', (SELECT count(*) FROM core.txn WHERE issue IS NULL AND is_cancel), 'Move the expiry date, never counted as a payment'
UNION ALL SELECT 9, 'Extra transactions on the same day', (SELECT count(*) FROM core.txn WHERE issue IS NULL) - (SELECT count(*) FROM core.day_event), 'Combined into one event per day'
UNION ALL SELECT 10, 'Cancellations after the subscription had ended', (SELECT count(*) FROM core.day_event) - (SELECT count(*) FROM core.event), 'Ignored'
UNION ALL SELECT 11, 'Purchases that overlap current coverage', (SELECT count(*) FROM core.event WHERE is_purchase AND txn_date < covered_before), 'Early renewal, coverage is extended'
UNION ALL SELECT 12, 'Customers in the transactions', (SELECT count(*) FROM core.customer_key), 'All are kept'
UNION ALL SELECT 13, 'Customers without a member record', (SELECT count(*) FROM core.customer WHERE registration_date IS NULL), 'Channel, age and registration unknown'
UNION ALL SELECT 14, 'Customers without a plausible age', (SELECT count(*) FROM core.customer WHERE age_band = 'Unknown'), 'Age band Unknown'
UNION ALL SELECT 15, 'Expiries with an outcome not yet known', (SELECT count(*) FROM core.expiry WHERE outcome = 'Not yet known'), 'Shown separately, never counted as churn';

-- Which data the report shows. The label appears on every page.
CREATE TABLE rpt.data_source (is_synthetic boolean NOT NULL, label text NOT NULL);
