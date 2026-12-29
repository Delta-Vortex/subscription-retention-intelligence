# Data quality

Nothing is deleted without a trace. Unusable rows stay in `core.txn` with an `issue`, and every check is counted in `rpt.data_quality` and shown on the last report page.

| Check | Treatment |
|---|---|
| Exact repeated rows | One copy is kept. The number of copies is stored |
| Transaction outside the observed period | Not used |
| Expiry date before 2015 | Impossible for a transaction in this period. Not used |
| Purchase that expires before it starts | Not used |
| Negative amount or duration | Not used |
| Plan with a length of 0 days | The expiry date is still used. No revenue exposure is calculated |
| Several transactions on one day | Combined into one event |
| Cancellation after the subscription ended | Ignored |
| Purchase during current coverage | Early renewal |
| No member record, or an impossible age | Kept, with the value Unknown |

The synthetic data contains planted examples of these defects, so the treatment can be tested.
