"""
Statement Upload API — MongoDB-backed, user-scoped
===================================================
Provides endpoints for authenticated users to upload a bank statement,
poll for processing progress, retrieve categorized results, and view
their upload history.

  POST /statements/upload          (protected)
  GET  /statements/status/{job_id} (protected)
  GET  /statements/result/{job_id} (protected)
  GET  /statements/history         (protected)
  GET  /statements/summary         (protected, cumulative deduplicated report)

All heavy lifting (parsing + categorization) happens in a BackgroundTask so
the upload response is immediate (HTTP 202).

Persistence
-----------
Statement job documents are stored in a MongoDB ``statements`` collection,
each linked to the authenticated user via a ``user_id`` field.  This
replaces the earlier in-memory dict and works correctly across multiple
Uvicorn workers.

Authorization
-------------
Every endpoint requires a valid JWT (``get_current_user``).  The
status/result endpoints verify that ``user_id`` on the document matches
the requesting user — if not (or the document doesn't exist), a 404 is
returned (never 403, to avoid confirming a job_id exists for another user).
"""

import asyncio
import logging
import os
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

import pandas as pd
from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.ml.categorizer import ExpenseCategorizer
from app.ml.enrichment import enrich_categorized_transactions
from app.ml.parser.payee_extractor import PAYEE_FIELDS, extract_payee_details
from app.ml.financial_events import excluded_from_spending, financial_event
from app.ml.llm_fallback import get_llm_fallback_provider
from app.ml.upi_review import UPI_MARKER, extract_upi_debit_memo, upi_memo_categories
from app.ml.payee_temporal_profile import (
    build_payee_profile,
    build_pattern_summary_string,
    match_deterministic_pattern,
)
from app.ml.transfer_resolution import resolve_unmatched_transactions
from app.ml.parser import parse_statement
from app.ml.parser.amount_normalizer import parse_balance, parse_date
from app.ml.loan_tracking import paise
from app.ml.parser.exceptions import DecryptionError
from app.ml.payee_cache import PayeeLLMCache
from app.ml.rules import RULES
from app.ml.financial_planning import build_financial_summary
from app.ml.income_detection import build_monthly_report
from app.models.user import UserOut
from app.db.transactions_repository import upsert_transactions, get_transactions_by_job_id, get_user_transactions
from app.db.payee_profiles_repository import recompute_payee_profiles
from app.db.monthly_summaries_repository import recompute_monthly_summaries

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/statements", tags=["statements"])

# ── Constants ──────────────────────────────────────────────────────────────────

# Bound concurrent fallback work across all uploads in this process.
_CATEGORIZATION_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="categorization")

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
ALLOWED_EXTENSIONS = {".pdf", ".csv"}

# Required columns for CSV uploads — must match the financial_data.csv schema.
REQUIRED_CSV_COLUMNS = [
    "transaction_date",
    "description",
    "debit_amount",
    "credit_amount",
]
# These columns are optional / may be absent in minimal CSVs, but are used
# when present (payee_id for LLM cache keying, balance for context).
OPTIONAL_CSV_COLUMNS = [
    "value_date",
    "balance",
    "payee_id",
    "source_bank",
    "source_page",
    "extraction_method",
    "extraction_confidence",
]

# Known categories derived from rules + required extras — built once at import.
_KNOWN_CATEGORIES = list({cat for _, cat, _, _ in RULES} | {"Salary/Income", "Transfer", "Uncategorized"})


# ── Sync → Async bridge for BackgroundTasks ────────────────────────────────────

# Stores a reference to the main uvicorn event loop, set by the upload endpoint
# before dispatching background tasks. This is necessary because background tasks
# run in a thread pool where asyncio.get_running_loop() returns nothing, but
# Motor's MongoDB client is bound to the main loop.
_main_event_loop: asyncio.AbstractEventLoop | None = None


def _run_async(coro):
    """Run an async coroutine from within a sync BackgroundTask thread.

    Uses the captured main event loop reference to schedule the coroutine
    via ``run_coroutine_threadsafe``, which is the correct way to run
    Motor (async MongoDB) operations from a background thread.
    """
    loop = _main_event_loop
    if loop is not None and loop.is_running():
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=120)
    else:
        # Last resort fallback — should not normally be reached
        return asyncio.run(coro)


# ── MongoDB helpers ────────────────────────────────────────────────────────────

async def _create_job(user_id: str, filename: str) -> str:
    """Insert a new job document into MongoDB and return its ``_id`` as a string."""
    db = get_database()
    doc = {
        "user_id": user_id,
        "status": "processing",
        "filename": filename,
        "error": None,
        "created_at": datetime.now(tz=timezone.utc),
    }
    result = await db.statements.insert_one(doc)
    return str(result.inserted_id)


