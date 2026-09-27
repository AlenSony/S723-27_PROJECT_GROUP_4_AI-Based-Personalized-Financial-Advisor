import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

DISCLAIMER_TEXT = "This is an affordability estimate based on public rate data and is not a loan offer. Confirm current rates directly with the bank before applying."

def _get_verdict_translation(verdict: str) -> str:
    mapping = {
        "affordable": "affordable",
        "affordable_with_caution": "affordable with caution",
        "not_recommended": "not currently affordable based on your income",
        "insufficient_data": "unknown affordability due to missing data"
    }
    return mapping.get(verdict, verdict)

class LoanNarrationProvider:
    def __init__(self):
        pass
        
    def narrate(self, rag_output: Dict[str, Any]) -> Dict[str, Any]:
        """
        Takes the deterministic output from match_banks_rag() and summarizes it 
        using deterministic Python templating into the standard ChatResponseStructure.
        """
        matched_banks = rag_output.get("matched_banks", [])
        excluded_count = rag_output.get("excluded_count", 0)
        stale_data_warning = rag_output.get("stale_data_warning", False)
        affordability_flag = rag_output.get("affordability_flag", "")
        
        loan_type = rag_output.get("loan_type", "personal")
        requested_amount = rag_output.get("requested_amount", 0)
        evidence = rag_output.get("affordability_evidence", {})
        
        foir = evidence.get("foir")
        foir_str = f"{foir*100:.1f}%" if foir is not None else "unknown"
        
        suggested_actions = evidence.get("suggested_actions", [])
        
        summary_lines = []
        key_figures = []
        
        if matched_banks:
            summary_lines.append(f"Based on a ₹{requested_amount:,.0f} {loan_type} loan, here are the schemes you'd likely qualify for, given your current income and FOIR:\n")
            
            for i, bank in enumerate(matched_banks, 1):
                b_name = bank.get("bank_name", "Unknown Bank")
                rate = bank.get("rate_range", "Unknown rate")
                eligibility = bank.get("eligibility_summary", "Subject to bank terms")
                date = bank.get("data_as_of", "Unknown date")
                url = bank.get("source_url", "Unknown URL")
                
                summary_lines.append(f"{i}. {b_name} — {rate} interest, {eligibility}.")
                summary_lines.append(f"   (as of {date}, {url})")
                
                key_figures.append({
                    "label": f"{b_name} Rate",
                    "value": rate,
                    "source_tool": "get_matching_banks_rag"
                })
                
            summary_lines.append("")
            
            translated_flag = _get_verdict_translation(affordability_flag)
            summary_lines.append(f"Your current FOIR ({foir_str}) suggests this loan is {translated_flag}.")
            
            if excluded_count > 0:
                summary_lines.append(f"\nNote: {excluded_count} other lender(s) were excluded based on your income/FOIR eligibility.")
                
            if stale_data_warning:
                summary_lines.append("\nWarning: Some banks have data older than the staleness threshold.")
                
        else:
            verdict = evidence.get("verdict", "insufficient_data")
            if verdict == "not_recommended":
                reason = "your FOIR is above the threshold lenders typically require"
            else:
                reason = "we couldn't find a matching product for your profile"
                
            reason = evidence.get("reason", reason)
            
            summary_lines.append(f"Based on a ₹{requested_amount:,.0f} {loan_type} loan, you don't currently qualify for any of the lenders in our data set. This is because {reason}.")
            
            if suggested_actions:
                summary_lines.append("\nConsider: " + ", ".join(suggested_actions) + ".")
                
        summary_lines.append(f"\nDisclaimer:\n{DISCLAIMER_TEXT}")
        
        summary = "\n".join(summary_lines)
        
        return {
            "summary": summary,
            "key_figures": key_figures,
            "suggested_actions": suggested_actions,
            "follow_up_questions": [],
            "disclaimer_required": True,
            "insufficient_data_note": None
        }
