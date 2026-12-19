# AI-Based Personalized Financial Advisor

A multi-agent system that reads a user's bank statements, understands where their money goes, and gives them personalized, explainable financial guidance — through both a dashboard and a conversational assistant.

This document explains **what the system actually does and why it's built the way it is**, so anyone joining the project can understand the moving parts without having to reverse-engineer them from code.

---

## The one idea that explains almost every design decision in this codebase

> **Deterministic logic makes every financial judgment. The LLM only narrates results or extracts parameters from natural language — it never computes, estimates, or invents a financial number.**

Every category a transaction gets, every loan verdict, every risk score, every recommendation — all of it comes from plain, auditable Python (regex rules, arithmetic formulas, weighted rubrics). The LLM (Groq) shows up in exactly three narrow jobs:
1. Classifying the small number of transactions our rules and ML model genuinely can't figure out.
2. Turning an already-computed result into a readable sentence in the chatbot.
3. Pulling structured parameters (a loan amount, a date, a category name) out of something the user typed in plain English.

Why this matters: a wrong category or a wrong loan verdict is a real problem in a *finance* app, and "the LLM said so" is not a good enough answer to "why did it say that." Every number the system shows can be traced back to a specific formula or rule. Keep this boundary in mind before adding anything new — if a change means "let the LLM decide X," ask whether X should really be a deterministic function instead.

---

## What actually happens, end to end

```
1. User signs up / logs in                         (JWT auth, MongoDB)
2. User uploads a bank statement PDF                 
3. The PDF gets parsed into raw transaction rows     (layout-aware table extraction, handles
                                                       multi-page tables, scanned pages, weird
                                                       header formats)
4. Every transaction gets categorized                (rules → ML → LLM, in that cost order)
5. Categorized transactions get enriched              (financial role, trust level, a stable ID
                                                       so re-uploading overlapping statements
                                                       doesn't double-count anything)
6. Monthly income/expense/savings gets computed       (with partial-month handling, since a
                                                       statement rarely starts on the 1st)
7. The user gets:
     - A dashboard: category breakdown, monthly trends, savings rate
     - Structured recommendations (a rule-based waterfall, not free-form LLM opinion)
     - A loan affordability check, if they ask for one
     - A risk profile, from a short questionnaire + their actual financial data
     - A chatbot that can answer questions about all of the above, grounded in
       real numbers it fetches — not numbers it guesses
```

---

## The pieces, in the order they process a transaction

### 1. Statement parsing
Bank statement PDFs are messy — multi-line cells, tables that break across pages, and (a real bug we found) at least one bank renders its own header row as an image/vector graphic instead of real text, because of how it handles the ₹ symbol. The parser is layout-aware: it extracts structured tables (not flattened text), forward-fills merged cells, stitches multi-page tables back together, and falls back to inferring columns by their *content shape* (dates look like dates, amounts look like amounts) when a statement's header text isn't machine-readable at all.

Dated rows with a nonzero debit or credit survive boilerplate filters, including interest credits and cash deposits whose narrations mention a branch. Date-and-balance rows with no money movement are skipped. A local validation matched all 690 visible transactions in a sample PDF against an independently categorized ledger by date, direction, and amount. Missing pages cannot be reconstructed from summary totals.

