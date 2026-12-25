from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member


class ModerationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="mute", description="Mute un membre (minutes)")
    async def mute(self, interaction: discord.Interaction, membre: discord.Member, minutes: int, raison: str = "Mute"):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        mins = max(1, min(40320, minutes))
        try:
            await membre.timeout(discord.utils.utcnow() + timedelta(minutes=mins), reason=raison)
            db.add_sanction(interaction.guild.id, membre.id, "mute", interaction.user.id, raison, f"{mins}m")
            db.add_log("MUTE", f"{membre} ({mins}m) par {interaction.user} : {raison}")
            await interaction.response.send_message(f"🔇 {membre.mention} mute **{mins} min** ({raison}).")
        except discord.Forbidden:
            await interaction.response.send_message("Permissions/hiérarchie insuffisantes.", ephemeral=True)

    @app_commands.command(name="unmute", description="Unmute un membre")
    async def unmute(self, interaction: discord.Interaction, membre: discord.Member):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        try:
            await membre.timeout(None, reason=f"Unmute par {interaction.user}")
            await interaction.response.send_message(f"🔊 {membre.mention} unmute.")
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @app_commands.command(name="kick", description="Expulse un membre")
    async def kick(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Kick"):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        try:
            await membre.kick(reason=raison)
            db.add_sanction(interaction.guild.id, membre.id, "kick", interaction.user.id, raison)
            db.add_log("KICK", f"{membre} par {interaction.user} : {raison}")
            await interaction.response.send_message(f"👢 **{membre}** expulsé ({raison}).")
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @app_commands.command(name="ban", description="Bannit un membre")
    async def ban(self, interaction: discord.Interaction, membre: discord.Member, raison: str = "Ban"):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        try:
            await membre.ban(reason=raison, delete_message_days=0)
            db.add_sanction(interaction.guild.id, membre.id, "ban", interaction.user.id, raison)
            db.add_log("BAN", f"{membre} par {interaction.user} : {raison}")
            await interaction.response.send_message(f"🔨 **{membre}** banni ({raison}).")
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @app_commands.command(name="warn", description="Avertit un membre (auto-mute à 3 et 5)")
    async def warn(self, interaction: discord.Interaction, membre: discord.Member, raison: str):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        db.add_sanction(interaction.guild.id, membre.id, "warn", interaction.user.id, raison)
        warns = db.count_warns(interaction.guild.id, membre.id)
        db.add_log("WARN", f"{membre} (#{warns}) par {interaction.user} : {raison}")
        extra = ""
        if warns in (3, 5):
            mins = 15 if warns == 3 else 1440
            try:
                await membre.timeout(discord.utils.utcnow() + timedelta(minutes=mins), reason=f"Auto-mute {warns} warns")
                db.add_sanction(interaction.guild.id, membre.id, "mute", self.bot.user.id, f"Auto-mute {warns} warns", f"{mins}m")
                extra = f"\n⏱️ Auto-mute **{mins} min**."
            except discord.Forbidden:
                extra = "\n⚠️ Auto-mute impossible (permissions)."
        await interaction.response.send_message(f"⚠️ {membre.mention} averti (**{warns}** warns) : {raison}{extra}")

    @app_commands.command(name="casier", description="Voir les sanctions d'un membre")
    async def casier(self, interaction: discord.Interaction, membre: discord.Member):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        rows = db.get_sanctions(interaction.guild.id, membre.id, limit=10)
        if not rows:
            await interaction.response.send_message("Aucune sanction.", ephemeral=True)
            return
        txt = "\n".join(f"• `#{r['id']}` **{r['kind']}** — {r['reason']}" for r in rows)
        await interaction.response.send_message(txt, ephemeral=True)

    @app_commands.command(name="clear", description="Supprime N messages (1-100)")
    async def clear(self, interaction: discord.Interaction, nombre: int):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel) or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        n = max(1, min(100, nombre))
        deleted = await interaction.channel.purge(limit=n)
        await interaction.response.send_message(f"🧹 {len(deleted)} message(s) supprimé(s).", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
