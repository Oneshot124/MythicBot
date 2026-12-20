import os
import discord
from discord.ext import commands


def parse_id_set(env_name: str) -> set[int]:
    raw = os.getenv(env_name, "")
    return {int(p.strip()) for p in raw.split(",") if p.strip().isdigit()}


ALLOWED_USER_IDS: set[int] = parse_id_set("ALLOWED_USER_IDS")
STAFF_ROLE_IDS: set[int] = parse_id_set("STAFF_ROLE_IDS")


async def is_owner_or_friend(bot: commands.Bot, user: discord.abc.User) -> bool:
    if user.id in ALLOWED_USER_IDS:
        return True
    return await bot.is_owner(user)


def is_staff_member(user: discord.abc.User | discord.Member) -> bool:
    if user.id in ALLOWED_USER_IDS:
        return True
    if isinstance(user, discord.Member):
        if user.guild_permissions.administrator or user.guild_permissions.manage_guild:
            return True
        return any(role.id in STAFF_ROLE_IDS for role in user.roles)
    return False
