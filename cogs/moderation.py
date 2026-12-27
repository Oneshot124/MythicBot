from datetime import timedelta
import time
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member


class ModerationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _set_colle_channel_access(
        self,
        channel: discord.abc.GuildChannel,
        member: discord.Member,
        *,
        allow: bool,
        reason: str,
    ) -> None:
        if not isinstance(channel, (discord.TextChannel, discord.VoiceChannel, discord.StageChannel, discord.ForumChannel)):
            return
        if allow:
            overwrite = channel.overwrites_for(member)
            overwrite.view_channel = True
            if isinstance(channel, discord.TextChannel):
                overwrite.send_messages = True
                overwrite.read_message_history = True
            elif isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
                overwrite.connect = True
                overwrite.speak = True
            await channel.set_permissions(member, overwrite=overwrite, reason=reason)
        else:
            await channel.set_permissions(member, overwrite=None, reason=reason)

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
            await interaction.guild.unban(discord.Object(id=uid), reason=f"{raison} (par {interaction.user})")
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

    @app_commands.command(name="colle", description="Sauvegarde et retire les rôles d'un membre, accès à 1 seul salon")
    @app_commands.describe(
        membre="Membre à mettre en colle",
        salon="Seul salon auquel le membre aura accès pendant la colle",
        heures="Durée indicative en heures (0 = illimité jusqu'à /colle_fin)",
        raison="Motif de la colle",
    )
    async def colle(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        salon: discord.abc.GuildChannel,
        heures: app_commands.Range[int, 0, 168] = 1,
        raison: str = "Heure de colle",
    ):
        guild = interaction.guild
        if not guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        bot_member = guild.me
        if not bot_member or not bot_member.guild_permissions.manage_roles:
            await interaction.response.send_message("Il me manque la permission **Gérer les rôles**.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)

        removable_roles = [
            r
            for r in membre.roles
            if not r.is_default() and not r.managed and r < bot_member.top_role
        ]
        locked_roles = [r for r in membre.roles if not r.is_default() and r not in removable_roles]
        saved_ids = [r.id for r in removable_roles]

        expires_at = time.time() + (heures * 3600) if heures > 0 else None
        duree_txt = f"{heures}h" if heures > 0 else "manuel"
        reason_txt = f"/colle ({duree_txt}) par {interaction.user} : {raison}"

        removed_count = 0
        failed_roles = 0
        if removable_roles:
            try:
                await membre.remove_roles(*removable_roles, reason=reason_txt)
                removed_count = len(removable_roles)
            except discord.Forbidden:
                for r in removable_roles:
                    try:
                        await membre.remove_roles(r, reason=reason_txt)
                        removed_count += 1
                    except discord.Forbidden:
                        failed_roles += 1

        try:
            await self._set_colle_channel_access(salon, membre, allow=True, reason=reason_txt)
        except discord.Forbidden:
            await interaction.followup.send(
                "Impossible de modifier les permissions du salon choisi (vérifie **Gérer les permissions**).",
                ephemeral=True,
            )
            return

        db.save_colle_session(guild.id, membre.id, salon.id, saved_ids, raison, expires_at)
        db.add_sanction(guild.id, membre.id, "colle", interaction.user.id, f"{raison} (salon #{salon.name})", duree_txt)
        db.add_log("COLLE", f"{membre} en colle dans #{salon.name} ({removed_count} rôle(s) retirés) par {interaction.user}")

        locked_note = ""
        if locked_roles:
            locked_names = ", ".join(r.name for r in locked_roles)
            locked_note = f"\n⚠️ Rôles non retirables (hiérarchie/managé) : {locked_names}"

        await interaction.followup.send(
            f"📝 {membre.mention} mis en colle (**{duree_txt}**) dans {salon.mention}.\n"
            f"• Rôles sauvegardés & retirés : **{removed_count}** (échecs : **{failed_roles}**)"
            f"{locked_note}",
            ephemeral=True,
        )

    @app_commands.command(name="colle_fin", description="Termine la colle et restaure les rôles sauvegardés")
    @app_commands.describe(membre="Membre à libérer de colle")
    async def colle_fin(self, interaction: discord.Interaction, membre: discord.Member):
        guild = interaction.guild
        if not guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        session = db.get_colle_session(guild.id, membre.id)
        if not session:
            await interaction.response.send_message(f"Aucune colle active trouvée pour {membre.mention}.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)

        bot_member = guild.me
        reason_txt = f"/colle_fin par {interaction.user}"

        channel = guild.get_channel(session["channel_id"])
        if channel:
            try:
                await self._set_colle_channel_access(channel, membre, allow=False, reason=reason_txt)
            except discord.Forbidden:
                pass

        roles_to_restore = [
            guild.get_role(rid)
            for rid in session["role_ids"]
        ]
        valid_roles = [
            r
            for r in roles_to_restore
            if r is not None and not r.managed and bot_member and r < bot_member.top_role
        ]

        restored = 0
        if valid_roles:
            try:
                await membre.add_roles(*valid_roles, reason=reason_txt)
                restored = len(valid_roles)
            except discord.Forbidden:
                for r in valid_roles:
                    try:
                        await membre.add_roles(r, reason=reason_txt)
                        restored += 1
                    except discord.Forbidden:
                        pass

        db.delete_colle_session(guild.id, membre.id)
        db.add_log("COLLE_FIN", f"{membre} libéré ({restored} rôle(s) restaurés) par {interaction.user}")

        await interaction.followup.send(
            f"✅ Colle terminée pour {membre.mention} : **{restored}** rôle(s) restauré(s).",
            ephemeral=True,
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


async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
