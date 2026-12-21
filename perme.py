import discord


def is_staff_member(member: discord.abc.User) -> bool:
    if isinstance(member, discord.Member):
        perms = member.guild_permissions
        if perms.administrator or perms.manage_guild or perms.manage_roles:
            return True
        return any(
            r.name.lower() in {"staff", "admin", "administrateur", "modo", "modérateur", "moderateur"}
            for r in member.roles
        )
    return False
