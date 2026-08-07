import os
import sys
import pandas as pd
from collections import Counter

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.ml.categorizer import ExpenseCategorizer
from app.ml.rules import _COMPILED_RULES
from app.ml.normalize import normalize_merchant

def debug_categorize():
    df = pd.read_csv("app/ml/data/sample_transactions.csv")
    
    cat_counter = Counter()
    
    wdl_tfr_overrides = []
    atm_overrides = []
    
    for idx, row in df.iterrows():
        raw_desc = row['description']
        norm_desc = normalize_merchant(raw_desc)
        
        # Determine the matched category and rule via the same logic as rules.py
        matched_cat = None
        matched_pattern = None
        for pattern, cat in _COMPILED_RULES:
            if pattern.search(norm_desc):
                matched_cat = cat
                matched_pattern = pattern.pattern
                break
                
        # What if "wdl tfr" or "atm" wasn't short-circuiting?
        # Let's check rules that come AFTER them.
        merchant_match_wdl = None
        merchant_match_atm = None
        
        # Check all rules ignoring structural ones
        for pattern, cat in _COMPILED_RULES:
            # skip structural rules
            if cat in ["Transfer", "ATM & Cash Withdrawal", "Bank Charges & Fees", "Interest & Cashback", "Salary/Income"]:
                continue
            if pattern.search(norm_desc):
                if matched_cat == "Transfer" and "wdl\\s*tfr" in matched_pattern:
                    merchant_match_wdl = cat
                if matched_cat == "ATM & Cash Withdrawal":
                    merchant_match_atm = cat
                break
                
        if merchant_match_wdl:
            wdl_tfr_overrides.append((raw_desc, merchant_match_wdl))
            
        if merchant_match_atm:
            atm_overrides.append((raw_desc, merchant_match_atm))

        cat_counter[matched_cat or "Uncategorized"] += 1
        
    print("--- CATEGORY FREQUENCIES ---")
    total = sum(cat_counter.values())
    for cat, count in cat_counter.most_common():
        print(f"{cat}: {count} ({count/total*100:.1f}%)")
        
    print("\n--- 'wdl tfr' OVERRIDES ---")
    print(f"Total 'Transfer' via 'wdl tfr' that also had a merchant match: {len(wdl_tfr_overrides)}")
    for raw, merchant_cat in wdl_tfr_overrides[:20]:
        print(f" - [{merchant_cat}] {raw}")

    print("\n--- 'ATM & Cash Withdrawal' OVERRIDES ---")
    print(f"Total 'ATM' that also had a merchant match: {len(atm_overrides)}")
    for raw, merchant_cat in atm_overrides[:20]:
        print(f" - [{merchant_cat}] {raw}")

if __name__ == "__main__":
    debug_categorize()
