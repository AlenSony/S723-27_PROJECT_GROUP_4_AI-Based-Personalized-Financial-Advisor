"""A report is computed for one authenticated request and never stored."""
import asyncio
import base64
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.encoders import jsonable_encoder

from app.core.security import get_current_user
from app.db.transactions_repository import get_user_transactions
from app.models.user import UserOut
from app.services.individual_tax import StatementScope, TaxRequest
from app.services.tax_analysis import analyse, statement_income
from app.services.tax_report import excel_report, pdf_report

router = APIRouter(prefix="/tax", tags=["tax"])


@router.post("/statement-income")
async def preview_income(request: StatementScope, response: Response,
                         current_user: UserOut = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    rows = await get_user_transactions(current_user.id)
    try:
        return jsonable_encoder(await asyncio.to_thread(statement_income, request, rows))
    except ValueError as exc:
        raise HTTPException(422, "Check the selected year and receipt adjustments.") from exc


@router.post("/analysis")
async def tax_analysis(request: TaxRequest, response: Response,
                       export: Literal["pdf", "xlsx"] | None = None,
                       current_user: UserOut = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    rows = await get_user_transactions(current_user.id)
    try:
        report = await asyncio.to_thread(analyse, request, rows)
    except ValueError as exc:
        raise HTTPException(422, "Check the selected year and receipt adjustments.") from exc
    if not report["totals"]["count"]:
        raise HTTPException(404, "No transactions in this financial year. Choose another year or add a statement.")
    if export:
        data = await asyncio.to_thread(pdf_report if export == "pdf" else excel_report, report)
        return {"content": base64.b64encode(data).decode("ascii")}
    return jsonable_encoder(report)
