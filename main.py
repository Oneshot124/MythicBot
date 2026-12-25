import os
import discord
from discord.ext import commands

import database as db
from keep_alive import set_bot_status, start_keep_alive

EXTENSIONS = (
    "cogs.moderation",
    "cogs.niveaux",
    "cogs.roles_setup",
    "cogs.salons",
)

db.init_db()

# Format : ID:Pseudo:MotDePasse (ou ID:Pseudo:MotDePasse:staff)
raw_panel_users = os.getenv("PANEL_USERS", "").strip()
if raw_panel_users:
    for entry in raw_panel_users.split("|"):
        parts = [p.strip() for p in entry.split(":")]
        if len(parts) >= 3 and parts[0].isdigit() and len(parts[2]) >= 6:
            db.upsert_panel_account(int(parts[0]), parts[1] or parts[0], parts[2], "staff")

start_keep_alive()

intents = discord.Intents.default()
intents.members = True
intents.message_content = True


class MythicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self) -> None:
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            print(f"[COG] Chargé : {ext}")

        guild_raw = os.getenv("GUILD_ID", "").strip()
        if guild_raw.isdigit():
            guild = discord.Object(id=int(guild_raw))
            self.tree.copy_global_to(guild=guild)
            synced_guild = await self.tree.sync(guild=guild)
            print(f"[SYNC] Guild {guild.id} : {[c.name for c in synced_guild]}")
        else:
            synced_global = await self.tree.sync()
            print(f"[SYNC] Global : {[c.name for c in synced_global]}")


bot = MythicBot()


@bot.event
async def on_ready():
    set_bot_status(
        online=True,
        bot_name=bot.user.name if bot.user else "MythicBot",
        bot_id=bot.user.id if bot.user else None,
        guilds=len(bot.guilds),
    )
    print(f"[READY] Connecté en tant que {bot.user} ({len(bot.guilds)} serveur(s))")


token = os.getenv("DISCORD_TOKEN", "").strip()
if token:
    bot.run(token)
