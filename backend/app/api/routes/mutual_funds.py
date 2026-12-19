"""Account-scoped SIP shortlist, historical comparisons and manual holdings."""
from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.security import get_current_user
from app.db.mongo import get_database
from app.models.user import UserOut
from app.services.fund_data import SCHEMES, SNAPSHOT, today_ist
from app.services.fund_history import HistoryRequest, backtest, catalogue
from app.services.fund_monitor import (
    Holding, account_monitor, recommendations_with_status, remove_holding, save_holding,
)

router = APIRouter(prefix="/mutual-funds", tags=["mutual-funds"])


@router.get("/recommendations")
async def recommendations(response: Response, current_user: UserOut = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return await recommendations_with_status(current_user.id)


@router.get("/holdings")
async def holdings(response: Response, current_user: UserOut = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    return await account_monitor(current_user.id)


@router.post("/holdings")
async def update_holding(holding: Holding, current_user: UserOut = Depends(get_current_user)):
    await save_holding(current_user.id, holding)
    return {"saved": True}


@router.delete("/holdings/{code}")
async def delete_holding(code: int, current_user: UserOut = Depends(get_current_user)):
    if code not in SCHEMES:
        raise HTTPException(422, "Unknown fund code")
    await remove_holding(current_user.id, code)
    return {"removed": True}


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
