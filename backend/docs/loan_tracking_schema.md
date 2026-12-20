# Fixed-EMI loan tracking

All routes use the authenticated user's bearer token. The server supplies the owner.
Use the loan's `loan_id` and the instalment's `payment_id` from the schedule. An
`allocation_id` identifies one payment or reversal within that instalment.

| Method and path | Purpose |
| --- | --- |
| `POST /loans` | Create a loan. Returns `loan` and the first three rows as `schedule_preview`. |
| `GET /loans?include_progress=true` | List the owner's loans with progress, next due date and nullable remaining principal. Omit the query to fetch only loan terms. |
| `GET /loans/{loan_id}` | Get `loan` and `progress`, including `next_unpaid_instalment` and `statement_coverage_end`. |
| `GET /loans/{loan_id}/schedule` | Get all monthly instalments in due order, including allocations. |
| `GET /loans/{loan_id}/payments` | Get the history of confirmed payments and reversals, with instalment IDs. |
| `POST /loans/{loan_id}/payments/{payment_id}/allocations` | Confirm all or part of the remaining amount. Returns the updated instalment. |
| `POST /loans/{loan_id}/payments/{payment_id}/allocations/{allocation_id}/reverse` | Reverse the remaining allocation, or send an amount to reverse part. Returns the updated instalment. |
| `PATCH /loans/{loan_id}/payments/{payment_id}` | Legacy toggle. `{"paid":true}` manually settles the remainder. `{"paid":false}` reverses all active allocations on this row. |
| `POST /loans/{loan_id}/match-payments` | Recheck existing account transactions for a loan. Competing loans are still considered. |
| `GET /loans/matches` | List review items. Use `?status=all` for decision history, including automatic matches. |
| `POST /loans/matches/{transaction_id}` | Confirm, reject, undo, link or manually allocate a transaction, or confirm a return. |
| `PATCH /loans/{loan_id}/status` | Set `status` to `active`, `closed` or `defaulted`. This leaves the payment history intact. |

## Run the Flutter demo

With the project dependencies installed, open two terminals at the repository
root. Run `cd backend` then `python -m scripts.loan_demo` in the backend Python
environment. This starts FastAPI on the loopback interface with in-memory
MongoDB. Restart it to reset the demo.

In the second terminal run `cd frontend` and choose either command.

* `flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8010`
  opens the interactive demo. Sign in as `loans@example.com` with
  `September5250!`. Go to **Loans → My Loans → Car loan •••• 8842**.
  Open the September payment to inspect the match, then select **Payments
  to Review → Confirm reversal** for the return. Go back to see the unpaid
  instalment and both history entries. The generic debit stays in review.
* `flutter test --dart-define=API_BASE_URL=http://127.0.0.1:8010 test/support/loan_demo_live.dart`
  runs the flow from scratch with a separate test account. It also exercises
  rejection, undo, confirmation and correction of the generic debit.

Both loans have a ₹5,250 EMI due 5 September 2026. The account label for the
demo is `salary`. The seed imports the 6 September debits, repeats the statement
and adds a 7 September return for review. The **My Loans** page uses
`progress.remaining_principal` only when the server can reconcile the schedule
with the principal. The schedule includes allocation history, so Flutter can
refresh the amounts and history together.

## Example requests

Create a loan with a fixed EMI. Omit `emi_amount` to calculate it using the
reducing-balance formula. The annual interest rate is a percentage. The first EMI
falls one calendar month after the start date. The original day anchors each
month, so January 31 leads to the last day of February and March 31. The final
instalment settles the outstanding principal plus that month's interest.

```json
{
  "bank_name": "HDFC",
  "nickname": "Home repairs",
  "loan_type": "personal",
  "principal_amount": "1000.00",
  "interest_rate": 12,
  "tenure_months": 3,
  "start_date": "2024-01-31",
  "emi_amount": "340.00",
  "repayment_account_id": "salary"
}
```

This example gives instalments of ₹340, ₹340 and ₹340.07. Amounts in API requests
are rupees with at most two decimal places. Tenure is 1–480 months. The optional
`linked_recommendation_id` is stored as a reference.

* For a manual payment, including one from a different account, send
  `{"amount":"100.10","paid_date":"2024-02-29"}` to the allocations route.
  The date defaults to today in India.
* To confirm an imported debit, send `{"amount":"100.10","transaction_id":"v2:..."}`.
  The transaction supplies the payment date. A debit is reserved for one active
  allocation until fully reversed. The amount cannot exceed the debit or the
  remaining instalment.
* To reverse ₹25, send `{"amount":"25.00"}` to the reversal route. Omit the body
  to undo the entire remaining allocation.

