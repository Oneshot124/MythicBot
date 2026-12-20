import random
from datetime import datetime, timezone
import discord
from discord import app_commands
from discord.ext import commands

COMMUNITY_MISSIONS: list[tuple[str, str, str]] = [
    (
        "Récolte collective",
        "Récolter ou valider **500 ressources** en équipe avant la fin de la session.",
        "Badge + Boost XP",
    ),
    (
        "Chasse aux bugs / secrets",
        "Trouver **3 zones cachées** et poster un screen dans le salon dédié.",
        "Rôle Chasseur",
    ),
    (
        "Esprit d'équipe",
        "Aider **5 nouveaux joueurs** (questions, trade, tuto) aujourd'hui.",
        "Coffre Communautaire",
    ),
    (
        "Record du serveur",
        "Battre le score moyen sur un mini-jeu avec au moins 4 participants.",
        "Titre Temporaire",
    ),
]

GENRES = [
    "Survival / Base",
    "Simulator",
    "Tycoon",
    "Roguelike Coop",
    "Horreur Sociale",
    "ARPG / Fusion",
]
TWISTS = [
    "météo qui change les règles du combat",
    "économie pilotée par les joueurs",
    "fusion de pouvoirs en temps réel",
    "cycles jour/nuit punitifs avec événements spéciaux",
]
HOOKS = [
    "sessions courtes de 10 min ultra rejouables",
    "coopération obligatoire pour ouvrir les coffres",
    "objets rares qui gardent une trace de leur ancien propriétaire",
]


def _generate_game_concept(prompt: str | None) -> dict[str, str]:
    genre = random.choice(GENRES)
    twist = random.choice(TWISTS)
    hook = random.choice(HOOKS)
    theme = (prompt or "univers mystique").strip()

    prefixes = ["Mythic", "Chrono", "Astral", "Echo", "Rift", "Nova"]
    suffixes = ["Forge", "Garden", "Protocol", "Realm", "Odyssey", "Lab"]
    title = f"{random.choice(prefixes)} {random.choice(suffixes)}"

    return {
        "title": title,
        "genre": genre,
        "theme": theme,
        "loop": f"Explorer ({theme}) → récolter/fusionner → survivre à un {twist}.",
        "hook": hook.capitalize(),
        "monetization": "Cosmétiques, passes de saison et slots de sauvegarde (zéro pay-to-win).",
    }


def _build_game_embed(concept: dict[str, str], requester: discord.abc.User) -> discord.Embed:
    embed = discord.Embed(
        title=f"🎮 Concept : {concept['title']}",
        description=f"**Thème :** {concept['theme']}\n**Genre :** {concept['genre']}",
        color=discord.Color.blurple(),
        timestamp=datetime.now(timezone.utc),
    )
    embed.add_field(name="Boucle de gameplay", value=concept["loop"], inline=False)
    embed.add_field(name="Point fort", value=concept["hook"], inline=False)
    embed.add_field(name="Monétisation saine", value=concept["monetization"], inline=False)
    embed.set_footer(text=f"Demandé par {requester.display_name}")
    return embed


class RerollGameView(discord.ui.View):
    def __init__(self, theme: str | None):
        super().__init__(timeout=180)
        self.theme = theme

    @discord.ui.button(label="Relancer l'idée", style=discord.ButtonStyle.secondary)
    async def reroll(self, interaction: discord.Interaction, button: discord.ui.Button):
        concept = _generate_game_concept(self.theme)
        embed = _build_game_embed(concept, interaction.user)
        await interaction.response.edit_message(embed=embed, view=self)


class FunEvents(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_mission: tuple[str, str, str] | None = None

    @app_commands.command(name="mission", description="Donne une mission communautaire")
    async def mission(self, interaction: discord.Interaction):
        self.active_mission = random.choice(COMMUNITY_MISSIONS)
        name, objective, reward = self.active_mission
        embed = discord.Embed(
            title=f"📜 Mission : {name}",
            description=objective,
            color=discord.Color.green(),
        )
        embed.add_field(name="Récompense", value=reward, inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="cree-ton-jeu", description="Génère une fiche concept de jeu dans un Embed")
    @app_commands.describe(idee="Thème ou idée de départ (optionnel)")
    async def cree_ton_jeu(self, interaction: discord.Interaction, idee: str | None = None):
        concept = _generate_game_concept(idee)
        embed = _build_game_embed(concept, interaction.user)
        await interaction.response.send_message(embed=embed, view=RerollGameView(idee))


async def setup(bot: commands.Bot):
    await bot.add_cog(FunEvents(bot))
