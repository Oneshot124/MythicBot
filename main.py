import asyncio
import os
from pathlib import Path
import discord
from discord.ext import commands
from dotenv import load_dotenv
from keep_alive import start_keep_alive

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
PREFIX = os.getenv("BOT_PREFIX", "?").strip() or "?"
GUILD_ID_RAW = os.getenv("GUILD_ID", "").strip()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True


class MythicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=PREFIX, intents=intents)

    async def setup_hook(self) -> None:
        cogs_dir = Path(__file__).parent / "cogs"
        for file in sorted(cogs_dir.glob("*.py")):
            if file.name.startswith("_"):
                continue
            ext = f"cogs.{file.stem}"
            await self.load_extension(ext)

        if GUILD_ID_RAW.isdigit():
            guild = discord.Object(id=int(GUILD_ID_RAW))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self) -> None:
        print(f"Connecté en tant que {self.user} (ID: {self.user.id})")


async def main() -> None:
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN manquant dans l'environnement.")
    start_keep_alive()
    bot = MythicBot()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
