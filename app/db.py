import asyncio
import logging
from typing import Any, Callable, Optional

from app.config import settings
from app.dataserver_client import CloudFragment
from app.utils.dates import DateUtil
from app.utils.ids import generate_expense_id

logger = logging.getLogger("finbot.db")


def _empty_schema() -> dict:
    return {"users": {}, "expenses": {}, "otps": {}, "sessions": {}}


class Database:
    """
    In-memory cache of the single DataServer fragment, guarded by one asyncio.Lock.
    This process is the sole writer, so reads are served from the cache; every
    mutation read-modify-writes the *entire* document, per DataServer's flat
    document-store model.
    """

    def __init__(self) -> None:
        self.fragment = CloudFragment(
            apiKey=settings.dataserver_api_key,
            fragmentID=settings.dataserver_fragment_id,
            secret=settings.dataserver_secret,
            url=settings.dataserver_url,
        )
        self.lock = asyncio.Lock()
        self.data: dict = _empty_schema()

    async def init(self) -> None:
        async with self.lock:
            result = await asyncio.to_thread(self.fragment.read)
            if isinstance(result, str) and result.startswith("ERROR"):
                logger.warning("Fragment read failed (%s); starting from an empty document.", result)
                self.data = _empty_schema()
            else:
                self.data = result or _empty_schema()
                for key in ("users", "expenses", "otps", "sessions"):
                    self.data.setdefault(key, {})

    async def _write_locked(self) -> None:
        result = await asyncio.to_thread(self.fragment.write, self.data)
        if isinstance(result, str) and result.startswith("ERROR"):
            raise RuntimeError(f"DataServer write failed: {result}")

    async def mutate(self, fn: Callable[[dict], Any], skip_if_unchanged: bool = False) -> Any:
        async with self.lock:
            result = fn(self.data)
            if skip_if_unchanged and not result:
                return result
            await self._write_locked()
            return result

    # -- users --------------------------------------------------------------

    def get_user(self, discord_id: str) -> Optional[dict]:
        return self.data["users"].get(discord_id)

    def get_user_by_username(self, username: str) -> Optional[dict]:
        target = username.casefold()
        for user in self.data["users"].values():
            if user.get("username", "").casefold() == target:
                return user
        return None

    async def upsert_user(self, discord_id: str, **fields) -> dict:
        def _m(data: dict) -> dict:
            user = data["users"].setdefault(discord_id, {"discord_id": discord_id})
            user.update(fields)
            return user

        return await self.mutate(_m)

    async def delete_account(self, discord_id: str) -> None:
        """Wipe every trace of a user: profile, all expenses, any pending OTP,
        and any active sessions (sessions are keyed by token, not discord_id)."""

        def _m(data: dict) -> None:
            data["users"].pop(discord_id, None)
            data["expenses"].pop(discord_id, None)
            data["otps"].pop(discord_id, None)
            for token in [t for t, s in data["sessions"].items() if s.get("discord_id") == discord_id]:
                del data["sessions"][token]

        await self.mutate(_m)

    # -- expenses -------------------------------------------------------------

    def list_expenses(self, discord_id: str) -> dict[str, dict]:
        return self.data["expenses"].get(discord_id, {})

    def get_expense(self, discord_id: str, expense_id: str) -> Optional[dict]:
        return self.data["expenses"].get(discord_id, {}).get(expense_id)

    async def add_expense(self, discord_id: str, fields: dict) -> dict:
        def _m(data: dict) -> dict:
            bucket = data["expenses"].setdefault(discord_id, {})
            expense_id = generate_expense_id(bucket.keys())
            expense = {"id": expense_id, **fields}
            bucket[expense_id] = expense
            return expense

        return await self.mutate(_m)

    async def update_expense(self, discord_id: str, expense_id: str, fields: dict) -> Optional[dict]:
        def _m(data: dict) -> Optional[dict]:
            bucket = data["expenses"].get(discord_id, {})
            expense = bucket.get(expense_id)
            if expense is not None:
                expense.update(fields)
            return expense

        return await self.mutate(_m)

    async def delete_expense(self, discord_id: str, expense_id: str) -> bool:
        def _m(data: dict) -> bool:
            bucket = data["expenses"].get(discord_id, {})
            if expense_id in bucket:
                del bucket[expense_id]
                return True
            return False

        return await self.mutate(_m)

    async def bulk_update_expenses(self, discord_id: str, expense_ids: list[str], fields: dict) -> int:
        def _m(data: dict) -> int:
            bucket = data["expenses"].get(discord_id, {})
            count = 0
            for expense_id in expense_ids:
                if expense_id in bucket:
                    bucket[expense_id].update(fields)
                    count += 1
            return count

        return await self.mutate(_m, skip_if_unchanged=True)

    async def bulk_delete_expenses(self, discord_id: str, expense_ids: list[str]) -> int:
        def _m(data: dict) -> int:
            bucket = data["expenses"].get(discord_id, {})
            count = 0
            for expense_id in expense_ids:
                if expense_id in bucket:
                    del bucket[expense_id]
                    count += 1
            return count

        return await self.mutate(_m, skip_if_unchanged=True)

    # -- otps -----------------------------------------------------------------

    def get_otp(self, discord_id: str) -> Optional[dict]:
        return self.data["otps"].get(discord_id)

    async def set_otp(self, discord_id: str, code: str, expires_at_iso: str) -> None:
        def _m(data: dict) -> None:
            data["otps"][discord_id] = {"code": code, "expires_at": expires_at_iso}

        await self.mutate(_m)

    async def clear_otp(self, discord_id: str) -> None:
        def _m(data: dict) -> bool:
            return data["otps"].pop(discord_id, None) is not None

        await self.mutate(_m, skip_if_unchanged=True)

    # -- sessions ---------------------------------------------------------------

    def get_session(self, token: str) -> Optional[dict]:
        return self.data["sessions"].get(token)

    async def create_session(self, token: str, discord_id: str, expires_at_iso: str) -> None:
        def _m(data: dict) -> None:
            data["sessions"][token] = {"discord_id": discord_id, "expires_at": expires_at_iso}

        await self.mutate(_m)

    async def delete_session(self, token: str) -> None:
        def _m(data: dict) -> bool:
            return data["sessions"].pop(token, None) is not None

        await self.mutate(_m, skip_if_unchanged=True)

    # -- housekeeping -------------------------------------------------------

    async def purge_expired_auth(self) -> bool:
        def _m(data: dict) -> bool:
            now = DateUtil.now()
            changed = False
            for token in [t for t, s in data["sessions"].items() if DateUtil.fromISO(s["expires_at"]) <= now]:
                del data["sessions"][token]
                changed = True
            for discord_id in [d for d, o in data["otps"].items() if DateUtil.fromISO(o["expires_at"]) <= now]:
                del data["otps"][discord_id]
                changed = True
            return changed

        return await self.mutate(_m, skip_if_unchanged=True)


db = Database()
