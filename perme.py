import os
import discord

import database as db

SPECIAL_ROLE_ID = int(os.getenv("SPECIAL_ROLE_ID", "0") or "0")
OWNER_ROLE_ID = int(os.getenv("OWNER_ROLE_ID", "0") or "0")


BOT_OWNER_ID = int(os.getenv("BOT_OWNER_ID", "0") or "0")


def is_bot_owner(user: discord.abc.User | None) -> bool:
    if user is None:
        return False
    return bool(BOT_OWNER_ID and user.id == BOT_OWNER_ID)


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


def _has_exclusive_access(user: discord.abc.User | None) -> bool:
    if user is None:
        return False
    if is_bot_owner(user):
        return True
    if not isinstance(user, discord.Member):
        return False
    allowed_ids = _configured_role_ids(user.guild.id)
    if not allowed_ids:
        return user.guild_permissions.administrator
    return any(role.id in allowed_ids for role in user.roles)


def is_special_role(member: discord.abc.User) -> bool:
    return _has_exclusive_access(member)


def is_staff_member(member: discord.abc.User) -> bool:
    return _has_exclusive_access(member)
