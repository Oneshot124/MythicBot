import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
import discord
from discord.ext import commands

from keep_alive import start_keep_alive

load_dotenv()


GUILD_ID: int | None = None

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="?",
    intents=intents,
    help_command=None,
)


async def load_cogs():
    cogs_dir = Path(__file__).parent / "cogs"
    for file in sorted(cogs_dir.glob("*.py")):
        if file.name.startswith("_"):
            continue
        await bot.load_extension(f"cogs.{file.stem}")


@bot.event
async def on_ready():
    try:
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            bot.tree.copy_global_to(guild=guild)
            synced = await bot.tree.sync(guild=guild)
            print(f"Connecté en tant que {bot.user} ({len(synced)} commande(s) slash synchronisée(s) sur le serveur {GUILD_ID})")
        else:
            synced = await bot.tree.sync()
            print(f"Connecté en tant que {bot.user} ({len(synced)} commande(s) slash synchronisée(s) globalement)")
    except discord.HTTPException as exc:
        print(f"Connecté en tant que {bot.user}, mais erreur de synchro slash : {exc}")


async def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN est manquant (ajoute-le dans .env ou dans les variables d'environnement Render)")

    start_keep_alive()

    async with bot:
        await load_cogs()
        await bot.start(token)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot arrêté.")
import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
import discord
from discord.ext import commands

from keep_alive import start_keep_alive

load_dotenv()


GUILD_ID: int | None = None

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="?",
    intents=intents,
    help_command=None,
)


async def load_cogs():
    cogs_dir = Path(__file__).parent / "cogs"
    for file in sorted(cogs_dir.glob("*.py")):
        if file.name.startswith("_"):
            continue
        await bot.load_extension(f"cogs.{file.stem}")


@bot.event
async def on_ready():
    try:
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            bot.tree.copy_global_to(guild=guild)
            synced = await bot.tree.sync(guild=guild)
            print(f"Connecté en tant que {bot.user} ({len(synced)} commande(s) slash synchronisée(s) sur le serveur {GUILD_ID})")
        else:
            synced = await bot.tree.sync()
            print(f"Connecté en tant que {bot.user} ({len(synced)} commande(s) slash synchronisée(s) globalement)")
    except discord.HTTPException as exc:
        print(f"Connecté en tant que {bot.user}, mais erreur de synchro slash : {exc}")


async def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN est manquant (ajoute-le dans .env ou dans les variables d'environnement Render)")

    start_keep_alive()

    async with bot:
        await load_cogs()
        await bot.start(token)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot arrêté.")
