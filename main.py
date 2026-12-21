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
GUILD_ID_RAW = os.getenv("GUILD_ID", "").strip()


class MythicBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        cogs_dir = Path(__file__).parent / "cogs"
        for file in sorted(cogs_dir.glob("*.py")):
            if file.stem.startswith("_"):
                continue
            ext = f"cogs.{file.stem}"
            try:
                await self.load_extension(ext)
                print(f"[COG] Charge : {ext}")
            except Exception as exc:
                print(f"[COG] ERREUR {ext} : {exc}")
                db.add_log("COG_ERROR", f"{ext} : {exc}")

        if GUILD_ID_RAW.isdigit():
            guild = discord.Object(id=int(GUILD_ID_RAW))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self):
        print(f"MythicBot connecte : {self.user} (ID: {self.user.id})")


async def main():
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN manquante dans les variables d'environnement.")
    db.init_db()
    start_keep_alive()
    bot = MythicBot()
    await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
