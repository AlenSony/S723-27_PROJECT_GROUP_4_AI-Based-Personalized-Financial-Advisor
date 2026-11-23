"""
Expense Categorization Script

Categorizes transactions from parsed bank statements using the rule-based
and ML classification layers. This script specifically avoids using an LLM
fallback path, allowing inspection of where the deterministic layers fall short.

Usage:
    python scripts/run_categorization.py --input data/financial_data.csv --output data/output.csv
"""

import argparse
import logging
import os
import sys
from typing import Any

import pandas as pd

# Add the backend directory to sys.path so we can import from app
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.ml.categorizer import ExpenseCategorizer
from app.utils.currency import format_inr
from app.ml.llm_fallback import get_llm_fallback_provider, get_known_categories
from app.ml.payee_cache import PayeeLLMCache
from app.ml.payee_temporal_profile import (
    build_payee_profile,
    build_pattern_summary_string,
    match_deterministic_pattern,
)
from app.ml.transfer_resolution import resolve_unmatched_transactions
from app.ml.rules import RULES

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "transaction_date",
    "value_date",
    "description",
    "debit_amount",
    "credit_amount",
    "balance",
    "payee_id",
    "source_bank",
    "source_page",
    "extraction_method",
    "extraction_confidence",
]


def load_and_validate(input_path: str) -> pd.DataFrame:
    """Load the CSV and validate that all required columns are present."""
    if not os.path.exists(input_path):
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    try:
        df = pd.read_csv(input_path)
    except Exception as e:
        logger.error(f"Failed to read CSV at {input_path}: {e}")
        sys.exit(1)

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        logger.error(f"Input CSV is missing required columns: {missing_cols}")
        logger.error(f"Expected columns: {REQUIRED_COLUMNS}")
        sys.exit(1)

    # Convert amounts to float just in case
    df["debit_amount"] = pd.to_numeric(df["debit_amount"], errors="coerce").fillna(0.0)
    df["credit_amount"] = pd.to_numeric(df["credit_amount"], errors="coerce").fillna(0.0)

    # Fill NaN values in text columns
    df["description"] = df["description"].fillna("").astype(str)

    return df


