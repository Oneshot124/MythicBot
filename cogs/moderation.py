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

    @app_commands.command(name="unban", description="Débannit un utilisateur via son ID Discord")
    @app_commands.describe(user_id="ID Discord de l'utilisateur banni", raison="Raison du déban")
    async def unban(self, interaction: discord.Interaction, user_id: str, raison: str = "Unban"):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        if not user_id.strip().isdigit():
            await interaction.response.send_message("ID Discord invalide.", ephemeral=True)
            return

        uid = int(user_id.strip())
        try:
            user_obj = discord.Object(id=uid)
            await interaction.guild.unban(user_obj, reason=f"{raison} (par {interaction.user})")
            db.add_log("UNBAN", f"ID {uid} par {interaction.user} : {raison}")
            await interaction.response.send_message(f"🔓 Utilisateur `{uid}` débanni ({raison}).")
        except discord.NotFound:
            await interaction.response.send_message("Cet utilisateur n'est pas banni sur ce serveur.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes pour débannir.", ephemeral=True)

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

    @app_commands.command(name="unwarn", description="Retire un avertissement (le dernier ou par ID)")
    @app_commands.describe(
        membre="Membre concerné",
        sanction_id="ID précis du warn (visible dans /casier). Vide = retire le dernier warn.",
    )
    async def unwarn(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        sanction_id: int | None = None,
    ):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        if sanction_id is not None:
            deleted = db.delete_sanction(sanction_id)
            if not deleted:
                await interaction.response.send_message(f"Sanction `#{sanction_id}` introuvable.", ephemeral=True)
                return
            removed_id = sanction_id
        else:
            removed_id = db.remove_last_warn(interaction.guild.id, membre.id)
            if removed_id is None:
                await interaction.response.send_message(f"{membre.mention} n'a aucun warn à retirer.", ephemeral=True)
                return

        remaining = db.count_warns(interaction.guild.id, membre.id)
        db.add_log("UNWARN", f"{membre} (warn #{removed_id} retiré, reste {remaining}) par {interaction.user}")
        await interaction.response.send_message(
            f"✅ Warn `#{removed_id}` retiré à {membre.mention} (**{remaining}** warn(s) restant(s))."
        )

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
    @app_commands.command(name="colle", description="Met un membre en heure de colle (enregistrée dans le casier)")
    @app_commands.describe(
        membre="Membre concerné",
        heures="Nombre d'heures de colle (1 à 24)",
        raison="Motif de la colle",
        mute_duree="Optionnel : mute automatique en minutes pendant la sanction (0 = aucun)",
    )
    async def colle(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        heures: app_commands.Range[int, 1, 24],
        raison: str = "Heure de colle",
        mute_duree: app_commands.Range[int, 0, 1440] = 0,
    ):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        duree_txt = f"{heures}h"
        db.add_sanction(
            interaction.guild.id,
            membre.id,
            "colle",
            interaction.user.id,
            raison,
            duree_txt,
        )
        db.add_log("COLLE", f"{membre} ({duree_txt}) par {interaction.user} : {raison}")

        extra = ""
        if mute_duree > 0:
            try:
                await membre.timeout(
                    discord.utils.utcnow() + timedelta(minutes=int(mute_duree)),
                    reason=f"Heure de colle ({duree_txt}) : {raison}",
                )
                extra = f"\n🔇 Timeout appliqué pendant **{mute_duree} min**."
            except discord.Forbidden:
                extra = "\n⚠️ Colle enregistrée, mais timeout impossible (permissions/hiérarchie)."

        await interaction.response.send_message(
            f"📝 {membre.mention} reçoit **{duree_txt}** de colle — *{raison}*{extra}"
        )

async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
