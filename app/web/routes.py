from typing import Literal, Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.api.expenses import create_expense, delete_expense, list_expenses, list_expenses_in_period, update_expense
from app.db import db
from app.models import ExpenseCreateBody, ExpenseUpdateBody
from app.utils.dates import DateUtil
from app.utils.periods import parse_local_datetime

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/web/templates")
templates.env.filters["localdt"] = lambda iso, tz: DateUtil.readable(DateUtil.fromISO(iso), DateUtil.Readable.MEDIUM_24H, tz)

CHANGED_HEADERS = {"HX-Trigger": "expenses-changed, stats-changed"}


def _build_body(model, **kwargs):
    """Construct a request body model outside FastAPI's own validation path
    (these partials build it from Form fields), converting a Pydantic
    ValidationError into the same 400 a JSON caller of /api/expenses would see
    instead of an unhandled 500."""
    try:
        return model(**kwargs)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"])
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field}: {first['msg']}")


@router.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse(request, "dashboard.html", {})


@router.get("/partials/expenses-table", response_class=HTMLResponse)
async def expenses_table_partial(
    request: Request,
    user: dict = Depends(get_current_user),
    start: Optional[str] = None,
    end: Optional[str] = None,
    category: Optional[str] = None,
    currency: Optional[str] = None,
    q: Optional[str] = None,
    sort: Literal["asc", "desc"] = "desc",
) -> HTMLResponse:
    expenses = await list_expenses(
        discord_id=user["discord_id"], start=start, end=end, category=category, currency=currency, q=q, sort=sort
    )
    return templates.TemplateResponse(
        request, "partials/expenses_table.html", {"expenses": expenses, "tz": user["timezone"]}
    )


@router.get("/partials/expenses-period/{granularity}/{date}", response_class=HTMLResponse)
async def expenses_period_partial(
    request: Request,
    granularity: Literal["day", "week", "month", "year"],
    date: str,
    user: dict = Depends(get_current_user),
) -> HTMLResponse:
    expenses = await list_expenses_in_period(granularity=granularity, date=date, user=user)
    return templates.TemplateResponse(
        request, "partials/expenses_table.html", {"expenses": expenses, "tz": user["timezone"]}
    )


@router.post("/partials/expenses")
async def create_expense_partial(
    amount: float = Form(...),
    category: str = Form("General"),
    location: Optional[str] = Form(None),
    currency: Optional[str] = Form(None),
    date: Optional[str] = Form(None),
    time: Optional[str] = Form(None),
    user: dict = Depends(get_current_user),
) -> Response:
    local_dt = parse_local_datetime(date, time, user["timezone"])
    dt_utc_iso = DateUtil.toISO(DateUtil.toTz(local_dt, DateUtil.TZ.UTC))
    body = _build_body(
        ExpenseCreateBody,
        amount=amount, category=category, location=location or None, currency=currency or None, datetime_utc=dt_utc_iso,
    )
    await create_expense(body, user)
    return Response(status_code=204, headers=CHANGED_HEADERS)


@router.patch("/partials/expenses/{expense_id}")
async def update_expense_partial(
    expense_id: str,
    amount: Optional[float] = Form(None),
    category: Optional[str] = Form(None),
    location: Optional[str] = Form(None),
    currency: Optional[str] = Form(None),
    date: Optional[str] = Form(None),
    time: Optional[str] = Form(None),
    user: dict = Depends(get_current_user),
) -> Response:
    dt_utc_iso = None
    if date is not None or time is not None:
        existing = db.get_expense(user["discord_id"], expense_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found.")
        existing_local = DateUtil.toTz(DateUtil.fromISO(existing["datetime_utc"]), user["timezone"])
        local_dt = parse_local_datetime(
            date or existing_local.strftime("%Y-%m-%d"), time or existing_local.strftime("%H:%M"), user["timezone"]
        )
        dt_utc_iso = DateUtil.toISO(DateUtil.toTz(local_dt, DateUtil.TZ.UTC))

    body = _build_body(
        ExpenseUpdateBody, amount=amount, category=category, location=location, currency=currency, datetime_utc=dt_utc_iso
    )
    await update_expense(expense_id, body, user["discord_id"])
    return Response(status_code=204, headers=CHANGED_HEADERS)


@router.delete("/partials/expenses/{expense_id}")
async def delete_expense_partial(expense_id: str, user: dict = Depends(get_current_user)) -> Response:
    await delete_expense(expense_id, user["discord_id"])
    return Response(status_code=204, headers=CHANGED_HEADERS)
