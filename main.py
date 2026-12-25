import os
import discord
from discord.ext import commands

import database as db
from keep_alive import set_bot_status, start_keep_alive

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
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    set_bot_status(
        online=True,
        bot_name=bot.user.name if bot.user else "MythicBot",
        bot_id=bot.user.id if bot.user else None,
        guilds=len(bot.guilds),
    )
    await bot.tree.sync()


token = os.getenv("DISCORD_TOKEN", "").strip()
if token:
    bot.run(token)
