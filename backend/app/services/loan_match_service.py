"""Reconcile statement evidence with the existing instalment allocation ledger."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from bson import ObjectId
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from app.db.mongo import get_database
from app.ml.loan_payment_matcher import (
    avoid_competing_matches, candidate, classify_debit, classify_return, matching_window,
    valid_transaction,
)
from app.ml.loan_tracking import active_amounts, allocations, day, paise, settlement
from app.services.loan_repayments import (
    Money, account_filter, bank_returns, confirm_payment, find_loan, get_payment,
    reverse_payment, save_allocations,
)


class MatchDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["confirm", "reject", "undo", "allocate", "link", "confirm_reversal"]
    loan_id: str | None = None
    payment_id: str | None = None
    allocation_id: str | None = None
    debit_transaction_id: str | None = None
    amount: Money | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=500)


@asynccontextmanager
async def owner_write(user_id):
    """Serialise a user's matching and owner decisions across worker processes.

    A short-lived Mongo lease also works on standalone servers. The ledger
    independently enforces revision and transaction uniqueness on every write.
    """
    locks = get_database().loan_match_locks
    token = str(uuid4())
    for _ in range(200):
        now = datetime.now(timezone.utc)
        try:
            await locks.update_one(
                {"_id": user_id, "expires": {"$lt": now}},
                {"$set": {"token": token, "expires": now + timedelta(minutes=2)}},
                upsert=True,
            )
            break
        except DuplicateKeyError:
            await asyncio.sleep(0.05)
    else:
        raise HTTPException(409, "Another repayment update is in progress")
    try:
        yield
    finally:
        await locks.delete_one({"_id": user_id, "token": token})


async def record(user_id, txn_id, status, reason, **details):
    event = {"status": status, "reason": reason, "at": datetime.now(timezone.utc), **details}
    await get_database().loan_matches.update_one(
        {"_id": txn_id, "user_id": user_id},
        {"$set": event, "$push": {"history": event}}, upsert=True,
    )


async def list_matches(user_id, status):
    db = get_database()
    query = {"user_id": user_id}
    if status != "all":
        query["status"] = status
    decisions = await db.loan_matches.find(query).sort("at", -1).to_list(length=None)
    ids = [d["_id"] for d in decisions]
    fields = ("date", "amount", "is_expense", "account_id", "description", "raw_narration",
              "bank_transaction_id", "bank_reference", "loan_reference", "reversal_of", "category")
    txns = {t["_id"]: {k: t.get(k) for k in fields} async for t in db.transactions.find(
        {"user_id": ObjectId(user_id), "_id": {"$in": ids}}
    )}
    for decision in decisions:
        key = decision.pop("_id")
        decision.update(transaction_id=key, transaction=txns.get(key))
    return decisions


async def debit_decision(loan, row, txn, amount, reason, *, automatic=False, link=None):
    tid = txn["_id"]
    if not txn["is_expense"] or (txn.get("account_id") or "") != (loan.get("repayment_account_id") or ""):
        raise HTTPException(404, "Repayment account debit not found")
    if link:
        entries = allocations(row)
        active = active_amounts(entries)
        target = next((e for e in entries if e["allocation_id"] == link), None)
        if not target or target.get("transaction_id") or link not in active:
            raise HTTPException(409, "Select an active manual payment")
        if active[link] != paise(txn["amount"]) or amount != active[link]:
            raise HTTPException(422, "Debit and manual payment amounts must agree")
        if await get_database().loan_payments.find_one({
            "user_id": loan["user_id"],
            "$or": [{"active_transaction_ids": tid}, {"matched_transaction_id": tid, "paid": True}],
        }):
            raise HTTPException(409, "Debit already allocated")
        target.update(transaction_id=tid, link_reason=reason)
        await save_allocations(row, entries)
        status = "linked"
    else:
        await confirm_payment(loan, row, amount, transaction_id=tid, automatic=automatic, reason=reason)
        status = "confirmed"
    await record(loan["user_id"], tid, status, reason, loan_id=loan["loan_id"],
                 payment_id=row["payment_id"], allocation_id=link or row["allocations"][-1]["allocation_id"],
                 automatic=automatic, amount=amount / 100)


async def apply_return(uid, credit, debit_id, reason, *, automatic=False):
    db = get_database()
    tid = credit["_id"]
    debit = await db.transactions.find_one({
        "_id": debit_id, "user_id": ObjectId(uid), "is_expense": True,
    })
    if (credit["is_expense"] or not debit or day(credit["date"]) < day(debit["date"])
            or (credit.get("account_id") or "") != (debit.get("account_id") or "")):
        raise HTTPException(422, "Choose a prior debit on this credit's account")
    row = await db.loan_payments.find_one({
        "user_id": uid, "$or": [{"active_transaction_ids": debit_id},
                                 {"matched_transaction_id": debit_id, "paid": True}],
    })
    if not row:
        raise HTTPException(409, "Original debit is not allocated")
    entries = allocations(row)
    active = active_amounts(entries)
    target = next((e for e in entries if e.get("transaction_id") == debit_id
                   and e["allocation_id"] in active), None)
    if not target or any(e["credit_transaction_id"] == tid for e in bank_returns(entries)):
        raise HTTPException(409, "Return already recorded or debit no longer active")
    await reverse_payment(row, target["allocation_id"], paise(credit["amount"]),
                          credit_id=tid, reason=reason)
    await record(uid, tid, "reversed", reason, debit_transaction_id=debit_id,
                 loan_id=row["loan_id"], payment_id=row["payment_id"], automatic=automatic,
                 allocation_id=row["allocations"][-1]["allocation_id"], amount=credit["amount"])


async def undo(uid, decision, reason):
    row = await get_payment({"user_id": uid, "loan_id": decision["loan_id"]}, decision["payment_id"])
    entries = allocations(row)
    key = decision["allocation_id"]
    target = next((e for e in entries if e["allocation_id"] == key), None)
    if not target:
        raise HTTPException(409, "The allocation has changed")
    if decision["status"] == "reversed":
        if target not in bank_returns(entries) or target["amount_paise"] > paise(settlement(row)["remaining_amount"]):
            raise HTTPException(409, "Cannot restore this return against the current balance")
        entries.append({"kind": "restore", "allocation_id": str(uuid4()), "undo_return": key,
                        "restores": target["reverses"], "amount_paise": target["amount_paise"],
                        "reason": reason, "recorded_at": datetime.now(timezone.utc)})
        await save_allocations(row, entries)
    elif any(e["reverses"] == key for e in bank_returns(entries)):
        raise HTTPException(409, "Undo the bank return first")
    elif decision["status"] == "linked":
        target.update(transaction_id=None, unlink_reason=reason)
        await save_allocations(row, entries)
    else:
        await reverse_payment(row, key, reason=reason)
    await record(uid, decision["_id"], "undone", reason)


async def reverse_from_tracker(loan, payment_id, allocation_id=None, amount=None):
    """The original payment toggle and reversal API also release match claims."""
    uid = loan["user_id"]
    async with owner_write(uid):
        row = await get_payment(loan, payment_id)
        entries = allocations(row)
        active = active_amounts(entries)
        await reverse_payment(row, allocation_id, amount)
        remaining = active_amounts(allocations(row))
        for entry in entries:
            key = entry["allocation_id"]
            tid = entry.get("transaction_id")
            if tid and key in active and remaining.get(key) != active[key]:
                returned = any(e["reverses"] == key for e in bank_returns(entries))
                status = "undone" if key not in remaining and not returned else (
                    "linked" if entry["source"] == "manual" else "confirmed"
                )
                await record(uid, tid, status, "Owner reversed payment in the loan tracker",
                             loan_id=loan["loan_id"], payment_id=payment_id,
                             allocation_id=key, amount=remaining.get(key, 0) / 100)
        return row


async def decide_match(uid, tid, body: MatchDecision):
    db = get_database()
    async with owner_write(uid):
        txn = await db.transactions.find_one({"user_id": ObjectId(uid), "_id": tid})
        if not txn:
            raise HTTPException(404, "Transaction not found")
        if not valid_transaction(txn):
            raise HTTPException(422, "Invalid transaction date or amount")
        decision = await db.loan_matches.find_one({"_id": tid, "user_id": uid})
        state = decision and decision["status"]
        reason = body.reason or f"Owner decision: {body.action}"
        if body.action == "undo":
            if state == "rejected":
                await record(uid, tid, "review", reason)
            elif state in ("confirmed", "linked", "reversed"):
                await undo(uid, decision, reason)
            else:
                raise HTTPException(409, "No active decision to undo")
        elif state in ("confirmed", "linked", "reversed"):
            raise HTTPException(409, "Transaction already matched")
        elif body.action == "reject":
            if state != "review":
                raise HTTPException(409, "Only a review item can be rejected")
            await record(uid, tid, "rejected", reason)
        elif body.action == "confirm_reversal":
            if not body.debit_transaction_id:
                raise HTTPException(422, "Specify the original debit transaction ID")
            await apply_return(uid, txn, body.debit_transaction_id, reason)
        else:
            if not body.loan_id or not body.payment_id:
                raise HTTPException(422, "Specify a loan and instalment")
            if body.action == "confirm" and not any(
                p["loan_id"] == body.loan_id and p["payment_id"] == body.payment_id
                for p in (decision or {}).get("candidates", [])
            ):
                raise HTTPException(422, "Select a review candidate or use allocate")
            if body.action == "link" and not body.allocation_id:
                raise HTTPException(422, "Specify a manual allocation ID")
            loan = await find_loan(uid, body.loan_id)
            row = await get_payment(loan, body.payment_id)
            amount = paise(body.amount if body.amount is not None else txn["amount"])
            await debit_decision(loan, row, txn, amount, reason,
                                 link=body.allocation_id if body.action == "link" else None)
        return await db.loan_matches.find_one({"user_id": uid, "_id": tid}, {"_id": 0})


async def reconcile(uid, account, *, job_id=None, loan_id=None):
    db = get_database()
    loans = {loan["loan_id"]: loan async for loan in db.user_loans.find(
        {"user_id": uid, "status": {"$ne": "closed"}}
    ) if (loan.get("repayment_account_id") or "") == account}
    result = {"auto_matched": [], "needs_manual_review": [], "reversed": []}
    if not loans:
        return result
    rows = {row["payment_id"]: row async for row in db.loan_payments.find(
        {"user_id": uid, "loan_id": {"$in": list(loans)}}
    )}
    options = [candidate(row, loans[row["loan_id"]]) for row in rows.values()]
    options = [p for p in options if p["remaining_amount"] or p["manual_allocations"]]
    seen = {e["transaction_id"] for row in rows.values() for e in allocations(row)
            if e.get("transaction_id")}
    query = account_filter({"user_id": uid, "repayment_account_id": account})
    if job_id:
        # A return can reference a debit from an earlier statement.
        query["$or"] = [{"source_statement_ids": job_id}, {"_id": {"$in": list(seen)}}]
    txns = [t async for t in db.transactions.find(query) if valid_transaction(t)]
    debits = {t["_id"]: t for t in txns if t["is_expense"]}
    decisions = {d["_id"]: d async for d in db.loan_matches.find(
        {"user_id": uid, "_id": {"$in": [t["_id"] for t in txns]}}, {"history": 0}
    )}
    window = matching_window()

    # Work from one account-wide snapshot, even when invoked from a single
    # loan. Plan before allocating so statement order cannot resolve a tie.
    for debit_phase in (True, False):
        applied = {}
        if not debit_phase:
            for row in rows.values():
                entries = allocations(row)
                active = active_amounts(entries)
                for entry in entries:
                    if entry.get("transaction_id") and entry["allocation_id"] in active:
                        applied[entry["transaction_id"]] = {
                            **candidate(row, loans[row["loan_id"]]),
                            "amount": active[entry["allocation_id"]] / 100,
                        }
        plans = []
        for txn in txns:
            tid = txn["_id"]
            if txn["is_expense"] != debit_phase or tid in seen:
                continue
            if job_id and job_id not in txn.get("source_statement_ids", []):
                continue
            previous = decisions.get(tid)
            if previous:
                if previous["status"] == "review":
                    plans.append((txn, {"auto": False, "reason": previous["reason"],
                                        "candidates": previous["candidates"]}))
                continue
            plan = (classify_debit(txn, loans, options, *window) if debit_phase
                    else classify_return(txn, debits, applied, loans))
            if plan:
                plans.append((txn, plan))
        avoid_competing_matches(plans)
        for txn, plan in plans:
            tid = txn["_id"]
            choices = [p for p in plan["candidates"] if not loan_id or p["loan_id"] == loan_id]
            if loan_id and not choices:
                continue
            if plan["auto"]:
                choice = choices[0]
                payment_id = choice["payment_id"]
                if debit_phase:
                    await debit_decision(loans[choice["loan_id"]], rows[payment_id], txn,
                                         paise(txn["amount"]), plan["reason"], automatic=True)
                    result["auto_matched"].append(payment_id)
                else:
                    await apply_return(uid, txn, choice["debit_transaction_id"], plan["reason"],
                                       automatic=True)
                    result["reversed"].append(payment_id)
            else:
                if tid not in decisions:
                    await record(uid, tid, "review", plan["reason"], candidates=plan["candidates"])
                if job_id:
                    result["needs_manual_review"].append(tid)
                    continue
                for choice in choices:
                    result["needs_manual_review"].append({
                        "payment_id": choice["payment_id"], "candidates": [tid], "reason": plan["reason"],
                    })
    return result


async def match_statement(user_id, account_id, job_id):
    if not await get_database().user_loans.find_one({"user_id": user_id}, {"_id": 1}):
        return {"auto_matched": 0, "needs_manual_review": 0, "reversed": 0}
    async with owner_write(user_id):
        result = await reconcile(user_id, account_id, job_id=job_id)
    return {key: len(value) for key, value in result.items()}


