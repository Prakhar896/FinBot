import logging

import discord
from discord import app_commands

logger = logging.getLogger("finbot.bot")


class FinBotClient(discord.Client):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        from app.bot.commands import register_commands

        register_commands(self.tree)
        await self.tree.sync()
        logger.info("Slash command tree synced.")

    async def on_ready(self) -> None:
        logger.info("FinBot logged in as %s (id=%s)", self.user, self.user.id if self.user else None)

    async def dm_user(self, discord_id: str, **send_kwargs) -> bool:
        try:
            user = await self.fetch_user(int(discord_id))
            await user.send(**send_kwargs)
            return True
        except (discord.Forbidden, discord.HTTPException, ValueError) as exc:
            logger.warning("Failed to DM user %s: %s", discord_id, exc)
            return False


bot_client = FinBotClient()