async def _update_job(job_id: str, update: dict) -> None:
    """Update a job document in MongoDB."""
    db = get_database()
    await db.statements.update_one(
        {"_id": ObjectId(job_id)},
        {"$set": update},
    )


async def _get_job(job_id: str, user_id: str) -> dict | None:
    """Fetch a job document, scoped to the given user.

    Returns ``None`` if the job doesn't exist **or** belongs to a different
    user (to avoid confirming the job_id exists for another user).
    """
    db = get_database()
    try:
        oid = ObjectId(job_id)
    except Exception:
        return None
    return await db.statements.find_one({"_id": oid, "user_id": user_id})


# ── Pydantic models ───────────────────────────────────────────────────────────


class UploadResponse(BaseModel):
    job_id: str


class StatusResponse(BaseModel):
    status: Literal["processing", "done", "failed"]
    error: Optional[str] = None
    loan_matching: dict[str, int] | None = None


class TransactionOut(BaseModel):
    date: str
    description: str
    amount: float
    category: str
    spend_type: str
    is_expense: bool
    payee_name: str = ""
    payee_address: str = ""
    payee_address_partial: bool = False
    payee_bank: str = ""
    payment_method: str = ""
    payment_reference: str = ""
    merchant_type: str = ""
    merchant_code: str = ""
    merchant_name: str | None = None


class CategoryTotalOut(BaseModel):
    category: str
    total: float
    percentage: float


class MonthlySummary(BaseModel):
    month: str
    is_partial_month: bool
    total_income: float
    total_savings: float
    card_repayments: float = 0.0
    total_essential: float
    total_discretionary: float
    total_recurring_obligation: float
    total_social_transfer: float
    total_unclassified_cash: float
    total_unclassified: float
    net_expense: float
    savings_rate: Optional[float] = None


class MonthlyIncomeExpense(BaseModel):
    month: str
    is_partial_month: bool
    total_income: float
    salary_income: float
    other_income: float
    total_expenditure: float
    card_repayments: float = 0.0
    expenditure_by_category: dict[str, float]
    net: float


class MonthlyReportResponse(BaseModel):
    monthly: list[MonthlyIncomeExpense]
    recurring_income_sources: dict[str, dict]


class CumulativeReportResponse(MonthlyReportResponse):
    transactions_needing_review: int


class FinancialSummaryResponse(BaseModel):
    monthly: list[MonthlySummary]
    transfer_payee_labels: dict[str, str]


class ResultResponse(BaseModel):
    transactions: list[TransactionOut]
    category_totals: list[CategoryTotalOut]
    total_spend: float
    total_income: float
    financial_summary: Optional[FinancialSummaryResponse] = None
    monthly_report: Optional[MonthlyReportResponse] = None


class HistoryItem(BaseModel):
    """Lightweight summary of a past statement upload."""
    job_id: str
    filename: str
    status: Literal["processing", "done", "failed"]
    created_at: datetime
    total_transactions: Optional[int] = None


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
    total: int
    skip: int
    limit: int


# ── Background processing ─────────────────────────────────────────────────────


