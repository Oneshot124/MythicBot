import time
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_special_role


class NiveauxCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._last_xp: dict[tuple[int, int], float] = {}

    async def _sync_rewards(self, member: discord.Member, level: int):
        if not member.guild:
            return
        rewards = db.get_rewards_up_to(member.guild.id, level)
        for r in rewards:
            role = member.guild.get_role(int(r["role_id"]))
            if role and role not in member.roles:
                try:
                    await member.add_roles(role, reason=f"Récompense niveau {r['level']}")
                except discord.Forbidden:
                    pass

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild or not isinstance(message.author, discord.Member):
            return
        key = (message.guild.id, message.author.id)
        now = time.monotonic()
        if now - self._last_xp.get(key, 0.0) < 25:
            return
        self._last_xp[key] = now
        xp, lvl, up = db.add_xp(message.guild.id, message.author.id, 20)
        if up:
            await self._sync_rewards(message.author, lvl)
            try:
                await message.channel.send(f"🎉 {message.author.mention} passe **niveau {lvl}** ({xp} XP) !")
            except discord.Forbidden:
                pass

    @app_commands.command(name="niveau", description="Voir ton niveau ou celui d'un membre")
    async def niveau(self, interaction: discord.Interaction, membre: discord.Member | None = None):
        if not interaction.guild:
            return
        target = membre or interaction.user
        xp, lvl = db.get_level(interaction.guild.id, target.id)
        await interaction.response.send_message(f"📊 **{target.display_name}** — Niveau **{lvl}** (`{xp}` XP)")

    @app_commands.command(name="top", description="Classement des niveaux")
    async def top(self, interaction: discord.Interaction):
        if not interaction.guild:
            return
        rows = db.get_leaderboard(interaction.guild.id, limit=10)
        if not rows:
            await interaction.response.send_message("Aucune donnée.", ephemeral=True)
            return
        lines = []
        for i, r in enumerate(rows, start=1):
            m = interaction.guild.get_member(int(r["user_id"]))
            name = m.display_name if m else str(r["user_id"])
            lines.append(f"{i}. **{name}** — Niv. {r['level']} ({r['xp']} XP)")
        await interaction.response.send_message("\n".join(lines))

    @app_commands.command(name="lvladd", description="Ajoute des niveaux à un membre (rôle spécial)")
    async def lvladd(self, interaction: discord.Interaction, membre: discord.Member, niveaux: int):
        if not interaction.guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        _, cur_lvl = db.get_level(interaction.guild.id, membre.id)
        xp, new_lvl = db.set_level(interaction.guild.id, membre.id, cur_lvl + max(1, niveaux))
        await self._sync_rewards(membre, new_lvl)
        await interaction.response.send_message(f"✅ {membre.mention} est maintenant **niveau {new_lvl}** ({xp} XP).")

    @app_commands.command(name="lvlremove", description="Retire des niveaux à un membre (rôle spécial)")
    async def lvlremove(self, interaction: discord.Interaction, membre: discord.Member, niveaux: int):
        if not interaction.guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        _, cur_lvl = db.get_level(interaction.guild.id, membre.id)
        xp, new_lvl = db.set_level(interaction.guild.id, membre.id, cur_lvl - max(1, niveaux))
        await interaction.response.send_message(f"✅ {membre.mention} est maintenant **niveau {new_lvl}** ({xp} XP).")

    @app_commands.command(name="lvlreward", description="Lie un rôle récompense à un niveau (rôle spécial)")
    async def lvlreward(self, interaction: discord.Interaction, niveau: int, role: discord.Role):
        if not interaction.guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        db.set_level_reward(interaction.guild.id, niveau, role.id)
        await interaction.response.send_message(f"🎁 Niveau **{niveau}** -> rôle {role.mention}.")


async def setup(bot: commands.Bot):
    await bot.add_cog(NiveauxCog(bot))
