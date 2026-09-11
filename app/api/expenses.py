from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_discord_id, get_current_user
from app.db import db
from app.models import (
    BulkResultResponse,
    ExpenseCreateBody,
    ExpenseResponse,
    ExpenseUpdateBody,
    PeriodBulkUpdateBody,
)
from app.utils.currency import is_valid_currency
from app.utils.dates import DateUtil
from app.utils.periods import GRANULARITIES, parse_date_bound, parse_period_range

router = APIRouter(prefix="/api/expenses", tags=["expenses"])


def _sorted(expenses: list[dict], descending: bool = True) -> list[dict]:
    return sorted(expenses, key=lambda e: e["datetime_utc"], reverse=descending)


@router.get("", response_model=list[ExpenseResponse])
async def list_expenses(
    discord_id: str = Depends(get_current_discord_id),
    start: Optional[str] = Query(default=None, description="ISO-8601 UTC datetime, inclusive lower bound"),
    end: Optional[str] = Query(default=None, description="ISO-8601 UTC datetime, exclusive upper bound"),
    category: Optional[str] = None,
    currency: Optional[str] = None,
    q: Optional[str] = Query(default=None, description="Case-insensitive substring search on location"),
    sort: Literal["asc", "desc"] = "desc",
) -> list[dict]:
    # Filter-form fields arrive as "" (not absent) when left blank, since they're
    # named inputs on a submitted form — treat blank the same as omitted.
    category = category or None
    currency = currency or None
    start_dt = parse_date_bound(start)
    end_dt = parse_date_bound(end, bump_if_date_only=True)
    needle = q.lower() if q else None

    results = []
    for expense in db.list_expenses(discord_id).values():
        dt = DateUtil.fromISO(expense["datetime_utc"])
        if start_dt is not None and dt < start_dt:
            continue
        if end_dt is not None and dt >= end_dt:
            continue
        if category is not None and expense["category"] != category:
            continue
        if currency is not None and expense["currency"] != currency.upper():
            continue
        if needle is not None and needle not in (expense.get("location") or "").lower():
            continue
        results.append(expense)

    return _sorted(results, descending=(sort == "desc"))


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
async def create_expense(body: ExpenseCreateBody, user: dict = Depends(get_current_user)) -> dict:
    currency_code = (body.currency or user["currency"]).upper()
    if not is_valid_currency(currency_code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown currency code: {currency_code}")

    now_iso = DateUtil.toISO(DateUtil.now())
    return await db.add_expense(
        user["discord_id"],
        {
            "amount": round(body.amount, 2),
            "currency": currency_code,
            "category": body.category or "General",
            "location": body.location,
            "datetime_utc": body.datetime_utc or now_iso,
            "created_at": now_iso,
            "updated_at": now_iso,
        },
    )


@router.get("/period/{granularity}/{date}", response_model=list[ExpenseResponse])
async def list_expenses_in_period(
    granularity: Literal["day", "week", "month", "year"],
    date: str,
    user: dict = Depends(get_current_user),
) -> list[dict]:
    start_utc, end_utc = _parse_period_or_400(granularity, date, user["timezone"])
    results = [
        e
        for e in db.list_expenses(user["discord_id"]).values()
        if start_utc <= DateUtil.fromISO(e["datetime_utc"]) < end_utc
    ]
    return _sorted(results)


@router.patch("/period/{granularity}/{date}", response_model=BulkResultResponse)
async def bulk_update_period(
    granularity: Literal["day", "week", "month", "year"],
    date: str,
    body: PeriodBulkUpdateBody,
    user: dict = Depends(get_current_user),
) -> dict:
    start_utc, end_utc = _parse_period_or_400(granularity, date, user["timezone"])
    fields = {}
    if body.category is not None:
        fields["category"] = body.category
    if body.currency is not None:
        if not is_valid_currency(body.currency):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown currency code: {body.currency}")
        fields["currency"] = body.currency.upper()
    if not fields:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update.")
    fields["updated_at"] = DateUtil.toISO(DateUtil.now())

    ids = [
        e["id"]
        for e in db.list_expenses(user["discord_id"]).values()
        if start_utc <= DateUtil.fromISO(e["datetime_utc"]) < end_utc
    ]
    affected = await db.bulk_update_expenses(user["discord_id"], ids, fields)
    return {"affected": affected}


@router.delete("/period/{granularity}/{date}", response_model=BulkResultResponse)
async def bulk_delete_period(
    granularity: Literal["day", "week", "month", "year"],
    date: str,
    user: dict = Depends(get_current_user),
) -> dict:
    start_utc, end_utc = _parse_period_or_400(granularity, date, user["timezone"])
    ids = [
        e["id"]
        for e in db.list_expenses(user["discord_id"]).values()
        if start_utc <= DateUtil.fromISO(e["datetime_utc"]) < end_utc
    ]
    affected = await db.bulk_delete_expenses(user["discord_id"], ids)
    return {"affected": affected}


@router.get("/{expense_id}", response_model=ExpenseResponse)
async def get_expense(expense_id: str, discord_id: str = Depends(get_current_discord_id)) -> dict:
    expense = db.get_expense(discord_id, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found.")
    return expense


@router.patch("/{expense_id}", response_model=ExpenseResponse)
async def update_expense(expense_id: str, body: ExpenseUpdateBody, discord_id: str = Depends(get_current_discord_id)) -> dict:
    if db.get_expense(discord_id, expense_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found.")

    fields = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    if "currency" in fields:
        if not is_valid_currency(fields["currency"]):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown currency code: {fields['currency']}")
        fields["currency"] = fields["currency"].upper()
    if "amount" in fields:
        fields["amount"] = round(fields["amount"], 2)
    if not fields:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update.")
    fields["updated_at"] = DateUtil.toISO(DateUtil.now())

    return await db.update_expense(discord_id, expense_id, fields)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(expense_id: str, discord_id: str = Depends(get_current_discord_id)) -> None:
    if not await db.delete_expense(discord_id, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found.")


def _parse_period_or_400(granularity: str, date: str, tz: str):
    if granularity not in GRANULARITIES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown granularity: {granularity}")
    try:
        return parse_period_range(granularity, date, tz)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
