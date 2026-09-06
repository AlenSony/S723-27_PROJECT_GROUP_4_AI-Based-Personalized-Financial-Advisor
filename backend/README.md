# Expense Categorizer — Starter Module

## What's here
- `app/main.py` — FastAPI application entry point (CORS + router mounts + MongoDB lifecycle)
- `app/db/mongo.py` — Async MongoDB connection management (Motor)
- `app/core/security.py` — Password hashing (bcrypt), JWT creation/verification, `get_current_user` dependency
- `app/core/exceptions.py` — Custom exceptions for JWT validation (expired, invalid)
- `app/models/user.py` — Pydantic models for user accounts (UserCreate, UserOut, UserInDB)
- `app/api/routes/auth.py` — Authentication endpoints (register, login, me)
- `app/api/routes/statements.py` — Statement Upload API (upload → poll → result → history), MongoDB-backed, user-scoped
- `app/api/routes/transactions.py` — FastAPI endpoints wrapping the categorizer
- `app/ml/normalize.py` — cleans raw transaction text
- `app/ml/rules.py` — fast deterministic merchant->category rules
- `app/ml/recurring.py` — detects recurring peer-to-peer payees by account ID
- `app/ml/payee_temporal_profile.py` — Stage 2 temporal pattern analysis for P2P transactions
- `app/ml/data/generate_sample_data.py` — synthetic bootstrap dataset generator
- `app/ml/train/train_categorizer.py` — trains TF-IDF + LogisticRegression, saves to app/ml/artifacts/
- `app/ml/categorizer.py` — the pipeline: rules -> ML -> LLM-fallback flag

---

## Authentication & Data Storage

### Overview

The backend uses **JWT-based authentication** (access tokens) with **MongoDB** for persistent storage. Users must register and log in to upload statements; all statement data is scoped to the authenticated user.

### Registration & Login Flow

```
POST /auth/register  →  201 { id, email, name, created_at }
                         (No token returned — requires separate login)

POST /auth/login     →  200 { access_token, token_type, user }
                         Body: { "email": "...", "password": "..." }

GET  /auth/me        →  200 { id, email, name, created_at }
                         Header: Authorization: Bearer <token>
```

1. **Register** (`POST /auth/register`): Creates a new user account. Passwords must be ≥8 characters. Returns 409 if the email is already registered. Does **not** return a token — a separate login is required.
2. **Login** (`POST /auth/login`): Accepts email + password as JSON, returns a JWT access token. Returns a generic "Invalid email or password" on failure (does not reveal whether the email exists).
3. **Profile** (`GET /auth/me`): Returns the authenticated user's profile. Requires a valid Bearer token.

### Token Expiry

- Access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default: **60 minutes**).
- Expired tokens return `401` with the message: *"Access token has expired. Please log in again."*
- Invalid or malformed tokens return `401` with: *"Invalid authentication token."*

### MongoDB Collections

#### `users`

| Field             | Type     | Notes                                           |
|-------------------|----------|-------------------------------------------------|
| `_id`             | ObjectId | Primary key, exposed as `id: str` in API        |
| `email`           | string   | Unique index — case-normalized to lowercase      |
| `name`            | string   |                                                  |
| `hashed_password` | string   | bcrypt hash — **never** returned in any response |
| `created_at`      | datetime | UTC                                              |

#### `statements`

| Field        | Type          | Notes                                                   |
|--------------|---------------|---------------------------------------------------------|
| `_id`        | ObjectId      | Primary key, exposed as `job_id: str` in API            |
| `user_id`    | string        | Indexed — links to `users._id` as string                |
| `status`     | string        | `"processing"` / `"done"` / `"failed"`                  |
| `filename`   | string        | Original upload filename                                |
| `error`      | string / null | User-facing error message                               |
| `result`     | object / null | Full categorization result (transactions, totals, etc.) |
| `created_at` | datetime      | UTC, compound-indexed with `user_id`                    |

### Environment Variables

