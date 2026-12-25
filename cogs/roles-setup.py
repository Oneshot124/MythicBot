import asyncio
import re
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_special_role


def _parse_member_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    ids: list[int] = []
    for token in re.split(r"[\s,;]+", raw.strip()):
        cleaned = re.sub(r"[<@!>]", "", token)
        if cleaned.isdigit():
            uid = int(cleaned)
            if uid not in ids:
                ids.append(uid)
    return ids


async def _resolve_targets(
    guild: discord.Guild,
    raw_members: str | None,
    all_members: bool,
) -> list[discord.Member]:
    if all_members:
        if not guild.chunked:
            try:
                await guild.chunk(cache=True)
            except discord.HTTPException:
                pass
        return [m for m in guild.members if not m.bot]

    ids = _parse_member_ids(raw_members)
    targets: list[discord.Member] = []
    for uid in ids:
        member = guild.get_member(uid)
        if member is None:
            try:
                member = await guild.fetch_member(uid)
            except discord.NotFound:
                member = None
        if member and not member.bot and member not in targets:
            targets.append(member)
    return targets


class RolesSetupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    role_group = app_commands.Group(name="role", description="Gestion groupée des rôles (rôle spécial requis)")

    @app_commands.command(name="setuprole", description="Définit le rôle spécial (rôle spécial requis)")
    async def setuprole(self, interaction: discord.Interaction, role: discord.Role):
        if not interaction.guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return
        db.set_special_role(interaction.guild.id, role.id)
        db.add_log("SETUProle", f"{role.name} ({role.id}) par {interaction.user}")
        await interaction.response.send_message(f"✅ Rôle spécial défini sur {role.mention}.", ephemeral=True)

    @role_group.command(name="set", description="Ajoute un rôle à plusieurs membres ou à tout le serveur")
    @app_commands.describe(
        role="Rôle à ajouter",
        membres="Mentions ou IDs séparés (ex: @Alice @Bob ou 123,456)",
        tous="Appliquer à tous les membres humains du serveur",
    )
    async def role_set(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
        membres: str | None = None,
        tous: bool = False,
    ):
        await self._apply_role(interaction, role, membres, tous, add=True)

    @role_group.command(name="retire", description="Retire un rôle à plusieurs membres ou à tout le serveur")
    @app_commands.describe(
        role="Rôle à retirer",
        membres="Mentions ou IDs séparés (ex: @Alice @Bob ou 123,456)",
        tous="Retirer à tous les membres humains du serveur",
    )
    async def role_retire(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
        membres: str | None = None,
        tous: bool = False,
    ):
        await self._apply_role(interaction, role, membres, tous, add=False)

    async def _apply_role(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
        raw_members: str | None,
        all_members: bool,
        *,
        add: bool,
    ):
        guild = interaction.guild
        if not guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return

        bot_member = guild.me
        if not bot_member or role >= bot_member.top_role or role.managed:
            await interaction.response.send_message(
                "Impossible de modifier ce rôle (vérifie la hiérarchie du rôle du bot).",
                ephemeral=True,
            )
            return

        if not all_members and not _parse_member_ids(raw_members):
            await interaction.response.send_message(
                "Indique au moins un membre (`membres`) ou active `tous: True`.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        targets = await _resolve_targets(guild, raw_members, all_members)
        if not targets:
            await interaction.followup.send("Aucun membre valide trouvé.", ephemeral=True)
            return

        action = "ajout" if add else "retrait"
        reason = f"/role {'set' if add else 'retire'} par {interaction.user}"
        ok = 0
        skipped = 0
        errors = 0

        for member in targets:
            has_role = role in member.roles
            if add and has_role:
                skipped += 1
                continue
            if not add and not has_role:
                skipped += 1
                continue
            try:
                if add:
                    await member.add_roles(role, reason=reason)
                else:
                    await member.remove_roles(role, reason=reason)
                ok += 1
            except discord.Forbidden:
                errors += 1
            except discord.HTTPException:
                errors += 1
            if len(targets) > 15:
                await asyncio.sleep(0.25)

        log_kind = "ROLE_SET" if add else "ROLE_REMOVE"
        db.add_log(
            log_kind,
            f"{action} {role.name} ({role.id}) -> ok={ok}, ignorés={skipped}, erreurs={errors} par {interaction.user}",
        )
        await interaction.followup.send(
            f"✅ **{action.capitalize()}** de {role.mention} terminé : **{ok}** mis à jour, **{skipped}** ignorés, **{errors}** erreurs.",
            ephemeral=True,
        )
    @role_group.command(name="remplace", description="Remplace un ancien rôle par un nouveau rôle")
    @app_commands.describe(
        ancien_role="Rôle à retirer",
        nouveau_role="Rôle à ajouter à la place",
        membres="Mentions ou IDs séparés (laisser vide si tous=True)",
        tous="Appliquer à tous les membres humains ayant l'ancien rôle",
    )
    async def role_remplace(
        self,
        interaction: discord.Interaction,
        ancien_role: discord.Role,
        nouveau_role: discord.Role,
        membres: str | None = None,
        tous: bool = False,
    ):
        guild = interaction.guild
        if not guild or not is_special_role(interaction.user):
            await interaction.response.send_message("Réservé au rôle spécial.", ephemeral=True)
            return

        if ancien_role.id == nouveau_role.id:
            await interaction.response.send_message("Les deux rôles sont identiques.", ephemeral=True)
            return

        bot_member = guild.me
        if (
            not bot_member
            or ancien_role >= bot_member.top_role
            or nouveau_role >= bot_member.top_role
            or ancien_role.managed
            or nouveau_role.managed
        ):
            await interaction.response.send_message(
                "Impossible de modifier ces rôles (vérifie la hiérarchie du rôle du bot).",
                ephemeral=True,
            )
            return

        if not tous and not _parse_member_ids(membres):
            await interaction.response.send_message(
                "Indique au moins un membre (`membres`) ou active `tous: True`.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        targets = await _resolve_targets(guild, membres, tous)
        if not targets:
            await interaction.followup.send("Aucun membre valide trouvé.", ephemeral=True)
            return

        reason = f"/role remplace par {interaction.user}"
        ok = 0
        skipped = 0
        errors = 0

        for member in targets:
            has_old = ancien_role in member.roles
            has_new = nouveau_role in member.roles
            if not has_old:
                skipped += 1
                continue
            try:
                if has_new:
                    await member.remove_roles(ancien_role, reason=reason)
                else:
                    await member.remove_roles(ancien_role, reason=reason)
                    await member.add_roles(nouveau_role, reason=reason)
                ok += 1
            except (discord.Forbidden, discord.HTTPException):
                errors += 1
            if len(targets) > 15:
                await asyncio.sleep(0.25)

        db.add_log(
            "ROLE_REPLACE",
            f"{ancien_role.name} -> {nouveau_role.name} | ok={ok}, ignorés={skipped}, erreurs={errors} par {interaction.user}",
        )
        await interaction.followup.send(
            f"✅ Remplacement {ancien_role.mention} → {nouveau_role.mention} terminé : "
            f"**{ok}** mis à jour, **{skipped}** ignorés (n'avaient pas l'ancien rôle), **{errors}** erreurs.",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(RolesSetupCog(bot))
