import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member


class SetupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    setup_group = app_commands.Group(name="setup", description="Configuration rapide du serveur")

    @setup_group.command(name="spell", description="Crée et sauvegarde la config Spell (catégorie, salon, rôle)")
    @app_commands.describe(cooldown="Cooldown en secondes entre deux sorts (1 à 120)")
    async def spell(self, interaction: discord.Interaction, cooldown: int = 5):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        cooldown = max(1, min(120, cooldown))

        category = discord.utils.get(guild.categories, name="SPELL") or await guild.create_category("SPELL")
        role = discord.utils.get(guild.roles, name="Mage") or await guild.create_role(name="Mage")
        channel = discord.utils.get(category.text_channels, name="arene-spell") or await guild.create_text_channel(
            "arene-spell", category=category
        )

        db.set_spell_config(guild.id, category.id, channel.id, role.id, cooldown)
        await interaction.followup.send(
            f"Config Spell enregistrée : catégorie **{category.name}**, salon {channel.mention}, rôle **{role.name}**, cooldown **{cooldown}s**.",
            ephemeral=True,
        )

    @setup_group.command(name="comptage", description="Définit le salon de comptage")
    async def comptage(self, interaction: discord.Interaction, salon: discord.TextChannel):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        db.set_counting_channel(interaction.guild.id, salon.id)
        await interaction.response.send_message(
            f"Salon de comptage configuré sur {salon.mention} (prochain nombre : **1**).",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(SetupCog(bot))
