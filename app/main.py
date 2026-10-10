import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.auth import me_router, router as auth_router
from app.api.expenses import router as expenses_router
from app.api.stats import router as stats_router
from app.bot.client import bot_client
from app.config import settings
from app.db import db
from app.utils.rate_limit import limiter
from app.web.routes import router as web_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("finbot.main")

PURGE_INTERVAL_SECONDS = 15 * 60


async def _purge_loop() -> None:
    while True:
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)
        try:
            await db.purge_expired_auth()
        except Exception:
            logger.exception("Periodic auth purge failed.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.init()

    bot_task = asyncio.create_task(bot_client.start(settings.discord_bot_token))
    purge_task = asyncio.create_task(_purge_loop())

    yield

    purge_task.cancel()
    await bot_client.close()
    for task in (bot_task, purge_task):
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass


app = FastAPI(title="FinBot", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.mount("/static", StaticFiles(directory="app/web/static"), name="static")

app.include_router(web_router)
app.include_router(auth_router)
app.include_router(me_router)
app.include_router(expenses_router)
app.include_router(stats_router)
