from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import uuid

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.models.user import UserOut
from app.ml.loan_tracking import generate_amortization_schedule, get_loan_progress_summary
from app.ml.loan_payment_matcher import match_transactions_to_loan_payments

router = APIRouter(prefix="/loans", tags=["loans"])

class LoanCreate(BaseModel):
    bank_name: str
    loan_type: str
    principal_amount: float = Field(gt=0)
    interest_rate: float = Field(ge=0)
    tenure_months: int = Field(gt=0)
    start_date: datetime
    linked_recommendation_id: Optional[str] = None

class PaymentUpdate(BaseModel):
    paid: bool
    paid_date: Optional[datetime] = None

class StatusUpdate(BaseModel):
    status: str

@router.post("", response_model=Dict[str, Any])
async def create_loan(
    loan_in: LoanCreate,
    current_user: UserOut = Depends(get_current_user)
):
    db = get_database()
    user_id = str(current_user["id"])
    loan_id = str(uuid.uuid4())
    
    # 1. Generate schedule (it computes EMI if needed)
    schedule = generate_amortization_schedule(
        principal=loan_in.principal_amount,
        annual_rate=loan_in.interest_rate,
        tenure_months=loan_in.tenure_months,
        start_date=loan_in.start_date
    )
    
    if not schedule:
        raise HTTPException(status_code=400, detail="Could not generate schedule")
        
    emi_amount = schedule[0]["emi_amount"]
    
    # 2. Create user_loans entry
    now = datetime.now(tz=timezone.utc)
    loan_doc = {
        "loan_id": loan_id,
        "user_id": user_id,
        "bank_name": loan_in.bank_name,
        "loan_type": loan_in.loan_type,
        "principal_amount": loan_in.principal_amount,
        "interest_rate": loan_in.interest_rate,
        "tenure_months": loan_in.tenure_months,
        "emi_amount": emi_amount,
        "start_date": loan_in.start_date,
        "status": "active",
        "linked_recommendation_id": loan_in.linked_recommendation_id,
        "created_at": now,
        "updated_at": now
    }
    
    await db.user_loans.insert_one(loan_doc)
    
    # 3. Insert schedule into loan_payments
    # Attach loan_id and user_id to all items
    for p in schedule:
        p["loan_id"] = loan_id
        p["user_id"] = user_id
        
    await db.loan_payments.insert_many(schedule)
    
    # Return loan + first few schedule entries
    loan_doc.pop("_id", None)
    return {
        "loan": loan_doc,
        "schedule_preview": schedule[:3]
    }

@router.get("", response_model=List[Dict[str, Any]])
async def list_loans(current_user: UserOut = Depends(get_current_user)):
    db = get_database()
    cursor = db.user_loans.find({"user_id": str(current_user["id"])})
    loans = await cursor.to_list(length=None)
    for loan in loans:
        loan.pop("_id", None)
    return loans

@router.get("/{loan_id}", response_model=Dict[str, Any])
async def get_loan(
    loan_id: str,
    current_user: UserOut = Depends(get_current_user)
):
    db = get_database()
    loan = await db.user_loans.find_one({"loan_id": loan_id, "user_id": str(current_user["id"])})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
        
    loan.pop("_id", None)
    progress = await get_loan_progress_summary(loan_id, str(current_user["id"]))
    
    return {
        "loan": loan,
        "progress": progress
    }

@router.get("/{loan_id}/schedule", response_model=List[Dict[str, Any]])
async def get_loan_schedule(
    loan_id: str,
    current_user: UserOut = Depends(get_current_user)
):
    db = get_database()
    # Verify ownership
    loan = await db.user_loans.find_one({"loan_id": loan_id, "user_id": str(current_user["id"])})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
        
    cursor = db.loan_payments.find({
        "loan_id": loan_id,
        "user_id": str(current_user["id"])
    }).sort("month_number", 1)
    
    schedule = await cursor.to_list(length=None)
    for p in schedule:
        p.pop("_id", None)
    return schedule

@router.patch("/{loan_id}/payments/{payment_id}", response_model=Dict[str, Any])
async def update_payment(
    loan_id: str,
    payment_id: str,
    update_in: PaymentUpdate,
    current_user: UserOut = Depends(get_current_user)
):
    db = get_database()
    user_id = str(current_user["id"])
    
    # Verify loan ownership
    loan = await db.user_loans.find_one({"loan_id": loan_id, "user_id": user_id})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
        
    # Verify payment exists and belongs to user/loan
    payment = await db.loan_payments.find_one({
        "payment_id": payment_id,
        "loan_id": loan_id,
        "user_id": user_id
    })
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
        
    update_fields = {
        "paid": update_in.paid,
        "paid_date": update_in.paid_date if update_in.paid else None,
        "payment_source": "manual"
    }
    
    await db.loan_payments.update_one(
        {"payment_id": payment_id},
        {"$set": update_fields}
    )
    
    return {"status": "success"}

@router.post("/{loan_id}/match-payments", response_model=Dict[str, Any])
async def match_payments(
    loan_id: str,
    current_user: UserOut = Depends(get_current_user)
):
    db = get_database()
    user_id = str(current_user["id"])
    
    loan = await db.user_loans.find_one({"loan_id": loan_id, "user_id": user_id})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
        
    result = await match_transactions_to_loan_payments(user_id, loan_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
        
    return result

@router.patch("/{loan_id}/status", response_model=Dict[str, Any])
async def update_loan_status(
    loan_id: str,
    update_in: StatusUpdate,
    current_user: UserOut = Depends(get_current_user)
):
    if update_in.status not in ["active", "closed", "defaulted"]:
        raise HTTPException(status_code=400, detail="Invalid status")
        
    db = get_database()
    user_id = str(current_user["id"])
    
    result = await db.user_loans.update_one(
        {"loan_id": loan_id, "user_id": user_id},
        {"$set": {
            "status": update_in.status,
            "updated_at": datetime.now(tz=timezone.utc)
        }}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Loan not found")
        
    return {"status": "success"}
