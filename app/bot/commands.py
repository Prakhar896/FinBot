from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import discord
from discord import app_commands

from app.config import settings
from app.db import db
from app.utils.currency import is_valid_currency, search_currencies
from app.utils.dates import DateUtil
from app.utils.periods import parse_local_datetime, parse_period_range

CATEGORY_COLOR = discord.Color.blurple()
ERROR_COLOR = discord.Color.red()

NOT_REGISTERED_MESSAGE = "You need to run `/register` first before using FinBot."


class ConfirmCloseAccountView(discord.ui.View):
    def __init__(self, discord_id: str) -> None:
        super().__init__(timeout=30)
        self.discord_id = discord_id
        self.message: Optional[discord.Message] = None

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.discord_id:
            await interaction.response.send_message("This confirmation isn't for you.", ephemeral=True)
            return False
        return True

    def _disable(self) -> None:
        for child in self.children:
            child.disabled = True

    @discord.ui.button(label="Delete my account", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not await self._guard(interaction):
            return
        await db.delete_account(self.discord_id)
        self._disable()
        await interaction.response.edit_message(
            content="Your FinBot account and all associated data have been permanently deleted.",
            embed=None,
            view=self,
        )
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not await self._guard(interaction):
            return
        self._disable()
        await interaction.response.edit_message(content="Cancelled — your account is unchanged.", embed=None, view=self)
        self.stop()

    async def on_timeout(self) -> None:
        self._disable()
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


def _touch_user_context(interaction: discord.Interaction) -> None:
    """Fire-and-forget refresh of username/DM channel, best-effort only."""
    discord_id = str(interaction.user.id)
    user = db.get_user(discord_id)
    if user is None:
        return
    fields = {}
    if user.get("username") != str(interaction.user.name):
        fields["username"] = str(interaction.user.name)
    channel_id = str(interaction.channel_id) if interaction.channel_id else None
    if channel_id and user.get("last_dm_channel_id") != channel_id:
        fields["last_dm_channel_id"] = channel_id
    if fields:
        interaction.client.loop.create_task(db.upsert_user(discord_id, **fields))


def _require_registered(interaction: discord.Interaction) -> Optional[dict]:
    return db.get_user(str(interaction.user.id))


def _error_embed(message: str) -> discord.Embed:
    return discord.Embed(description=message, color=ERROR_COLOR)


def _format_expense_line(expense: dict, tz: str) -> str:
    dt_local = DateUtil.toTz(DateUtil.fromISO(expense["datetime_utc"]), tz)
    where = f" @ {expense['location']}" if expense.get("location") else ""
    return (
        f"`{expense['id']}` **{expense['amount']:.2f} {expense['currency']}** "
        f"[{expense['category']}]{where} — {DateUtil.readable(dt_local, DateUtil.Readable.MEDIUM_24H)}"
    )


async def currency_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=f"{code} — {name}", value=code)
        for code, name in search_currencies(current)
    ]


async def timezone_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
    needle = current.lower()
    matches = [tz.value for tz in DateUtil.TZ if needle in tz.value.lower()]
    return [app_commands.Choice(name=tz, value=tz) for tz in matches[:25]]


