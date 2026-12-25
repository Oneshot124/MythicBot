import os
import discord

import database as db

SPECIAL_ROLE_ID = int(os.getenv("SPECIAL_ROLE_ID", "0") or "0")

# Optionnel : mets ici l'ID de ton rôle directement si tu ne veux pas passer par Render
OWNER_ROLE_ID = int(os.getenv("OWNER_ROLE_ID", "0") or "0")

# Optionnel : garde ton ID Discord en secours pour ne jamais te bloquer hors du bot
BOT_OWNER_ID = int(os.getenv("BOT_OWNER_ID", "0") or "0")


def _configured_role_ids(guild_id: int) -> set[int]:
    ids: set[int] = set()
    if OWNER_ROLE_ID:
        ids.add(OWNER_ROLE_ID)
    elif SPECIAL_ROLE_ID:
        ids.add(SPECIAL_ROLE_ID)
    else:
        ids.update(db.get_allowed_roles(guild_id))
    return ids


def get_special_role_id() -> int:
    return OWNER_ROLE_ID or SPECIAL_ROLE_ID


def get_allowed_role_ids(guild_id: int) -> set[int]:
    return _configured_role_ids(guild_id)


def _has_exclusive_access(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if BOT_OWNER_ID and member.id == BOT_OWNER_ID:
        return True
    allowed_ids = _configured_role_ids(member.guild.id)
    if not allowed_ids:
        # Secours uniquement si aucun rôle n'est configuré (évite un lock total)
        return member.guild_permissions.administrator
    return any(role.id in allowed_ids for role in member.roles)


def is_special_role(member: discord.abc.User) -> bool:
    return _has_exclusive_access(member)


def is_staff_member(member: discord.abc.User) -> bool:
    return _has_exclusive_access(member)
