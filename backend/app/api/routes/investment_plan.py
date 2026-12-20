"""Account-scoped planning preferences. Saving a scenario never places orders.

Only user inputs are persisted; allocations and affordability are recalculated
from current recommendations by the client, never restored as financial facts.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.models.user import UserOut

router = APIRouter(prefix="/investment-plan", tags=["investment-plan"])


class PlanPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)

    monthly_budget: float | None = Field(None, ge=0, le=100_000_000)
    goal_name: str = Field("Custom scenario", min_length=1, max_length=80)
    target_amount: float | None = Field(None, gt=0, le=10_000_000_000)
    initial_amount: float = Field(0, ge=0, le=1_000_000_000)
    monthly_sip: float = Field(0, ge=0, le=100_000_000)
    months: int = Field(60, ge=1, le=600, strict=True)
    annual_return_pct: float = Field(0, ge=-20, le=30)
    monthly_income: float | None = Field(None, gt=0, le=100_000_000)
    annual_income_growth_pct: float = Field(0, ge=0, le=30)
    reminder_day: int | None = Field(None, ge=1, le=28, strict=True)


class SavedPlan(PlanPreferences):
    updated_at: datetime

    @field_validator("updated_at")
    @classmethod
    def utc_milliseconds(cls, value: datetime) -> datetime:
        # MongoDB stores UTC datetimes at millisecond precision and may return
        # naive values. Keep save and load responses identical and timezone-safe.
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        value = value.astimezone(timezone.utc)
        return value.replace(microsecond=(value.microsecond // 1000) * 1000)


class PlanResponse(BaseModel):
    plan: SavedPlan | None = None


@router.get("", response_model=PlanResponse)
async def get_plan(current_user: UserOut = Depends(get_current_user)):
    doc = await get_database()["investment_plans"].find_one({"_id": str(current_user.id)})
    if not doc:
        return PlanResponse()
    return PlanResponse(plan=SavedPlan(**{key: value for key, value in doc.items() if key != "_id"}))


@router.post("", response_model=PlanResponse)
async def save_plan(preferences: PlanPreferences, current_user: UserOut = Depends(get_current_user)):
    saved = SavedPlan(**preferences.model_dump(), updated_at=datetime.now(timezone.utc))
    # The authenticated ID is also the unique key, preventing duplicate plans
    # and disallowing client-selected ownership.
    await get_database()["investment_plans"].update_one(
        {"_id": str(current_user.id)}, {"$set": saved.model_dump()}, upsert=True,
    )
    return PlanResponse(plan=saved)
