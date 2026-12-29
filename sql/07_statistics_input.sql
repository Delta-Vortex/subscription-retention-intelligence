-- Tables filled by scripts/statistics.py, and the cross-section it uses.
-- One expiry month is used, so each customer appears once and the observations can be treated as independent.
DROP TABLE IF EXISTS rpt.stat_segment, rpt.stat_adjusted, rpt.stat_strata, rpt.stat_curve, rpt.finding;
CREATE TABLE rpt.stat_segment (
    dimension text, segment text, sort_order int, customers int, churned int, churn_rate float8, ci_low float8, ci_high float8,
    reference text, difference float8, diff_low float8, diff_high float8, relative_risk float8, rr_low float8, rr_high float8);
CREATE TABLE rpt.stat_adjusted (
    sort_order int, method text, customers int, share_of_customers float8, crude_difference float8, manual_rate float8, automatic_rate float8,
    difference float8, diff_low float8, diff_high float8, relative_risk float8, rr_low float8, rr_high float8);
CREATE TABLE rpt.stat_strata (
    plan_group text, tenure_band text, band_order int, manual_customers int, manual_rate float8,
    automatic_customers int, automatic_rate float8, difference float8);
CREATE TABLE rpt.stat_curve (
    curve text, day int, at_risk int, churned int, retention float8, ci_low float8, ci_high float8);

CREATE TABLE rpt.finding (sort_order int, section text, body text, basis text);

CREATE OR REPLACE VIEW core.cross_section AS
SELECT x.customer_id, (x.outcome = 'Churned')::int AS churned,
       CASE WHEN x.auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type,
       rpt.plan_group(x.plan_days) AS plan_group, x.payment_method_id,
       CASE WHEN x.amount_paid > 0 THEN 'Paid' ELSE 'Free' END AS payment_status,
       CASE WHEN x.was_cancelled THEN 'Cancelled' ELSE 'Not cancelled' END AS cancellation,
       t.tenure_band, t.band_order,
       c.acquisition_class, c.registration_channel, c.age_band
FROM core.expiry AS x
JOIN core.customer AS c USING (customer_id)
JOIN rpt.dim_tenure AS t ON t.tenure_month = LEAST(GREATEST(ceil((x.tenure_days - 5) / 30.0), 1), 60)
CROSS JOIN core.config AS g
WHERE x.expiry_month = g.last_measurable_month AND x.outcome IN ('Churned', 'Renewed');

-- Time from the first observed purchase to the first confirmed churn, for likely new customers.
-- Customers without a confirmed churn are censored at the last day on which churn could have been confirmed.
CREATE OR REPLACE VIEW core.survival AS
SELECT c.customer_id,
       CASE WHEN c.first_auto_renew THEN 'Automatic' ELSE 'Manual' END AS renewal_type,
       COALESCE(f.first_churn_date, (g.last_measurable_month + interval '1 month' - interval '1 day')::date) - c.first_purchase_date AS days,
       (f.first_churn_date IS NOT NULL)::int AS churned
FROM core.customer AS c
CROSS JOIN core.config AS g
LEFT JOIN core.first_churn AS f USING (customer_id)
WHERE c.acquisition_class = 'Likely new'
  AND c.first_purchase_date <= (g.last_measurable_month + interval '1 month' - interval '1 day')::date
  AND (f.first_churn_date IS NULL OR f.first_churn_date >= c.first_purchase_date);
