import time
import discord
from discord import app_commands
from discord.ext import commands

import database as db


class NiveauxCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._last_xp: dict[tuple[int, int], float] = {}

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        key = (message.guild.id, message.author.id)
        now = time.monotonic()
        if now - self._last_xp.get(key, 0.0) < 25:
            return
        self._last_xp[key] = now

        xp, level, leveled_up = db.add_xp(message.guild.id, message.author.id, 15)
        if leveled_up:
            try:
                await message.channel.send(
                    f"GG {message.author.mention}, tu passes **niveau {level}** ({xp} XP) !"
                )
            except discord.Forbidden:
                pass

    @app_commands.command(name="niveau", description="Affiche ton niveau ou celui d'un membre")
    async def niveau(self, interaction: discord.Interaction, membre: discord.Member | None = None):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        target = membre or interaction.user
        xp, level = db.get_level(interaction.guild.id, target.id)
        await interaction.response.send_message(
            f"**{target.display_name}** — Niveau **{level}** (`{xp}` XP)"
        )

    @app_commands.command(name="top_niveaux", description="Classement XP du serveur")
    async def top_niveaux(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        rows = db.get_leaderboard(interaction.guild.id, limit=10)
        if not rows:
            await interaction.response.send_message("Aucune donnée XP pour le moment.", ephemeral=True)
            return
        lines = []
        for idx, (uid, xp, level) in enumerate(rows, start=1):
            member = interaction.guild.get_member(uid)
            name = member.display_name if member else f"ID {uid}"
            lines.append(f"{idx}. **{name}** — Niv. {level} ({xp} XP)")
        await interaction.response.send_message("\n".join(lines))


async def setup(bot: commands.Bot):
    await bot.add_cog(NiveauxCog(bot))