def _process_statement(
    user_id: str,
    job_id: str,
    tmp_path: str,
    file_extension: str,
    password: Optional[str],
    account_id: str = "",
) -> None:
    """Parse and categorize a statement file.

    Runs inside FastAPI's BackgroundTasks thread pool. Guarantees:
    - Temp file is always deleted (try/finally).
    - Any exception sets the job to "failed" with a safe user-facing message.
    - Real exception details are logged server-side with the job_id for debugging.
    - Password is never written to any log.
    """
    try:
        # ── Step A: Parse the uploaded file into a DataFrame ──────────────────
        df = _parse_file(job_id, tmp_path, file_extension, password)
        if df is None:
            # _parse_file already set the job status to "failed"
            return

        # ── Step B: Categorize every row ──────────────────────────────────────
        df = _categorize(df, job_id)
        if df is None:
            return

        # ── Step C: Build Base Transactions & Enrich ──────────────────────────
        transactions: list[dict] = []
        for _, row in df.iterrows():
            is_expense = bool(row["is_expense"])
            amount = float(row["debit_amount"]) if is_expense else float(row["credit_amount"])
            transactions.append(
                {
                    "date": str(row["transaction_date"]),
                    "description": str(row["description"]),
                    "raw_narration": row["raw_narration"],
                    "bank_transaction_id": row["bank_transaction_id"],
                    "bank_reference": row["bank_reference"],
                    "transfer_reference": row["transfer_reference"],
                    "loan_reference": row["loan_reference"],
                    "reversal_of": row["reversal_of"],
                    "amount": amount,
                    "category": str(row["category"]),
                    "is_expense": is_expense,
                    "expense_pattern": str(row.get("expense_pattern", "one_off")),
                    "payee_id": str(row.get("payee_id", "") or ""),
                    "_identity_payee": row.get("_identity_payee", row.get("payee_id", "")),
                    **{field: row[field] for field in PAYEE_FIELDS if field in row},
                    "source": str(row.get("source", "error")),
                    "confidence": float(row.get("confidence", 0.0)),
                    "normalized_text": str(row.get("normalized_text", "")),
                }
            )

        transactions = enrich_categorized_transactions(
            transactions, user_id=user_id, account_id=account_id,
        )

        # ── Step D: Upsert Transactions to MongoDB ────────────────────────────
        upsert_res = _run_async(upsert_transactions(user_id, job_id, transactions))

        from app.services.loan_match_service import match_statement
        matching = _run_async(match_statement(user_id, account_id, job_id))

        # ── Step E: Trigger Recomputations ────────────────────────────────────
        has_transfers = any(t.get("category") == "Transfer" for t in transactions)
        if has_transfers:
            _run_async(recompute_payee_profiles(user_id))

        affected_months = {t["date"][:7] for t in transactions if len(t.get("date", "")) >= 7}
        if affected_months:
            _run_async(recompute_monthly_summaries(user_id, affected_months))
            try:
                from app.api.routes.risk_profile import recompute_profile_from_statements
                _run_async(recompute_profile_from_statements(user_id))
            except Exception as e:
                logger.warning("Failed to trigger risk profile recomputation: %s", e)

        # ── Step F: Store Lightweight Metadata ───────────────────────────────
        dates = pd.to_datetime(df["transaction_date"], errors="coerce")
        min_date = dates.min().strftime("%Y-%m-%d") if not dates.empty and pd.notna(dates.min()) else None
        max_date = dates.max().strftime("%Y-%m-%d") if not dates.empty and pd.notna(dates.max()) else None

        _run_async(_update_job(job_id, {
            "status": "done",
            "date_range": {"start": min_date, "end": max_date} if min_date else None,
            "statement_period_end": max_date,
            "loan_matching": matching,
            "account_id": account_id,
            **_balance_evidence(df),
            "transaction_count": len(transactions),
            "new_transaction_count": upsert_res["new_count"],
            "duplicate_count": upsert_res["duplicate_count"]
        }))

        logger.info("job_id=%s completed successfully (%d transactions)", job_id, len(transactions))

    except Exception as exc:
        # Catch-all: log real details server-side, never expose to client.
        logger.exception("job_id=%s unhandled exception during processing: %s", job_id, exc)
        _fail_job(job_id, "An unexpected error occurred while processing your statement. Please try again.")
    finally:
        # Always clean up the temp file, whether processing succeeded or failed.
        try:
            os.unlink(tmp_path)
            logger.debug("job_id=%s deleted temp file %s", job_id, tmp_path)
        except OSError:
            pass  # File may already be gone; safe to ignore.


def _balance_evidence(df: pd.DataFrame) -> dict:
    """Retain dated bank observations separately from calculated cash flows."""
    evidence = {
        "opening_balance": df.attrs.get("opening_balance"),
        "closing_balance": df.attrs.get("closing_balance"),
        "incomplete": bool(df.attrs.get("incomplete")),
    }
    dates = df["transaction_date"]
    if not dates.map(parse_date).all():
        return {"incomplete": True, "opening_balance": None, "closing_balance": None}
    if dates.is_monotonic_decreasing and not dates.is_monotonic_increasing:
        df = df.iloc[::-1]
    if df.empty or not df["transaction_date"].is_monotonic_increasing:
        return evidence
    for key, index in (("opening_balance", 0), ("closing_balance", -1)):
        if key in df:
            evidence[key] = parse_balance(df[key].iloc[index])
    if "balance" in df:
        # A post-transaction balance is a daily close only at the last posting.
        # Reject ambiguous ordering within a day instead of treating a blank as 0.
        daily = {}
        for when, group in df.groupby("transaction_date", sort=False):
            previous = None
            for row in group.itertuples():
                balance = parse_balance(row.balance)
                if balance is None or (previous is not None and
                        paise(balance) != previous + paise(row.credit_amount) - paise(row.debit_amount)):
                    break
                previous = paise(balance)
            else:
                daily[when] = previous / 100
        evidence["daily_closing_balances"] = daily
        if evidence["closing_balance"] is None:
            evidence["closing_balance"] = daily.get(df["transaction_date"].iloc[-1])
    return evidence


