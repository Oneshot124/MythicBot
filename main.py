import asyncio
import os
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

import database as db
from keep_alive import set_bot_status, start_keep_alive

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
                print(f"[COG] Chargé : {ext}")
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
        set_bot_status(
            online=True,
            bot_name=str(self.user),
            bot_id=self.user.id if self.user else None,
            guilds=len(self.guilds),
        )
        db.add_log("BOT_ONLINE", f"Connecté sur {len(self.guilds)} serveur(s)")
        print(f"MythicBot connecté : {self.user}")


async def main():
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN manquante.")
    db.init_db()
    start_keep_alive()
    bot = MythicBot()
    try:
        await bot.start(TOKEN)
    finally:
        set_bot_status(online=False)


if __name__ == "__main__":
    asyncio.run(main())
