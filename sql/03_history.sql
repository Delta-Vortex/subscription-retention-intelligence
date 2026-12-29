-- Rebuilds each subscription history: one event per customer and day, then coverage, renewals and breaks.

-- Several transactions on one day become one event.
--   A cancellation of the same plan and payment method follows the purchase it belongs to.
--   A cancellation of a different plan is a plan change, so the purchase decides.
CREATE UNLOGGED TABLE core.day_event AS
WITH marked AS (
    SELECT t.*,
           bool_or(is_cancel) OVER same_plan                        AS same_plan_cancelled,
           max(amount_paid) FILTER (WHERE NOT is_cancel) OVER same_plan AS purchase_amount,
           bool_or(NOT is_cancel) OVER (PARTITION BY customer_id, txn_date) AS day_has_purchase
    FROM core.txn AS t
    WHERE issue IS NULL
    WINDOW same_plan AS (PARTITION BY customer_id, txn_date, plan_days, list_price, payment_method_id)
),
final_row AS (
    SELECT DISTINCT ON (customer_id, txn_date) *
    FROM marked
    ORDER BY customer_id, txn_date,
             (is_cancel OR same_plan_cancelled),             -- a purchase that stands comes first
             is_cancel DESC,
             CASE WHEN is_cancel THEN expiry_date END,       -- the earliest end after cancellation
             expiry_date DESC, amount_paid DESC, plan_days DESC, list_price DESC, payment_method_id, auto_renew
)
SELECT customer_id, txn_date, expiry_date, is_cancel,
       -- Bought and cancelled on the same day still counts as a purchase if some service remains.
       day_has_purchase AND (NOT is_cancel OR expiry_date > txn_date) AS is_purchase,
       plan_days, list_price, payment_method_id, auto_renew,
       CASE WHEN is_cancel THEN COALESCE(purchase_amount, 0) ELSE amount_paid END AS amount_paid
FROM final_row;

-- Coverage after each event. A cancellation resets the end date. A purchase can only extend it.
CREATE UNLOGGED TABLE core.event AS
WITH previous AS (
    SELECT d.*,
           lag(expiry_date) OVER w AS previous_expiry,
           lag(txn_date)    OVER w AS previous_date
    FROM core.day_event AS d
    WINDOW w AS (PARTITION BY customer_id ORDER BY txn_date)
),
relevant AS (
    -- A cancellation after the subscription has already ended changes nothing.
    SELECT *, GREATEST(expiry_date, previous_date) AS cancel_expiry
    FROM previous
    WHERE is_purchase OR previous_expiry IS NULL OR txn_date <= previous_expiry
),
grouped AS (
    SELECT *, count(*) FILTER (WHERE is_cancel) OVER (PARTITION BY customer_id ORDER BY txn_date) AS reset_no
    FROM relevant
),
covered AS (
    SELECT *,
           max(CASE WHEN is_cancel AND NOT is_purchase THEN cancel_expiry ELSE expiry_date END)
               OVER (PARTITION BY customer_id, reset_no ORDER BY txn_date) AS covered_until
    FROM grouped
),
gaps AS (
    SELECT *, lag(covered_until) OVER (PARTITION BY customer_id ORDER BY txn_date) AS covered_before
    FROM covered
),
spells AS (
    SELECT g.*,
           count(*) FILTER (WHERE covered_before IS NULL OR txn_date > covered_before + c.churn_days)
               OVER (PARTITION BY customer_id ORDER BY txn_date) AS spell_no
    FROM gaps AS g CROSS JOIN core.config AS c
)
SELECT customer_id,
       (row_number() OVER w)::int AS event_no,
       spell_no::int,
       min(txn_date) OVER (PARTITION BY customer_id, spell_no) AS spell_start,
       txn_date, covered_before, covered_until, is_purchase, is_cancel,
       plan_days, payment_method_id, auto_renew, amount_paid,
       lead(txn_date) OVER w                      AS next_event_date,
       lead(is_cancel AND NOT is_purchase) OVER w AS next_is_cancellation,
       min(txn_date) FILTER (WHERE is_purchase)
           OVER (PARTITION BY customer_id ORDER BY txn_date DESC
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS next_purchase_date
FROM spells
WINDOW w AS (PARTITION BY customer_id ORDER BY txn_date);
CREATE INDEX ON core.event (customer_id, event_no);
ANALYZE core.event;
