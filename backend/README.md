# Financial Advisor Backend

This is the backend API for the AI-Based Personalized Financial Advisor application, built with FastAPI, MongoDB, and Python 3.10+.

## Key Features

- **Authentication**: JWT-based user authentication
- **Statement Upload & Parsing**: Asynchronous PDF statement processing with automatic payee extraction and categorization
- **Transaction Analysis**: Recurring transaction detection, income detection, and dynamic financial planning bucket allocation
- **Loan Affordability**: Deterministic FOIR-based loan assessment
- **AI Chat**: LLM-powered assistant with conversation history

## Transaction categorizer

From `backend/` with the Python environment active, run

```bash
python app/ml/data/generate_sample_data.py
python app/ml/train/train_categorizer.py --evaluate-only
python app/ml/train/train_categorizer.py
```

The first command regenerates the checked-in synthetic CSV with a fixed seed.
The second runs both evaluations without changing the installed model. The last
command runs the evaluations, fits on all training rows and replaces the local
`app/ml/artifacts/categorizer_model.joblib`. This file is ignored by Git.
On a fresh checkout, only the last command is needed. Restart running backend
workers to reload a previously cached model.

Five-fold validation keeps each merchant family, brand's aliases, peer payee
or bank template together. The model learns from normalized descriptions only.
The separate hand-written cases in `app/ml/data/categorizer_holdout.csv` are
used for development checks and excluded from fitting. Both datasets are
synthetic, so the scores do not estimate accuracy on customer statements.

Top-1 accuracy scores every ML guess. Macro F1 gives each category equal
weight. Automatic coverage measures the share assigned by rules or confident
ML predictions, excluding `Transfer` and `Uncategorized`. Precision measures
how often those assignments are correct. The report also counts ambiguous
payments assigned a specific category. These checks run before any LLM,
transaction-history or personalized correction logic.

### Payee extraction

`app/ml/parser/payee_extractor.py` reads the counterparty from structured UPI, bank transfer, clearing and POS narrations. PDF rows are joined before extraction. A dedicated payee column takes priority, with beneficiary names for debits and remitter names for credits. CSV uploads can also include `payee_name`. The original description remains available for review.

The parser stores payment references separately from payee IDs. In compact UPI records with a trailing four-digit code, a 24-character address with an unfamiliar provider suffix may have been cut off by the bank. The parser flags it as partial and excludes it from automatic payee matching. The v2 transaction fingerprint still uses the original parsing rules so reuploads can retain saved corrections.

