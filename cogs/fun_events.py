import asyncio
import json
import os
import re
import urllib.error
import urllib.request
import discord
from discord import app_commands
from discord.ext import commands

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()


def _call_gemini_game_sync(theme: str | None) -> dict[str, str]:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY manquante sur Render.")

    prompt_theme = (theme or "univers libre / survival / fusion de pouvoirs").strip()
    prompt = (
        "Tu es un game designer Discord. Génère UN concept de jeu original et concret en français, "
        f"basé sur ce thème : {prompt_theme}. "
        "Réponds UNIQUEMENT en JSON valide avec exactement ces clés : "
        '{"title": "...", "genre": "...", "pitch": "...", "loop": "...", "mechanics": "...", "first_event": "..."}'
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:200]
        raise RuntimeError(f"Erreur API IA ({exc.code}) : {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"Appel IA impossible : {exc}") from exc

    text = ""
    for cand in raw.get("candidates", []):
        parts = cand.get("content", {}).get("parts", [])
        for part in parts:
            if "text" in part:
                text += part["text"]

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise RuntimeError("Réponse IA illisible (JSON absent).")

    data = json.loads(match.group(0))
    return {
        "title": str(data.get("title", "Projet Sans Nom"))[:100],
        "genre": str(data.get("genre", "Sandbox"))[:100],
        "pitch": str(data.get("pitch", ""))[:500],
        "loop": str(data.get("loop", ""))[:500],
        "mechanics": str(data.get("mechanics", ""))[:500],
        "first_event": str(data.get("first_event", ""))[:500],
    }


def _build_game_embed(data: dict[str, str], requester: discord.abc.User) -> discord.Embed:
    embed = discord.Embed(
        title=f"🎮 {data['title']}",
        description=f"**Genre :** {data['genre']}\n{data['pitch']}",
        color=discord.Color.blurple(),
    )
    if data.get("loop"):
        embed.add_field(name="Boucle de jeu", value=data["loop"], inline=False)
    if data.get("mechanics"):
        embed.add_field(name="Mécaniques clés", value=data["mechanics"], inline=False)
    if data.get("first_event"):
        embed.add_field(name="Premier événement", value=data["first_event"], inline=False)
    embed.set_footer(text=f"Généré par IA pour {requester.display_name}")
    return embed


class RerollGameView(discord.ui.View):
    def __init__(self, cog: "FunEvents", theme: str | None):
        super().__init__(timeout=300)
        self.cog = cog
        self.theme = theme

    @discord.ui.button(label="Régénérer avec l'IA", style=discord.ButtonStyle.primary)
    async def reroll(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        try:
            data = await asyncio.to_thread(_call_gemini_game_sync, self.theme)
        except RuntimeError as exc:
            await interaction.followup.send(f"❌ {exc}", ephemeral=True)
            return
        await interaction.edit_original_response(
            embed=_build_game_embed(data, interaction.user),
            view=self,
        )


class FunEvents(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="cree-ton-jeu", description="Génère un vrai concept de jeu via l'IA")
    @app_commands.describe(idee="Thème, style ou contrainte du jeu")
    async def cree_ton_jeu(self, interaction: discord.Interaction, idee: str | None = None):
        await interaction.response.defer()
        try:
            data = await asyncio.to_thread(_call_gemini_game_sync, idee)
        except RuntimeError as exc:
            await interaction.followup.send(f"❌ {exc}", ephemeral=True)
            return
        await interaction.followup.send(
            embed=_build_game_embed(data, interaction.user),
            view=RerollGameView(self, idee),
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(FunEvents(bot))
