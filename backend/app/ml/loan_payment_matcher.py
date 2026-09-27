from datetime import datetime, timedelta
from typing import Dict, Any

from app.db.mongo import get_database
from app.ml.normalize import normalize_merchant
from app.db.transactions_repository import get_user_transactions

async def match_transactions_to_loan_payments(user_id: str, loan_id: str) -> dict:
    """
    Auto-match real transactions to expected EMI payments using recurrence logic.
    """
    db = get_database()
    
    # Ensure user_id is consistent
    user_id_str = str(user_id)
    
    loan = await db.user_loans.find_one({"loan_id": loan_id, "user_id": user_id_str})
    if not loan:
        return {"error": "Loan not found"}
        
    bank_name_norm = normalize_merchant(loan.get("bank_name", ""))
    
    cursor = db.loan_payments.find({
        "loan_id": loan_id,
        "user_id": user_id_str,
        "paid": False
    })
    unpaid_payments = await cursor.to_list(length=None)
    
    if not unpaid_payments:
        return {"auto_matched": [], "needs_manual_review": []}
        
    transactions = await get_user_transactions(user_id)
    
    auto_matched = []
    needs_manual_review = []
    
    for payment in unpaid_payments:
        due_date = payment["due_date"]
        emi_amount = payment["emi_amount"]
        payment_id = payment["payment_id"]
        
        # Ensure due_date is datetime
        if isinstance(due_date, str):
            try:
                due_date = datetime.fromisoformat(due_date.replace("Z", "+00:00"))
            except Exception:
                continue
                
        window_start = due_date - timedelta(days=5)
        window_end = due_date + timedelta(days=5)
        
        candidates = []
        for txn in transactions:
            txn_date_str = txn.get("date")
            try:
                txn_date = datetime.fromisoformat(txn_date_str.replace("Z", "+00:00"))
                # align timezones
                if due_date.tzinfo is None:
                    txn_date = txn_date.replace(tzinfo=None)
            except Exception:
                continue
                
            if window_start <= txn_date <= window_end:
                txn_amount = txn.get("amount", 0.0)
                txn_norm = normalize_merchant(txn.get("description", ""))
                
                # We only match expenses for EMIs
                if not txn.get("is_expense", True):
                    continue
                
                # Check amount tolerance
                if abs(txn_amount - emi_amount) <= 5.0:
                    candidates.append({
                        "transaction": txn,
                        "date": txn_date,
                        "norm_desc": txn_norm,
                    })
                    
        # Filter candidates by fuzzy string match
        confident_matches = []
        for c in candidates:
            # either bank name is in transaction desc, or transaction desc (if meaningful) is in bank name
            if (bank_name_norm and bank_name_norm in c["norm_desc"]) or (len(c["norm_desc"]) > 3 and c["norm_desc"] in bank_name_norm):
                confident_matches.append(c)
                
        if len(confident_matches) == 1:
            match = confident_matches[0]
            txn_id = match["transaction"]["transaction_id"]
            
            # Check if another payment already matched this transaction
            existing = await db.loan_payments.find_one({"matched_transaction_id": txn_id})
            if existing:
                continue
                
            await db.loan_payments.update_one(
                {"payment_id": payment_id, "user_id": user_id_str},
                {"$set": {
                    "paid": True,
                    "paid_date": match["date"],
                    "matched_transaction_id": txn_id,
                    "payment_source": "auto_matched"
                }}
            )
            auto_matched.append(payment_id)
        elif len(candidates) > 0:
            needs_manual_review.append({
                "payment_id": payment_id,
                "candidates": [c["transaction"]["transaction_id"] for c in candidates]
            })
            
    return {
        "auto_matched": auto_matched,
        "needs_manual_review": needs_manual_review
    }
