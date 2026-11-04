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

### 2. Expense categorization — the most mature part of the system
A three-tier pipeline, ordered cheapest-and-most-reliable first:
- **Rules** (`rules.py`): regex patterns matching known merchants and bank codes to categories. Cheap, instant, 100% explainable.
- **ML classifier**: a small TF-IDF + Logistic Regression model for transactions rules don't recognize.
- **LLM fallback**: only for the genuine leftovers — and even then, we check for a repeating pattern (a recurring payee, a generic bank transfer code) *before* spending an LLM call, because most "unrecognized" transactions turn out to be something we can figure out for free.

This pipeline has been tested against four real bank statements, and every round of testing found real bugs worth knowing about as a class, since they'll happen again with new statements:
- **Rule-ordering bugs**: a generic code (like a bank's own "this was a transfer" tag) matching *before* a specific merchant rule gets a chance to fire. One real fix here recovered nearly 15% of an entire statement's transactions.
- **Word-boundary bugs**: real narrations truncate merchant names (`playstoreg`, `mcdonalds`) or split them mid-word across PDF line breaks (`VODAFON` + `E` on separate lines).
- **Normalization mismatches**: our text-cleaning step turns hyphens and periods into spaces — so a rule pattern with a literal `-` or `.` in it will silently never match. Always test a new rule against the *actual* cleaned text, not what you assume it looks like.

### 3. Financial planning
Categorized transactions get grouped into Income, Savings, Essential, and Discretionary buckets, aggregated by month. The tricky part isn't the arithmetic — it's that peer-to-peer transfers (someone paying rent to a landlord via personal UPI, or splitting food orders with roommates) don't come with a category label at all. We classify these by *pattern*: a payee who's credited you 15 times at a consistent large amount is probably income; one you've paid a large, consistent amount to repeatedly is probably a fixed obligation (rent, a loan); everything else stays generic. We also flag the first and last month of any statement as "partial," because a savings rate computed on 5 days of data is meaningless and has actually produced nonsense numbers (430%+) when we didn't guard against it.

### 4. Loan affordability
Given a hypothetical loan amount, rate, and tenure, we compute the EMI (standard formula) and the FOIR — Fixed Obligation to Income Ratio, a real metric banks actually use, not something we invented — against the user's own reliable income and existing obligations. This produces a verdict (recommended / consider with caution / not recommended) that is pure arithmetic. **We do not recommend specific lenders, products, or rates** — this stays at the level of "can you afford this," never "here's an offer," which keeps us clear of investment/loan advisory licensing territory.

### 5. Risk assessment
Two separate scores, reconciled by taking the more cautious one:
- **Risk tolerance** — a standard questionnaire (age, time horizon, how you'd react to a 20% market drop, etc.), scored with a fixed point system.
- **Risk capacity** — computed from your actual data: how stable is your income, how much debt do you carry, do you have an emergency fund. A person can *say* they're aggressive, but if they have no emergency fund, their capacity caps the final result at Conservative regardless — the number can't be talked up.

This score doesn't decide anything on its own yet — it's a dial other agents read to adjust *tone*, not substance. For example, the loan recommender uses it to soften or sharpen how a "consider with caution" verdict gets framed, while a hard "not recommended" or "recommended" verdict never changes tone based on risk appetite — the math already spoke.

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

Transactions live in **one shared collection**, not nested inside each statement upload — because a user might upload two statements with overlapping date ranges, and we need to recognize "this is the same real transaction" rather than counting it twice. Every transaction gets a deterministic ID computed from its own date/amount/payee, and re-uploading the same transaction via a different statement just links that upload to the existing record instead of duplicating it.

Monthly summaries and payee classifications are **cached and updated incrementally** — uploading a new statement only recomputes the months that new statement actually touched, not the user's entire history. This matters once someone has uploaded a year's worth of statements; recomputing everything from scratch on every upload doesn't scale.

---

## Where things stand

- **Categorization pipeline**: mature, validated against real data, actively hardened against new bugs as we test more statements.
- **Loan affordability**: built and tested.
- **Risk assessment**: questionnaire and risk profile APIs are implemented. Market ticker suitability uses the profile when available.
- **Investment analysis and recommendations**: market overview, candidate scans, ticker detail/history, comparisons, and personalized recommendations are implemented. Market data uses Yahoo Finance through `yfinance`; its availability/rate limits are external dependencies. An explicitly configured demo mode serves illustrative data.
- **Chatbot**: tool-calling chat with persisted conversations is implemented. It uses financial summary, category trend, and loan affordability tools; it is not a document RAG system.
- **Frontend**: auth, statement upload, dashboard/summary, chat, loan assessment, risk questionnaire, and investment analysis/recommendation screens are present. API integration can be pointed at local, device, or deployed backends with `API_BASE_URL` (see setup below).
- **Partial or unavailable**: transaction category corrections currently acknowledge requests but do not persist them; chat recommendation evidence lookup is a TODO; anomaly detection and market regime coverage are incomplete. Recommendations are deterministic and explainable but are not brokerage/trading instructions.

## Local setup

Start MongoDB and the API from the repository root:

```bash
docker compose up --build
```

Compose uses a development-only JWT secret for convenience. For production, set `APP_ENV=production` and provide a unique `JWT_SECRET` of at least 32 characters (for example, `openssl rand -hex 32`); the backend refuses the known development fallback and refuses to start without MongoDB. Configure external market data access/network as needed. To run the Flutter app, install Flutter dependencies from `frontend/` and set the API URL for the target:

```bash
cd frontend
flutter pub get
flutter run --dart-define=API_BASE_URL=http://localhost:8000
```

Use `http://10.0.2.2:8000` for the Android emulator, the development machine's LAN address for a physical device, and the deployed HTTPS API origin for production/web builds. Do not embed backend secrets in Flutter defines.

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

**Surplus allocation framing stub**: `get_surplus_allocation_framing()` in `risk_framing.py` is a fully tested, ready-to-use function for the not-yet-built recommendation engine (`app/ml/recommendation_engine.py`). It follows the same return shape as the loan verdict framing, and its intended call site is the surplus-allocation waterfall step, which will use it to adjust the *tone* of allocation suggestions (e.g. emphasize emergency fund for Conservative, growth language for Aggressive) without ever naming specific products. Nothing invokes this function yet — it exists so the recommendation engine has a defined, tested contract to call when it's built.

If you're picking up work on this project, the single most useful habit to carry forward: **whenever you add a new capability, ask "should the LLM decide this, or should there be a deterministic function it calls?"** Every time this project has gotten that right, the result has been something we can test, trust, and defend. Every bug we've found has come from a place where a pattern-match or a piece of text didn't behave the way we assumed — never from the deterministic logic being wrong once it was written correctly.