def _parse_file(
    job_id: str,
    tmp_path: str,
    file_extension: str,
    password: Optional[str],
) -> Optional[pd.DataFrame]:
    """Return a DataFrame from the file, or None (and set job to failed) on error."""
    if file_extension == ".pdf":
        try:
            df = parse_statement(tmp_path, password=password or None)
            references = df.attrs.pop("bank_references", None)
            if references:
                for key in ("bank_transaction_id", "reference"):
                    df[key] = [item[key] for item in references]
        except DecryptionError:
            logger.warning("job_id=%s DecryptionError (bad password or corrupt PDF)", job_id)
            _fail_job(
                job_id,
                "We couldn't read this statement. Please check the file and password and try again.",
            )
            return None
        except FileNotFoundError:
            logger.error("job_id=%s temp file not found: %s", job_id, tmp_path)
            _fail_job(job_id, "We couldn't read this statement. Please try again.")
            return None
        except Exception as exc:
            logger.warning("job_id=%s PDF parsing failed: %s", job_id, exc)
            _fail_job(
                job_id,
                "We couldn't read this statement. Please check the file and password and try again.",
            )
            return None

        if df.empty:
            _fail_job(job_id, "No transactions were found in this statement.")
            return None

    else:  # .csv
        try:
            # Numeric parsing would drop leading zeroes on bank identifiers.
            df = pd.read_csv(tmp_path, dtype=str, keep_default_na=False)
        except Exception as exc:
            logger.warning("job_id=%s CSV read failed: %s", job_id, exc)
            _fail_job(job_id, "We couldn't parse this CSV file. Please check the file format and try again.")
            return None

        # Validate required columns
        missing = [col for col in REQUIRED_CSV_COLUMNS if col not in df.columns]
        if missing:
            logger.warning("job_id=%s CSV missing required columns: %s", job_id, missing)
            _fail_job(
                job_id,
                f"The CSV is missing required columns: {', '.join(missing)}. "
                "Expected columns: transaction_date, description, debit_amount, credit_amount.",
            )
            return None

    # Coerce numeric columns; fill missing optionals with sensible defaults.
    df["debit_amount"] = pd.to_numeric(df["debit_amount"], errors="coerce").fillna(0.0)
    df["credit_amount"] = pd.to_numeric(df["credit_amount"], errors="coerce").fillna(0.0)
    df["description"] = df["description"].fillna("").astype(str)
    df["transaction_date"] = df["transaction_date"].fillna("").astype(str)
    if file_extension == ".csv":
        df["transaction_date"] = df["transaction_date"].map(lambda value: parse_date(value) or value)

    # Capture bank evidence before categorisation can remove reference numbers.
    for field, aliases in {
        "raw_narration": ("raw_narration", "narration", "description"),
        "bank_transaction_id": ("bank_transaction_id", "txn_id", "transaction_id", "utr"),
        "bank_reference": ("bank_reference", "reference", "ref_no"),
        "transfer_reference": ("transfer_reference", "utr"),
        "loan_reference": ("loan_reference", "loan_account_number"),
        "reversal_of": ("reversal_of", "original_transaction_id", "refund_of"),
    }.items():
        values = pd.Series("", index=df.index, dtype="str")
        for key in aliases:
            if key in df:
                values = values.where(values != "", df[key].fillna("").astype(str).str.strip())
        df[field] = values

    if "payee_id" not in df.columns:
        df["payee_id"] = ""
    df["payee_id"] = df["payee_id"].fillna("").astype(str)
    df["_identity_payee"] = df.attrs.pop("identity_payees", df["payee_id"])
    if file_extension != ".pdf":
        # CSV imports often provide only a narration. Keep an explicit bank
        # name or ID where the narration lacks a structured address.
        names = df["payee_name"].fillna("").astype(str) if "payee_name" in df else [""] * len(df)
        details = []
        for text, debit, stored, name in zip(df["description"], df["debit_amount"], df["payee_id"], names):
            item = extract_payee_details(text, debit=debit > 0)
            if not item["payee_address"] and "@" not in text:
                item["payee_id"] = stored
            if name.strip():
                item["payee_name"] = name.strip()
            details.append(item)
        for field in ("payee_id", *PAYEE_FIELDS):
            df[field] = [entry[field] for entry in details]

    return df


