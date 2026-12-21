import asyncio
import os
from pathlib import Path
import discord
from discord.ext import commands
from dotenv import load_dotenv
import database as db
from keep_alive import start_keep_alive

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
PREFIX = os.getenv("BOT_PREFIX", "?").strip() or "?"
GUILD_ID = os.getenv("GUILD_ID", "").strip()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True


class MythicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=PREFIX, intents=intents)

    async def setup_hook(self) -> None:
        db.init_db()
        cogs_dir = Path(__file__).parent / "cogs"
        for file in sorted(cogs_dir.glob("*.py")):
            if file.name.startswith("_"):
                continue
            await self.load_extension(f"cogs.{file.stem}")
            print(f"[COG] Chargé : cogs.{file.stem}")

               if GUILD_ID.isdigit():
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            print(f"[SYNC] Slash synchronisées uniquement sur {GUILD_ID}")
        else:
            await self.tree.sync()
            print("[SYNC] Slash synchronisées globalement")


    async def on_ready(self) -> None:
        print(f"MythicBot connecté : {self.user} ({self.user.id})")
        db.add_log("BOT_READY", f"Connecté en tant que {self.user}")


async def main() -> None:
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN manquant.")
    start_keep_alive()
    bot = MythicBot()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
