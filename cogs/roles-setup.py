import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_special_role


class RolesSetupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setuprole", description="Définit le rôle spécial (rôle spécial requis)")
    async def setuprole(self, interaction: discord.Interaction, role: discord.Role):
        if not interaction.guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        db.set_special_role(interaction.guild.id, role.id)
        db.add_log("SETUProle", f"{role.name} ({role.id}) par {interaction.user}")
        await interaction.response.send_message(f"✅ Rôle spécial défini sur {role.mention}.", ephemeral=True)

    @app_commands.command(name="permadd", description="Ajoute une permission clé à un membre (rôle spécial requis)")
    @app_commands.choices(
        permission=[
            app_commands.Choice(name="Gérer les messages", value="manage_messages"),
            app_commands.Choice(name="Modérer les membres", value="moderate_members"),
            app_commands.Choice(name="Gérer les rôles", value="manage_roles"),
            app_commands.Choice(name="Gérer le salon", value="manage_channels"),
        ]
    )
    async def permadd(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        permission: app_commands.Choice[str],
    ):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel) or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        overwrite = interaction.channel.overwrites_for(membre)
        setattr(overwrite, permission.value, True)
        try:
            await interaction.channel.set_permissions(membre, overwrite=overwrite, reason=f"/permadd par {interaction.user}")
            db.add_log("PERMADD", f"{permission.name} -> {membre} par {interaction.user}")
            await interaction.response.send_message(f"✅ Permission **{permission.name}** ajoutée à {membre.mention} ici.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions du bot insuffisantes.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(RolesSetupCog(bot))
