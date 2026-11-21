"""Deterministic replies for single-month spending overviews."""

import re

from app.ml.chat_response_schema import ChatResponseStructure, get_minimal_safe_structure
from app.ml.intent_router import MONTH_NAMES, format_month_label, resolve_month_name
from app.utils.currency import format_inr

MONTHLY_SPENDING_REQUEST = re.compile(
    r"(?:please\s+)?(?:(?:find|show|analy[sz]e|summari[sz]e|give)\s+"
    r"(?:me\s+)?(?:my\s+|a\s+)?spending"
    r"(?:\s+(?:patterns?|summary|overview|analysis|breakdown|report))?"
    r"|how\s+did\s+i\s+spend)"
    r"\s+(?:in|for)\s+(?:(?P<iso>\d{4}-(?:0[1-9]|1[0-2]))|"
    rf"(?P<name>{'|'.join(MONTH_NAMES)})(?:\s+(?P<year>\d{{4}}))?)"
    r"[.!?]*",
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
