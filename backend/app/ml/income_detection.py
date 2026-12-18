from collections import defaultdict
from statistics import mean, pstdev
from datetime import datetime
from typing import Dict, List, Any
from .rules import NON_INCOME_CREDIT_TYPES, VARIABLE_INCOME
from .financial_events import CARD_REPAYMENT, DIVIDEND

def detect_recurring_income_sources(
    transactions: List[Dict[str, Any]],
    min_occurrences: int = 3,
    day_of_month_tolerance: int = 5,
    amount_tolerance: float = 0.15
) -> Dict[str, Dict[str, Any]]:
    """
    transactions: all CREDIT transactions (is_expense == False) with
    at least: date (ISO), amount, payee_id (may be None), category.

    Groups credit transactions by payee_id (skip transactions with no
    payee_id - they cannot be evaluated for recurrence this way).
    For each payee with >= min_occurrences credits:
      - Compute the day-of-month for each occurrence and check the
        spread (max - min day-of-month, accounting for month-end
        wraparound) is within day_of_month_tolerance.
      - Compute amount consistency using the same coefficient-of-
        variation style check against amount_tolerance.
      - If BOTH checks pass, classify this payee as a recurring
        income source.
    Returns {payee_id: {"occurrences": int, "avg_amount": float,
    "day_of_month_spread": int, "confidence": float}}.
    """
    by_payee = defaultdict(list)
    for t in transactions:
        if (t.get('needs_review') or t.get('is_internal_transfer')
                or t.get('category') == DIVIDEND or t.get('category') in VARIABLE_INCOME
                or t.get('category') in NON_INCOME_CREDIT_TYPES):
            continue
        payee_id = t.get("payee_id")
        if payee_id and not t.get("is_expense", True):
            by_payee[payee_id].append(t)

    recurring_sources = {}
    for payee_id, txns in by_payee.items():
        if len(txns) < min_occurrences:
            continue

        amounts = [t["amount"] for t in txns]
        avg_amount = mean(amounts)
        if avg_amount == 0:
            continue

        relative_spread = pstdev(amounts) / avg_amount
        
        days = []
        for t in txns:
            try:
                dt = datetime.fromisoformat(t["date"].split("T")[0])
                days.append(dt.day)
            except ValueError:
                continue
                
        if len(days) < min_occurrences:
             continue
             
        # Check day of month spread, accounting for month-end wraparound
        # Month-end wraparound: e.g. 28, 29, 30, 31, 1, 2
        # A simple way to handle month-end is to map days > 15 to negative numbers (distance from end of month)
        # But since the month length varies, we can use a circular distance on a 31-day circle.
        # Alternatively, we just check max - min. If it's too large, check the wraparound spread.
        # For simplicity, if standard max - min <= tolerance, it's fine.
        # Otherwise, adjust days: if day > 25, day = day - 31 (approximate wraparound).
        min_day = min(days)
        max_day = max(days)
        day_spread = max_day - min_day
        
        if day_spread > day_of_month_tolerance:
            adjusted_days = [d if d < 20 else d - 31 for d in days]
            day_spread = max(adjusted_days) - min(adjusted_days)

        if relative_spread <= amount_tolerance and day_spread <= day_of_month_tolerance:
            # Calculate confidence
            # More occurrences = higher confidence. Tighter spread = higher confidence.
            # Base confidence 0.7 for min_occurrences. +0.05 for each extra occurrence (max +0.2).
            # +0.1 for very tight amount spread (< 0.05).
            occ_bonus = min((len(txns) - min_occurrences) * 0.05, 0.2)
            amount_bonus = 0.1 if relative_spread < 0.05 else 0.0
            confidence = min(0.7 + occ_bonus + amount_bonus, 1.0)
            
            recurring_sources[payee_id] = {
                "occurrences": len(txns),
                "avg_amount": round(avg_amount, 2),
                "day_of_month_spread": day_spread,
                "confidence": round(confidence, 2)
            }

    return recurring_sources


