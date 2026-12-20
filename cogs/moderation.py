from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
import database as db
from perme import is_owner_or_friend, is_staff_member


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="unmute")
    async def unmute_dm(self, ctx: commands.Context, guild_id: int, user_id: int):
        if not await is_owner_or_friend(self.bot, ctx.author):
            await ctx.reply("Permission refusée.")
            return
        guild = self.bot.get_guild(guild_id)
        if not guild:
            await ctx.reply("Serveur introuvable.")
            return
        member = guild.get_member(user_id) or await guild.fetch_member(user_id)
        await member.timeout(None, reason=f"Unmute par {ctx.author}")
        db.deactivate_sanctions(member.id, "mute")
        db.add_log("UNMUTE", f"{ctx.author} a unmute {member} sur {guild.name}")
        await ctx.reply(f"✅ {member.mention} unmute sur **{guild.name}**.")

    @app_commands.command(name="mute", description="Mute temporairement un membre")
    async def mute(self, interaction: discord.Interaction, membre: discord.Member, minutes: int = 10, motif: str = "Mute"):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        mins = max(1, min(40320, minutes))
        until = discord.utils.utcnow() + timedelta(minutes=mins)
        await membre.timeout(until, reason=motif)
        db.add_sanction("mute", interaction.guild.id, membre.id, str(membre), interaction.user.id, str(interaction.user), motif, f"{mins} min")
        db.add_log("MUTE", f"{interaction.user} a mute {membre} ({mins} min) : {motif}")
        await interaction.response.send_message(f"🔇 {membre.mention} mute pour {mins} min ({motif}).")

    @app_commands.command(name="ordre-de-colle", description="Émet un ordre de colle enregistré sur le site")
    async def ordre_de_colle(self, interaction: discord.Interaction, membre: discord.Member, minutes: int = 30, motif: str = "Ordre de colle"):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        mins = max(1, min(1440, minutes))
        until = discord.utils.utcnow() + timedelta(minutes=mins)
        await membre.timeout(until, reason=f"Ordre de colle: {motif}")
        db.add_sanction("ordre_de_colle", interaction.guild.id, membre.id, str(membre), interaction.user.id, str(interaction.user), motif, f"{mins} min")
        db.add_log("ORDRE_DE_COLLE", f"{interaction.user} -> {membre} ({mins} min) : {motif}")
        await interaction.response.send_message(f"🏫 Ordre de colle émis pour {membre.mention} ({mins} min) : *{motif}*.")

    @app_commands.command(name="clear", description="Supprime des messages (1 à 100)")
    async def clear(self, interaction: discord.Interaction, nombre: int):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Salon texte requis.", ephemeral=True)
            return
        deleted = await interaction.channel.purge(limit=max(1, min(100, nombre)))
        db.add_log("CLEAR", f"{interaction.user} a supprimé {len(deleted)} messages dans #{interaction.channel.name}")
        await interaction.response.send_message(f"🧹 {len(deleted)} messages supprimés.", ephemeral=True)

    @app_commands.command(name="parental", description="Ajoute un mot filtré sur le serveur")
    async def parental(self, interaction: discord.Interaction, mot: str):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        words = db.add_blocked_word(interaction.guild.id, mot)
        await interaction.response.send_message(f"🛡️ Filtre mis à jour ({len(words)} mot(s)).", ephemeral=True)

    @app_commands.command(name="treve", description="Active ou désactive la trêve sur le serveur")
    async def treve(self, interaction: discord.Interaction):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        active = db.toggle_treve(interaction.guild.id)
        db.add_log("TREVE", f"{interaction.user} -> {'activée' if active else 'désactivée'}")
        await interaction.response.send_message("🕊️ Trêve activée." if active else "🕊️ Trêve terminée.")

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        words = db.get_blocked_words(message.guild.id)
        if words and any(w in message.content.lower() for w in words):
            await message.delete()
            db.add_log("PARENTAL_BLOCK", f"Message supprimé de {message.author} dans #{message.channel}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
