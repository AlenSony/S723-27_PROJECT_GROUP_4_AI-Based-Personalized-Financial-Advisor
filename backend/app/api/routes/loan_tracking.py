"""Authenticated fixed-EMI loan tracking."""
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.ml.loan_payment_matcher import match_transactions_to_loan_payments
from app.services.loan_match_service import (
    MatchDecision, decide_match, list_matches,
    owner_write, reverse_from_tracker,
)
from app.ml.loan_tracking import IST, day, paise, payment_view, progress_summary, settlement
from app.models.user import UserOut
from app.services.loan_repayments import (
    LoanCreate, Money, confirm_payment, create_tracked_loan, find_loan,
    get_payment, read_schedule, statement_periods,
)

router = APIRouter(prefix="/loans", tags=["loans"])
User = Annotated[UserOut, Depends(get_current_user)]


class PaymentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paid: bool
    paid_date: datetime | None = None


class AllocationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: Money
    transaction_id: str | None = Field(default=None, min_length=1)
    paid_date: date | None = None


class Reversal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: Money | None = None


class StatusUpdate(BaseModel):
    status: Literal["active", "closed", "defaulted"]


@router.post("")
async def create_loan(loan_in: LoanCreate, current_user: User):
    return await create_tracked_loan(current_user.id, loan_in)


@router.get("")
async def list_loans(current_user: User, include_progress: bool = False):
    cursor = get_database().user_loans.find({"user_id": current_user.id}, {"_id": 0})
    loans = await cursor.to_list(length=None)
    if include_progress:
        rows = {loan["loan_id"]: [] for loan in loans}
        today = datetime.now(IST).date()
        payments = get_database().loan_payments.find(
            {"user_id": current_user.id, "loan_id": {"$in": list(rows)}}
        ).sort("month_number", 1)
        async for payment in payments:
            rows[payment["loan_id"]].append(payment_view(payment, [], today))
        for loan in loans:
            progress = progress_summary(rows[loan["loan_id"]], loan)
            loan["progress"] = {key: progress[key] for key in (
                "next_due_date", "months_paid", "months_remaining", "remaining_principal",
            )}
    return loans


@router.get("/matches")
async def matches(current_user: User, status: Literal[
    "review", "confirmed", "linked", "rejected", "reversed", "undone", "all"
] = "review"):
    return await list_matches(current_user.id, status)


@router.post("/matches/{transaction_id}")
async def decide(transaction_id: str, body: MatchDecision, current_user: User):
    return await decide_match(current_user.id, transaction_id, body)


@router.get("/{loan_id}")
async def get_loan(loan_id: str, current_user: User):
    loan = await find_loan(current_user.id, loan_id)
    return {"loan": loan, "progress": progress_summary(await read_schedule(loan), loan)}


@router.get("/{loan_id}/schedule")
async def get_loan_schedule(loan_id: str, current_user: User):
    return await read_schedule(await find_loan(current_user.id, loan_id))


@router.get("/{loan_id}/payments")
async def payment_history(loan_id: str, current_user: User):
    schedule = await read_schedule(await find_loan(current_user.id, loan_id))
    history = [
        {**entry, "payment_id": row["payment_id"], "month_number": row["month_number"]}
        for row in schedule for entry in row["allocations"]
    ]
    return sorted(history, key=lambda e: str(e.get("recorded_at") or e.get("paid_date") or ""))


@router.post("/{loan_id}/payments/{payment_id}/allocations")
async def allocate(loan_id: str, payment_id: str, body: AllocationCreate, current_user: User):
    loan = await find_loan(current_user.id, loan_id)
    row = await get_payment(loan, payment_id)
    if body.transaction_id:
        await decide_match(current_user.id, body.transaction_id, MatchDecision(
            action="allocate", loan_id=loan_id, payment_id=payment_id, amount=body.amount,
        ))
        row = await get_payment(loan, payment_id)
    else:
        async with owner_write(current_user.id):
            await confirm_payment(loan, row, paise(body.amount), body.paid_date)
    return payment_view(row, await statement_periods(loan), datetime.now(IST).date())


@router.post("/{loan_id}/payments/{payment_id}/allocations/{allocation_id}/reverse")
async def reverse(loan_id: str, payment_id: str, allocation_id: str, current_user: User,
                  body: Reversal | None = None):
    loan = await find_loan(current_user.id, loan_id)
    amount = paise(body.amount) if body and body.amount is not None else None
    row = await reverse_from_tracker(loan, payment_id, allocation_id, amount)
    return payment_view(row, await statement_periods(loan), datetime.now(IST).date())


@router.patch("/{loan_id}/payments/{payment_id}")
async def update_payment(loan_id: str, payment_id: str, update_in: PaymentUpdate, current_user: User):
    """Legacy toggle settles the remainder or reverses all active allocations."""
    loan = await find_loan(current_user.id, loan_id)
    row = await get_payment(loan, payment_id)
    if update_in.paid:
        remaining = paise(settlement(row)["remaining_amount"])
        if remaining:
            async with owner_write(current_user.id):
                await confirm_payment(loan, row, remaining,
                                      day(update_in.paid_date) if update_in.paid_date else None)
    else:
        await reverse_from_tracker(loan, payment_id)
    return {"status": "success"}


@router.post("/{loan_id}/match-payments")
async def match_payments(loan_id: str, current_user: User):
    return await match_transactions_to_loan_payments(current_user.id, loan_id)


@router.patch("/{loan_id}/status")
async def update_loan_status(loan_id: str, update_in: StatusUpdate, current_user: User):
    result = await get_database().user_loans.update_one(
        {"loan_id": loan_id, "user_id": current_user.id},
        {"$set": {"status": update_in.status}, "$currentDate": {"updated_at": True}},
    )
    if not result.matched_count:
        raise HTTPException(404, "Loan not found")
    return {"status": "success"}
