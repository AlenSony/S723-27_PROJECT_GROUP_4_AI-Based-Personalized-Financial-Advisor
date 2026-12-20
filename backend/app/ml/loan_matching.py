from typing import List, Dict, Any

from app.ml.bank_loan_kb import BANK_LOAN_PRODUCTS_SEED

def match_banks(
    loan_type: str, 
    requested_amount: float, 
    tenure_months: int,
    affordability_evidence: Dict[str, Any], 
    top_n: int = 5
) -> List[Dict[str, Any]]:
    """
    Deterministically filters and ranks banks from the static knowledge base
    based on the user's affordability profile and requested loan parameters.
    
    Ranking Formula:
    Score = 0.5 * (10 / interest_rate_min) + 0.3 * (user_income / min_income_monthly) + 0.2 * (1 / (1 + processing_fee_pct))
    
    Returns a sorted list of matched bank dictionaries.
    If no bank passes eligibility, returns an empty list.
    """
    matched_banks = []
    
    # Extract user financial metrics
    user_income = affordability_evidence.get("monthly_reliable_income", 0.0)
    user_foir = affordability_evidence.get("foir")
    verdict = affordability_evidence.get("verdict", "insufficient_data")
    
    for bank in BANK_LOAN_PRODUCTS_SEED:
        # 1. Product Filter
        if loan_type.lower() not in [t.lower() for t in bank["loan_types"]]:
            continue
            
        # 2. Tenure bounds
        if tenure_months < bank["min_tenure_months"] or tenure_months > bank["max_tenure_months"]:
            continue
            
        # 3. Income Eligibility
        if user_income < bank["min_income_monthly"]:
            continue
            
        # 4. FOIR Eligibility (if both user_foir and bank limit are available)
        if user_foir is not None and bank["max_foir_allowed"] is not None:
            if user_foir > bank["max_foir_allowed"]:
                continue
                
        # Calculate composite score
        # Weight 1: Interest Rate (lower is better) -> max weight 0.5
        # We use a baseline of 10% to normalize: 10 / interest_rate_min
        ir_score = 10.0 / max(bank["interest_rate_min"], 1.0)
        
        # Weight 2: Income Margin (higher is better) -> max weight 0.3
        # Capped at 3.0 to prevent outlier high incomes from dominating
        income_margin = min(user_income / max(bank["min_income_monthly"], 1.0), 3.0)
        
        # Weight 3: Processing Fee (lower is better) -> max weight 0.2
        # 1 / (1 + processing_fee_pct)
        fee_score = 1.0 / (1.0 + bank["processing_fee_pct"])
        
        composite_score = (0.5 * ir_score) + (0.3 * income_margin) + (0.2 * fee_score)
        
        matched_bank = bank.copy()
        matched_bank["match_score"] = round(composite_score, 3)
        
        # Flag if overall verdict is not recommended
        if verdict == "not_recommended":
            matched_bank["affordability_flag"] = "not_recommended"
            
        matched_banks.append(matched_bank)
        
    # Sort by descending score
    matched_banks.sort(key=lambda x: x["match_score"], reverse=True)
    
    if not matched_banks:
        # Instead of relaxing constraints silently, we return a structured empty list
        # We can append a reason dict, but the signature expects a list of banks.
        # We return empty, which upstream should handle appropriately.
        return []
        
    return matched_banks[:top_n]

# Global singleton for retrieval to avoid reloading the model on every call
_embed_store = None
_loan_retriever = None

def get_retriever():
    global _embed_store, _loan_retriever
    if _embed_store is None:
        from app.rag.embed_store import LocalEmbedStore
        from app.rag.loan_retriever import LoanRetriever

        _embed_store = LocalEmbedStore()
        _loan_retriever = LoanRetriever(_embed_store)
    return _loan_retriever

def match_banks_rag(loan_type: str, requested_amount: float, tenure_months: int, affordability_evidence: dict, top_n: int = 5) -> dict:
    retriever = get_retriever()
    
    # 1. Retrieve Candidate Chunks
    # Ask for more chunks from the semantic search to allow for user-eligibility filtering
    candidate_chunks = retriever.retrieve_bank_context(loan_type, requested_amount, tenure_months, top_k=top_n * 3)
    
    user_income = affordability_evidence.get("monthly_reliable_income", 0.0)
    user_foir = affordability_evidence.get("foir")
    verdict = affordability_evidence.get("verdict", "insufficient_data")
    
    matched_banks_map = {}
    excluded_count = 0
    stale_warning = False
    
    # 2. Apply Eligibility Filter
    for chunk in candidate_chunks:
        bank_name = chunk.get("bank_name")
        if chunk.get("stale"):
            stale_warning = True
            
        parsed = chunk.get("parsed_fields", {})
        
        # Filter by Income
        min_income = parsed.get("min_income_monthly")
        if min_income is not None and user_income < min_income:
            excluded_count += 1
            continue
            
        # Filter by FOIR
        max_foir = parsed.get("max_foir_allowed")
        if user_foir is not None and max_foir is not None:
            if user_foir > max_foir:
                excluded_count += 1
                continue
                
        if bank_name not in matched_banks_map:
            matched_banks_map[bank_name] = {
                "bank_name": bank_name,
                "rate_range": parsed.get("interest_rate_range", "Varies based on profile"),
                "eligibility_summary": parsed.get("eligibility_summary", "Subject to bank terms"),
                "source_url": chunk.get("source_url"),
                "data_as_of": chunk.get("fetched_at"),
                "evidence_chunk_ids": [chunk.get("chunk_id")],
                "parsed_fields": parsed
            }
        else:
            # Aggregate evidence chunks
            matched_banks_map[bank_name]["evidence_chunk_ids"].append(chunk.get("chunk_id"))
            
    # 3. Rank Remaining Banks
    # Ranking Formula: Base Score is 100.
    # Subtract up to 50 points based on interest rate (lower is better)
    # Add up to 20 points based on income margin (higher is better)
    ranked_banks = []
    for b_name, b_info in matched_banks_map.items():
        parsed = b_info.pop("parsed_fields")
        
        min_rate = parsed.get("interest_rate_min", 15.0)  # default assumption if missing
        min_income_req = parsed.get("min_income_monthly", 1.0)
        
        rate_score = max(0.0, 50.0 - (min_rate * 2.0))  # Penalty for high rate
        income_margin = min(user_income / max(min_income_req, 1.0), 3.0)
        margin_score = income_margin * (20.0 / 3.0)
        
        total_score = rate_score + margin_score
        b_info["match_score"] = round(total_score, 3)
        
        ranked_banks.append(b_info)
        
    ranked_banks.sort(key=lambda x: x["match_score"], reverse=True)
    final_banks = ranked_banks[:top_n]
    
    # Remove match_score from final output as it's an internal ranking metric
    for b in final_banks:
        b.pop("match_score", None)
    
    return {
        "loan_type": loan_type,
        "requested_amount": requested_amount,
        "matched_banks": final_banks,
        "excluded_count": excluded_count,
        "stale_data_warning": stale_warning,
        "affordability_flag": verdict,
        "affordability_evidence": affordability_evidence
    }
