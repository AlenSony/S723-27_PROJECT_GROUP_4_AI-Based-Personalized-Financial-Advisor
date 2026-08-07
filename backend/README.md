# Expense Categorizer — Starter Module

## What's here
- `app/main.py` — FastAPI application entry point (CORS + router mounts)
- `app/ml/normalize.py` — cleans raw transaction text
- `app/ml/rules.py` — fast deterministic merchant->category rules
- `app/ml/recurring.py` — detects recurring peer-to-peer payees by account ID
- `app/ml/payee_temporal_profile.py` — Stage 2 temporal pattern analysis for P2P transactions
- `app/ml/data/generate_sample_data.py` — synthetic bootstrap dataset generator
- `app/ml/train/train_categorizer.py` — trains TF-IDF + LogisticRegression, saves to app/ml/artifacts/
- `app/ml/categorizer.py` — the pipeline: rules -> ML -> LLM-fallback flag
- `app/api/routes/transactions.py` — FastAPI endpoints wrapping the categorizer
- `app/api/routes/statements.py` — Statement Upload API (upload → poll → result)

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

## Known Narration Patterns
* **`WDL TFR`**: This bank-specific transaction-type code explicitly denotes a transfer (functionally identical to `P2P` or `P2A`). It is structurally parsed in `app/ml/rules.py` rather than relying on the LLM to prevent unnecessary fallback calls.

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