def categorize_dataframe(df: pd.DataFrame, use_llm: bool = False) -> pd.DataFrame:
    """Run the categorization pipeline on every row in the DataFrame."""
    categorizer = ExpenseCategorizer()
    llm_cache = PayeeLLMCache()

    all_transactions_for_profiles: list[dict] = []
    for _, r in df.iterrows():
        all_transactions_for_profiles.append({
            "payee_id": str(r.get("payee_id", "")) if pd.notna(r.get("payee_id")) else "",
            "transaction_date": str(r.get("transaction_date", "")),
            "debit_amount": float(r.get("debit_amount", 0)),
            "credit_amount": float(r.get("credit_amount", 0)),
        })

    known_categories = get_known_categories()

    # Pass 1: Run deterministic Rules + ML
    # We store the state of each row as a dict so we can batch-process unresolved ones
    row_states = []
    
    for index, row in df.iterrows():
        desc = str(row["description"])
        debit = float(row["debit_amount"])
        credit = float(row["credit_amount"])
        is_expense = debit > 0
        payee_id = str(row.get("payee_id", "")) if pd.notna(row.get("payee_id")) else ""
        
        state = {
            "index": index,
            "description": desc,
            "payee_id": payee_id,
            "amount": debit if is_expense else credit,
            "is_expense": is_expense,
            "category": "Uncategorized",
            "source": "error",
            "confidence": 0.0,
            "ml_best_guess": "",
            "normalized_text": "",
        }

        try:
            result = categorizer.categorize(desc)
            state["source"] = result.get("source", "error")
            state["confidence"] = result.get("confidence", 0.0)
            state["ml_best_guess"] = result.get("ml_best_guess", "")
            state["normalized_text"] = result.get("normalized_text", "")

            if state["source"] in ("rule", "ml"):
                state["category"] = result.get("category", "Uncategorized")
            elif state["source"] == "needs_llm_fallback":
                state["category"] = None

        except Exception as e:
            logger.warning(f"Error categorizing row {index} ('{desc[:30]}...'): {e}")
            state["category"] = "Uncategorized"
            state["source"] = "error"

        row_states.append(state)

    # Pass 2: Transfer Resolution (batch process unresolved rows)
    unmatched_rows = [s for s in row_states if s["source"] == "needs_llm_fallback"]
    if unmatched_rows:
        unmatched_rows = resolve_unmatched_transactions(unmatched_rows)
        # Update row_states with the resolved values
        for resolved in unmatched_rows:
            idx = resolved["index"]
            row_states[idx]["category"] = resolved["category"]
            row_states[idx]["source"] = resolved["source"]
            row_states[idx]["confidence"] = resolved["confidence"]

    # Pass 3: LLM Fallback (for rows still needing LLM)
    for state in row_states:
        if state["source"] != "needs_llm_fallback":
            continue
            
        if not use_llm:
            state["category"] = "Uncategorized"
            continue

        desc = state["description"]
        payee_id = state["payee_id"]
        normalized = state["normalized_text"]
        index = state["index"]

        # --- Stage 2: temporal pattern matching ---
        pattern_summary = None
        stage2_resolved = False

        profile = build_payee_profile(all_transactions_for_profiles, payee_id)
        if profile is not None:
            det_match = match_deterministic_pattern(profile)
            if det_match is not None:
                state["category"] = det_match["category"]
                state["confidence"] = det_match["confidence"]
                state["source"] = "temporal_pattern"
                stage2_resolved = True
                logger.info(
                    "Row %s ('%s') resolved by Stage 2 pattern: %s (%.2f)",
                    index, desc[:40], state["category"], state["confidence"],
                )
            else:
                pattern_summary = build_pattern_summary_string(profile)

        if not stage2_resolved:
            cached_res = llm_cache.get(payee_id, normalized)
            if cached_res:
                state["category"] = cached_res["category"]
                state["source"] = "llm_cache"
                state["confidence"] = cached_res["confidence"]
            else:
                try:
                    provider = get_llm_fallback_provider()
                    llm_res = provider.categorize(
                        description=desc,
                        memo=None,
                        few_shot_examples=[],
                        known_categories=known_categories,
                        pattern_summary=pattern_summary,
                    )
                    state["category"] = llm_res["category"]
                    state["source"] = "llm_fallback"
                    state["confidence"] = llm_res["confidence"]
                    llm_cache.set(payee_id, normalized, llm_res)
                except Exception as e:
                    logger.warning(f"LLM Provider error for row {index}: {e}")
                    state["category"] = "Uncategorized"

    # Compile results back to DataFrame
    result_df = df.copy()
    result_df["category"] = [s["category"] for s in row_states]
    result_df["categorization_source"] = [s["source"] for s in row_states]
    result_df["categorization_confidence"] = [s["confidence"] for s in row_states]
    result_df["ml_best_guess"] = [s["ml_best_guess"] for s in row_states]
    result_df["is_expense"] = [s["is_expense"] for s in row_states]

    return result_df