def _categorize(df: pd.DataFrame, job_id: str) -> Optional[pd.DataFrame]:
    """Run the rules → ML → LLM-cache → Groq fallback pipeline on the DataFrame.

    Mirrors the logic in scripts/run_categorization.py::categorize_dataframe()
    but adapted for in-process use (no argparse, no sys.exit).
    """
    try:
        categorizer = ExpenseCategorizer()
    except Exception as exc:
        logger.error("job_id=%s failed to load ExpenseCategorizer: %s", job_id, exc)
        _fail_job(job_id, "Internal error loading the categorization model. Please try again.")
        return None

    # Try to build the LLM provider once; if it fails (missing API key etc.)
    # we degrade gracefully to "Uncategorized" for LLM-needed rows.
    try:
        llm_provider = get_llm_fallback_provider()
    except Exception as exc:
        logger.warning("job_id=%s LLM provider unavailable (%s); LLM rows will be Uncategorized", job_id, exc)
        llm_provider = None

    started = time.perf_counter()
    description_results = {}

    # Build a transaction lookup for temporal profile building.
    transactions_by_payee = defaultdict(list)
    for _, r in df.iterrows():
        key = (str(r.get("payee_id", "") or "").strip(), float(r["debit_amount"]) > 0)
        transactions_by_payee[key].append({
            "payee_id": str(r.get("payee_id", "") or ""),
            "transaction_date": str(r.get("transaction_date", "")),
            "debit_amount": float(r.get("debit_amount", 0)),
            "credit_amount": float(r.get("credit_amount", 0)),
        })

    row_states = []

    # Pass 1: Run deterministic Rules + ML
    for idx, (_, row) in enumerate(df.iterrows()):
        desc = str(row["description"])
        debit = float(row["debit_amount"])
        credit = float(row["credit_amount"])
        payee_id = str(row.get("payee_id", "") or "")
        is_expense = debit > 0

        state = {
            "index": idx,
            "description": desc,
            "payee_id": payee_id,
            "amount": debit if is_expense else credit,
            "is_expense": is_expense,
            "category": "Uncategorized",
            "source": "error",
            "confidence": 0.0,
            "expense_pattern": "one_off",
            "normalized_text": "",
        }

        try:
            if desc not in description_results:
                description_results[desc] = categorizer.categorize(desc)
            result = description_results[desc]
            state["source"] = result.get("source", "error")
            state["confidence"] = result.get("confidence", 0.0)
            state["normalized_text"] = result.get("normalized_text", "")

            event = financial_event(desc, is_expense)
            if event:
                state.update(category=event, source="rule", confidence=1.0)
            elif state["source"] in ("rule", "ml"):
                state["category"] = result.get("category", "Uncategorized") or "Uncategorized"
            elif state["source"] == "needs_llm_fallback":
                state["category"] = None

        except Exception as row_exc:
            logger.warning(
                "job_id=%s categorization error for row %s ('%s'): %s",
                job_id, idx, desc[:40], row_exc,
            )
            state["category"] = "Uncategorized"
            state["source"] = "error"

        if state["category"] in (None, "Transfer", "Uncategorized") and UPI_MARKER.search(desc):
            # Keep ambiguous credits and opaque debits in review. A structured
            # debit memo with purpose wording may go directly to the fallback.
            state["category"] = "Transfer"
            state["source"] = "transfer_code_default"
            state["confidence"] = 0.5
            memo = extract_upi_debit_memo(desc) if is_expense else None
            if memo:
                state["upi_memo"] = memo

        row_states.append(state)

    # Pass 2: Transfer Resolution
    unmatched_rows = [s for s in row_states if s["source"] == "needs_llm_fallback"]
    for direction in (True, False):
        directional = [s for s in unmatched_rows if s["is_expense"] == direction]
        for resolved in resolve_unmatched_transactions(directional):
            idx = resolved["index"]
            row_states[idx]["category"] = resolved["category"]
            row_states[idx]["source"] = resolved["source"]
            row_states[idx]["confidence"] = resolved["confidence"]
            if resolved["source"] == "recurring_pattern":
                # Frequency alone is not evidence of the payment purpose.
                row_states[idx]["category"] = "Transfer"
                row_states[idx]["expense_pattern"] = "recurring"

    # Build each required profile once using only that payee's transactions.
    profiles = {}
    groups = defaultdict(list)
    for state in row_states:
        if memo := state.get("upi_memo"):
            key = PayeeLLMCache.key_for(None, f"upi-debit:{memo.casefold()}")
        elif state["source"] == "needs_llm_fallback":
            payee = state["payee_id"].strip()
            profile_key = (payee, state["is_expense"])
            if payee and profile_key not in profiles:
                profiles[profile_key] = build_payee_profile(transactions_by_payee[profile_key], payee)
            key = (state["is_expense"], PayeeLLMCache.key_for(payee, state["normalized_text"]))
        else:
            continue
        groups[key].append(state)

    # Repeated cache keys stay sequential, independent keys can run concurrently.
    def classify_group(states):
        llm_cache = PayeeLLMCache()
        for state in states:
            if memo := state.get("upi_memo"):
                if llm_provider is None:
                    continue
                cache_key = f"upi-debit:{memo.casefold()}"
                try:
                    result = llm_cache.get(None, cache_key)
                    if result is None:
                        result = llm_provider.categorize(
                            description="Outgoing UPI payment",
                            memo=memo,
                            few_shot_examples=[],
                            known_categories=_KNOWN_CATEGORIES,
                            upi_debit=True,
                        )
                        llm_cache.set(None, cache_key, result)
                    if (result.get("category") in upi_memo_categories(memo)
                            and result.get("confidence", 0.0) >= 0.8):
                        state["category"] = result["category"]
                        state["confidence"] = result["confidence"]
                        state["source"] = "llm_fallback"
                        state["expense_pattern"] = "insufficient_data"
                except Exception:
                    logger.warning("job_id=%s UPI memo classification failed; kept for review", job_id)
                continue

            if state["source"] != "needs_llm_fallback":
                continue

            desc = state["description"]
            payee_id = state["payee_id"]
            normalized = state["normalized_text"]
            idx = state["index"]

            # --- Stage 2: temporal pattern matching ---
            pattern_summary = None
            stage2_resolved = False

            profile = profiles.get((payee_id.strip(), state["is_expense"]))
            if profile is not None:
                det_match = match_deterministic_pattern(profile)
                if det_match is not None:
                    state["category"] = "Transfer"
                    state["confidence"] = det_match["confidence"]
                    state["source"] = "temporal_pattern"
                    state["expense_pattern"] = "monthly_recurring" if profile.interval_pattern == "monthly" else "daily_routine" if profile.interval_pattern == "daily" else "one_off"
                    stage2_resolved = True
                    logger.info(
                        "job_id=%s row %s resolved by Stage 2 pattern: %s (%.2f)",
                        job_id, idx, state["category"], state["confidence"],
                    )
                else:
                    pattern_summary = build_pattern_summary_string(profile)

            if not stage2_resolved:
                cached = llm_cache.get(payee_id, normalized)
                if cached:
                    state["category"] = cached.get("category", "Uncategorized") or "Uncategorized"
                    state["expense_pattern"] = cached.get("expense_pattern", "one_off")
                    state["source"] = "llm_cache"
                elif llm_provider is not None:
                    try:
                        llm_res = llm_provider.categorize(
                            description=desc,
                            memo=None,
                            few_shot_examples=[],
                            known_categories=_KNOWN_CATEGORIES,
                            pattern_summary=pattern_summary,
                        )
                        state["category"] = llm_res.get("category", "Uncategorized") or "Uncategorized"
                        state["expense_pattern"] = llm_res.get("expense_pattern", "one_off")
                        state["source"] = "llm_fallback"
                        llm_cache.set(payee_id, normalized, llm_res)
                    except Exception as llm_exc:
                        logger.warning(
                            "job_id=%s LLM call failed for row %s ('%s'): %s",
                            job_id, idx, desc[:40], llm_exc,
                        )
                        state["category"] = "Uncategorized"
                else:
                    state["category"] = "Uncategorized"

    # Await every worker before saving the completed statement.
    list(_CATEGORIZATION_EXECUTOR.map(classify_group, groups.values()))
    logger.info("job_id=%s categorized %d rows in %.2fs (%d fallback groups)",
                job_id, len(row_states), time.perf_counter() - started, len(groups))

    result_df = df.copy()
    result_df["category"] = [s["category"] for s in row_states]
    result_df["is_expense"] = [s["is_expense"] for s in row_states]
    result_df["expense_pattern"] = [s["expense_pattern"] for s in row_states]
    result_df["source"] = [s.get("source", "error") for s in row_states]
    result_df["confidence"] = [s.get("confidence", 0.0) for s in row_states]
    result_df["normalized_text"] = [s.get("normalized_text", "") for s in row_states]
    return result_df


