"""
Detects recurring payees - e.g. a monthly rent split to "Ravi", or a repeating
freelance client payment - using the payee's account/UPI identifier as the key,
NOT text similarity. Descriptions vary; account identifiers don't.
"""
from collections import defaultdict
from statistics import mean, pstdev


def detect_recurring(transactions, min_occurrences: int = 3, amount_tolerance: float = 0.15):
    """
    transactions: list of dicts, each with keys:
        - payee_id: str (account number / UPI ID / phone - a stable identifier)
        - amount: float
    min_occurrences: how many times a payee must appear to be considered recurring
    amount_tolerance: allowed relative variation in amount (0.15 = +/-15%)

    Returns: dict mapping payee_id -> suggested category label, for payees that
    show a consistent, repeating payment pattern.
    """
    by_payee = defaultdict(list)
    for t in transactions:
        by_payee[t["payee_id"]].append(t["amount"])

    recurring_payees = {}
    for payee_id, amounts in by_payee.items():
        if len(amounts) < min_occurrences:
            continue
        avg = mean(amounts)
        if avg == 0:
            continue
        relative_spread = pstdev(amounts) / avg
        if relative_spread <= amount_tolerance:
            recurring_payees[payee_id] = "Recurring transfer"

    return recurring_payees

import pandas as pd
from app.ml.normalize import normalize_merchant

def build_pattern_summaries(df: pd.DataFrame) -> dict:
    """
    Returns a dict mapping group_key (payee_id or normalized_text) -> str summary.
    """
    groups = defaultdict(list)
    for idx, row in df.iterrows():
        payee_id = str(row.get("payee_id", "") or "").strip()
        desc = str(row.get("description", "") or "").strip()
        norm = normalize_merchant(desc)
        group_key = payee_id if payee_id else norm
        if not group_key:
            continue
        
        try:
            date = pd.to_datetime(row["transaction_date"])
        except Exception:
            continue
            
        debit = float(row.get("debit_amount", 0))
        credit = float(row.get("credit_amount", 0))
        amount = debit if debit > 0 else credit
        
        groups[group_key].append({
            "date": date,
            "amount": amount
        })

    summaries = {}
    for key, txns in groups.items():
        if len(txns) < 2:
            continue
            
        amounts = [t["amount"] for t in txns]
        avg_amt = mean(amounts)
        rel_spread = (pstdev(amounts) / avg_amt) if avg_amt > 0 else 0
        var_str = "low" if rel_spread <= 0.15 else "high"
        
        months = defaultdict(int)
        days = []
        for t in txns:
            dt = t["date"]
            month_key = dt.strftime("%Y-%m")
            months[month_key] += 1
            days.append(dt.day)
            
        avg_day = mean(days)
        day_spread = pstdev(days)
        day_str = f"around day {int(avg_day)} (±{int(day_spread)} days)"
        
        month_summary = ", ".join([f"{k}: {v}" for k, v in sorted(months.items())])
        
        summary = (
            f"This payee has appeared {len(txns)} times. "
            f"Monthly breakdown: {{{month_summary}}}. "
            f"Average amount: ₹{avg_amt:.2f} (variance {var_str}). "
            f"Date clustering: {day_str}."
        )
        summaries[key] = summary
        
    return summaries
