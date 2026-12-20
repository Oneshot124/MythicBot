import discord
from discord import app_commands
from discord.ext import commands

WELCOME_CHANNEL_ID = 123456789012345678  # remplace par l'ID de ton salon #bienvenue
DEFAULT_ROLE_ID = 123456789012345678     # remplace par l'ID du rôle attribué à l'arrivée

ROLE_BUTTONS: dict[str, tuple[str, int]] = {
    "role_gaming": ("🎮 Gaming", 123456789012345678),
    "role_annonces": ("🔔 Annonces", 123456789012345678),
}


class RoleToggleView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for cid, (label, _) in ROLE_BUTTONS.items():
            button = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary,
                custom_id=cid,
            )
            button.callback = self._make_callback(cid)
            self.add_item(button)

    def _make_callback(self, cid: str):
        async def callback(interaction: discord.Interaction):
            if not interaction.guild or not isinstance(interaction.user, discord.Member):
                return

            label, role_id = ROLE_BUTTONS[cid]
            role = interaction.guild.get_role(role_id)
            if not role:
                await interaction.response.send_message(
                    "Rôle introuvable sur ce serveur.", ephemeral=True
                )
                return

            try:
                if role in interaction.user.roles:
                    await interaction.user.remove_roles(role, reason="Retrait via bouton de rôles")
                    await interaction.response.send_message(
                        f"Rôle retiré : **{label}**", ephemeral=True
                    )
                else:
                    await interaction.user.add_roles(role, reason="Ajout via bouton de rôles")
                    await interaction.response.send_message(
                        f"Rôle ajouté : **{label}**", ephemeral=True
                    )
            except discord.Forbidden:
                await interaction.response.send_message(
                    "Je n'ai pas les permissions pour modifier ce rôle (vérifie ma place dans la hiérarchie des rôles).",
                    ephemeral=True,
                )

        return callback


class Roles(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.bot.add_view(RoleToggleView())

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if DEFAULT_ROLE_ID:
            role = member.guild.get_role(DEFAULT_ROLE_ID)
            if role:
                try:
                    await member.add_roles(role, reason="Rôle par défaut à l'arrivée")
                except discord.Forbidden:
                    pass

        if WELCOME_CHANNEL_ID:
            channel = member.guild.get_channel(WELCOME_CHANNEL_ID)
            if isinstance(channel, discord.TextChannel):
                await channel.send(f"Bienvenue sur **{member.guild.name}**, {member.mention} !")

    @commands.command(name="setup-roles")
    @commands.is_owner()
    async def setup_roles(self, ctx: commands.Context):
        try:
            await ctx.message.delete()
        except discord.Forbidden:
            pass
        await ctx.send(
            "Clique sur un bouton pour ajouter ou retirer un rôle :",
            view=RoleToggleView(),
        )

    @app_commands.command(name="setup-roles", description="Envoie le message avec les boutons de rôles")
    async def slash_setup_roles(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.channel or not isinstance(interaction.channel, discord.abc.Messageable):
            await interaction.response.send_message("Salon invalide.", ephemeral=True)
            return
        await interaction.channel.send(
            "Clique sur un bouton pour ajouter ou retirer un rôle :",
            view=RoleToggleView(),
        )
        await interaction.response.send_message("Message de rôles envoyé.", ephemeral=True)

    @setup_roles.error
    async def setup_roles_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.NotOwner):
            await ctx.reply("Seul le propriétaire du bot peut utiliser cette commande.", delete_after=5)


async def setup(bot: commands.Bot):
    await bot.add_cog(Roles(bot))