Foreign or unknown IDs return 404. Overpayment, duplicate use of a debit,
excess reversals and stale writes return 409. Refresh the schedule before retrying.

## Reading the result

* `payment_status` is `unpaid`, `partially_paid` or `paid`. `paid_amount` is the
  sum of confirmed allocations less reversals. `remaining_amount` is the actual
  instalment amount less that sum. `is_overdue` compares an open instalment's
  calendar due date with today in India. `paid_late` describes completed payments.
  Neither field establishes that a lender has recorded a missed payment.
* Partial payments cover that row's interest first, then principal. Progress
  reports `remaining_principal` (also `outstanding_balance`) separately from
  `remaining_emi_total`, which includes scheduled interest and unpaid arrears.
  Paying a later row leaves earlier instalments unchanged.
* Use the same `repayment_account_id` as the statement upload's `account_id`.
  The empty alias identifies the project's default account. Use distinct aliases
  to keep separate accounts apart. Completed statements provide coverage using
  the imported date range, which currently ends on the last parsed transaction.
  Older jobs without an alias require a link from an owned account transaction
  via `source_statement_ids`. Unknown coverage and gaps show
  “Awaiting statement update”. An unpaid row covered by a statement shows
  “No payment found through YYYY-MM-DD”.

## Automatic matching and owner review

Set the optional `loan_reference` on loan creation to the loan account reference
printed on statements. Upload statements normally to `POST /statements/upload`
with the matching `account_id`. After transactions are persisted, the importer
considers all open loans on that account together. The statement status endpoint
returns `loan_matching` counts for `auto_matched`, `needs_manual_review` and
`reversed`.

The matcher uses the original narration, bank reference, cleaned description,
direction and the existing `Loan/EMI` category. It requires a unique loan reference
or compatible lender, an exact match in paise against the unpaid amount and a
date inside the inclusive window. Configure `EMI_MATCH_DAYS_BEFORE` (default 3)
and `EMI_MATCH_DAYS_AFTER` (default 7). Equally plausible instalments or competing
debits go to review. Manual payments can be linked without adding an allocation.

CSV files may include `raw_narration`, `bank_transaction_id` (also `txn_id`,
`transaction_id` or `utr`), `bank_reference`, `loan_reference` and `reversal_of`.
Use `reversal_of` for the original bank transaction ID on a return credit.
PDF reference columns are retained separately. A generic reference or cheque
number can be reused and is treated as evidence, not a unique posting ID.
Bank IDs are scoped by user, account and direction. In their absence the importer
uses transaction details and occurrence numbers. Truly indistinguishable rows
in separate files cannot be distinguished from repeat exports without a bank ID.

Use the internal `transaction_id` from the review list in the decision URL.
Each request accepts an optional `reason`. The decision history includes the
original review reason. Candidate rows include loan, payment and manual allocation IDs.

| Action | Example request body |
| --- | --- |
| Confirm a candidate | `{"action":"confirm","loan_id":"…","payment_id":"…"}` |
| Reject a candidate transaction | `{"action":"reject","reason":"Different mandate"}` |
| Allocate an amount manually | `{"action":"allocate","loan_id":"…","payment_id":"…","amount":"250.12"}` |
| Link a debit to an existing manual payment | `{"action":"link","loan_id":"…","payment_id":"…","allocation_id":"…"}` |
| Confirm a return on a credit | `{"action":"confirm_reversal","debit_transaction_id":"…"}` |
| Undo a decision | `{"action":"undo"}` |

An identified full return reverses the original allocation and retains both
transaction IDs. An uncertain credit needs owner confirmation. Undoing a link
leaves the manual payment intact. Undoing a return restores the allocation only
if there is room left in the instalment. Reimports respect prior decisions.

## MongoDB compatibility

`user_loans` stores the loan terms, string owner ID and UUID loan ID. Each
`loan_payments` row carries the same owner and loan IDs, a UUID payment ID, the
scheduled components and its own `allocations` array. Currency calculations use
Decimal with half-up rounding and integer paise. Scheduled amounts keep their
existing rupee fields. Each allocation records integer `amount_paise`, its ID,
kind and timestamp. Payments record their source, date and optional transaction
ID. Reversals reference the original allocation via `reverses`.

The row's revision protects concurrent edits. A partial unique index on owner
and active transaction IDs prevents a debit from funding two instalments.
The `loan_matches` collection keeps the review queue and decision history.
An owner-scoped lease in `loan_match_locks` serializes matching across workers.
Existing paid rows without an allocation array project as a single legacy
payment. Their history is materialized on the first change, with no bulk rewrite.
