"""Read-only, account-scoped SIP shortlist using the cached public snapshot."""
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.routes.investment_plan import get_plan
from app.core.security import get_current_user
from app.db.mongo import get_database
from app.db.monthly_summaries_repository import get_monthly_summaries
from app.db.risk_profile_repository import get_current_risk_profile
from app.models.user import UserOut
from app.services.fund_data import SNAPSHOT, today_ist
from app.services.fund_history import HistoryRequest, backtest, catalogue
from app.services.fund_recommendations import recommend_funds

router = APIRouter(prefix="/mutual-funds", tags=["mutual-funds"])


@router.get("/recommendations")
async def recommendations(response: Response, current_user: UserOut = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    profile, summaries, saved, snapshot = await asyncio.gather(
        get_current_risk_profile(current_user.id),
        get_monthly_summaries(current_user.id),
        get_plan(current_user),
        get_database().fund_snapshots.find_one({"_id": SNAPSHOT}, {"series": 0}),
    )
    return recommend_funds(profile, summaries, saved.plan, snapshot, today_ist())


@router.get("/catalogue", dependencies=[Depends(get_current_user)])
async def fund_catalogue():
    snapshot = await get_database().fund_snapshots.find_one({"_id": SNAPSHOT}, {"series": 0})
    return {"funds": catalogue(snapshot, today_ist())}


@router.post("/history", dependencies=[Depends(get_current_user)])
async def fund_history(request: HistoryRequest):
    projection = {"funds": 1, "updated": 1, **{f"series.{code}": 1 for code in request.codes}}
    snapshot = await get_database().fund_snapshots.find_one({"_id": SNAPSHOT}, projection)
    try:
        return backtest(snapshot, today_ist(), request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
