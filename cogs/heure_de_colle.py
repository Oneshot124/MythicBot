from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import discord
from discord import app_commands
from discord.ext import commands

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "detentions.json"


DEFAULT_COLLE_ROLE_ID: int | None = None
DEFAULT_SALON_ID: int | None = None


def _parse_duration(raw: str | None) -> timedelta | None:
    if not raw:
        return None
    match = re.fullmatch(r"(\d+)\s*([smhdj])", raw.strip().lower())
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2)
    if value <= 0:
        return None
    if unit == "s":
        delta = timedelta(seconds=value)
    elif unit == "m":
        delta = timedelta(minutes=value)
    elif unit == "h":
        delta = timedelta(hours=value)
    else:
        delta = timedelta(days=value)
    if delta > timedelta(days=28):
        return None
    return delta


class HeureDeColle(commands.Cog):
    """Système d'heure de colle : sauvegarde les rôles, les retire, isole dans un seul salon, puis restaure."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.detentions: dict[int, dict[str, dict]] = self._load_data()

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _load_data(self) -> dict[int, dict[str, dict]]:
        if not DATA_FILE.exists():
            return {}
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

        loaded: dict[int, dict[str, dict]] = {}
        for gid_str, users in raw.items():
            try:
                gid = int(gid_str)
            except ValueError:
                continue
            if isinstance(users, dict):
                loaded[gid] = {str(k): dict(v) for k, v in users.items() if isinstance(v, dict)}
        return loaded

    def _save_data(self) -> None:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.detentions, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(DATA_FILE)

    async def _get_or_create_colle_role(
        self, guild: discord.Guild, role: discord.Role | None
    ) -> discord.Role:
        if role:
            return role
        if DEFAULT_COLLE_ROLE_ID:
            existing = guild.get_role(DEFAULT_COLLE_ROLE_ID)
            if existing:
                return existing
        existing_by_name = discord.utils.get(guild.roles, name="Heure de colle")
        if existing_by_name:
            return existing_by_name
        return await guild.create_role(
            name="Heure de colle",
            color=discord.Color.dark_red(),
            reason="Création automatique du rôle Heure de colle",
        )

    async def _apply_channel_lockdown(
        self,
        guild: discord.Guild,
        role: discord.Role,
        allowed_channel: discord.abc.GuildChannel,
        reason: str,
    ) -> tuple[int, int]:
        locked = 0
        errors = 0
        for channel in guild.channels:
            try:
                if channel.id == allowed_channel.id:
                    overwrite = discord.PermissionOverwrite(
                        view_channel=True,
                        read_message_history=True,
                        send_messages=isinstance(channel, discord.TextChannel),
                        connect=isinstance(channel, discord.VoiceChannel),
                        speak=isinstance(channel, discord.VoiceChannel),
                    )
                else:
                    overwrite = discord.PermissionOverwrite(
                        view_channel=False,
                        send_messages=False,
                        connect=False,
                    )
                await channel.set_permissions(role, overwrite=overwrite, reason=reason)
                locked += 1
            except discord.Forbidden:
                errors += 1
        return locked, errors

    async def _start_colle(
        self,
        guild: discord.Guild,
        member: discord.Member,
        allowed_channel: discord.abc.GuildChannel | None,
        role_override: discord.Role | None,
        duree: str | None,
        raison: str,
    ) -> str:
        if member.bot or member.id == guild.me.id:
            return "Impossible de mettre ce compte en heure de colle."
        if member.guild_permissions.administrator:
            return "Impossible de mettre un administrateur en heure de colle."

        target_channel = allowed_channel
        if not target_channel and DEFAULT_SALON_ID:
            target_channel = guild.get_channel(DEFAULT_SALON_ID)
        if not target_channel:
            return "Précise le **salon** autorisé pendant l'heure de colle (ou configure `DEFAULT_SALON_ID`)."

        delta = _parse_duration(duree)
        if duree and not delta:
            return "Durée invalide (ex. `30m`, `2h`, `1j`, max `28j`)."

        guild_map = self.detentions.setdefault(guild.id, {})
        key = str(member.id)
        if key in guild_map:
            return f"{member.mention} est déjà en heure de colle. Utilise `/fin-colle` pour le libérer d'abord."

        reason_clean = raison.strip() or "Aucune raison précisée"
        audit_reason = f"Heure de colle : {reason_clean}"

        try:
            colle_role = await self._get_or_create_colle_role(guild, role_override)
        except discord.Forbidden:
            return "Permission refusée : le bot n'a pas **Gérer les rôles** pour créer/utiliser le rôle Heure de colle."

        if colle_role >= guild.me.top_role and guild.owner_id != guild.me.id:
            return (
                f"Le rôle {colle_role.mention} est au-dessus ou au même niveau que celui du bot. "
                "Déplace le rôle du bot plus haut dans *Paramètres du serveur > Rôles*."
            )

        # Sauvegarde des rôles actuels (hors @everyone et hors rôle de colle)
        saved_roles = [
            r for r in member.roles
            if r != guild.default_role and r.id != colle_role.id and not r.managed
        ]
        saved_role_ids = [r.id for r in saved_roles]

        removable_roles = [r for r in saved_roles if r < guild.me.top_role]
        skipped_roles = [r.name for r in saved_roles if r >= guild.me.top_role]

        try:
            if removable_roles:
                await member.remove_roles(*removable_roles, reason=audit_reason)
            await member.add_roles(colle_role, reason=audit_reason)
        except discord.Forbidden:
            return "Permission refusée : vérifie que le bot a **Gérer les rôles** et est placé au-dessus des rôles du membre."

        locked_count, perm_errors = await self._apply_channel_lockdown(
            guild, colle_role, target_channel, audit_reason
        )

        expires_at = datetime.now(timezone.utc) + delta if delta else None
        guild_map[key] = {
            "role_ids": saved_role_ids,
            "colle_role_id": colle_role.id,
            "allowed_channel_id": target_channel.id,
            "reason": reason_clean,
            "expires_at": expires_at.isoformat() if expires_at else None,
        }
        self._save_data()

        lines = [
            f"🏫 {member.mention} est en **heure de colle** !",
            f"**Salon autorisé :** {target_channel.mention}",
            f"**Rôle appliqué :** {colle_role.mention}",
            f"**Rôles sauvegardés :** `{len(saved_role_ids)}`",
            f"**Raison :** {reason_clean}",
        ]
        if expires_at:
            lines.append(f"**Fin prévue :** <t:{int(expires_at.timestamp())}:R>")
        if skipped_roles:
            lines.append(f"⚠️ Rôles non retirés (hiérarchie) : `{', '.join(skipped_roles)}`")
        if perm_errors:
            lines.append(f"⚠️ Permissions non modifiées sur `{perm_errors}` salon(s) (verrouillés : `{locked_count}`).")
        return "\n".join(lines)

    async def _end_colle(self, guild: discord.Guild, member: discord.Member) -> str:
        guild_map = self.detentions.get(guild.id)
        key = str(member.id)
        if not guild_map or key not in guild_map:
            return f"{member.mention} n'est pas enregistré en heure de colle."

        entry = guild_map[key]
        colle_role_id = entry.get("colle_role_id")
        saved_ids = [int(rid) for rid in entry.get("role_ids", [])]

        roles_to_restore = [
            guild.get_role(rid) for rid in saved_ids
        ]
        restorable = [
            r for r in roles_to_restore
            if r is not None and r != guild.default_role and not r.managed and r < guild.me.top_role
        ]
        colle_role = guild.get_role(int(colle_role_id)) if colle_role_id else None

        try:
            if colle_role and colle_role in member.roles:
                await member.remove_roles(colle_role, reason="Fin d'heure de colle")
            if restorable:
                await member.add_roles(*restorable, reason="Restauration des rôles après heure de colle")
        except discord.Forbidden:
            return "Permission refusée : impossible de restaurer tous les rôles (vérifie la hiérarchie du bot)."

        del guild_map[key]
        if not guild_map:
            self.detentions.pop(guild.id, None)
        self._save_data()
        return f"✅ Fin d'heure de colle pour {member.mention} : **{len(restorable)}** rôle(s) restauré(s)."

    @app_commands.command(
        name="heure-de-colle",
        description="Sauvegarde les rôles, les retire, et isole le membre dans un seul salon",
    )
    @app_commands.describe(
        membre="Membre à mettre en heure de colle",
        salon="Le seul salon auquel le rôle heure de colle aura accès",
        role="Rôle 'Heure de colle' existant (optionnel, créé auto sinon)",
        duree="Durée optionnelle (ex. 30m, 2h, 1j — max 28j)",
        raison="Raison de l'heure de colle",
    )
    async def slash_heure_de_colle(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        salon: discord.abc.GuildChannel,
        role: discord.Role | None = None,
        duree: str | None = None,
        raison: str = "Aucune raison précisée",
    ):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.defer()
        result = await self._start_colle(interaction.guild, membre, salon, role, duree, raison)
        await interaction.followup.send(result)

    @app_commands.command(
        name="fin-colle",
        description="Retire le rôle heure de colle et restaure les rôles sauvegardés",
    )
    @app_commands.describe(membre="Membre à libérer de l'heure de colle")
    async def slash_fin_colle(self, interaction: discord.Interaction, membre: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.defer()
        result = await self._end_colle(interaction.guild, membre)
        await interaction.followup.send(result)

    @app_commands.command(
        name="colles",
        description="Liste les membres actuellement en heure de colle",
    )
    async def slash_colles(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        guild_map = self.detentions.get(interaction.guild.id, {})
        if not guild_map:
            await interaction.response.send_message("Aucune heure de colle active.", ephemeral=True)
            return
        lines = []
        for uid_str, entry in guild_map.items():
            salon_id = entry.get("allowed_channel_id")
            salon_txt = f"<#{salon_id}>" if salon_id else "inconnu"
            nb_roles = len(entry.get("role_ids", []))
            raison = entry.get("reason", "Aucune raison précisée")
            exp = entry.get("expires_at")
            exp_txt = ""
            if exp:
                try:
                    exp_txt = f" • fin <t:{int(datetime.fromisoformat(exp).timestamp())}:R>"
                except ValueError:
                    pass
            lines.append(f"• <@{uid_str}> → salon {salon_txt} (`{nb_roles}` rôle(s)){exp_txt} — *{raison}*")
        await interaction.response.send_message("🏫 **Heures de colle actives :**\n" + "\n".join(lines))

    @commands.command(name="heure-de-colle", aliases=["colle"])
    @commands.is_owner()
    async def prefix_heure_de_colle(
        self,
        ctx: commands.Context,
        member: discord.Member,
        channel: discord.abc.GuildChannel,
        duree: str | None = None,
        *,
        raison: str = "Aucune raison précisée",
    ):
        if not ctx.guild:
            return
        result = await self._start_colle(ctx.guild, member, channel, None, duree, raison)
        await ctx.send(result)

    @commands.command(name="fin-colle", aliases=["decolle"])
    @commands.is_owner()
    async def prefix_fin_colle(self, ctx: commands.Context, member: discord.Member):
        if not ctx.guild:
            return
        result = await self._end_colle(ctx.guild, member)
        await ctx.send(result)


async def setup(bot: commands.Bot):
    await bot.add_cog(HeureDeColle(bot))
