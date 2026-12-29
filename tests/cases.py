"""Hand-written subscription histories. Expected results in test_lifecycle.py were worked out by hand."""


def buy(day, end, plan=30, paid=100, price=None, method=1, auto=1):
    return [method, plan, paid if price is None else price, paid, auto, day, end, 0]


def cancel(day, end, plan=30, price=100, method=1):
    return [method, plan, price, price, 1, day, end, 1]


CASES = {
    # The three examples in the KKBox data description
    "doc_churned":        [buy(20170101, 20170228), buy(20170225, 20170315), buy(20170430, 20170520)],  # last row is after the cutoff
    "doc_plan_change":    [buy(20160101, 20160228), buy(20160225, 20160403), cancel(20160315, 20160316), buy(20160401, 20160630)],
    "doc_not_in_scope":   [buy(20160101, 20160228), buy(20160225, 20160403), cancel(20160315, 20160316), buy(20160318, 20160402)],
    # Churn boundary: expiry 31 January 2016
    "back_on_day_30":     [buy(20160101, 20160131), buy(20160301, 20160331)],
    "back_on_day_31":     [buy(20160101, 20160131), buy(20160302, 20160401)],
    # Observation window
    "expires_feb_2017":   [buy(20170129, 20170228)],
    "expires_mar_2017":   [buy(20170201, 20170301)],
    "expires_later":      [buy(20170315, 20170414)],
    "renewed_mar_2017":   [buy(20170201, 20170303), buy(20170303, 20170402)],
    # Cancellation is not churn
    "cancel_then_leave":  [buy(20160101, 20160131), cancel(20160110, 20160131)],
    "cancel_ends_early":  [buy(20160101, 20160331, plan=90), cancel(20160110, 20160110, plan=90)],
    "late_cancel":        [buy(20160101, 20160131), cancel(20160205, 20160205)],
    # Several transactions
    "repeated_row":       [buy(20160101, 20160131), buy(20160101, 20160131)],
    "early_renewals":     [buy(20160101, 20160131), buy(20160105, 20160301), buy(20160110, 20160331)],
    "same_day_change":    [buy(20160101, 20160131), cancel(20160115, 20160115), buy(20160115, 20160414, plan=90, paid=280)],
    "same_day_reversal":  [buy(20160101, 20160131), buy(20160131, 20160301), cancel(20160131, 20160131)],
    "shorter_overlap":    [buy(20160101, 20160630, plan=180, paid=500), buy(20160201, 20160208, plan=7, paid=0)],
    "short_plans":        [buy(20160301, 20160308, plan=7, paid=0), buy(20160308, 20160315, plan=7, paid=20)],
    # Invalid records
    "bad_expiry":         [buy(20160101, 20160131), buy(20160131, 19700101)],
    "ends_before_start":  [buy(20160101, 20160131), buy(20160210, 20160120)],
    "zero_length":        [buy(20160101, 20160131, plan=0)],
    # Reactivation and tenure
    "returns_twice":      [buy(20150201, 20150303), buy(20150601, 20150701), buy(20150701, 20150731), buy(20160101, 20160131)],
    # Free to paid
    "trial_converts":     [buy(20160101, 20160108, plan=7, paid=0), buy(20160108, 20160207)],
    # Acquisition class
    "new_customer":       [buy(20160110, 20160209)],
    "old_registration":   [buy(20160110, 20160209)],
    "existing_customer":  [buy(20150110, 20150209)],
    "no_member_record":   [buy(20160110, 20160209)],
    "opens_with_cancel":  [cancel(20160110, 20160115)],
    "adds_to_coverage":   [buy(20160110, 20160301)],
}

# age, registration date
MEMBERS = {
    "new_customer": (25, 20160105),
    "old_registration": (1000, 20120301),
    "existing_customer": (0, 20120301),
    "adds_to_coverage": (35, 20120301),
}