def _build_result(transactions: list[dict]) -> dict:
    """Build the exact JSON payload the Flutter frontend expects from raw dicts."""
    total_spend = 0.0
    total_income = 0.0
    spend_by_cat = {}
    spend_by_pattern = {}

    from app.ml.rules import NON_INCOME_CREDIT_TYPES, get_spend_type

    for txn in transactions:
        cat = txn.get("category", "Uncategorized")
        if "spend_type" not in txn:
            txn["spend_type"] = get_spend_type(cat)
            
        if excluded_from_spending(txn):
            continue
        amt = float(txn.get("amount", 0.0))
        if txn.get("is_expense", True):
            total_spend += amt
            spend_by_cat[cat] = spend_by_cat.get(cat, 0.0) + amt
            
            pat = txn.get("expense_pattern", "one_off")
            spend_by_pattern[pat] = spend_by_pattern.get(pat, 0.0) + amt
        elif not txn.get('needs_review') and cat not in NON_INCOME_CREDIT_TYPES:
            total_income += amt

    # Category totals — sum debit_amount (spend) by category, sorted descending
    category_totals: list[dict] = []
    if total_spend > 0:
        for cat, total in sorted(spend_by_cat.items(), key=lambda x: x[1], reverse=True):
            category_totals.append({
                "category": cat,
                "total": total,
                "percentage": round((total / total_spend * 100), 2),
            })
            
    pattern_totals: list[dict] = []
    if total_spend > 0:
        for pat, total in sorted(spend_by_pattern.items(), key=lambda x: x[1], reverse=True):
            pattern_totals.append({
                "pattern": pat,
                "total": total,
                "percentage": round((total / total_spend * 100), 2),
            })

    # Financial planning summary
    try:
        financial_summary = build_financial_summary(transactions)
    except Exception as exc:
        logger.warning("Financial summary computation failed: %s", exc)
        financial_summary = None

    try:
        monthly_report = build_monthly_report(transactions)
    except Exception as exc:
        logger.warning("Monthly report computation failed: %s", exc)
        monthly_report = None

    return {
        "total_spend": total_spend,
        "total_income": total_income,
        "category_totals": category_totals,
        "pattern_totals": pattern_totals,
        "transactions": transactions,
        "financial_summary": financial_summary,
        "monthly_report": monthly_report,
    }


