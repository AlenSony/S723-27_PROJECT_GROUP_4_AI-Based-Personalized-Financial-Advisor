import pandas as pd
import os
import sys

backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)

from app.ml.categorizer import ExpenseCategorizer
from app.ml.payee_cache import PayeeLLMCache

def dry_run():
    df = pd.read_csv("app/ml/data/financial_data.csv")
    df["description"] = df["description"].fillna("").astype(str)
    
    categorizer = ExpenseCategorizer()
    llm_cache = PayeeLLMCache()
    
    rule_count = 0
    ml_count = 0
    llm_fallback_count = 0
    llm_cache_count = 0
    
    for index, row in df.iterrows():
        desc = row["description"]
        result = categorizer.categorize(desc)
        source = result.get("source", "error")
        
        if source == "rule":
            rule_count += 1
        elif source == "ml":
            ml_count += 1
        elif source == "needs_llm_fallback":
            payee_id = str(row.get("payee_id", "")) if pd.notna(row.get("payee_id")) else ""
            normalized = result.get("normalized_text", "")
            
            cached_res = llm_cache.get(payee_id, normalized)
            if cached_res:
                llm_cache_count += 1
            else:
                llm_fallback_count += 1
                llm_cache.set(payee_id, normalized, {"category": "Mock", "confidence": 1.0})
                
    total_needs_llm = llm_fallback_count + llm_cache_count
    
    print("\n--- Dry Run Stats ---")
    print(f"Total Rows: {len(df)}")
    print(f"Rule Hits: {rule_count}")
    print(f"ML Hits: {ml_count}")
    print(f"Total needs_llm_fallback: {total_needs_llm}")
    print(f"  -> Cache Hits (Avoided API): {llm_cache_count}")
    print(f"  -> LLM Misses (Hit API): {llm_fallback_count}")
    
    if total_needs_llm > 0:
        reduction = (llm_cache_count / total_needs_llm) * 100
        print(f"Reduction in LLM API calls: {llm_cache_count} ({reduction:.1f}%)")
        
if __name__ == "__main__":
    dry_run()
