import os
import discord

SPECIAL_ROLE_ID = int(os.getenv("SPECIAL_ROLE_ID", "0") or "0")


def get_special_role_id() -> int:
    return SPECIAL_ROLE_ID


def is_special_role(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    if SPECIAL_ROLE_ID and any(r.id == SPECIAL_ROLE_ID for r in member.roles):
        return True
    return any(r.name.lower() in {"fondateur", "owner", "special", "admin"} for r in member.roles)


def is_staff_member(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    perms = member.guild_permissions
    if perms.administrator or perms.manage_guild or perms.manage_roles or perms.moderate_members:
        return True
    if SPECIAL_ROLE_ID and any(r.id == SPECIAL_ROLE_ID for r in member.roles):
        return True
    return any(
        r.name.lower() in {"staff", "admin", "administrateur", "modo", "modérateur", "moderateur"}
        for r in member.roles
    )