def _fail_job(job_id: str, message: str) -> None:
    """Set a job to 'failed' with a sanitised user-facing message.

    Uses _run_async first (event-loop bridge).  If that itself fails
    (e.g. timeout, loop closed), falls back to a direct asyncio.run()
    so the job never stays permanently stuck in 'processing'.
    """
    try:
        _run_async(_update_job(job_id, {"status": "failed", "error": message}))
    except Exception as exc:
        logger.error("job_id=%s failed to update job status in MongoDB: %s", job_id, exc)
        # Last-resort direct fallback so the job doesn't stay stuck in "processing"
        try:
            asyncio.run(_update_job(job_id, {"status": "failed", "error": message}))
        except Exception as exc2:
            logger.critical(
                "job_id=%s CRITICAL: could not update job status even with direct fallback: %s",
                job_id, exc2,
            )


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.get(
    "/summary", response_model=CumulativeReportResponse,
    summary="Cumulative monthly report from the user's deduplicated transactions",
)
async def get_cumulative_summary(
    current_user: UserOut = Depends(get_current_user),
) -> CumulativeReportResponse:
    """Count each stored transaction once, regardless of its statement links.

    Uses the same income/expenditure contract as per-statement reports, with
    recurring income and partial-month flags calculated across the full history.
    Upload history pagination does not restrict this report.
    """
    transactions = await get_user_transactions(current_user.id)
    return CumulativeReportResponse(
        **build_monthly_report(transactions),
        transactions_needing_review=sum(bool(t.get("needs_review")) for t in transactions),
    )


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=202,
    summary="Upload a bank statement for async processing",
)
async def upload_statement(
    background_tasks: BackgroundTasks,
    current_user: UserOut = Depends(get_current_user),
    file: UploadFile = File(..., description="Bank statement (.pdf or .csv)"),
    password: Optional[str] = Form(
        default=None,
        description="PDF decryption password (PAN / DOB), if the file is password-protected. Never logged.",
    ),
    account_id: str = Form(default="", max_length=128, description="Stable account alias; reuse for overlapping statements from the same account."),
):
    """Upload a bank statement (.pdf or .csv) for background parsing and categorization.

    **Requires authentication.** Returns a job_id immediately (HTTP 202).
    Poll ``GET /statements/status/{job_id}`` to check progress, then call
    ``GET /statements/result/{job_id}`` when done.
    """
    # Capture the main event loop so background threads can schedule async MongoDB ops
    global _main_event_loop
    _main_event_loop = asyncio.get_running_loop()

    # ── 1. Validate file extension ────────────────────────────────────────────
    filename = file.filename or ""
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Only .pdf and .csv files are accepted.",
        )

    # ── 2. Validate file size (read into memory to check, then write to disk) ─
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(contents) / 1_048_576:.1f} MB). Maximum allowed size is 15 MB.",
        )

    # ── 3. Write to a secure temp file (never a statically-served path) ───────
    # delete=False: we pass the path to the background thread; cleanup is done
    # there via try/finally, even on failure.
    suffix = ext  # preserves .pdf / .csv so parsers can rely on extension
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(contents)
        tmp.flush()
        tmp_path = tmp.name
    finally:
        tmp.close()

    # ── 4. Create the job in MongoDB ──────────────────────────────────────────
    job_id = await _create_job(user_id=current_user.id, filename=filename)

    # ── 5. Enqueue background processing ─────────────────────────────────────
    # Password is passed as a value (not logged); if absent, None is forwarded.
    background_tasks.add_task(
        _process_statement,
        user_id=current_user.id,
        job_id=job_id,
        tmp_path=tmp_path,
        file_extension=ext,
        password=password,  # Never logged inside _process_statement
        account_id=account_id.strip(),
    )

    logger.info("job_id=%s created for user=%s file='%s' size=%d bytes", job_id, current_user.id, filename, len(contents))
    return UploadResponse(job_id=job_id)


