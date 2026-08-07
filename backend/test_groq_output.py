import pandas as pd
import os
import sys

backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)

from app.ml.categorizer import ExpenseCategorizer
from app.ml.llm_fallback import get_llm_fallback_provider
from app.ml.rules import RULES

def test_groq():
    print("Loading data...")
    df = pd.read_csv("app/ml/data/financial_data.csv")
    
    # Clean text
    df["description"] = df["description"].fillna("").astype(str)
    
    categorizer = ExpenseCategorizer()
    provider = get_llm_fallback_provider()
    
    known_categories = list(set([cat for _, cat in RULES]))
    for extra in ["Salary/Income", "Transfer", "Uncategorized"]:
        if extra not in known_categories:
            known_categories.append(extra)
            
    print("Categorizing (Rule/ML)...")
    
    llm_count = 0
    
    print("\n--- GROQ LLM FALLBACK TEST (First 5 Uncategorized) ---")
    
    for index, row in df.iterrows():
        desc = row["description"]
        result = categorizer.categorize(desc)
        source = result.get("source", "error")
        
        if source == "needs_llm_fallback":
            print(f"\n[{llm_count+1}/5] Uncategorized Description: {desc}")
            try:
                llm_res = provider.categorize(
                    description=desc,
                    memo=None,
                    few_shot_examples=[],
                    known_categories=known_categories
                )
                print(f"   -> LLM Category:   {llm_res['category']}")
                print(f"   -> LLM Reasoning:  {llm_res['reasoning']}")
                print(f"   -> LLM Confidence: {llm_res['confidence']:.2f}")
            except Exception as e:
                print(f"   -> Error: {e}")
                
            llm_count += 1
            if llm_count >= 5:
                break
                
    print("\nDone.")

if __name__ == "__main__":
    test_groq()
