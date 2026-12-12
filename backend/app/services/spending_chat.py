"""Deterministic replies for single-month spending overviews."""

import re

from app.ml.chat_response_schema import ChatResponseStructure, get_minimal_safe_structure
from app.ml.intent_router import MONTH_NAMES, format_month_label, resolve_month_name
from app.utils.currency import format_inr

_MONTH_SELECTOR = (
    r"(?:(?P<iso>\d{4}-(?:0[1-9]|1[0-2]))|"
    rf"(?P<name>{'|'.join(MONTH_NAMES)})(?:\s+(?P<year>\d{{4}}))?)"
)

MONTHLY_SPENDING_REQUEST = re.compile(
    r"(?:please\s+)?(?:(?:find|show|analy[sz]e|summari[sz]e|give)\s+"
    r"(?:me\s+)?(?:my\s+|a\s+)?spending"
    r"(?:\s+(?:patterns?|summary|overview|analysis|breakdown|report))?"
    r"|how\s+did\s+i\s+spend)"
    rf"\s+(?:in|for)\s+{_MONTH_SELECTOR}"
    r"[.!?]*",
    re.IGNORECASE,
)
TOP_SPENDING_TRANSACTIONS_REQUEST = re.compile(
    rf"(?:please\s+)?show\s+me\s+the\s+transactions\s+behind\s+my\s+top\s+"
    rf"spending\s+category\s+in\s+{_MONTH_SELECTOR}[.!?]*",
    re.IGNORECASE,
)


def resolve_spending_month(request: re.Match[str], available_months: list[str]) -> str:
    if iso := request["iso"]:
        return iso

    name = request["name"].lower()
    number = MONTH_NAMES[name]
    if year := request["year"]:
        return f"{year}-{number}"

    matching = [month for month in available_months if month.endswith(f"-{number}")]
    return matching[-1] if matching else resolve_month_name(name)


def build_spending_chat_response(analysis: dict, month: str) -> ChatResponseStructure:
    """Summarize recorded category amounts and the analyzer's existing flags."""
    label = format_month_label(month)
    categories = sorted(
        (entry for entry in analysis["categories"] if entry["total_spent"] > 0),
        key=lambda entry: entry["total_spent"],
        reverse=True,
    )
    if not categories:
        return get_minimal_safe_structure(
            f"Your records for {label} show no categories with positive net spending."
        )

    figures = [
        {
            "label": entry["category"],
            "value": "₹" + format_inr(entry["total_spent"]),
            "source_tool": "get_spending_analysis",
        }
        for entry in categories[:3]
    ]
    amounts = ", ".join(f"{figure['label']} ({figure['value']})" for figure in figures)
    summary = f"Largest recorded spending in {label}: {amounts}."
    flagged = [entry["category"] for entry in categories if entry.get("flagged")]
    if flagged:
        summary += f" Flagged for spending above budget or the usual baseline: {', '.join(flagged)}."
    if any(entry.get("insufficient_history") for entry in categories):
        summary += " Some categories have too little history for a reliable comparison."

    reply = get_minimal_safe_structure(summary)
    reply["key_figures"] = figures
    reply["follow_up_questions"] = [
        f"Show me the transactions behind my top spending category in {month}",
    ]
    return reply


def build_top_spending_response(result: dict, month: str) -> ChatResponseStructure:
    if result.get("insufficient_data") or not result.get("transactions"):
        return get_minimal_safe_structure(
            result.get("reason") or f"No spending transactions were found for {format_month_label(month)}."
        )

    category = result["top_category"]
    amount = format_inr(result["top_category_total"])
    parts = [f"{category} was your largest spending category in {format_month_label(month)}, at ₹{amount}."]
    if result["truncated"]:
        parts.append(f"Showing {result['showing']} of {result['transaction_count']} transactions by amount.")
    parts.append("\n".join(
        f"• {entry['date'][:10]} · {' '.join(entry['description'].split()) or category} · "
        f"{'Refund or credit ' if not entry['is_expense'] else ''}₹{format_inr(entry['amount'])}"
        for entry in result["transactions"]
    ))
    return get_minimal_safe_structure("\n\n".join(parts))
