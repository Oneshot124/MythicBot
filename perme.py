import discord
from discord.ext import commands

ALLOWED_USER_IDS: set[int] = {
    123456789012345678,  # remplace par l'ID Discord de ton ami
}


async def is_allowed_user(bot: commands.Bot, user: discord.abc.User) -> bool:
    if user.id in ALLOWED_USER_IDS:
        return True
    return await bot.is_owner(user)


def is_owner_or_friend():
    async def predicate(ctx: commands.Context) -> bool:
        if await is_allowed_user(ctx.bot, ctx.author):
            return True
        raise commands.NotOwner("Non autorisé")
    return commands.check(predicate)
