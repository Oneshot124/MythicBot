import discord
from discord import app_commands
from discord.ext import commands

from perme import is_staff_member


class ToggleRoleView(discord.ui.View):
    def __init__(self, role_id: int):
        super().__init__(timeout=None)
        self.role_id = role_id

    @discord.ui.button(label="Prendre / Retirer le rôle", style=discord.ButtonStyle.primary, custom_id="mythic_toggle_role")
    async def toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        role = interaction.guild.get_role(self.role_id)
        if not role:
            await interaction.response.send_message("Rôle introuvable.", ephemeral=True)
            return
        try:
            if role in interaction.user.roles:
                await interaction.user.remove_roles(role, reason="Panneau /role")
                await interaction.response.send_message(f"Rôle **{role.name}** retiré.", ephemeral=True)
            else:
                await interaction.user.add_roles(role, reason="Panneau /role")
                await interaction.response.send_message(f"Rôle **{role.name}** ajouté.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Hiérarchie de rôles insuffisante.", ephemeral=True)


class RolesCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    role_group = app_commands.Group(name="role", description="Gestion des rôles")

    @role_group.command(name="ajouter", description="Ajoute un rôle à un membre")
    async def ajouter(self, interaction: discord.Interaction, membre: discord.Member, role: discord.Role):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        try:
            await membre.add_roles(role, reason=f"/role ajouter par {interaction.user}")
            await interaction.response.send_message(f"Rôle **{role.name}** ajouté à {membre.mention}.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @role_group.command(name="retirer", description="Retire un rôle à un membre")
    async def retirer(self, interaction: discord.Interaction, membre: discord.Member, role: discord.Role):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        try:
            await membre.remove_roles(role, reason=f"/role retirer par {interaction.user}")
            await interaction.response.send_message(f"Rôle **{role.name}** retiré à {membre.mention}.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @role_group.command(name="panneau", description="Crée un bouton pour s'attribuer un rôle")
    async def panneau(self, interaction: discord.Interaction, role: discord.Role):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        view = ToggleRoleView(role.id)
        await interaction.response.send_message(f"Clique pour gérer le rôle **{role.name}** :", view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(RolesCog(bot))