| Variable                       | Required | Default                  | Description                                       |
|--------------------------------|----------|--------------------------|---------------------------------------------------|
| `MONGODB_URI`                  | Yes      | `mongodb://localhost:27017` | MongoDB connection string                        |
| `MONGODB_DB_NAME`              | No       | `financial_advisor`      | Database name                                     |
| `JWT_SECRET`                   | Yes      | —                        | HS256 signing key (generate with `openssl rand -hex 32`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES`  | No       | `60`                     | Token expiry duration in minutes                  |

### Protected Endpoints

All `/statements/*` endpoints now require authentication. The `Authorization: Bearer <token>` header must be included in every request. Users can only access their own statement data — requests for another user's data return `404` (not `403`, to avoid confirming a job_id exists).

### Upload History

`GET /statements/history?skip=0&limit=20` returns a paginated list of the current user's past statement uploads, including job_id, filename, status, created_at, and total_transactions (if processing is complete).

### Future Extension: Refresh Tokens

The current implementation uses access-token-only auth. A future iteration could add:
- A `POST /auth/refresh` endpoint that accepts a refresh token and returns a new access token.
- Stored token families with rotation and revocation support.
- Shorter access token expiry (e.g. 15 minutes) paired with longer-lived refresh tokens (e.g. 7 days).

This is deferred to keep the initial auth layer simple and auditable.

---


## Statement Upload API

Three async-friendly endpoints expose the full parsing + categorization pipeline
to the Flutter frontend. The upload response is immediate (HTTP 202); all heavy
work happens in a background task.

### Running the server
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# OpenAPI docs at http://localhost:8000/docs
```

### Job lifecycle

```
POST /statements/upload  ──► 202 { job_id }
                                    │
                        ┌──── background task ────┐
                        │  parse PDF / CSV         │
                        │  categorize rows          │
                        │  compute totals           │
                        └─────────────────────────┘
                                    │
GET /statements/status/{job_id} ◄───┤
  { "status": "processing" }        │
  { "status": "done" }     ─────────┘
  { "status": "failed", "error": "..." }

GET /statements/result/{job_id}
  200 OK  (only when status == "done")
  409 Conflict  (if still processing or failed)
  404 Not Found (unknown or expired job_id — jobs expire after 1 hour)
```

### POST /statements/upload

| Field      | Type   | Required | Notes |
|------------|--------|----------|-------|
| `file`     | File   | ✅        | `.pdf` or `.csv`; max 15 MB |
| `password` | string | ❌        | PDF decryption password (PAN / DOB). **Never logged.** |

**Response `202`**
```json
{ "job_id": "550e8400-e29b-41d4-a716-446655440000" }
```

**Error responses**

| Code | Reason |
|------|--------|
| `400` | Unsupported file extension |
| `413` | File exceeds 15 MB limit |

---

### GET /statements/status/{job_id}

**Response `200`**
```json
{
  "status": "processing" | "done" | "failed",
  "error": null | "<user-safe message>"
}
```

| Code | Reason |
|------|--------|
| `404` | Unknown or expired job_id |

---

### GET /statements/result/{job_id}

**Response `200`** (only when `status == "done"`)
```json
{
  "transactions": [
    {
      "date": "2026-04-02",
      "description": "UPI/SWIGGY FOOD DELIVERY",
      "amount": 450.0,
      "category": "Food & Delivery",
      "is_expense": true
    }
  ],
  "category_totals": [
    { "category": "Food & Delivery", "total": 450.0, "percentage": 15.27 }
  ],
  "total_spend": 2949.0,
  "total_income": 75000.0
}
```

- `amount` is always positive; `is_expense` indicates the direction.
- `category_totals` covers **expenses only** (debit_amount), sorted descending by total.
- `percentage` is each category's share of `total_spend`.

| Code | Reason |
|------|--------|
| `409` | Job is still processing, or failed |
| `404` | Unknown or expired job_id |

---

### CSV upload schema

When uploading a `.csv` file, these columns are **required**:

| Column             | Type  | Description |
|--------------------|-------|-------------|
| `transaction_date` | str   | ISO date (`YYYY-MM-DD`) |
| `description`      | str   | Transaction narration |
| `debit_amount`     | float | Withdrawal amount (0.0 if credit) |
| `credit_amount`    | float | Deposit amount (0.0 if debit) |

These columns are **optional** (used for LLM cache keying and context when present):
`value_date`, `balance`, `payee_id`, `source_bank`, `source_page`, `extraction_method`, `extraction_confidence`

This matches the schema produced by the bank statement PDF parser (`app/ml/parser`).

---

### Running the API tests
```bash
cd backend
pytest tests/test_statements_api.py -v
```

---


## How to run
### 1. Train the ML Model
```bash
pip install -r requirements.txt
python app/ml/train/train_categorizer.py      # trains and saves the model
```

### 2. Run Categorization on Parsed Statements
Once you have extracted bank statements using the Parser (see below), you can run the full deterministic + ML pipeline to categorize the transactions.
```bash
python scripts/run_categorization.py --input app/ml/data/financial_data.csv --output app/ml/data/output.csv
```

#### Transfer Resolution

After the deterministic Rules and ML classification run, any transaction that couldn't be categorized falls into a 3-tier transfer resolution pipeline to prevent unnecessary LLM fallback calls:

1. **Recurring Pattern**: Transactions are grouped by payee (e.g. `payee@upi`) and checked for a recurring payment pattern using `app/ml/recurring.py`. If a payee has 3+ transactions with similar amounts (within a configurable `amount_tolerance`, defaulting to 15%), it is safely resolved as a `Recurring transfer`.
   *Tuning Note*: `amount_tolerance` is a tuning parameter designed to be revisited against real data. If friends send frequent but varying small amounts (rather than strictly fixed recurring amounts), this tolerance may need loosening to effectively group peer-to-peer transfers.
2. **Generic Transfer Code Default**: Unresolved transactions are then checked for generic bank transfer codes (e.g. "WDL TFR", "DEP TFR") using `is_generic_transfer_code()`. Since these narrations contain no merchant name, they are safely defaulted to category "Transfer" without further reasoning.
3. **LLM Fallback**: Only rows matching NEITHER of the above signals proceed to the LLM Fallback layer.

#### LLM Fallback (Groq)
For P2P transactions and unrecognized merchants, the script securely falls back to the Groq API (using the `llama-3.3-70b-versatile` model by default). 

Groq offers a fast, free tier for API access. To use this feature:
1. Obtain an API key from [console.groq.com](https://console.groq.com/).
2. Add your key to `.env` as `GROQ_API_KEY`.
3. Set `LLM_PROVIDER=groq` in `.env`.
4. Run with the `--use-llm` flag:
```bash
python scripts/run_categorization.py --input app/ml/data/financial_data.csv --output app/ml/data/output_with_llm.csv --use-llm
```
*Note*: The application includes in-memory rate limiting to ensure you do not exceed Groq's RPM (requests per minute) and RPD (requests per day) free-tier limits. If you hit a limit, the system gracefully falls back to `Uncategorized`. You can easily swap Groq with another provider by creating a new class matching `LLMFallbackProvider` in `app/ml/llm_fallback.py` and extending `get_llm_fallback_provider()`.

#### Prompt Design (LLM Fallback)

The LLM fallback fires only for transactions that could not be matched to a
known merchant by either the rule engine (`app/ml/rules.py`) or the ML
classifier — typically genuine P2P/Transfer transactions with no recognizable
merchant name. For these rows the raw narration text (e.g.
`UPI/9876543210@ybl/Transfer`) is usually uninformative, so the prompt is
designed to leverage the **payee's temporal payment pattern** as the primary
classification signal instead.

**System prompt template** (`_SYSTEM_PROMPT_TEMPLATE` in `llm_fallback.py`):
- Lists the full category set dynamically from `rules.py` + extras
  (`Salary/Income`, `Transfer`, `Uncategorized`) — never hardcoded in the
  prompt string, so the two can never drift out of sync.
- Provides pattern-recognition guidance (meal-time clustering → Food & Delivery,
  monthly fixed amount → Rent, weekly same-weekday → Education, etc.).
- Enforces strict JSON output with a four-field schema: `category`,
  `expense_pattern`, `confidence`, `reasoning`.

**Pattern-vs-memo priority rule**:
- When **no memo** is present (the common case for P2P), the temporal pattern
  summary is treated as PRIMARY evidence for classification.
- When a **memo/note** is present and clearly states a purpose (e.g. "rent
  payment"), the memo takes priority and the pattern is used only to
  sanity-check, not override, the stated purpose.
- When **neither** pattern data nor a meaningful memo exists, the model is
  instructed to return `"Transfer"` with `expense_pattern: "insufficient_data"`
  rather than guessing.

**Allowed `expense_pattern` values**:
`daily_routine` · `monthly_recurring` · `infrequent` · `one_off` · `insufficient_data`

**Response validation** ensures no raw/partial model output propagates to the
caller: invalid categories fall back to `Uncategorized`, invalid expense
patterns default to `insufficient_data`, confidence is clamped to `[0.0, 1.0]`,
and reasoning is truncated to 300 characters. A malformed JSON response triggers
exactly one retry before falling back.

#### Stage 2: Deterministic Pattern Matching

Before falling back to the LLM, the pipeline runs a deterministic heuristic
layer (`app/ml/payee_temporal_profile.py`) that can resolve certain P2P
transactions based purely on the payee's historical transaction pattern.
This avoids LLM calls entirely for confidently-matching patterns.

**Processing pipeline order**: Rules → ML → **Stage 2 pattern** → LLM fallback

**Heuristic rules** (checked in order, first match wins):

| # | Pattern | Required signals | Category | Confidence | Notes |
|---|---------|-----------------|----------|------------|-------|
| 1 | Daily meal-time | daily interval + low variance + dominant time bucket ≥ 70% | Food & Delivery | 0.75 | **Currently disabled** — bank statements have no time-of-day data (see below) |
| 2 | Monthly rent | monthly interval + day-of-month clustering (σ ≤ 3) + low variance + avg ≥ `LARGE_AMOUNT_THRESHOLD_INR` | Rent | 0.60 | |
| 3 | Weekly tuition | weekly interval + dominant weekday ≥ 70% + low variance | Education | 0.55 | Evening time-of-day check skipped due to missing data |

All confidence values are **< 1.0** because these are statistical inferences
about informal arrangements, not verified facts.

**Tunable parameters** (named constants in `payee_temporal_profile.py`):
- `LARGE_AMOUNT_THRESHOLD_INR = 5000` — "large" amount cutoff for Rent.
  This is inherently subjective; a future improvement could derive it from
  the user's median transaction size.
- `DAY_OF_MONTH_CLUSTER_STDDEV = 3` — max std dev of day-of-month for clustering.
- `WEEKDAY_DOMINANCE_THRESHOLD = 0.70` — min fraction for a dominant weekday.
- `AMOUNT_TOLERANCE_LOW = 0.15` — reused from `recurring.py`'s tolerance.

**Time-of-day data limitation**: Indian bank statement PDFs contain only
transaction *dates* (YYYY-MM-DD), not timestamps. The parser outputs
date-only values. As a result, Rule 1 (Food & Delivery daily meal-time
pattern) is explicitly skipped with a debug log rather than fabricating
synthetic times. Time-of-day bucket constants are defined for future use
if a timestamp source (e.g. UPI settlement timestamps from an API) is added.

**Future extension**: A "Domestic Help" pattern (daily/weekly small
consistent payments) could be added once that category is defined in the
`rules.py` category list. Currently omitted to avoid introducing an
unlisted category.

### 3. API Integration
Then mount `app/api/routes/transactions.py`'s router in your `app/main.py`:
```python
from app.api.routes import transactions
app.include_router(transactions.router)
```

## Next steps once real user data accumulates
1. Replace `app/ml/data/sample_transactions.csv` with real, anonymized,
   user-corrected transaction history exported from your database.
2. Wire `/transactions/categorize/correct` to actually persist corrections
   and periodically re-run `train_categorizer.py` on the growing dataset.
3. Wire the `needs_llm_fallback` case into your LangGraph orchestrator as a
   conditional edge that calls the LLM few-shot agent.
4. Promote frequently-seen new merchants from the ML layer (or LLM fallback layer) into `rules.py`
   once you're confident they're stable and common.

---

## Financial Planning Summary

After categorization completes, the pipeline runs a **financial planning layer**
(`app/ml/financial_planning.py`) that maps per-transaction categories into a
smaller set of financial-planning buckets and computes per-calendar-month
summaries with savings rates.

### Bucket Mapping

| Bucket              | Source Categories                                                              |
|---------------------|--------------------------------------------------------------------------------|
| Income              | Salary/Income, Interest & Cashback                                             |
| Savings             | Investments                                                                    |
| Essential           | Groceries, Utilities, Rent, Insurance, Loan/EMI, Healthcare, Transport, Education |
| Discretionary       | Food & Delivery, Shopping, Entertainment, Subscriptions, Travel                |
| Unclassified Cash   | ATM & Cash Withdrawal                                                          |
| Unclassified        | Uncategorized (and any unmapped category — logged as a warning)                |

The **Transfer** category is handled separately via payee-level analysis
(see below), not a static mapping.

### Transfer Payee Classification

Transactions with `category == "Transfer"` are grouped by `payee_id` and
classified into sub-buckets based on four configurable thresholds:

| Parameter                | Default  | Description                                              |
|--------------------------|----------|----------------------------------------------------------|
| `min_occurrences`        | `3`      | Minimum transactions per payee before pattern analysis    |
| `min_avg_amount`         | `1000.0` | Minimum average amount (₹) for income/obligation labels   |
| `credit_ratio_income`    | `0.7`    | Minimum credit ratio for Recurring Income classification  |
| `credit_ratio_obligation`| `0.3`    | Maximum credit ratio for Recurring Obligation              |

**Sub-bucket labels:**
- **Recurring Income (Transfer)** — high avg amount + high credit ratio (e.g. a payee
  appearing 16 times, 94% credits, ~₹3,550 avg in validated testing)
- **Recurring Obligation (Transfer)** — high avg amount + low credit ratio (e.g. 6
  occurrences, 100% debits, ~₹7,133 avg with exact-amount repeats)
- **Social/Discretionary (Transfer)** — default for everything else (low occurrence,
  low amount, or mixed credit/debit patterns); also the fallback for rows with
  no extractable `payee_id` (~15–20% of Transfer rows in testing)

These thresholds were derived from limited real-data testing and are exposed as
function parameters for per-user or per-bank tuning.

### Partial Month Caveat

Statements often start or end mid-month. The first and last calendar months in
any statement are flagged as `is_partial_month = true` in the monthly summary.
This prevents misleading aggregate statistics — for example, one real test case
produced a nonsensical 430% "savings rate" for a partial month with almost no
income data because the statement cut off early.

**Partial months are:**
- Flagged, not excluded — the frontend can visually de-emphasize or annotate them
- Excluded from averaged/aggregate headline figures (e.g. "average monthly savings rate")

### API Response

The financial summary is returned under a new `financial_summary` key in the
`GET /statements/result/{job_id}` response, alongside the existing
`transactions`, `category_totals`, `total_spend`, and `total_income` fields.

```json
{
  "financial_summary": {
    "monthly": [
      {
        "month": "2026-05",
        "is_partial_month": false,
        "total_income": 33500.0,
        "total_savings": 2046.0,
        "total_essential": 757.0,
        "total_discretionary": 22215.0,
        "total_recurring_obligation": 6500.0,
        "total_social_transfer": 36905.0,
        "total_unclassified_cash": 11000.0,
        "total_unclassified": 0.0,
        "net_expense": 77377.0,
        "savings_rate": 6.1
      }
    ],
    "transfer_payee_labels": {
      "thundiyilj": "Recurring Income (Transfer)"
    }
  }
}
```

## Transaction Storage Schema

The backend uses a normalized schema for transactions to support cross-statement deduplication and incremental aggregations, preventing O(N) recomputation problems.

- **`transactions`**: Stores normalized transactions from all statements. Uniqueness is defined by a deterministic `transaction_id`. Deduplication is handled natively in MongoDB via `UpdateOne(..., upsert=True)`. Uses a `rules_version` attribute to prefer attributes calculated by newer rule logic.
- **`user_payee_profiles`**: Caches pre-computed Transfer payee rules such as `avg_amount` and classification logic on an ongoing basis.
- **`monthly_summaries`**: Caches aggregated metrics (totals and savings rate) per month per user. Partial month calculation allows the frontend to easily present this logic.

Note: Existing test/seed data that relies on the old `statements` array-embedded-transaction design is incompatible.


### Running tests
```bash
cd backend
pytest tests/test_financial_planning.py -v
```

---

## Known Narration Patterns
* **`WDL TFR`**: This bank-specific transaction-type code explicitly denotes a transfer (functionally identical to `P2P` or `P2A`). It is structurally parsed in `app/ml/rules.py` rather than relying on the LLM to prevent unnecessary fallback calls.

* **`playstore` / Google Play truncation**: Some banks truncate the UPI identifier
  field to a fixed width, producing `playstoreg` (the trailing `g` is from a
  continuation token) and merchant names like `Google A` / `Google I` instead of
  `Google Play`. The Subscriptions pattern therefore matches `\bplaystore` (leading
  word boundary only, no trailing `\b`) so that `playstoreg` and any future
  single-character truncation artifacts still match.

* **Google Pay as a payment rail (three sub-patterns, NOT one blanket rule)**:
  Google Pay (`gpay` / `goog`) appears as a payment *intermediary* across many
  unrelated transaction types — food, transfers, recharges, cashback.  A blanket
  `"google"` rule was explicitly tested against 352 real transactions and rejected
  because it would misclassify peer-to-peer transfers routed through Google Pay.
  Instead, three purpose-specific sub-patterns are handled individually:
  - `gpay.bp.re` / `gpay\s*bp\s*re` → **Utilities** (bill-pay / mobile recharge;
    appeared 5× at the exact same amount — a clear recurring recharge signal)
  - `gpayrechar` → **Utilities** (same recharge intent, different literal identifier)
  - `goog-payme` / `goog\s*payme` → **Interest & Cashback** (Google Pay reward
    micro-credits of ₹1–2 on CREDIT rows only)

* **Normalization-vs-pattern mismatches — test against `normalize_merchant()` output,
  not assumed output**:
  - `normalize_merchant()` replaces **all** non-alphanumeric characters (including
    hyphens and dots) with spaces. So `goog-payme` becomes `goog payme` and
    `gpay.bp.re` becomes `gpay bp re`. A regex using a literal hyphen or dot will
    NOT match the normalized text. Use `\s*-?\s*` or simply `\s*` to bridge tokens
    that may have had punctuation between them.
  - The suffix `"-ed"` is optional in real narrations: bank statements contain both
    `INTEREST CREDIT` and `INTEREST CREDITED`. The pattern
    `interest\s*credit(ed)?` handles both forms.

---

## Bank Statement Parser

### What it does
Parses Indian bank statement PDFs (password-protected or plain) and extracts
structured transaction data into `app/ml/data/financial_data.csv`.  This CSV
feeds directly into the expense categorization pipeline (`app/ml/categorizer.py`)
and the recurring payment detector (`app/ml/recurring.py`).

### Supported banks (tested layouts)
| Bank   | Layout                          | Status  |
|--------|--------------------------------|---------|
| HDFC   | Separate Withdrawal/Deposit     | ✅ Tested |
| SBI    | Separate Debit/Credit           | ✅ Tested |
| ICICI  | Single Amount + Dr/Cr indicator | ✅ Tested |
| Axis   | Separate Debit/Credit           | ⚠️ Untested (should work) |
| Kotak  | Separate Debit/Credit           | ⚠️ Untested (should work) |
| Others | Auto-detected column mapping    | ⚠️ Best-effort |

### CLI usage
```bash
# Basic usage (outputs to app/ml/data/financial_data.csv)
python -m app.ml.parser.cli statement.pdf

# With password (PAN or DOB)
python -m app.ml.parser.cli statement.pdf --password ABCDE1234F

# Custom output path
python -m app.ml.parser.cli statement.pdf -p ABCDE1234F -o output.csv

# Verbose logging
python -m app.ml.parser.cli statement.pdf -p ABCDE1234F -v
```

### Programmatic usage
```python
from app.ml.parser import parse_statement

df = parse_statement("statement.pdf", password="ABCDE1234F")
# df has columns: transaction_date, value_date, description, debit_amount,
#   credit_amount, balance, payee_id, source_bank, source_page,
#   extraction_method, extraction_confidence
```

### System dependencies
The parser requires these system-level tools (installed in the Docker image):

| Dependency     | Required by       | Install (Ubuntu/Debian)          |
|---------------|-------------------|----------------------------------|
| Tesseract OCR | `pytesseract`     | `apt install tesseract-ocr`      |
| Poppler       | `pdf2image`       | `apt install poppler-utils`      |
| Ghostscript   | `camelot-py`      | `apt install ghostscript`        |

On Windows, install via:
- Tesseract: https://github.com/UB-Mannheim/tesseract/wiki
- Poppler: https://github.com/oschwartz10612/poppler-windows/releases
- Ghostscript: https://ghostscript.com/releases/gsdnld.html

### Output schema (`financial_data.csv`)
| Column                | Type   | Description                                    |
|-----------------------|--------|------------------------------------------------|
| transaction_date      | str    | ISO date (YYYY-MM-DD)                          |
| value_date            | str    | ISO date or empty                              |
| description           | str    | Cleaned, whitespace-normalized narration        |
| debit_amount          | float  | Withdrawal amount (0.00 if credit)             |
| credit_amount         | float  | Deposit amount (0.00 if debit)                 |
| balance               | float  | Running balance as stated                      |
| payee_id              | str    | UPI VPA / NEFT ref / account fragment / empty  |
| source_bank           | str    | Detected bank name                             |
| source_page           | int    | PDF page number                                |
| extraction_method     | str    | "text" or "ocr"                                |
| extraction_confidence | float  | 1.0 for text, 0.0–1.0 for OCR                 |

### Known limitations
1. **Column mapping is heuristic**: The parser uses keyword matching to detect
   headers. If a bank uses very unusual column names not in the synonym
   dictionary, detection may fail. Add new synonyms to `column_mapper.py`.
   *Note*: Some banks (like certain SBI/HDFC variants) render header text as
   non-extractable vector paths due to font-substitution fallbacks (often
   triggered by the "₹" symbol). For these, the parser includes a
   **content-shape-inference fallback** that identifies columns by analyzing
   the data types (dates, amounts) in the table body. If a new bank fails
   with "Could not identify required columns", check if it needs a new date
   or amount format added to the normalizers to help the fallback succeed.

2. **OCR accuracy**: Scanned statements produce lower-quality extractions.
   Check `extraction_confidence` values and review OCR rows manually.

3. **Camelot fallback needs Ghostscript**: If Ghostscript is not installed,
   the camelot fallback is silently skipped (pdfplumber-only mode).

4. **Complex table layouts**: Some banks use nested tables or split a single
   transaction across multiple sub-tables. These may not merge correctly.

5. **Amount edge cases**: Amounts with trailing text (e.g. "1,000.00 (by transfer)")
   may not parse correctly. The parser strips known indicators but can't
   anticipate all variants.

### When reconciliation fails
If the processing summary reports reconciliation failures:

1. **Small differences (< ₹1)**: Usually floating-point rounding — safe to ignore.
2. **Medium differences**: May indicate a missed or duplicated transaction.
   Run with `-v` and check the per-page logs.
3. **Large differences**: Likely a parsing error (wrong column mapping, or
   a transaction was filtered as non-transaction). Inspect the raw extracted
   data and consider adding bank-specific logic.

### Running tests
```bash
cd backend
pip install -r requirements.txt
pytest tests/test_statement_parser.py -v
```

---

## Layout-Aware Document Parsing

### Overview

The layout-aware parser (`app/parsing/layout_parser.py`) is a general-purpose PDF
parsing layer that produces a structured, ordered representation of a document's
content.  It sits **below** the bank-statement-specific transaction extractor —
the statement parser consumes `TableBlock`s from this layer rather than calling
pdfplumber/camelot directly.

This architecture makes the document-structure logic reusable for other financial
document types (investment statements, insurance schedules, salary slips), while
bank-statement-specific column-mapping and reconciliation logic stays in
`app/ml/parser/`.

### Block types produced

Each page is represented as an ordered list of content blocks:

| Block Type       | Fields                                                        | Description |
|-----------------|---------------------------------------------------------------|-------------|
| `HeadingBlock`   | `text`, `level`, `bbox`, `extraction_confidence`              | A heading detected via relative font size or bold+short heuristic |
| `ParagraphBlock` | `text`, `bbox`, `extraction_confidence`                       | Body text merged from consecutive lines with similar font size |
| `TableBlock`     | `rows`, `has_header`, `markdown`, `csv`, `bbox`, `row_source_pages`, `extraction_confidence` | Structured table — `rows` is the single source of truth |
| `ImageBlock`     | `bbox`, `width`, `height`, `is_likely_decorative`, `extraction_confidence` | An embedded image with decorative classification |

Blocks preserve **reading order** (top-to-bottom, left-to-right within a page).

### Heading detection heuristic

**Library choice**: PyMuPDF (`fitz`) is used for text/font-metadata extraction
because it exposes per-span font size, font weight, and character bounding boxes
more reliably than pdfplumber's `chars` list.

**Threshold constants** (defined in `layout_parser.py`):

| Constant                   | Default | Description |
|---------------------------|---------|-------------|
| `HEADING_FONT_SIZE_RATIO` | `1.15`  | A text span with font size ≥ 1.15× the page's modal body-text font size is classified as a heading |
| `HEADING_MAX_WORDS`       | `12`    | Maximum word count for a bold-but-body-sized line to qualify as a heading |
| `HEADING_MIN_VERTICAL_GAP`| `4.0`   | Minimum vertical whitespace (PDF points) above/below for bold heading detection |

**Heading level assignment**: The largest heading font size on a page = level 1,
next tier = level 2, etc.  Bold headings at body font size get the next level
after all font-size-based levels.

### Table extraction pipeline

1. **pdfplumber** (primary) — uses `find_tables()` with optional bank-tuned `table_settings`
2. **pdfplumber fallback** — looser text-based settings if primary finds nothing
3. **camelot lattice** — if pdfplumber returns nothing or malformed data
4. **camelot stream** — last resort for borderless tables

Malformed table detection: tables with < 3 columns, < 2 rows, or < 60% column-count consistency across rows are rejected.

### Merged-cell forward-fill

When pdfplumber/camelot reports a merged cell as `None` or empty:
- **Horizontal merges**: empty cells take the value of the nearest non-empty cell to the left (only if that cell was also empty — indicating a true span)
- **Vertical merges**: empty first-column cells take the value from the row above (common in grouped financial tables)

A blank cell after forward-fill genuinely means "empty in the source document."

### Multi-page table continuation

If a table on page N+1 has a header row matching (by column count + ≥ 70% text
similarity) a table on page N, the data rows are appended to the page N table
(single logical `TableBlock`).  Per-row page attribution is preserved in
`row_source_pages` for downstream consumers that need source-page tracking.

### OCR confidence scoring

| Constant                        | Default | Description |
|--------------------------------|---------|-------------|
| `MIN_TEXT_DENSITY`             | `50`    | Pages with fewer characters are routed to OCR |
| `OCR_DEFAULT_DPI`              | `200`   | Rasterization DPI for OCR (range: 150–300) |
| `OCR_COLUMN_ALIGNMENT_TOLERANCE` | `15`  | Pixel tolerance for clustering OCR words into columns |
| `OCR_MIN_TABLE_COLUMNS`        | `3`     | Minimum consistent columns for OCR table reconstruction |
| `OCR_MIN_TABLE_ROWS`           | `3`     | Minimum rows to emit a table from OCR |

OCR uses `pytesseract.image_to_data()` for per-word bounding boxes and confidence
scores.  `extraction_confidence` on OCR blocks is the average of word-level
confidence scores (0–1 scale).

If OCR-based table reconstruction fails (no consistent column alignment), the
text is emitted as `ParagraphBlock`s instead of forcing a bad table structure.

### Decorative image classification

| Constant                       | Default | Description |
|-------------------------------|---------|-------------|
| `DECORATIVE_IMAGE_MAX_SIZE`    | `100`   | Width or height in pixels — smaller images MAY be decorative |
| `DECORATIVE_IMAGE_MARGIN_RATIO`| `0.10`  | Top/bottom 10% of page height = header/footer region |

An image is classified as `is_likely_decorative=True` when **both**:
- Width OR height < 100 pixels (at the page's native resolution)
- Positioned in the top or bottom 10% of the page (typical letterhead/logo/footer)

Larger or content-area images are extracted and optionally saved, but this module
does NOT interpret image content (no chart-reading, no OCR-on-image-content).

### Page number extraction

Searches header/footer regions (top/bottom 8% of page height) for:
- `"Page X of Y"` patterns
- `"X/Y"` patterns
- Bare integers (validated against running sequence across pages)

Returns `None` rather than guessing if no confident match is found.

### Programmatic usage (layout parser)
```python
from app.parsing import parse_document

doc = parse_document("document.pdf", password="optional")

for page in doc.pages:
    print(f"Page {page.page_index} ({page.extraction_method}):")
    for block in page.blocks:
        if block.block_type == "heading":
            print(f"  H{block.level}: {block.text}")
        elif block.block_type == "paragraph":
            print(f"  P: {block.text[:80]}...")
        elif block.block_type == "table":
            print(f"  TABLE: {len(block.rows)} rows, header={block.has_header}")
        elif block.block_type == "image":
            print(f"  IMG: {block.width}x{block.height}, decorative={block.is_likely_decorative}")

print(doc.summary())
```

### Running layout parser tests
```bash
cd backend
pytest tests/test_layout_parser.py -v
```
#   M o n t h l y   I n c o m e   &   E x p e n d i t u r e  
 R e c u r r i n g   i n c o m e   i s   d e t e c t e d   b y   g r o u p i n g   t r a n s a c t i o n s   b y   p a y e e   a n d   c h e c k i n g   f o r   a   m i n i m u m   o f   3   o c c u r r e n c e s .   W e   l o o k   f o r   a   d a y - o f - m o n t h   s p r e a d   o f   a t   m o s t   5   d a y s   a n d   a n   a m o u n t   c o n s i s t e n c y   t o l e r a n c e   ( c o e f f i c i e n t   o f   v a r i a t i o n   < =   0 . 1 5 ) .   P a r t i a l   m o n t h s   ( c h r o n o l o g i c a l l y   f i r s t   a n d   l a s t   m o n t h s )   a r e   f l a g g e d   s i n c e   t h e i r   t o t a l s   m a y   b e   i n c o m p l e t e .  
 