@router.get(
    "/status/{job_id}",
    response_model=StatusResponse,
    summary="Poll the processing status of an uploaded statement",
)
async def get_status(
    job_id: str,
    current_user: UserOut = Depends(get_current_user),
):
    """Returns the current status of a statement processing job.

    - ``processing`` — still running.
    - ``done`` — completed; call ``GET /statements/result/{job_id}`` to fetch results.
    - ``failed`` — processing failed; ``error`` contains a user-safe explanation.

    Returns 404 if the job doesn't exist or belongs to another user.
    """
    job = await _get_job(job_id, user_id=current_user.id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    return StatusResponse(status=job["status"], error=job["error"], loan_matching=job.get("loan_matching"))


@router.get(
    "/result/{job_id}",
    response_model=ResultResponse,
    summary="Retrieve the categorized results for a completed job",
)
async def get_result(
    job_id: str,
    current_user: UserOut = Depends(get_current_user),
):
    """Returns categorized transaction results once processing is complete.

    - Returns ``200`` with results when ``status == "done"``.
    - Returns ``409 Conflict`` if the job is still processing.
    - Returns ``404`` if the job_id is unknown, expired, or belongs to another user.
    """
    job = await _get_job(job_id, user_id=current_user.id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    status = job["status"]

    if status == "processing":
        raise HTTPException(
            status_code=409,
            detail="Results are not ready yet. The statement is still being processed.",
        )

    if status == "failed":
        raise HTTPException(
            status_code=409,
            detail=f"Processing failed: {job['error']}",
        )

    transactions = await get_transactions_by_job_id(current_user.id, job_id)
    result_payload = _build_result(transactions)
    return ResultResponse(**result_payload)


@router.get(
    "/history",
    response_model=HistoryResponse,
    summary="List the current user's past statement uploads",
)
async def get_history(
    current_user: UserOut = Depends(get_current_user),
    skip: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return"),
):
    """Return a paginated list of the current user's statement uploads.

    Each item includes the job_id, filename, status, created_at, and
    total_transactions (if processing is complete).  The full transaction
    list is not included — use ``GET /statements/result/{job_id}`` for that.
    """
    db = get_database()

    # Total count for the user
    total = await db.statements.count_documents({"user_id": current_user.id})

    # Fetch page, newest first
    cursor = (
        db.statements.find(
            {"user_id": current_user.id},
            {
                "user_id": 0,            # Don't return internal field
                "result.transactions": 0, # Don't return full transaction list in history
            },
        )
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )

    items: list[HistoryItem] = []
    async for doc in cursor:
        # Calculate total_transactions from result if available
        total_txns = None
        if doc.get("result") and doc["result"].get("total_spend") is not None:
            # Result exists and has been populated — count from category_totals
            # or use transactions count if available
            result = doc.get("result", {})
            txn_list = result.get("transactions")
            if isinstance(txn_list, list):
                total_txns = len(txn_list)

        items.append(
            HistoryItem(
                job_id=str(doc["_id"]),
                filename=doc.get("filename", ""),
                status=doc["status"],
                created_at=doc["created_at"],
                total_transactions=total_txns,
            )
        )

    return HistoryResponse(items=items, total=total, skip=skip, limit=limit)