The parser joins wrapped rows before reading payee details. It keeps the original narration alongside any name, UPI address, bank code and payment reference it can extract. Transaction review marks possibly truncated UPI addresses and shows merchant type hints where available. [Payee extraction](backend/README.md#payee-extraction) explains how these fields affect grouping and learning.

### 2. Expense categorization

```mermaid
flowchart TD
    A[PDF or CSV upload] --> B[Parse narration and identify payee]
    B --> C[Directional financial events and merchant rules]
    C -->|No match| D[TF-IDF and logistic regression]
    D -->|Low confidence| E[Transfer checks and eligible fallback]
    C -->|Match| F[Owner-scoped ledger upsert]
    D -->|Confident| F
    E --> F
    F --> G[Keep manual corrections and reconcile own-account transfers]
    G --> K[Check payment history, cadence and amount consistency]
    K --> H[Apply separate debit and credit rules across the ledger]
    H -->|Resolved| I[Effective ledger and financial summaries]
    H -->|Eligible unresolved rows| L[Offline merchant directory]
    L -->|Merchant match| I
    L -->|No match| M[Personal behavioral classifier]
    M -->|Strong score and matching debit purpose| I
    M -->|Suggestion or insufficient evidence| J[Review largest payee groups first]
    J -->|User corrections or rule changes| G
```

1. **Identify the payee.** The parser repairs line breaks inside compact UPI addresses such as `UPIOUT` and `UPI_IN`. Merchant extraction ignores references and payment processors. A partial address can identify a merchant but cannot serve as an automatic payee rule.
2. **Classify the description.** Merchant and bank rules run first. The classifier handles rule misses with a confidence threshold of 0.55. See the [training and evaluation guide](backend/README.md#transaction-categorizer) for grouped validation and the separate synthetic checks.
3. **Resolve ambiguity.** Transfer codes, recurring patterns and eligible LLM fallback handle uncertain results. Ambiguous UPI payments follow the stricter memo checks below.
4. **Personalize after storage.** The ledger deduplicates rows by owner and transaction identity, preserves manual decisions and matches own-account transfers. Context and personal rules can fill remaining debit and credit categories across uploads. The standalone description endpoint has no ledger history.
5. **Check merchant and payment history.** The offline [merchant directory](backend/app/ml/data/merchant_directory.csv) matches whole brand aliases in structured debit fields. Personal QR names and categories stay in the owner's account. A separate random forest learns from confirmed corrections. An uncertain guess stays in review and cannot change financial totals.

#### Context and financial events

The statement pipeline separates debits and credits before comparing payment patterns. It checks dates, frequency and amounts against the owner's history. A recurring debit can be inferred from three consistent payments with the same explicit UPI purpose. A generic QR payment stays in review. When an automatically learned category encounters an unusual amount or payment date, the review screen explains the exception. An explicit **Always apply** preference takes precedence over those pattern checks.

| Evidence | Treatment |
| --- | --- |
| Explicit dividend credit | Investment Income, excluded from salary and reliable loan income |
| Clearing debit with a fund marker or a consistent monthly clearing mandate | Investment Settlement in the savings bucket. A single unmarked clearing debit needs review. |
| Explicit card bill repayment | Separate cash outflow, excluded from purchase totals and EMIs. A generic payment app address alone is insufficient. |
| Identifiable advertising payment | Advertising under discretionary spending |
| Unique matched transfers or paired branch migrations | Own Account Transfer, excluded from income and spending |

See the [backend matching criteria](backend/README.md#context-and-financial-event-rules) for thresholds and limitations. The rules are evaluated on import. Reuploading the same statement with the same account label refreshes the rules and keeps saved manual corrections.

Rules recognize cash deposits, UPI reversals, ATM maintenance fees, and specific education and dining payees, including abbreviated bank narrations. Payment handles alone do not establish a subscription or the source of a credit. Cash deposits and UPI reversals remain visible as credits and are excluded from income.

An unclear UPI debit reaches the LLM only if the memo contains supported purpose wording. The app sends the cleaned memo, and the model must quote evidence from it that supports the chosen category. Repeated payees, similar amounts, and timing alone do not establish transaction purpose. Unclear credits and debits without sufficient evidence stay in review.

This pipeline has been tested against four real bank statements, and every round of testing found real bugs worth knowing about as a class, since they'll happen again with new statements:
- **Rule-ordering bugs**: a generic code (like a bank's own "this was a transfer" tag) matching *before* a specific merchant rule gets a chance to fire. One real fix here recovered nearly 15% of an entire statement's transactions.
- **Word-boundary bugs**: real narrations truncate merchant names (`playstoreg`, `mcdonalds`) or split them mid-word across PDF line breaks (`VODAFON` + `E` on separate lines).
- **Normalization mismatches**: our text-cleaning step turns hyphens and periods into spaces — so a rule pattern with a literal `-` or `.` in it will silently never match. Always test a new rule against the *actual* cleaned text, not what you assume it looks like.

### 3. Financial planning
Categorized transactions are grouped into Income, Savings, Essential, and Discretionary buckets and aggregated by month. Payee patterns can provide context for transfers, but unresolved credits cannot become reliable income and unresolved debits remain unclassified until reviewed. The first and last observed months are marked partial, because a savings rate computed from a few days of activity can be misleading.

### 4. Loan affordability
Given a hypothetical loan amount, rate, and tenure, we compute the EMI and FOIR (Fixed Obligation to Income Ratio) against the user's reliable income and existing obligations. The verdict—recommended, consider with caution, or not recommended—is deterministic. Users can browse published database products immediately; personalized scheme recommendations require the affordability gate described below. Comparisons are indicative, not lender offers or confirmed eligibility.

Loan assessments, capacity estimates, and scheme recommendations use a separate set of monthly inputs. Only confirmed salary or recurring income counts toward borrowing capacity. Users can confirm recurring earnings with the **Recurring Income** category in transaction review. Bank interest, cash deposits, reversals, unclear credits, and guessed salary are excluded. Existing `Loan/EMI` debits count toward fixed obligations and are excluded from the essential spending line used in the same calculation, so they are deducted once. When an older monthly summary lacks these loan-specific fields, the app derives them from the stored ledger.

### Affordability before scheme recommendations

`POST /loan-recommendation/schemes`, `GET /loan-recommendation/all-schemes`, and the chat `get_loan_schemes_tool` share the same deterministic gate. Recommendations require three usable complete months within the last six completed calendar months, plus an explicit loan amount and tenure. The same evidence window applies to affordability and borrowing capacity estimates. The Flutter loan screen provides both amount and tenure selectors.

The API returns `available_schemes` for products matching published amount and tenure limits. Pricing uses the highest usable published rate, with null estimates when pricing is unavailable. The separate `schemes` list includes only products that meet known income limits and pass affordability: FOIR at or below 40% with nonnegative disposable income after essentials and the new loan. Unfavorable or unconfirmed affordability leaves the published products visible.

Results include deterministic affordability evidence for each recommendation. The default order is **Repayment cost**, calculated as EMI × tenure plus any calculable processing fee. The app supports flat fees, percentage fees with published minimums or caps, and explicit waivers. Offers with unknown fees appear after offers with calculable costs and show repayment before fees alongside a missing-fee flag. The comparison does not estimate unlisted taxes or other charges. The POST and chat tool return up to five passing schemes, and `/all-schemes` returns all passing schemes within its existing 100-record query limit. LLM synthesis runs only when the POST has passing results and explains the recommendations. Empty responses include a verdict and an explanation for missing parameters, insufficient data, no matching schemes, or blocked affordability.

`GET /loan-recommendation/catalogue?loan_type=all` is a separate authenticated database-browsing endpoint. It reads stored `loan_schemes` without requiring a statement history, loan amount, or tenure, supports the same loan-type filters, and returns `verdict: catalogue`. Published products are explicitly unassessed, with no fabricated EMI, repayment total, or affordability evidence. Displayed rates use the highest usable published value; unknown rates remain null and genuine zero rates remain zero. An empty database/type selection returns a catalogue-specific empty message. Browsing neither imports seed data nor calls an LLM.

The Flutter Loan Schemes section loads the catalogue on entry. Selecting an amount and tenure enables **Check affordability**, which shows matching products and puts the affordability result below them. **Browse all schemes** returns to the catalogue. Catalogue cards hide uncomputed EMI and costs. Regression tests: `python -m pytest tests/test_scheme_catalogue.py tests/test_scheme_affordability.py -q` in `backend`, and `flutter test --no-pub test/loan_scheme_gate_test.dart` in `frontend`.

Chat displays current catalogue products and places the server-supplied affordability result at the end of the reply. Only options that pass affordability are named as personal recommendations.

Credit score, employment criteria, final underwriting, fees, and current rates still need verification with the lender. Unknown criteria are not proof of eligibility, and no current product data is fetched automatically.

### 5. Risk assessment
The assessment has three sections: declared financial situation, financial goals, and seven attitude questions adapted from the Grable–Lytton questionnaire. The Flutter form requires every attitude answer and submits the selected option IDs. Age, employment, dependents, and insurance inform capacity; goal horizons cap individual goal categories rather than changing tolerance.

- **Risk tolerance** is scored from the seven attitude answers, including experience, knowledge, comfort with risk, and reaction to losses. Raw points span 7–27 and normalize to 0–100. Actual answers and scores are persisted and retained when uploads trigger recalculation.
- **Risk capacity** uses income stability, essential expense ratio, liquid savings coverage, and debt ratio. It uses the latest three distinct usable complete months within the previous six completed calendar months. Usable months have finite, nonnegative income, essential expenses and fixed obligations. Declared facts support a preliminary assessment when statement evidence is insufficient. The profile records each factor's source and redistributes weights across known factors.

The **Your next financial step** card and the chat risk-profile tool use the same server guidance. Guidance first checks whether the user needs to verify financial data. It then considers recent cash surplus, accessible reserves, debt payments and combined monthly goal funding needs. The prototype prioritizes building reserves below three months of essential expenses and obligations, and prompts a debt review when recorded obligations reach 40% of reliable income. The cash surplus estimate subtracts recorded net expenses and net investment contributions from recorded income. Goal estimates divide each target by its timeline, with a minimum of one month, and add the results across goals with targets. These estimates assume no starting balance or investment growth. Existing goal risk categories still apply horizon and early-withdrawal limits.

Guidance withholds cash surplus when the assessment is overdue, its supporting months age out, declared income materially disagrees with statements, or unclassified debits account for at least 20% of recorded outflow. Older summaries without the expense fields needed for the calculation can support a capacity assessment and show a request to refresh evidence for contribution planning. Assessment and upload recomputation populate the new fields. Loan catalogue browsing is available without a financial assessment. The six-month evidence window and guidance thresholds are project policy choices.

Regression checks are in `backend/tests/test_financial_evidence.py`, `backend/tests/test_risk_profile_api.py`, and `backend/tests/test_scheme_affordability.py`.

The final score uses the existing 50/50 tolerance/capacity blend. When the scores differ by more than 30 points, high tolerance is capped at capacity + 10 points, while lower tolerance caps the result at tolerance itself. This is a heuristic rubric, **not** a strict minimum-of-two-scores rule or an automatic Conservative classification whenever savings are low. Individual goals retain their separate horizon/liquidity caps. The LLM explains the result without choosing scores or thresholds.

For API clients that omit attitude answers, the profile explicitly reports null tolerance scores/categories and `used_capacity_only: true` when capacity is available. Tolerance-only assessments set `used_tolerance_only: true` when financial data is unavailable. With neither score available, the compatibility fallback is a neutral 50 placeholder with low confidence and reassessment required; it is not measured tolerance or capacity. The UI labels unassessed components accordingly.

### Emergency-fund coverage and reassessment

Emergency coverage is `liquid reserves / (monthly essential expenses + recurring loan/fixed obligations)`. For example, ₹180,000 of liquid savings with ₹30,000 essentials and ₹10,000 EMI covers 4.5 months. Historical `total_savings` records net investment contributions; neither it nor `existing_investments` establishes an available emergency cash balance and neither is used as the numerator. Known zero reserves give zero coverage; missing reserves or a nonpositive/unknown cost denominator give unknown coverage, never an invented 12-month buffer.

Risk capacity uses the user's declared `liquid_savings` with statement-derived costs when sufficient history exists, otherwise declared costs. Its evidence records reserves, monthly emergency costs, coverage, and source. Missing coverage remains an omitted factor with reduced confidence rather than a fabricated zero or healthy buffer.

The dashboard applies the same coverage arithmetic to up to three complete months at or before the selected month. Cash source priority is a manual balance override, declared liquid savings, then an owned, completed statement's closing balance from no later than the selected month. A declared zero is authoritative. Statement ownership supports both string and ObjectId representations. One statement balance is not a consolidated multi-account emergency fund; the dashboard identifies that source and date. Legacy monthly summaries without essential buckets use their recorded total living outflow as a conservative denominator fallback. Unknown coverage shows insufficient data.

The questionnaire/scoring contract is now `grable_lytton_adapted_v3`. Existing v1/v2 or incomplete profiles are flagged for reassessment. Retaking the questionnaire creates a new assessment and archives the previous one. Upload-triggered recomputation retains valid attitude answers and the original assessment/review dates; answers discarded by the earlier capacity-only implementation cannot be reconstructed. There is no automatic bulk rewrite of stored profiles.

Regression checks: from `backend`, run `python -m pytest tests/test_risk_profile_api.py tests/test_risk_profiler.py tests/test_liquidity.py tests/test_dashboard_service.py tests/test_dashboard_api.py -q`. From `frontend`, run `flutter test --no-pub test/risk_questionnaire_test.dart test/test_risk_profile_widget.dart`. These cover real tolerance scoring, persistence/recomputation, the seven-question submit flow, zero/unknown liquidity, investment-contribution exclusion, EMI coverage, statement ownership, and reserve-source precedence.

This score doesn't decide anything on its own yet — it's a dial other agents read to adjust *tone*, not substance. For example, the loan recommender uses it to soften or sharpen how a "consider with caution" verdict gets framed, while a hard "not recommended" or "recommended" verdict never changes tone based on risk appetite — the math already spoke.

### Mutual fund recommendations

Open **Investments → My plan**, enter the goal duration, monthly budget and SIP, then select **Save my plan**. Open **Mutual Funds** to see the proposed monthly split. The tab uses saved inputs. It shares the monthly investment budget with the other planning views. It never starts a SIP or places an order.

The app checks the risk assessment, goal restrictions, statement surplus and emergency reserves. It limits the proposal to the smaller of the saved SIP, available budget and verified surplus. Each card explains the category, scheme Riskometer, minimum for the chosen duration, costs, historical returns and score. **Why this fund?** opens the score breakdown. **View on Groww** opens the corresponding direct growth scheme.

The initial catalogue covers 20 direct growth plans in seven categories. The backend refreshes public disclosures and NAV history in the background. The first load can take a minute. If data is missing, check again after the refresh. Unavailable or unsuitable portions stay unallocated. Scores only compare the selected peers in a category. Review current scheme documents before investing. See the [backend methodology](backend/README.md#mutual-funds) for the assumptions and data limits.

#### Compare funds and backtest a SIP

In **Investments → Mutual Funds**, select **Compare funds** to explore the catalogue even without a saved plan. Choose up to four funds by name, category or AMFI code. Use **Returns** for growth from a common baseline or **NAV** for unit prices. Change the period to one, three or five completed years. Tap the chart or move the slider to inspect a month. The comparison table lists current fees and risk alongside historical performance.

**Backtest SIP** on a fund card starts with that fund’s proposed amount. In **Compare funds → SIP backtest**, each fund receives the same hypothetical contribution independently. **Backtest my mix** instead divides one monthly contribution across the proposed funds and excludes any unallocated balance. Edit the SIP day and annual step-up, then select **Run backtest**. The chart shows contributions and month-end values. The purchase detail shows the simulated purchase date, NAV and units held. The results never change the saved plan.

Backtests use the current catalogue and historical prices. They exclude taxes, exit loads, order processing and subscription restrictions. They cannot predict future performance.

#### Compare SIP scenarios and plan for inflation

Select **Explore SIP scenarios** under **Investments → Mutual Funds** to project the allocated monthly SIP. The preview uses your saved goal, starting balance and annual contribution increase. It leaves out unallocated cash and manually tracked holdings. To try a different amount or duration before saving, use the same button in **My plan → Goal & SIP simulator**.

Edit the lower, baseline and higher annual returns. The baseline starts at your plan’s rate. The other two start three percentage points either side, within the simulator’s −20% to 30% range. Annual inflation starts at 5%. These are editable examples. The simulator applies one assumed return to the whole mix in each scenario, independently of historical NAVs.

Drag the chart slider to inspect any month. **Today’s rupees** displays the projected balance in current purchasing power. This display choice leaves the goal unchanged. Saved goals already use future rupees. Turn on **Goal is in today’s rupees** only when the amount you entered is a present-day cost. For example, a ₹1,00,000 cost today becomes a ₹1,10,250 target in two years at 5% annual inflation.

Each outcome shows the ending value, purchasing power, shortfall or surplus and the starting monthly SIP needed for the goal. This is an estimate, and affordability must be checked separately. **Reset** restores the initial assumptions. Changes stay in the preview and never change your saved plan, risk profile or orders.

#### Monitor holdings and review the next SIP

Open **Investments → Mutual Funds → My holdings → Add holding**. Select a scheme, enter the units you currently own and optionally enter the total cost of those remaining units. Update the units after buying or redeeming. The tracker is manual. Saving a SIP never adds units, and removing a holding only removes it from the tracker.

The app values holdings at the latest available NAV and shows the price date for each fund. It shows overall gain or loss when every holding has a cost. If a price is missing or stale, it pauses the total and the allocation review.

With a complete SIP mix, **My holdings** compares each category’s share of tracked value with its target. The Mutual Funds tab flags a review when a category differs by at least five percentage points or a fund exceeds the goal’s risk limit. The proposed next SIP directs new money toward underweight categories within the current budget. You decide whether to make any changes. The app never buys, sells or adjusts a SIP.

#### Ask the advisor about mutual funds

- “Which mutual funds have the lowest expense ratios?” and “Compare HDFC Liquid Fund and Axis Liquid Fund over 3 years” use the current catalogue without a risk profile. **Compare funds** opens the interactive chart.
- “How should I split ₹5,000 across mutual funds?” uses your saved SIP, current risk profile and statement checks. The preview can reduce your saved amount and leaves your plan unchanged.
- “Can I reach my goal with my current SIP?” projects the saved goal using the starting balance, return and annual SIP increase in **My plan**. This is an illustration, distinct from the historical simulation in “Backtest my SIP mix”.
- “Review my mutual fund holdings” checks the latest tracked units and opens **My holdings** for details.

#### Explore SIP projections in chat

Ask “Show return scenarios for my SIP at 6% inflation” to use the currently allocated amount and saved goal. The advisor checks your profile, available budget and eligible fund mix again on each personalized turn. For a standalone illustration, supply a monthly amount and duration. You can try this sequence in one chat.

1. “Project a ₹5,000 monthly SIP for 20 years at 8%, 10% and 12% annual returns with 6% inflation.”
2. “Set a goal of ₹25 lakh in today’s rupees.”
3. “What if I step up the SIP by 5% annually?”
4. “What if inflation falls to 4%?”

The reply includes three outcomes and an interactive monthly chart. Switch between **Future rupees** and **Today’s rupees** to inspect purchasing power. **Adjust assumptions** opens the simulator with the same inputs. Changes there stay local. Send a follow-up to get a new result in the conversation.

Saved targets are already in future rupees. To adjust the target itself, explicitly describe it as a cost in today’s money. If you give a target and duration without a monthly amount in a standalone example, the chart uses the estimated SIP needed at the baseline return. Standalone examples start at an illustrative 8% baseline, 5% inflation and no annual SIP increase unless specified. One return rate sets the baseline, with lower and higher rates three percentage points away within the simulator limits. No example updates your saved plan or places orders.

### 6. The chatbot
Built as a **tool-calling loop**, not a document-search (RAG) system — because the data it needs to answer questions (your monthly income, your loan affordability, your risk profile) is structured numbers already sitting in our database, not unstructured text to search through. When you ask it something, it decides which existing deterministic function answers that, calls it for real, and then explains the result in plain language. It never computes a number itself.

One specific security detail worth knowing: **the chatbot's own user ID is never something the LLM can influence.** It's injected server-side from your login token before any data-fetching function runs, and the LLM never sees it as something it could fill in. This closes off an entire class of "trick the AI into fetching someone else's data" attacks, structurally rather than by hoping the model behaves.

Every chatbot reply is also structured, not free text: it comes back as a summary plus a list of specific cited figures, each one tagged with *which* tool produced it. If the model ever cites a number from a tool it didn't actually call this turn, we drop that figure before it reaches the user — the closest thing this system has to an automatic hallucination check.

---

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Flutter (feature-first structure, Riverpod for state) |
| Backend | FastAPI (Python, async) |
| Database | MongoDB |
| LLM | Groq (`llama-3.3-70b-versatile`, free tier) |
| Auth | JWT (access tokens, bcrypt password hashing) |

---

## How the database is shaped (and why)

Transactions live in **one shared collection**, not nested inside each statement upload, so overlapping uploads can link to an existing transaction. Version 2 IDs (`v2:<sha256>`) hash a JSON array containing the authenticated user ID, account alias, date, amount rounded to two decimals, debit/credit direction, payee, normalized narration (raw description if unavailable), and an occurrence index. Narration remains part of the identity even when a payee is known, preserving distinct payment references. Repeated identical rows receive separate occurrence slots; uploading those rows again reuses the slots.

The repository recomputes IDs using the authenticated owner and includes that owner in the upsert filter. Incoming transaction IDs and row-level user IDs cannot select another user's record. `POST /statements/upload` accepts an optional `account_id` form field (a stable alias, at most 128 characters). Use the same alias for every statement from an account and different aliases for different accounts. Omitting it uses the user's default account namespace; the current Flutter uploader uses this default. Account identity is not inferred from filenames or bank names.

**Deduplication limits:** occurrence slots preserve the number of identical rows observed in a statement. If two overlapping statements contain different subsets of otherwise indistinguishable same-day transactions, their true identity cannot be recovered without a stable bank reference/account identifier. Changing the account alias or narration can also produce a new identity. Review such imports rather than assuming perfect deduplication.

### Migrating existing transaction IDs

Before accepting new uploads against an existing database, back it up and stop the API/workers. From `backend`, preview the migration with `python -m scripts.migrate_transaction_ids`, then run `python -m scripts.migrate_transaction_ids --apply` during the same maintenance window. Fresh databases need no migration. The script preserves surviving transaction metadata and statement links, merges links if a v2 record already exists, and can be rerun after an interrupted insert-before-delete. It does not run automatically at startup or modify your database during tests.

Legacy records have no reliable account context and migrate to the default namespace unless they already carry an `account_id`. Keep that namespace for subsequent uploads of those accounts until their history is deliberately reconciled. The migration cannot recover transactions previously overwritten across users or collapsed into one row; restore/re-import affected history from trusted statements and rebuild derived summaries/profiles after reconciliation. Do not re-upload legacy statements before migrating: old and v2 records would otherwise coexist.

### Regression checks for transaction identity and the dashboard sheet

From `backend`: `python -m pytest tests/test_transaction_id.py tests/test_enrichment.py tests/test_transactions_repository.py tests/test_transaction_identity_migration.py tests/test_statements_api.py tests/test_statements_auth.py -q`.

From `frontend`: `flutter test --no-pub test/bottom_sheet_panel_test.dart` and `flutter analyze --no-pub`. The bottom sheet uses valid left/top/right/bottom header padding; its regression test opens the modal, checks its content, and closes it.

Monthly summaries and payee classifications are **cached and updated incrementally** — uploading a new statement recomputes affected months and previously partial months that need reevaluation. Transfer classification still uses cross-month history.

### Async execution and transaction-query efficiency

Chat's tool-selection and final-answer LLM calls, risk-assessment/recomputation explanations, and loan-scheme narration run through Starlette's bounded worker thread pool. Slow synchronous Groq requests and fallback retries leave the async event loop available for other requests. The synchronous statement background pipeline retains its existing worker-thread execution. Shared Groq client initialization and model-health updates use short locks; network calls are not serialized by those locks. Worker capacity and provider quotas still bound throughput.

Each dashboard summary request and chat turn opens a fresh `transaction_read_scope`. The transaction repository coalesces full-history reads for the same owner, including concurrent consumers, into one query within that scope. ObjectId/string forms share the same key; different users and requests do not share snapshots. Consumers receive independent copies, failed reads can retry, and scope state is discarded on exit. This is a request-local starting snapshot, not a persistent cache or a live view during concurrent uploads.

On a dashboard analysis cache miss, analysis captures its input revision **before** loading the shared snapshot; dashboard widgets reuse that snapshot afterward. This preserves the late-writer cache guard. Cashflow uses a bounded calendar-month query against the existing `(user_id, date)` index instead of loading all history. Full history remains necessary for baseline comparisons and cross-month chat questions. Spending history and multi-month averages partition rows by month once, then aggregate each month's rows, preserving refund and pattern-exclusion rules.

Regression checks: from `backend`, run `python -m pytest tests/test_async_execution.py tests/test_transaction_read_optimization.py tests/test_chat_service.py tests/test_llm_gateway.py -q`. Tests cover event-loop responsiveness during each narration path, one history read per dashboard request/chat turn, cache hits and misses, revision races, owner/request isolation, result-copy isolation, failed-read cleanup, month query bounds including December rollover, and equivalent monthly aggregates.

### Dashboard transaction contract and cumulative profile totals

Persisted transactions use a positive `amount` and a Boolean `is_expense` (`true` for debit, `false` for credit). Dashboard cash flow, category comparisons, large-debit alerts, debt load, and upcoming payments all read these fields through the same direction-aware helpers. Credits, including shopping refunds and loan disbursements/refunds, cannot become spending or EMI payments merely because their category or description resembles an expense. Legacy callers supplying only `debit_amount`/`credit_amount` remain supported; when `amount` is present, its explicit direction takes precedence. An amount without a valid direction is excluded rather than guessed from category text.

The profile's overall financial picture comes from authenticated `GET /statements/summary`, which returns `{monthly: [...], recurring_income_sources: {...}}` using the same income/expenditure contract as per-statement reports. It groups the user's unique stored transactions once across their entire history, including transactions linked to multiple uploads. Monthly totals, category breakdowns, recurring income, and partial-month flags are calculated together across that history. The existing partial-month convention marks the earliest/latest months as partial; it does not prove full statement coverage.

The Flutter profile makes one upload-history request and one cumulative-summary request. Its 50-item upload-history display limit does not limit financial totals. It no longer fetches and adds per-upload reports, and it no longer warns that server-side deduplication is unavailable. A failed summary request surfaces an error and clears stale totals instead of showing a partially accumulated report. Existing v1 transaction data still requires the migration described above; this endpoint does not repair historical identity collisions.

**Upload History** opens an individual statement's monthly activity and category transactions. **View all statements by month** shows the equivalent view across the deduplicated ledger and uses month-scoped category and transaction queries. The Profile summary shows spending by category for the selected month. Monthly Trends loads the current financial overview rather than the original upload snapshot.

The Statement Categorizer distinguishes uploading from categorizing with an animated document scan and respects reduced-motion settings. **Manage account** lets users edit their name and email. Email changes and account removal require the current password. Account removal deletes the sign-in and profile, while existing financial records remain in storage and become inaccessible to that account.

### Transfer review and own-account movements

Open **Profile → Review unclear transactions**. UPI and POS groups stay together across pages, with debits and credits separated. The queue sorts by pending count, then newest transaction. Search filters all matching rows before ranking and pagination. A summary shows how many transactions the first ten repeating groups cover. Expand a group to inspect the dated payments, median amount and average interval. Select individual rows or all matches, choose **Set category**, then **Save changes**.

#### How the categorizer learns

To identify a local shop behind a QR code, open its debit group, choose **Always categorize this payee…**, pick a category and enter an optional merchant name before confirming. The name appears in **Automatic categories** and category transaction details. Check the exact address before confirming. Shared payment processors can cover many merchants. Undo removes the private mapping and reopens its automatic assignments.

The behavioral model starts with at least 12 eligible corrections in one direction and multiple supported categories. It considers amount, calendar patterns, payment frequency and the history of payments in both directions. Suggestions based on similar payments require individual review. Only a strongly supported debit with a matching purpose can be applied automatically. Check or undo these assignments under **Automatic categories**.

Only explicit corrections to distinct transactions in the signed-in user's ledger count. Incoming and outgoing UPI payments learn separately using the full address. POS debits can also use a normalized merchant name. A repeated amount, a truncated address or a display name alone cannot train a UPI rule.

| Corrections for one payee and direction | Behaviour |
| --- | --- |
| One matching correction | Suggest the saved category. |
| Two matching corrections | Continue suggesting and show progress. Group suggestions can be staged together whenever available. |
| Three or more consistent corrections | Check unresolved rows from earlier and future uploads. Leave unusual amounts and dates for individual review. |
| Multiple purposes | Learn separate amount ranges only when each category has at least three consistent examples and the ranges do not overlap. |
| Conflicting or unsupported categories | Suppress matching and reopen affected automatic assignments. |

Use **Always categorize this payee…** for debits or **Always categorize credits from this sender…** for credits to confirm a rule immediately. It covers eligible rows outside the current search and future uploads. **Automatic categories → Undo** pauses that direction and returns automatic assignments to review. Confirmed choices remain intact. Resume learned rules from the pending group.

Incoming payments can be classified as **Family Support**, **Reimbursement**, **Shared Expense Settlement**, **Refund** or **Personal Transfer**. These appear as cash inflows and do not count as income. **Business Income** and **Freelance Income** appear as other income and are excluded from reliable salary, loan and investment contribution estimates. A structured credit memo can directly identify a non-income payment. An unknown sender alone establishes no purpose.

Batch corrections count once per saved transaction. Reuploads and automatic assignments add no evidence. Matched internal transfers and existing specific categories are protected. Personalization never retrains the shared model or shares another user's corrections.

Authenticated `GET /transactions/review?group_upi=true` paginates whole payee-and-direction groups. `POST /transactions/categorize/correct-batch` validates transaction ownership and categories before saving, and refreshes dependent summaries once per batch. The single-transaction correction endpoint remains available. Manual categories take precedence after reuploads and rules updates. A successful save refreshes the Dashboard, Profile summary, and Monthly Trends automatically.

Automatic matching requires two Transfer rows with the same owner, distinct nonempty account labels, opposite directions, identical positive amounts, a shared reference, and dates within three days. References come from `transfer_reference` or explicit UTR/RRN/REF narration markers. More than two candidates sharing a reference/amount, missing evidence, and default accounts remain unresolved. Amount/date similarity or names alone are insufficient. Matching runs after uploads across stored history, including later-uploaded counterparts. Account ownership relies on the user's statement uploads.

Use the account-label field on upload, retaining exactly the same label for every statement from an account. Leave it blank for accounts whose earlier uploads used the blank default namespace: changing labels on reupload creates different transaction IDs. Existing rows are not reassigned automatically. Manually review transactions without sufficient evidence; for a manually identified pair, review each side separately.

Internal movements remain visible for review but are excluded from income, spending, baselines, and cashflow. Unresolved debits count as unclassified outflows; unresolved credits are excluded from verified income and cannot offset expenses. Recurrence alone no longer promotes these unresolved stored rows to reliable income or obligations. This may reduce earlier income/capacity estimates. Uploads/corrections rebuild summaries across stored months because cross-month matches can change earlier periods. Corrections invalidate spending caches and recompute an existing risk profile; spending cache version is 3. Existing summaries refresh on the next upload or correction. No production migration has been run.

Tests: `python -m pytest tests/test_transfer_review.py tests/test_transaction_browsing.py tests/test_statement_parser.py tests/test_categorization.py tests/test_llm_fallback.py -q` in `backend`; `flutter test --no-pub test/transaction_review_test.dart test/profile_screen_test.dart test/statement_months_test.dart test/session_refresh_test.dart` in `frontend`. Coverage includes parser filtering, evidence checks, owner isolation, grouped review, correction persistence, monthly drill-down, and automatic financial refresh.

### Spending-analysis cache revision rules

Cached analyses now carry a per-user input revision, a cache-format version, and the calendar month in which they were computed. Transaction upserts (including overlapping uploads and rules-version updates), budget-cap creation/update/deletion, and applied transaction-ID migrations invalidate that user's analyses. Historical imports invalidate all their cached months as well, since a changed past month can affect later rolling baselines. Other users' caches remain valid. Failed unordered writes also invalidate because some rows may already have been written.

Computations capture the revision and calendar context before reading inputs. Late results from an earlier revision are not published as valid cache entries, preventing in-flight work from reviving a stale cache after an upload. A request already in progress may reflect its starting data snapshot; this is not a transactionally isolated live view. Legacy unversioned caches, obsolete revisions, and results from a previous calendar month are ignored automatically, including by cached-history reads. No cache-data migration is needed. Increment `SPENDING_CACHE_VERSION` when changing analyzer semantics.

Analytics and dashboard requests share lazy recomputation: after invalidation, the dashboard rebuilds its target month's analysis instead of retaining old flags or waiting for a separate analytics visit. The history endpoint lists only currently valid cached results; missing months reappear when requested and recomputed. Cache invalidation does not delete transaction history. The chat spending tool continues to compute from current transactions and budget caps directly.

Regression checks: from `backend`, run `python -m pytest tests/test_spending_cache.py tests/test_scheme_affordability.py tests/test_spending_analysis_api.py tests/test_loan_recommendation_api.py -q`; from `frontend`, run `flutter test --no-pub test/loan_scheme_gate_test.dart`. Coverage includes current totals and historical baselines after imports, budget changes, late writers, calendar rollover, cache hits, user isolation, all three recommendation entry points, high FOIR, negative disposable income, caution verdicts, missing data/terms/rates, and genuine zero-interest schemes.

Regression checks: from `backend`, run `python -m pytest tests/test_dashboard_service.py tests/test_dashboard_api.py tests/test_statements_api.py tests/test_statements_auth.py -q`; from `frontend`, run `flutter test --no-pub test/profile_provider_test.dart test/profile_screen_test.dart`. Coverage includes canonical stored rows, exclusion of credits from spending/EMIs, nonempty cash flow and recurring payments, overlapping/repeated real uploads, owner isolation, full-history totals beyond the history page limit, and profile error/retry handling. Report failures remain visible with existing uploads, with a dedicated retry action.

---

## Where things stand

- **Categorization pipeline**: mature, validated against real data, actively hardened against new bugs as we test more statements.
- **Loan affordability**: built and tested.
- **Risk assessment** uses tolerance and capacity scoring, declared liquidity, recent statement evidence, goal limits, and guidance based on data confidence. Market ticker suitability uses the profile when available.
- **Transfer review** detects own-account movements and saves user corrections to stored transactions. Corrections refresh financial summaries, spending caches, and existing risk profiles.
- **Investment analysis and recommendations** include market overview, candidate scans, ticker details and history, comparisons, and personalized recommendations. Market data comes from Yahoo Finance through `yfinance`. An explicitly configured demo mode serves illustrative data.
- **Chatbot** uses tools for financial summaries, spending trends, risk guidance, and loan affordability, and persists conversations.
- **Frontend** includes authentication, statement upload, dashboard, chat, loan assessment, risk questionnaire, transfer review, and investment screens. Set `API_BASE_URL` to point the app at the appropriate backend.
- **Remaining work** includes chat recommendation evidence lookup, anomaly detection, and broader market regime coverage.

## Local setup

Start MongoDB and the API from the repository root:

```bash
docker compose up --build
```

Compose uses a development JWT secret. For production, set `APP_ENV=production`, supply a unique random `JWT_SECRET` of at least 32 characters, and configure `CORS_ORIGINS` with the exact trusted web origins. See the [backend setup guide](backend/README.md#setup--execution) for direct API setup and market data configuration.

From `frontend/`, install dependencies and start the Flutter app:

```bash
flutter pub get
flutter run --dart-define=API_BASE_URL=http://localhost:8000
```

Use `http://10.0.2.2:8000` for the Android emulator, the development machine's LAN address for a physical device, and the deployed HTTPS API origin for production web builds. Keep backend secrets in the backend environment.

### 7. Risk-aware framing

The risk assessment module produces a `final_category` (Conservative / Moderate / Aggressive) for each user. This category feeds into a **framing layer** (`app/ml/risk_framing.py`) that controls the *tone* of verdicts — never the verdict itself. Every framing hint is a deterministic table lookup, not something an LLM decides at narration time, preserving the same auditability property as the rest of the system: if a user reads a cautious-toned message, that tone is traceable to a specific table entry.

**The asymmetry rule** — a deliberate design choice documented in the code and enforced by tests:

| Verdict | Risk category effect on framing |
|---|---|
| `recommended` | **None** — all three categories produce the same neutral "looks affordable" framing. The math already gave a clear positive answer; risk appetite shouldn't add false enthusiasm or unnecessary hedging. |
| `consider_with_caution` | **Meaningful** — this is the genuinely ambiguous verdict (FOIR between 40–50%). Conservative users hear more caution and buffer-building advice; Aggressive users hear a less alarmed tone acknowledging they may be comfortable with tighter margins; Moderate users get balanced language. |
| `not_recommended` | **None** — all three categories produce the same firm "not advisable" framing. A hard "no" from the FOIR math is not a risk-tolerance matter; softening it for aggressive users would be irresponsible. |
| `insufficient_data` | **None** — framing is fixed ("not enough data") regardless of risk category, because risk-based tone is meaningless when there's no verdict to frame. |

**Default when unassessed**: if a user has never completed the risk questionnaire, framing defaults to `Moderate` (`DEFAULT_RISK_CATEGORY_WHEN_UNASSESSED`). Rationale: Conservative would add unnecessary alarm to borderline verdicts for users who might well turn out to be Moderate or Aggressive once assessed; Aggressive would downplay caution for users who might be Conservative. Moderate produces the most balanced, least presumptuous framing until real data is available. The response also includes `risk_profile_available: false` so the frontend can prompt (but never block) the user to complete the questionnaire.

The investment recommendation engine (`backend/app/services/recommendation_engine.py`) calls `get_surplus_allocation_framing()` to tailor the explanation of its allocation plan to the risk category. The engine computes the allocation from the user's financial inputs.

If you're picking up work on this project, the single most useful habit to carry forward: **whenever you add a new capability, ask "should the LLM decide this, or should there be a deterministic function it calls?"** Every time this project has gotten that right, the result has been something we can test, trust, and defend. Every bug we've found has come from a place where a pattern-match or a piece of text didn't behave the way we assumed — never from the deterministic logic being wrong once it was written correctly.
