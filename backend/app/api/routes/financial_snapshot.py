from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_user
from app.ml.loan_tracking import IST
from app.models.user import UserOut
from app.schemas.financial_snapshot import FinancialSnapshot

try:
    from app.services.financial_snapshot import get_financial_snapshot
except ModuleNotFoundError as exc:
    if exc.name != "app.services.financial_snapshot":
        raise
    get_financial_snapshot = None

router = APIRouter(tags=["financial-snapshot"])


@router.get("/api/v1/financial-snapshot", response_model=FinancialSnapshot,
            responses={503: {"description": "Financial snapshot service unavailable"}},
            response_model_exclude_none=False)
async def financial_snapshot(
    current_user: Annotated[UserOut, Depends(get_current_user)],
    as_of: date,
    account_id: Annotated[list[str] | None, Query(
        description="Repeat for each account. Omit for all. Empty selects the default account."
    )] = None,
    tax_reserve: Annotated[Decimal, Query(ge=0, max_digits=14, decimal_places=2)] = Decimal("0.00"),
):
    """Read calendar month-to-date cash activity through as_of, inclusive (IST)."""
    if as_of > datetime.now(IST).date() or as_of == date.min:
        raise HTTPException(422, "Choose a valid date through today")
    if get_financial_snapshot is None:
        raise HTTPException(503, "Financial snapshot service unavailable")
    return await get_financial_snapshot(current_user.id, as_of, account_id, tax_reserve)
