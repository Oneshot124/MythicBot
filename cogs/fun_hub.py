import asyncio
import json
import os
import random
import urllib.error
import urllib.request
import discord
from discord import app_commands
from discord.ext import commands

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

MISSIONS: dict[str, list[tuple[str, str, str]]] = {
    "recolte": [
        ("Récolte éclair", "Valider **500 ressources** en équipe.", "Boost XP 24h"),
        ("Coffre commun", "Déposer **250 matériaux rares**.", "Badge Forgeron"),
    ],
    "exploration": [
        ("Cartographe", "Découvrir **3 zones cachées**.", "Rôle Explorateur"),
        ("Chasse aux reliques", "Trouver **2 secrets** signalés.", "Coffre Mystère"),
    ],
    "entraide": [
        ("Mentor", "Aider **5 nouveaux membres**.", "Rôle Guide"),
        ("Trade clean", "Réaliser **3 échanges** équitables.", "Titre Fair-Play"),
    ],
    "record": [
        ("Record serveur", "Battre le score moyen sur un mini-jeu.", "Titre Champion"),
        ("Speedrun", "Finir le défi sous 5 minutes.", "Badge Chrono"),
    ],
}


def _ask_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY manquante sur Render.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.8}}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Erreur API IA ({exc.code})") from exc
    parts = [p["text"] for c in raw.get("candidates", []) for p in c.get("content", {}).get("parts", []) if "text" in p]
    return "".join(parts).strip()


class MissionSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)

    @discord.ui.select(
        placeholder="Choisis une catégorie de mission...",
        options=[
            discord.SelectOption(label="Récolte", value="recolte", emoji="⛏️"),
            discord.SelectOption(label="Exploration", value="exploration", emoji="🧭"),
            discord.SelectOption(label="Entraide", value="entraide", emoji="🤝"),
            discord.SelectOption(label="Record", value="record", emoji="🏆"),
        ],
    )
    async def pick(self, interaction: discord.Interaction, select: discord.ui.Select):
        await interaction.response.edit_message(embed=FunHub.mission_embed(select.values[0]), view=self)


class FunHub(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @staticmethod
    def mission_embed(cat: str) -> discord.Embed:
        embed = discord.Embed(title=f"📜 Missions — {cat.capitalize()}", color=discord.Color.green())
        for name, obj, reward in MISSIONS.get(cat, MISSIONS["recolte"]):
            embed.add_field(name=name, value=f"{obj}\n*Récompense :* {reward}", inline=False)
        return embed

    @app_commands.command(name="mission", description="Choisis une catégorie de mission communautaire")
    @app_commands.choices(
        categorie=[
            app_commands.Choice(name="Récolte", value="recolte"),
            app_commands.Choice(name="Exploration", value="exploration"),
            app_commands.Choice(name="Entraide", value="entraide"),
            app_commands.Choice(name="Record", value="record"),
        ]
    )
    async def mission(self, interaction: discord.Interaction, categorie: app_commands.Choice[str] | None = None):
        cat = categorie.value if categorie else "recolte"
        await interaction.response.send_message(embed=self.mission_embed(cat), view=MissionSelectView())

    @app_commands.command(name="cree-ton-jeu", description="Génère un concept de jeu complet via l'IA")
    async def cree_ton_jeu(self, interaction: discord.Interaction, idee: str | None = None):
        await interaction.response.defer()
        theme = (idee or "survival coopératif").strip()
        try:
            text = await asyncio.to_thread(_ask_gemini, f"Crée un concept de jeu détaillé en français : {theme}")
        except Exception as exc:
            await interaction.followup.send(f"❌ {exc}", ephemeral=True)
            return
        await interaction.followup.send(embed=discord.Embed(title=f"🎮 {theme[:80]}", description=text[:4000], color=discord.Color.gold()))

    @app_commands.command(name="pile-ou-face", description="Lance une pièce")
    async def coinflip(self, interaction: discord.Interaction):
        await interaction.response.send_message(f"🪙 **{random.choice(['Pile', 'Face'])}** !")

    @app_commands.command(name="de", description="Lance un dé")
    async def roll(self, interaction: discord.Interaction, faces: int = 6):
        faces = max(2, min(100, faces))
        await interaction.response.send_message(f"🎲 d{faces} : **{random.randint(1, faces)}**")

    @app_commands.command(name="help", description="Affiche les commandes de MythicBot")
    async def help_cmd(self, interaction: discord.Interaction):
        embed = discord.Embed(title="📖 MythicBot — Commandes", color=discord.Color.blurple())
        embed.add_field(name="IA", value="`/ai`, `/cree-ton-jeu`", inline=False)
        embed.add_field(name="Modération", value="`/mute`, `?unmute <guild_id> <user_id>` (MP), `/ordre-de-colle`, `/clear`, `/parental`, `/treve`", inline=False)
        embed.add_field(name="Serveur & Fun", value="`/ticket-panel`, `/roles`, `/logs`, `/reload`, `/mission`, `/pile-ou-face`, `/de`", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(FunHub(bot))