def classify_income(transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Returns the input transaction list with an added field
    `income_type` on every CREDIT transaction:
      - "salary_labeled": category is already "Salary/Income"
      - "recurring_income": payee_id matches a source identified by detect_recurring_income_sources()
      - "cash_deposit": cash put into the account, with no known income source
      - "upi_reversal": returned funds from a reversed payment
      - "one_off_income": other eligible credits
    Debit transactions are untouched.
    """
    credits = [t for t in transactions if not t.get("is_expense", True) and not t.get('needs_review') and not t.get('is_internal_transfer')]
    recurring_sources = detect_recurring_income_sources(credits)

    for t in transactions:
        if t.get("is_expense", True):
            continue

        non_income_type = NON_INCOME_CREDIT_TYPES.get(t.get('category'))
        if non_income_type:
            t['income_type'] = non_income_type
        elif t.get('needs_review'):
            t['income_type'] = 'unverified_credit'
        elif t.get('category') in VARIABLE_INCOME:
            t['income_type'] = 'variable_income'
        elif t.get('category') == DIVIDEND:
            t['income_type'] = 'investment_income'
        elif t.get("category") == "Salary/Income":
            t["income_type"] = "salary_labeled"
        elif t.get("payee_id") in recurring_sources:
            t["income_type"] = "recurring_income"
        else:
            t["income_type"] = "one_off_income"

    return transactions


def compute_monthly_income_expenditure(transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Groups by calendar month (YYYY-MM). For each month compute:
      - total_income
      - salary_income
      - other_income
      - total_expenditure
      - expenditure_by_category (sparse dict)
      - net
      - is_partial_month
    Returns list of per-month dicts chronologically.
    """
    if not transactions:
        return []

    by_month = defaultdict(lambda: {
        "total_income": 0.0,
        "salary_income": 0.0,
        "other_income": 0.0,
        "total_expenditure": 0.0,
        "card_repayments": 0.0,
        "expenditure_by_category": defaultdict(float)
    })

    months = set()

    for t in transactions:
        try:
            date_str = t["date"]
            if not date_str:
                continue
            month_key = date_str[:7] # YYYY-MM
            months.add(month_key)
        except (KeyError, TypeError):
            continue

        amount = t.get("amount", 0.0)
        
        if t.get("is_expense", True):
            if t.get("category") == CARD_REPAYMENT:
                by_month[month_key]["card_repayments"] += amount
                continue
            by_month[month_key]["total_expenditure"] += amount
            cat = t.get("category", "Uncategorized")
            by_month[month_key]["expenditure_by_category"][cat] += amount
        else:
            if (t.get('needs_review') or t.get('income_type') == 'unverified_credit'
                    or t.get('category') in NON_INCOME_CREDIT_TYPES):
                continue
            by_month[month_key]["total_income"] += amount
            income_type = t.get("income_type", "")
            if income_type in ("salary_labeled", "recurring_income"):
                by_month[month_key]["salary_income"] += amount
            else:
                by_month[month_key]["other_income"] += amount

    sorted_months = sorted(list(months))
    if not sorted_months:
        return []
        
    first_month = sorted_months[0]
    last_month = sorted_months[-1]

    result = []
    for m in sorted_months:
        data = by_month[m]
        
        # Format the expenditure_by_category dictionary
        exp_by_cat = {k: round(v, 2) for k, v in data["expenditure_by_category"].items() if v > 0}

        total_income = round(data["total_income"], 2)
        total_expenditure = round(data["total_expenditure"], 2)
        card_repayments = round(data["card_repayments"], 2)
        net = round(total_income - total_expenditure - card_repayments, 2)
        
        result.append({
            "month": m,
            "is_partial_month": m in (first_month, last_month) and first_month != last_month,
            "total_income": total_income,
            "salary_income": round(data["salary_income"], 2),
            "other_income": round(data["other_income"], 2),
            "total_expenditure": total_expenditure,
            "card_repayments": card_repayments,
            "expenditure_by_category": exp_by_cat,
            "net": net
        })
        
    # If there's only one month, it's both first and last, and thus likely partial.
    if len(sorted_months) == 1:
         result[0]["is_partial_month"] = True

    return result


def build_monthly_report(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Runs classify_income() then compute_monthly_income_expenditure().
    Returns {"monthly": [...], "recurring_income_sources": {...}}
    """
    transactions = [t for t in transactions if not t.get('is_internal_transfer') and t.get('category') != 'Own Account Transfer']
    if not transactions:
        return {"monthly": [], "recurring_income_sources": {}}
        
    # Operate on a copy to avoid mutating the original input unexpectedly, 
    # though the requirements say "Returns the input transaction list with an added field".
    # For safety, we classify_income which mutates the list.
    classified = classify_income(transactions)
    
    # We need recurring sources separately
    credits = [t for t in classified if not t.get("is_expense", True)]
    recurring_sources = detect_recurring_income_sources(credits)
    
    monthly_data = compute_monthly_income_expenditure(classified)
    
    return {
        "monthly": monthly_data,
        "recurring_income_sources": recurring_sources
    }