For compact UPI debits with a 12-digit reference, recognized trailing merchant category codes provide a searchable hint about the business type. A code alone cannot identify a merchant or assign a transaction category. The mapping uses [NPCI ecosystem statistics](https://www.npci.org.in/what-we-do/upi/upi-ecosystem-statistics), [NPCI's category circular](https://www.npci.org.in/uploads/UPI_OC_No185_B_FY_2025_26_Addendum_to_OC_185_A_Implementation_of_higher_per_transaction_limit_for_specific_categories_in_UPI_ba517a0902.pdf#page=2), [IDFC FIRST Bank's UPI reference](https://www.idfcfirst.bank.in/business-banking/retail-services/upi-for-business) and [Visa's merchant standards](https://www.visa.com/vcom-assets/content/dam/VCOM/download/merchants/visa-merchant-data-standards-manual.pdf).

### Context and financial event rules

`financial_events.py` reads bank fields before generic text matching. The statement route checks the actual debit or credit column. It keeps probability estimates from the shared text model separate from explicit event rules. Dividend credits count as other income. Card repayments reduce statement net cash flow through `card_repayments` and stay out of purchase charts and loan EMIs.

`payment_context.py` runs against the owner's deduplicated ledger during reconciliation. It rebuilds reversible `payment_context` evidence independently of `manual_category`. Each qualifying window contains three payments. Daily intervals span 1–2 days, weekly intervals 6–8 days and monthly intervals 25–35 days with at most four days of calendar drift from the first payment. UPI payments require the same account, full payee address, one consistent purpose marker and amounts within 15% of their median. Generic clearing mandates require an identified clearing provider, the same account, equal amounts and monthly timing. The resulting label denotes an inferred settlement. It does not identify the security or verify a purchase.

For learned payees with at least three manual examples, an amount more than 50% from a stable median or a date more than seven days from every established monthly payment day goes back to review. Variable amounts must be within 25% of a confirmed example. Multiple purposes require at least three examples per category, all within 15% of their category median, and disjoint 15% ranges. Review rows can include a `context_note` explaining an exception. These exceptions are excluded from bulk suggestions.

Cross-account matches require a unique opposite-direction pair with a shared reference (including structured UPI references), equal amounts and different non-default accounts within three days. A branch migration is a separate case. Both sides must share the explicit branch change, owner, account, statement, day and amount. An unmatched entry stays in review.

Run `python -m pytest tests/test_payment_context.py tests/test_transfer_review.py tests/test_statements_api.py -q` to verify recognition, history, reconciliation and totals.

## Individual tax analysis

`POST /tax/statement-income` takes a financial year such as `{"year":2025}` and optional receipt overrides. It returns the owner's statement totals and count of active months, without transaction details. It shares classification and date handling with the full report. The app submits only edited income values to the analysis endpoint so receipt corrections flow into unedited fields and exports. A manual zero overrides the detected amount.

`POST /tax/analysis` requires a signed-in user and reads their deduplicated ledger across account labels. Send a JSON body such as `{"year":2025,"occupation":"Salaried","age":"Under 60","ordinary_resident":true,"salary":1350000,"tds":50000}`. The starting year is 2024, 2025 or 2026. Occupation accepts Salaried, Business, Both or Other. Omit the residency and ordinary-income confirmation to get statement analysis alone. The optional `export=pdf` or `export=xlsx` query returns base64 document content. Each request rebuilds the report. The server does not save annual inputs, report adjustments or generated files.

- `tax_analysis.py` classifies April–March transactions by payment method and direction. Activity in a month does not establish complete coverage. No missing income is projected. The report excludes unverified receipts from the estimate. It distinguishes turnover from profit and principal from income. Credit overrides must reference the owner's selected-year credits. Review an exemption against records before selecting it.
- A recurring flag uses an existing recurrence signal or the same counterparty, amount, account and direction in three distinct months. Large nonrecurring movements require at least five non-internal entries in that direction and an amount at least five times their median and INR 25,000. This is a review prompt with no statutory significance.
- `individual_tax.py` compares ordinary Indian resident slab-rate cases up to INR 50 lakh gross income. Gross salary, interest and other income replace the corresponding statement totals when supplied. Business profit must be entered when applicable. Users supply verified old-regime salary exemptions, eligible deductions by regime, TDS and other prepaid tax. The calculation applies salary standard deductions, age bands, slab tax, rebate, new-regime marginal relief, 4% cess and final balance rounding. It does not verify claim eligibility, regime election, losses, special rates, surcharge, fees or interest.
- `tax_report.py` builds a PDF with shortened narration previews and an Excel workbook with full text, monthly chart, review flags and tax calculation. Imported text stays literal in Excel.

Rule references include the Income Tax Department's [rates and computation](https://wm.incometaxindia.gov.in/w/tax-rates-and-computation), [AY 2026–27 tables](https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1?mobile-app=1) and [salary deductions](https://www.incometaxindia.gov.in/income-from-salary). For the tax year beginning April 2026 see the Income-tax Act, 2025, [section 19](https://wmstatic-prd.incometaxindia.gov.in/web/guest/w/section-19-199), [section 156](https://www.incometaxindia.gov.in/documents/20117/43006/Income-tax-Act-2025_2026_2026-08-25_10-41-45_a1d3cd_en.pdf/b6240d88-c54c-d2b6-04ee-5703d0bcde4f#page=195) and [section 202](https://wmstatic-prd.incometaxindia.gov.in/web/guest/w/section-202-78). Review the Finance Act before adding any later year.

## Loan Recommendation System

The application uses a **FOIR (Fixed Obligation to Income Ratio)** based loan affordability system. 

### Core Principles
1. **Deterministic Logic**: The core loan math is purely deterministic (pure Python) to ensure financial accuracy. The LLM is never used to compute or estimate numeric loan values.
2. **Loan Catalogue and Gated Comparisons**: Authenticated `GET /loan-recommendation/catalogue?loan_type=all` reads published products from `loan_schemes` immediately, without requiring statement history or loan terms. Its `catalogue` verdict identifies unassessed products; missing rates remain null and EMI/cost are omitted. Personalized `/schemes`, `/all-schemes`, and chat recommendations still require a `recommended` affordability verdict, checked at the highest available published rate. Missing amount/tenure/history/rates do not produce recommendations. The Flutter screen starts with browsing and offers a separate Check affordability action. These comparisons are not loan offers or confirmed lender eligibility.

Catalogue regressions: `python -m pytest tests/test_scheme_catalogue.py tests/test_scheme_affordability.py -q`. Tests read real in-memory database records, cover browsing without history, authentication, type aliases, more than 100 stored products, empty catalogue messages, null/zero rates, and retained recommendation gates.
3. **Data Requirements**: Reliable averages require a minimum of `MIN_COMPLETE_MONTHS = 3` complete (non-partial) months of financial data.

### Assessment Logic
- **FOIR Thresholds**:
  - `<= 40%`: Recommended (Comfortable)
  - `40% - 50%`: Consider with Caution
  - `> 50%`: Not Recommended (High Risk)
- **Precedence Rule**: If a hypothetical loan drops the user's *Disposable Income After Loan* below zero, the verdict is overridden to "Not Recommended" regardless of the FOIR percentage.
- **Formulas**: Uses the standard reducing-balance formula for EMI computation.

### Integration
- `POST /loan-recommendation/assess`: Evaluates a user-supplied loan amount, rate, and tenure.
- `GET /loan-recommendation/capacity`: Provides illustrative max borrowing capacities based on the user's income and existing obligations.

## Financial Chatbot

The application includes a Groq-powered conversational agent that answers financial questions using the user's personal data.

### Tool Registry & Delegation
The LLM's role is strictly limited to extracting parameters from user questions and narrating the results. It NEVER computes financial figures itself. It relies on deterministic tools defined in `app/ml/chat_tools.py`:
- `get_monthly_summary`: Fetches the user's financial bucket totals.
- `get_category_trend`: Fetches expenditure trends for specific categories.
- `assess_loan_affordability_tool`: Evaluates loan affordability using existing transaction history.
- `get_max_safe_loan`: Computes borrowing capacity.

### Security: User ID Injection
The `user_id` parameter is structurally stripped from all LLM-facing schemas using the `strip_user_id_from_schema` helper. The backend explicitly injects the authenticated user's ID into the tool function arguments at execution time. This ensures the LLM can never query or manipulate data belonging to another user.

### System Limits & Quotas
- **Tool Loop Cap**: To prevent infinite tool-calling loops, the agent is restricted to a maximum of 4 tool rounds (`MAX_TOOL_CALL_ROUNDS`) per message.
- **Rate Limiting**: Protected by an in-memory `RateLimiter` (`CHAT_DAILY_MESSAGE_LIMIT` and `CHAT_RPM_LIMIT`) to prevent abuse and safely fallback if Groq's quotas are exhausted.

## Financial evidence and transfer review

The [categorizer architecture](../README.md#2-expense-categorization) covers the full upload path. Personalization happens after the base classification, during ledger reconciliation.

- `category_suggestions.py` derives owner-specific rules from distinct manual corrections. Exact UPI addresses use separate `upi` and `upi_credit` keys. Debit POS rules use normalized merchant names. One or two corrections suggest a category. Three consistent corrections enable automatic matching. Conflicts block automation unless the categories have distinct, well-supported amount ranges.
- `transaction_review_service.py` reconciles own-account transfers first and rechecks earlier and new rows after corrections, rule changes and imports. It stores reversible `learned_category` values separately from base and manual categories. Pauses, newly conflicting evidence and matched transfers remove affected assignments. Duplicate uploads add no training evidence.
- `upi_review.py` recognizes explicit incoming non-income purposes in structured memos. Personal credits are excluded from income and purchase totals. Business and freelance receipts contribute to other income. Their `variable_income` total is excluded from stable income calculations. Credit automation cannot assign salary or reliable recurring income.
- `transfer_review.py` resolves effective categories on reads. Manual corrections take precedence. Matched transfers cannot receive automatic expense labels. Sources include `payee_rule`, `payment_context`, `merchant_directory` and `behavioral`. None count as manual votes. Preference changes and corrections invalidate spending caches and refresh summaries and risk calculations.

### Merchant directory and behavioral classifier

`merchant_directory.py` loads canonical names, expense categories and whole brand aliases from `app/ml/data/merchant_directory.csv`. Keep this file free of customer names and payment addresses. It describes brand tokens, without certifying who owns a UPI address. Exact private debit mappings use the existing owner, rail and payee index. A merchant name is for display only and cannot join two handles. Paused, conflicting and explicit personal rules take priority.

`behavioral.py` fits separate scikit-learn random forests in a worker thread when the ledger changes. Models are short-lived and scoped to one owner. No shared model artifact or cross-user feedback is written. Training requires at least 12 eligible manual corrections per direction, with at least three examples each for two categories. The features use log amounts, day of month, weekday, payment method, prior count, gap, average amount and reverse activity. Identifiers serve only to group history. Repeated examples from one payee receive less weight.

Predictions require a score of at least 0.80 and comparable amounts from two distinct confirmed counterparties in that category and payment method. Automatic classification requires at least 0.95, a matching structured debit memo or merchant-type suffix and no reverse activity. Credit predictions are limited to suggestions for non-income categories. Scores are uncalibrated, so measure correctness on labeled payments held out by payee and report abstentions separately. Reconciliation rebuilds the evidence after imports and corrections. Reads do not fit a model.

Run `python -m pytest tests/test_merchant_behavior.py -q` to check merchant matching, personal aliases, isolation, undo, score thresholds and abstention.

All review endpoints require authentication and use the current owner's ledger.

| Endpoint | Purpose |
| --- | --- |
| `GET /transactions/review?group_upi=true` | Rank UPI and POS groups by unresolved count and recency before paging. Return confirmation counts, suggestions and a summary of the largest repeating groups. |
| `POST /transactions/review/search` | Search the full queue, then rank and page matching rows in groups. |
| `POST /transactions/categorize/correct` and `correct-batch` | Save manual labels for one or more owned transaction IDs. |
| `GET /transactions/review/automation` | List active learned and explicit rules, directory and behavioral matches, private merchant names and assignment counts. |
| `POST /transactions/review/automation` | Resolve the payee and direction from an owned `transaction_id`. Use an allowed `category` and an optional debit `merchant_name` of up to 64 characters. A null category pauses matching and clears the name. Send null with `resume: true` to resume a paused learned rule. |

Explicit choices and pauses live in `payee_category_preferences` with a unique index on owner, payment method and payee. Existing corrections are read directly from the ledger. No model rebuild is required for personal rules. Run `python -m pytest tests/test_personalized_credits.py tests/test_transfer_review.py tests/test_statements_api.py tests/test_upi_narrations.py -q` for regression coverage.

Risk assessment and personalized loan recommendations use the latest three usable complete months from the last six completed calendar months. The risk profile and chat provide guidance based on cash surplus, liquid reserves, debt, goal funding needs, and data confidence.

## Backend execution and caching

Async chat, risk-profile assessment/recomputation, and loan-scheme narration offload synchronous LLM work through `starlette.concurrency.run_in_threadpool`, preserving fallback/error behavior while leaving the event loop responsive. Groq client initialization and model-health updates are synchronized for worker concurrency.

Dashboard summaries and chat turns use `app/db/transaction_read_scope.py` to share a single owner-scoped full-history query per request. Snapshots are discarded at request exit and returned as independent copies; no data is cached across requests. Dashboard analysis captures the spending-cache revision before its shared read, so a concurrent upload cannot publish that snapshot under a newer revision. Cashflow queries use the existing owner/date index with calendar-month bounds. Spending baseline construction and multi-month averages partition history once instead of scanning the full list for each month.

Regression tests: `python -m pytest tests/test_async_execution.py tests/test_transaction_read_optimization.py tests/test_chat_service.py tests/test_llm_gateway.py -q`.

## Market analysis and investment recommendations

The authenticated `/market-analysis` routes provide a market overview, candidate scans, ticker details and history, comparisons, and personalized recommendations. The recommendation engine uses financial inputs and the available risk profile to produce an allocation plan.

Advisor chat uses the same recommendation service and risk-profile-aware cache as the investment page. Users can ask “Show technology stocks suited to my profile”, “What about Tata Motors?”, or “How should I allocate my investable surplus?”. The investment tool supports company/ticker search, sector, asset-class and instrument-risk filters, and up to ten results. Filters only narrow eligible candidates; they cannot override suitability, financial verification or goal limits. Replies preserve engine scores, allocation amounts, warnings, snapshot dates and demo/stale labels. When verification is required or no eligible instrument matches, chat explains the reason without substituting past picks.

## Setup & Execution

From the repository root, the easiest local setup is `docker compose up --build`.
It starts MongoDB as `mongo` on port 27017 and the API on port 8000. To run the
API directly, create `backend/.env` with `MONGODB_URI=mongodb://localhost:27017`,
`MONGODB_DB_NAME=financial_advisor`, and a local `JWT_SECRET`, then install and run:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Compose's default JWT secret is only for local development. Production deployments
must set `APP_ENV=production`, `JWT_SECRET` to a unique random value of at least
32 characters, and `CORS_ORIGINS` to a comma-separated list of exact trusted web
origins. Production startup rejects a missing/short JWT secret and does not fall
back to an in-memory database when MongoDB is unavailable. Set
`MARKET_DATA_DEMO_MODE=true` only when illustrative market data is intended;
otherwise market analysis requires network access to Yahoo Finance.