def print_summary(df: pd.DataFrame):
    """Print the final categorization summary."""
    total_txns = len(df)
    
    print("\n" + "=" * 60)
    print("  CATEGORIZATION SUMMARY")
    print("=" * 60)
    print(f"Total Transactions Processed: {total_txns}\n")

    if total_txns == 0:
        print("No transactions to summarize.")
        return

    # Count by source
    source_counts = df["categorization_source"].value_counts()
    print("Categorization Sources:")
    for src, count in source_counts.items():
        pct = (count / total_txns) * 100
        print(f"  - {src:20}: {count:4d} ({pct:5.1f}%)")
    print()
    
    # Detailed summary as requested
    rule_hits = source_counts.get("rule", 0)
    ml_hits = source_counts.get("ml", 0)
    pattern_hits = source_counts.get("temporal_pattern", 0)
    recurring_hits = source_counts.get("recurring_pattern", 0)
    transfer_default_hits = source_counts.get("transfer_code_default", 0)
    llm_misses = source_counts.get("llm_fallback", 0) # Missed cache, hit Groq
    cache_hits = source_counts.get("llm_cache", 0) # Hit cache, avoided Groq

    if recurring_hits > 0 or transfer_default_hits > 0 or pattern_hits > 0:
        print(f"--- Transfer & Pattern Resolution ---")
        if recurring_hits > 0:
            print(f"Rows resolved by recurring peer pattern: {recurring_hits} ({(recurring_hits/total_txns)*100:.1f}%)")
        if transfer_default_hits > 0:
            print(f"Rows resolved by generic transfer code:  {transfer_default_hits} ({(transfer_default_hits/total_txns)*100:.1f}%)")
        if pattern_hits > 0:
            print(f"Rows resolved by temporal pattern:       {pattern_hits} ({(pattern_hits/total_txns)*100:.1f}%)")
        print()
    
    needs_llm_total = llm_misses + cache_hits
    if needs_llm_total > 0:
        reduction_pct = (cache_hits / needs_llm_total) * 100
        print(f"--- LLM Fallback Metrics ---")
        print(f"Total rows requiring LLM: {needs_llm_total}")
        print(f"Rows served from Cache:   {cache_hits} (Cache hits)")
        print(f"Rows sent to Groq API:    {llm_misses} (LLM calls)")
        print(f"LLM Call Reduction:       {cache_hits} calls saved ({reduction_pct:.1f}% reduction)")
        print()

    # Uncategorized (LLM Fallback candidates)
    uncategorized_df = df[df["category"] == "Uncategorized"]
    uncategorized_count = len(uncategorized_df)
    uncat_pct = (uncategorized_count / total_txns) * 100
    print(f"Uncategorized Rows: {uncategorized_count} ({uncat_pct:5.1f}%)\n")

    if uncategorized_count > 0:
        print("Uncategorized Descriptions (Inspection):")
        for _, row in uncategorized_df.iterrows():
            desc = row["description"]
            guess = row["ml_best_guess"]
            conf = row["categorization_confidence"]
            src = row["categorization_source"]
            print(f"  • {desc} [Source: {src}, ML Guess: {guess} ({conf:.2f})]")
        print()

    # Spend and Income totals
    total_spend = df[df["is_expense"] == True]["debit_amount"].sum()
    total_income = df[df["is_expense"] == False]["credit_amount"].sum()

    print(f"Total Spend:  {format_inr(total_spend)}")
    print(f"Total Income: {format_inr(total_income)}\n")

    # Spend by category
    print("Spend by Category (Descending):")
    expense_df = df[df["is_expense"] == True]
    spend_by_category = expense_df.groupby("category")["debit_amount"].sum().sort_values(ascending=False)
    
    if spend_by_category.empty:
        print("  (No spend data available)")
    else:
        for cat, amt in spend_by_category.items():
            print(f"  - {cat:20}: {format_inr(amt)}")
            
    print("=" * 60 + "\n")


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Run expense categorization on parsed bank statements."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to the input CSV file (financial_data.csv).",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Path to the output CSV file.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging.",
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Use configured LLM provider (e.g., Groq) for fallback on uncategorized transactions.",
    )

    args = parser.parse_args(argv)

    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=log_level, format="%(levelname)s: %(message)s")

    # Load and validate
    logger.info(f"Loading data from {args.input}")
    df = load_and_validate(args.input)
    
    # Categorize
    logger.info(f"Running categorization pipeline... (LLM Fallback: {args.use_llm})")
    result_df = categorize_dataframe(df, use_llm=args.use_llm)

    # Ensure output directory exists
    output_dir = os.path.dirname(os.path.abspath(args.output))
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # Save output
    result_df.to_csv(args.output, index=False)
    logger.info(f"Results saved to {args.output}")

    # Print summary
    print_summary(result_df)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