def register_commands(tree: app_commands.CommandTree) -> None:
    install_kwargs = dict(guilds=False, users=True)
    context_kwargs = dict(guilds=False, dms=True, private_channels=False)

    @tree.command(name="register", description="Set up your FinBot profile (currency + timezone).")
    @app_commands.describe(currency="Your preferred currency", timezone="Your local timezone")
    @app_commands.autocomplete(currency=currency_autocomplete, timezone=timezone_autocomplete)
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def register(interaction: discord.Interaction, currency: str, timezone: str) -> None:
        if not is_valid_currency(currency):
            await interaction.response.send_message(embed=_error_embed(f"Unknown currency code: `{currency}`."), ephemeral=True)
            return
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError:
            await interaction.response.send_message(embed=_error_embed(f"Unknown timezone: `{timezone}`."), ephemeral=True)
            return

        discord_id = str(interaction.user.id)
        existing = db.get_user(discord_id)
        registered_at = existing["registered_at"] if existing else DateUtil.toISO(DateUtil.now())

        await db.upsert_user(
            discord_id,
            username=str(interaction.user.name),
            currency=currency.upper(),
            timezone=timezone,
            registered_at=registered_at,
            last_dm_channel_id=str(interaction.channel_id) if interaction.channel_id else None,
        )

        embed = discord.Embed(title="Profile saved", color=CATEGORY_COLOR)
        embed.add_field(name="Currency", value=currency.upper())
        embed.add_field(name="Timezone", value=timezone)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tree.command(name="add", description="Log a new expense.")
    @app_commands.describe(
        amount="Expense amount",
        category="Category (default: General)",
        location="Where the expense happened",
        date="Date, YYYY-MM-DD (default: today)",
        time="Time, HH:MM 24h (default: now)",
        currency="Currency code (default: your profile currency)",
    )
    @app_commands.autocomplete(currency=currency_autocomplete)
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def add(
        interaction: discord.Interaction,
        amount: float,
        category: Optional[str] = None,
        location: Optional[str] = None,
        date: Optional[str] = None,
        time: Optional[str] = None,
        currency: Optional[str] = None,
    ) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return
        _touch_user_context(interaction)

        if amount <= 0:
            await interaction.response.send_message(embed=_error_embed("Amount must be greater than zero."), ephemeral=True)
            return

        currency_code = (currency or user["currency"]).upper()
        if not is_valid_currency(currency_code):
            await interaction.response.send_message(embed=_error_embed(f"Unknown currency code: `{currency_code}`."), ephemeral=True)
            return

        try:
            local_dt = parse_local_datetime(date, time, user["timezone"])
        except ValueError:
            await interaction.response.send_message(
                embed=_error_embed("Invalid date/time. Use `YYYY-MM-DD` for date and `HH:MM` for time."), ephemeral=True
            )
            return

        dt_utc = DateUtil.toTz(local_dt, DateUtil.TZ.UTC)
        now_iso = DateUtil.toISO(DateUtil.now())
        discord_id = str(interaction.user.id)
        expense = await db.add_expense(
            discord_id,
            {
                "amount": round(amount, 2),
                "currency": currency_code,
                "category": category or "General",
                "location": location,
                "datetime_utc": DateUtil.toISO(dt_utc),
                "created_at": now_iso,
                "updated_at": now_iso,
            },
        )

        embed = discord.Embed(title="Expense logged", color=CATEGORY_COLOR)
        embed.add_field(name="ID", value=f"`{expense['id']}`", inline=True)
        embed.add_field(name="Amount", value=f"{expense['amount']:.2f} {expense['currency']}", inline=True)
        embed.add_field(name="Category", value=expense["category"], inline=True)
        if expense.get("location"):
            embed.add_field(name="Location", value=expense["location"], inline=True)
        embed.add_field(name="When", value=DateUtil.readable(local_dt, DateUtil.Readable.MEDIUM_24H), inline=True)
        await interaction.response.send_message(embed=embed)

    @tree.command(name="recent", description="View recent expenses.")
    @app_commands.describe(range="Time range to look back over")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def recent(interaction: discord.Interaction, range: Literal["day", "week", "month"] = "week") -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return
        _touch_user_context(interaction)

        tz = user["timezone"]
        now_local = DateUtil.now(tz)
        today_str = now_local.strftime("%Y-%m-%d")
        if range == "day":
            start_utc, end_utc = parse_period_range("day", today_str, tz)
        elif range == "week":
            iso_year, iso_week, _ = now_local.isocalendar()
            start_utc, end_utc = parse_period_range("week", f"{iso_year}-W{iso_week:02d}", tz)
        else:
            start_utc, end_utc = parse_period_range("month", now_local.strftime("%Y-%m"), tz)

        discord_id = str(interaction.user.id)
        expenses = [
            e
            for e in db.list_expenses(discord_id).values()
            if start_utc <= DateUtil.fromISO(e["datetime_utc"]) < end_utc
        ]
        expenses.sort(key=lambda e: e["datetime_utc"], reverse=True)

        embed = discord.Embed(title=f"Recent expenses ({range})", color=CATEGORY_COLOR)
        if not expenses:
            embed.description = "No expenses in this range."
        else:
            lines = [_format_expense_line(e, tz) for e in expenses[:25]]
            embed.description = "\n".join(lines)
            if len(expenses) > 25:
                embed.set_footer(text=f"Showing 25 of {len(expenses)} expenses.")
        await interaction.response.send_message(embed=embed)

    @tree.command(name="mtd", description="Month-to-date spending summary.")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def mtd(interaction: discord.Interaction) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return
        _touch_user_context(interaction)

        tz = user["timezone"]
        now_local = DateUtil.now(tz)
        start_utc, end_utc = parse_period_range("month", now_local.strftime("%Y-%m"), tz)

        discord_id = str(interaction.user.id)
        expenses = [
            e
            for e in db.list_expenses(discord_id).values()
            if start_utc <= DateUtil.fromISO(e["datetime_utc"]) < end_utc
        ]

        totals_by_currency: dict[str, float] = {}
        by_category: dict[str, dict[str, float]] = {}
        for e in expenses:
            totals_by_currency[e["currency"]] = totals_by_currency.get(e["currency"], 0) + e["amount"]
            cat_bucket = by_category.setdefault(e["category"], {})
            cat_bucket[e["currency"]] = cat_bucket.get(e["currency"], 0) + e["amount"]

        embed = discord.Embed(title=f"Month-to-date — {now_local.strftime('%B %Y')}", color=CATEGORY_COLOR)
        if not totals_by_currency:
            embed.description = "No expenses so far this month."
        else:
            embed.add_field(
                name="Total",
                value="\n".join(f"{amt:.2f} {cur}" for cur, amt in sorted(totals_by_currency.items())),
                inline=False,
            )
            for category, cur_totals in sorted(by_category.items()):
                embed.add_field(
                    name=category,
                    value="\n".join(f"{amt:.2f} {cur}" for cur, amt in sorted(cur_totals.items())),
                    inline=True,
                )
        await interaction.response.send_message(embed=embed)

    @tree.command(name="profile", description="View or update your currency/timezone.")
    @app_commands.describe(currency="New preferred currency", timezone="New timezone")
    @app_commands.autocomplete(currency=currency_autocomplete, timezone=timezone_autocomplete)
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def profile(
        interaction: discord.Interaction, currency: Optional[str] = None, timezone: Optional[str] = None
    ) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return

        fields = {}
        if currency is not None:
            if not is_valid_currency(currency):
                await interaction.response.send_message(embed=_error_embed(f"Unknown currency code: `{currency}`."), ephemeral=True)
                return
            fields["currency"] = currency.upper()
        if timezone is not None:
            try:
                ZoneInfo(timezone)
            except ZoneInfoNotFoundError:
                await interaction.response.send_message(embed=_error_embed(f"Unknown timezone: `{timezone}`."), ephemeral=True)
                return
            fields["timezone"] = timezone

        if fields:
            user = await db.upsert_user(str(interaction.user.id), **fields)

        embed = discord.Embed(title="Your FinBot profile", color=CATEGORY_COLOR)
        embed.add_field(name="Currency", value=user["currency"])
        embed.add_field(name="Timezone", value=user["timezone"])
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tree.command(name="edit", description="Edit an existing expense by ID.")
    @app_commands.describe(
        id="The expense's short ID",
        amount="New amount",
        category="New category",
        location="New location",
        date="New date, YYYY-MM-DD",
        time="New time, HH:MM 24h",
        currency="New currency code",
    )
    @app_commands.autocomplete(currency=currency_autocomplete)
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def edit(
        interaction: discord.Interaction,
        id: str,
        amount: Optional[float] = None,
        category: Optional[str] = None,
        location: Optional[str] = None,
        date: Optional[str] = None,
        time: Optional[str] = None,
        currency: Optional[str] = None,
    ) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return

        discord_id = str(interaction.user.id)
        existing = db.get_expense(discord_id, id)
        if existing is None:
            await interaction.response.send_message(embed=_error_embed(f"No expense found with ID `{id}`."), ephemeral=True)
            return

        fields: dict = {}
        if amount is not None:
            if amount <= 0:
                await interaction.response.send_message(embed=_error_embed("Amount must be greater than zero."), ephemeral=True)
                return
            fields["amount"] = round(amount, 2)
        if category is not None:
            fields["category"] = category
        if location is not None:
            fields["location"] = location
        if currency is not None:
            if not is_valid_currency(currency):
                await interaction.response.send_message(embed=_error_embed(f"Unknown currency code: `{currency}`."), ephemeral=True)
                return
            fields["currency"] = currency.upper()
        if date is not None or time is not None:
            existing_local = DateUtil.toTz(DateUtil.fromISO(existing["datetime_utc"]), user["timezone"])
            try:
                new_local = parse_local_datetime(
                    date or existing_local.strftime("%Y-%m-%d"),
                    time or existing_local.strftime("%H:%M"),
                    user["timezone"],
                )
            except ValueError:
                await interaction.response.send_message(
                    embed=_error_embed("Invalid date/time. Use `YYYY-MM-DD` for date and `HH:MM` for time."), ephemeral=True
                )
                return
            fields["datetime_utc"] = DateUtil.toISO(DateUtil.toTz(new_local, DateUtil.TZ.UTC))

        if not fields:
            await interaction.response.send_message(embed=_error_embed("Nothing to update."), ephemeral=True)
            return

        fields["updated_at"] = DateUtil.toISO(DateUtil.now())
        updated = await db.update_expense(discord_id, id, fields)

        embed = discord.Embed(title="Expense updated", color=CATEGORY_COLOR, description=_format_expense_line(updated, user["timezone"]))
        await interaction.response.send_message(embed=embed)

    @tree.command(name="delete", description="Delete an expense by ID.")
    @app_commands.describe(id="The expense's short ID")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def delete(interaction: discord.Interaction, id: str) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return

        discord_id = str(interaction.user.id)
        deleted = await db.delete_expense(discord_id, id)
        if not deleted:
            await interaction.response.send_message(embed=_error_embed(f"No expense found with ID `{id}`."), ephemeral=True)
            return
        await interaction.response.send_message(embed=discord.Embed(description=f"Deleted expense `{id}`.", color=CATEGORY_COLOR))

    @tree.command(name="dashboard", description="Get a link to the FinBot web dashboard.")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def dashboard_command(interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="FinBot Dashboard",
            description=f"[Open the dashboard]({settings.base_url})\n\nLog in there with your Discord username — you'll get a one-time code via DM.",
            color=CATEGORY_COLOR,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @tree.command(name="close-account", description="Permanently delete your FinBot account and all your expense data.")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def close_account(interaction: discord.Interaction) -> None:
        user = _require_registered(interaction)
        if user is None:
            await interaction.response.send_message(embed=_error_embed(NOT_REGISTERED_MESSAGE), ephemeral=True)
            return

        discord_id = str(interaction.user.id)
        expense_count = len(db.list_expenses(discord_id))
        embed = discord.Embed(
            title="Delete your FinBot account?",
            description=(
                f"This permanently deletes your profile and all **{expense_count}** logged expense(s), "
                "and signs you out of the dashboard everywhere. This cannot be undone."
            ),
            color=ERROR_COLOR,
        )
        view = ConfirmCloseAccountView(discord_id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        view.message = await interaction.original_response()

    @tree.command(name="help", description="List all FinBot commands.")
    @app_commands.allowed_installs(**install_kwargs)
    @app_commands.allowed_contexts(**context_kwargs)
    async def help_command(interaction: discord.Interaction) -> None:
        embed = discord.Embed(title="FinBot commands", color=CATEGORY_COLOR)
        embed.add_field(name="/register", value="Set your currency + timezone (do this first).", inline=False)
        embed.add_field(name="/add", value="Log a new expense.", inline=False)
        embed.add_field(name="/recent", value="View recent expenses (day/week/month).", inline=False)
        embed.add_field(name="/mtd", value="Month-to-date spending summary.", inline=False)
        embed.add_field(name="/profile", value="View or update your currency/timezone.", inline=False)
        embed.add_field(name="/edit", value="Edit an expense by ID.", inline=False)
        embed.add_field(name="/delete", value="Delete an expense by ID.", inline=False)
        embed.add_field(name="/dashboard", value="Get a link to the web dashboard.", inline=False)
        embed.add_field(name="/close-account", value="Permanently delete your account and all your data.", inline=False)
        embed.add_field(name="Dashboard", value="Log in at the FinBot dashboard with your Discord username for charts and bulk editing.", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)
