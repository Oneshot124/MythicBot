import os
import discord
from discord.ext import commands

import database as db
from keep_alive import set_bot_status, start_keep_alive

db.init_db()

# Création optionnelle des premiers comptes via variable d'env :
# PANEL_USERS="123456789012345678:Admin:admin:MonMdp1|987654321098765432:Modo:staff:MonMdp2"
raw_panel_users = os.getenv("PANEL_USERS", "").strip()
if raw_panel_users:
    for entry in raw_panel_users.split("|"):
        parts = [p.strip() for p in entry.split(":", 3)]
        if len(parts) == 4 and parts[0].isdigit() and len(parts[2]) >= 6:
            role_lbl = parts[3] if parts[3] in ("admin", "staff", "viewer") else "staff"
            db.upsert_panel_account(int(parts[0]), parts[1] or parts[0], parts[2], role_lbl)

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


# Charge ici tes cogs : moderation, roles_setup, infos, niveaux, jeu, salons
token = os.getenv("DISCORD_TOKEN", "").strip()
if token:
    bot.run(token)
