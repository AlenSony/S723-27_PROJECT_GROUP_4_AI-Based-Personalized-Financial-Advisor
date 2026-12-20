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

### Mutual funds

`GET /mutual-funds/recommendations` requires authentication. It reads the caller's saved plan, risk profile, monthly summaries and a shared market snapshot. Personal results are computed at request time. The endpoint never calls the market provider or writes to the investor's plan.

The FastAPI lifespan starts a daily refresh in India time. `app/services/fund_data.py` batches 20 curated AMFI codes through the [TigZig AMFI data API](https://api.tigzig.com/mf/v1/docs). MongoDB stores the scheme details, metrics and about five years of daily NAVs in one `fund_snapshots` document. A failed download preserves the last snapshot and retries hourly. Set `MUTUAL_FUND_REFRESH=0` to disable the worker. The reader checks the direct growth ISIN, active status, filed SIP terms, risk rating, NAV dates and direct expense ratio. It excludes unknown instalment schedules, mismatched codes and incomplete histories. Snapshot age is capped at two days, NAV and daily disclosures at seven days, and fees at fourteen days.

The following splits and [Riskometer](https://investor.sebi.gov.in/riskometer.html) limits are application assumptions. The shared profile checks and the saved goal duration can reduce risk. Six to eleven months uses overnight funds only. Shorter goals receive no proposal.

| Effective profile | Maximum scheme risk | Target monthly split |
| --- | --- | --- |
| Conservative | Low to Moderate | Overnight 60%, liquid 40% |
| Moderate | Moderate | Money market 50%, arbitrage 30%, liquid 20% |
| Aggressive | Very High | Nifty 50 index 50%, flexi cap 25%, conservative hybrid 15%, money market 10% |

The engine rounds down the available SIP to whole rupees and uses largest remainders for the split. It checks the monthly amount and minimum instalment count, requires at least two verified peers, and prefers a different eligible fund house within five points of the top score. There is no redistribution of skipped portions.

Scores use category percentile ranks with equal credit for ties. The general weights are 25% for monthly mean return relative to volatility, 20% for consistency over rolling one-year periods, 15% for three-year drawdown, 15% for cost, 10% for excess return versus the peer median portfolio, 5% for history and 10% for fund house diversification. Debt categories emphasize drawdown and fees. Index funds also score tracking consistency against the peer portfolio. The comparison uses 36 completed months. The disclosed scheme benchmark is shown for reference. The feed does not supply benchmark return series or holdings overlap in this workflow, so peer performance and fund house diversity are proxies. Scores and historical returns cannot predict future performance.

#### Goal scenario inputs

A ready recommendation includes a `scenario` object with the goal name, horizon in months, starting amount, target, assumed annual return, annual contribution increase and allocated monthly SIP. The server uses the same plan and affordability checks as the fund shortlist. It leaves unallocated portions out of the projection and omits the object when recommendations are paused.

Flutter uses the existing month-end SIP calculation for each return scenario. It discounts the balance at month `m` by dividing by `(1 + inflation)^(m / 12)`, with inflation as a decimal. A target entered as a present-day cost is multiplied by the same factor at the end of the horizon. A saved future target is used unchanged. Adjustments are local and require no additional API calls.

#### Historical comparison and SIP replay

Both research routes require authentication and work independently of the account’s risk profile and saved plan. They read only the shared snapshot. The daily download includes 45 extra days to cover the opening month-end of a five-year comparison.

- `GET /mutual-funds/catalogue` returns current scheme identities, risk, NAV and fees.
- `POST /mutual-funds/history` accepts one to four distinct catalogue codes, 12, 36 or 60 months, a positive monthly SIP in whole rupees, purchase day 1–25 and an optional annual step-up of 0–30%. Omitting `split` compares separate full SIPs. A positive amount per code summing to the SIP enables a combined portfolio.

```json
{"codes":[119110,120389],"months":36,"monthly_sip":5000,"split":[3000,2000],"day":5,"annual_step_pct":10}
```

The opening baseline is the last common published NAV before the first month. Each month uses the first common published NAV on or after the chosen day and the last common NAV for valuation. Changing funds can change these dates. Missing or stale windows produce a validation error. Each purchase adds fractional units equal to the instalment divided by its NAV. Instalments increase after every 12 payments, with each amount rounded to paise. The model assumes immediate processing and excludes loads, taxes, order cutoffs and scheme subscription constraints. [AMFI describes the factors that affect real purchase dates](https://www.amfiindia.com/Themes/Theme1/downloads/NewRuleonApplicableNAVeffectivefromFebruary12021.pdf).

The return chart tracks cumulative percentage change from the opening NAV. SIP gains subtract total contributions from final value. The [XIRR calculation](https://support.microsoft.com/en-us/excel/functions/xirr-function) uses dated contributions and one closing value on a 365-day basis. A combined portfolio uses combined cash flows. The route never sums independent alternatives into one portfolio.

#### Holdings and allocation review

All holdings routes use the authenticated account. MongoDB stores one entry per scheme in `fund_holdings`, keyed by account ID. The app does not import transactions, place orders or synchronize with a broker.

- `POST /mutual-funds/holdings` accepts an absolute position such as `{"code":119110,"units":12.75,"cost":15000}`. Repeating the request replaces that scheme’s position. The optional cost covers the units still held.
- `DELETE /mutual-funds/holdings/{code}` removes a tracked position.
- `GET /mutual-funds/holdings` returns NAV dates, values, gains where cost is known, risk flags and category allocations. `GET /mutual-funds/recommendations` includes the summary field `holdings_status` using the same snapshot and plan.

An empty tracker returns `empty`. Missing or stale market data returns `unpriced` and suppresses totals. A missing or incomplete plan, an unsuitable profile or insufficient cash flow pauses allocation suggestions. A complete mix returns `balanced` or `review`. Review starts at an absolute difference of five percentage points in any category or a scheme above the goal’s risk limit. This is an app setting. Each target shortfall is the positive difference between its share of the post-contribution portfolio and its current value. New money is divided proportionally across shortfalls and rounded to whole rupees by largest remainder. Below-minimum contributions stay unallocated. The review covers only manually tracked funds and runs on request.

#### Advisor chat

`fund_chat.py` answers catalogue, comparison and historical SIP queries directly from cached data. Personalized previews and monitoring share `fund_monitor.py` with the HTTP routes. A preview can shorten the horizon or lower the monthly amount. Goal projections use the saved starting amount, month-end contributions, annual return assumption and yearly contribution increase. The server attaches a typed `fund_action` to navigate to a comparison, SIP replay, plan or holdings screen. Follow-ups can reuse selected scheme codes from the last assistant reply in the same conversation. No LLM key is required for these flows.

`sip_scenario_chat.py` handles projected SIP returns and inflation-adjusted goals. The `scenario` variant of `fund_action` stores the monthly amount, duration, starting balance, annual step-up, three return assumptions, inflation, target and target basis. Flutter rebuilds the chart from these inputs and restores them in the simulator. The server computes the text summary from the same month-end timing and annual step-up rules. Historical backtests continue to use the separate `sip` action and NAV data.

Standalone examples require a duration and either a monthly SIP or a target. Personalized prompts recheck the caller’s allocation via `account_mix`. Follow-ups read the previous assistant action from the authenticated conversation and cannot raise the personalized amount above the current allocation. Changing the purchasing-power display leaves the target basis unchanged. These requests never persist investment plan edits.

Run `python -m pytest tests/test_mutual_funds.py tests/test_fund_history.py tests/test_fund_monitor_chat.py` from the backend directory for offline checks.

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

The ML categorization model is generated locally and is not included in the repository.
To enable ML predictions, train it from `backend` before starting the API:

```bash
python app/ml/train/train_categorizer.py
```

Without the generated model, the API still starts and applies deterministic merchant
rules; unmatched transactions continue through the existing fallback pipeline.

Compose's default JWT secret is only for local development. Production deployments
must set `APP_ENV=production`, `JWT_SECRET` to a unique random value of at least
32 characters, and `CORS_ORIGINS` to a comma-separated list of exact trusted web
origins. Production startup rejects a missing/short JWT secret and does not fall
back to an in-memory database when MongoDB is unavailable. Set
`MARKET_DATA_DEMO_MODE=true` only when illustrative market data is intended;
otherwise market analysis requires network access to Yahoo Finance.
