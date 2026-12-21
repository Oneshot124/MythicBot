import discord
from discord.ext import commands

import database as db


class ComptageCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        cfg = db.get_counting(message.guild.id)
        if not cfg or message.channel.id != cfg["channel_id"]:
            return

        content = message.content.strip()
        if not content.isdigit():
            return

        number = int(content)
        expected = int(cfg["current_number"]) + 1
        last_user = int(cfg["last_user_id"])

        if last_user == message.author.id:
            await message.delete()
            await message.channel.send(
                f"{message.author.mention} tu ne peux pas compter deux fois de suite ! Prochain nombre : **{expected}**.",
                delete_after=6,
            )
            return

        if number != expected:
            best = int(cfg["best_number"])
            db.update_counting(message.guild.id, 0, best, 0)
            await message.add_reaction("❌")
            await message.channel.send(
                f"Raté par {message.author.mention} ! On attendait **{expected}**. Retour à **0** (record : **{best}**)."
            )
            return

        best = max(int(cfg["best_number"]), number)
        db.update_counting(message.guild.id, number, best, message.author.id)
        await message.add_reaction("✅")


async def setup(bot: commands.Bot):
    await bot.add_cog(ComptageCog(bot))
