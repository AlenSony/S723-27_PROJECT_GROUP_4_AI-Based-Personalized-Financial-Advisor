"""Explanations that chat can answer directly, including as follow-up buttons."""

from app.ml.intent_router import Intent

PRICE_AND_PROFIT = "How do stock price gains differ from company profits?"
COMPARISON_CHART = "What does the stock comparison chart measure?"
RISK_PROFILE = "How does the app use my investment risk profile?"
EMI = "What does EMI mean?"

_EXPLANATIONS = {
    PRICE_AND_PROFIT: (
        "A share-price gain is the change in what investors pay for a share over a period. "
        "Company profit is what the business earns after expenses over a reporting period. "
        "The two can move in different directions because a share price also reflects expectations about the future."
    ),
    COMPARISON_CHART: (
        "The comparison chart sets each stock to 0% on the first trading date shared by the displayed histories. "
        "It shows the percentage change in closing price on subsequent shared dates. "
        "You can change the time range or tap a point for the exact value."
    ),
    RISK_PROFILE: (
        "The app uses your assessed risk category, goal horizon and available financial information "
        "to decide which investments can appear in your personalized shortlist. It ranks suitable "
        "investments first and flags eligible options that need caution. General market research is available separately."
    ),
    EMI: (
        "EMI stands for equated monthly instalment. It is the regular monthly payment on a loan "
        "and usually includes both principal and interest."
    ),
}
_ANSWERS = {prompt.casefold().rstrip("?"): explanation for prompt, explanation in _EXPLANATIONS.items()}


def get_followup_explanation(message: str) -> str | None:
    return _ANSWERS.get(message.strip().casefold().rstrip(".!?"))


def topic_followups(intent: Intent, *, has_chart: bool) -> list[str]:
    if has_chart:
        return [COMPARISON_CHART]
    if intent in (Intent.MARKET_RESEARCH, Intent.INVESTMENT_EDUCATION):
        return [PRICE_AND_PROFIT]
    if intent == Intent.INVESTMENT_RECOMMENDATIONS:
        return [RISK_PROFILE]
    if intent == Intent.LOAN_AFFORDABILITY:
        return [EMI]
    return []
