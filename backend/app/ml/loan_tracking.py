from datetime import datetime
import uuid
from dateutil.relativedelta import relativedelta

from app.agents.loan_based_recommendation_agent.loan_affordability import compute_emi
from app.db.mongo import get_database

def generate_amortization_schedule(
    principal: float, 
    annual_rate: float, 
    tenure_months: int, 
    start_date: datetime, 
    emi_amount: float | None = None
) -> list[dict]:
    """
    Generate a standard reducing-balance amortization schedule.
    """
    if emi_amount is None:
        emi_amount = compute_emi(principal, annual_rate, tenure_months)
        
    schedule = []
    remaining_balance = principal
    monthly_rate = annual_rate / 12.0 / 100.0 if annual_rate > 0 else 0.0
    
    current_date = start_date
    
    for month in range(1, tenure_months + 1):
        if annual_rate == 0:
            interest_component = 0.0
            principal_component = emi_amount
        else:
            interest_component = round(remaining_balance * monthly_rate, 2)
            principal_component = round(emi_amount - interest_component, 2)
            
        # Handle the final month rounding drift
        # The exact final remaining balance might be a few cents off 0 due to rounding each month.
        if month == tenure_months:
            # Adjust the principal component to exactly the remaining balance
            # This adjusts the final EMI slightly to ensure remaining balance is exactly 0.00.
            principal_component = remaining_balance
            emi_amount = round(principal_component + interest_component, 2)
            remaining_balance = 0.0
        else:
            remaining_balance = round(remaining_balance - principal_component, 2)
            
        # Move forward one month for the next due date
        # Assuming the first payment is 1 month from start_date
        current_date = current_date + relativedelta(months=1)
        
        payment = {
            "payment_id": str(uuid.uuid4()),
            "month_number": month,
            "due_date": current_date,
            "emi_amount": emi_amount,
            "principal_component": principal_component,
            "interest_component": interest_component,
            "remaining_balance_after": remaining_balance,
            "paid": False,
            "paid_date": None,
            "matched_transaction_id": None,
            "payment_source": "manual" # Default placeholder
        }
        schedule.append(payment)
        
    return schedule


async def get_loan_progress_summary(loan_id: str, user_id: str) -> dict:
    """
    Deterministic aggregation over loan_payments for this loan.
    """
    db = get_database()
    
    # Must scope every query by BOTH loan_id AND user_id to ensure tenant isolation.
    cursor = db.loan_payments.find({
        "loan_id": loan_id,
        "user_id": user_id
    }).sort("month_number", 1)
    
    payments = await cursor.to_list(length=None)
    
    if not payments:
        return {}
        
    months_paid = 0
    total_principal_paid = 0.0
    total_interest_paid = 0.0
    
    # If 0 payments have been made, the outstanding balance is the initial principal.
    # Initial principal = first month's remaining balance + first month's principal component
    outstanding_balance = round(payments[0].get("remaining_balance_after", 0.0) + payments[0].get("principal_component", 0.0), 2)
    
    next_due_date = None
    is_overdue = False
    
    now = datetime.utcnow()
    
    for p in payments:
        if p.get("paid"):
            months_paid += 1
            total_principal_paid += p.get("principal_component", 0.0)
            total_interest_paid += p.get("interest_component", 0.0)
            outstanding_balance = p.get("remaining_balance_after", 0.0)
        else:
            if next_due_date is None:
                next_due_date = p.get("due_date")
                
            due_date = p.get("due_date")
            if due_date and isinstance(due_date, datetime) and due_date < now:
                is_overdue = True
                
    months_remaining = len(payments) - months_paid
    
    return {
        "months_paid": months_paid,
        "months_remaining": months_remaining,
        "total_principal_paid": round(total_principal_paid, 2),
        "total_interest_paid": round(total_interest_paid, 2),
        "outstanding_balance": round(outstanding_balance, 2),
        "next_due_date": next_due_date,
        "is_overdue": is_overdue
    }
