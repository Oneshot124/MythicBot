import discord
from discord import app_commands
from discord.ext import commands


COMMAND_GUIDES: dict[str, str] = {
    "help": "**`/help` ou `?help`** — Affiche la liste complète et comment utiliser chaque commande.\n*Exemple :* `/help` ou `?help`",
    "say": "**`/say <texte>` ou `?say <texte>`** — Fait envoyer un message par le bot.\n*Exemple :* `/say texte:Bienvenue` ou `?say Bienvenue`",
    "clear": "**`/clear <nombre>` ou `?clear <nombre>`** — Supprime entre 1 et 100 messages.\n*Exemple :* `/clear nombre:10` ou `?clear 10`",
    "mute": "**`/mute <membre> [durée] [raison]`** — Mute temporairement un membre (défaut `10m`, max `28j`).\n*Exemple :* `/mute membre:@Pseudo duree:15m raison:Spam`",
    "unmute": "**`/unmute <membre>`** — Retire immédiatement le mute d'un membre.",
    "morpion": "**`/morpion <adversaire>`** — Lance une partie de morpion avec boutons.",
    "setup-comptage": "**`/setup-comptage`** — Active le jeu du comptage dans le salon actuel.",
    "setup-roles": "**`/setup-roles`** — Publie le message avec les boutons de rôles.",
    "treve": "**`/treve <membre_a> <membre_b> [durée]`** — Empêche deux membres de se ping ou se répondre.",
    "fin-treve": "**`/fin-treve <membre_a> <membre_b>`** — Lève la trêve entre deux membres.",
    "treves": "**`/treves`** — Liste les trêves actives sur le serveur.",
    "parental": "**`/parental <membre> <limite> [action] [duree_mute]`** — Limite le nombre de messages puis mute ou expulse.",
    "parental-off": "**`/parental-off <membre>`** — Désactive le contrôle parental pour un membre.",
    "parental-reset": "**`/parental-reset <membre>`** — Remet le compteur de messages à 0.",
    "parental-liste": "**`/parental-liste`** — Affiche les contrôles parentaux actifs.",
    "reload": "**`/reload <cog>`** — Recharge un Cog modifié à chaud.",
    "load": "**`/load <cog>`** — Charge un nouveau Cog.",
    "unload": "**`/unload <cog>`** — Décharge un Cog actif.",
}


class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _build_embed(self) -> discord.Embed:
        embed = discord.Embed(
            title="📘 Guide des commandes du bot",
            color=discord.Color.blurple(),
            description=(
                "Toutes les commandes sont disponibles en **slash (`/`)** et en **préfixe (`?`)**.\n"
                "Les paramètres entre `<...>` sont obligatoires, ceux entre `[...]` sont optionnels."
            ),
        )

        entries = list(COMMAND_GUIDES.values())
        half = (len(entries) + 1) // 2
        embed.add_field(
            name="Commandes (Partie 1)",
            value="\n\n".join(entries[:half]),
            inline=False,
        )
        embed.add_field(
            name="Commandes (Partie 2)",
            value="\n\n".join(entries[half:]),
            inline=False,
        )
        return embed

    @commands.command(name="help", aliases=["aide"])
    @commands.is_owner()
    async def help_command(self, ctx: commands.Context):
        await ctx.send(embed=self._build_embed())

    @app_commands.command(name="help", description="Affiche toutes les commandes et comment les utiliser")
    async def slash_help(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        await interaction.response.send_message(embed=self._build_embed())

    @help_command.error
    async def help_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.NotOwner):
            await ctx.reply("Seul le propriétaire du bot peut utiliser cette commande.", delete_after=5)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))
