import discord
from discord.ext import commands

# Remplace par les vrais IDs de salons (ou mets None pour désactiver une catégorie)
MESSAGE_LOG_CHANNEL_ID: int | None = 123456789012345678  # ex. #logs-message
MEMBER_LOG_CHANNEL_ID: int | None = 123456789012345678   # ex. #logs-membre


def _truncate(text: str, limit: int = 1000) -> str:
    if not text:
        return "*[Vide / Pièce jointe ou embed]*"
    return text if len(text) <= limit else f"{text[: limit - 3]}..."


class Logs(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _get_log_channel(
        self, guild: discord.Guild | None, channel_id: int | None
    ) -> discord.TextChannel | None:
        if not guild or not channel_id:
            return None
        channel = guild.get_channel(channel_id)
        if isinstance(channel, discord.TextChannel):
            return channel
        return None

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        channel = await self._get_log_channel(message.guild, MESSAGE_LOG_CHANNEL_ID)
        if not channel or message.channel.id == channel.id:
            return

        embed = discord.Embed(
            title="🗑️ Message supprimé",
            color=discord.Color.red(),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Auteur", value=f"{message.author.mention} (`{message.author.id}`)", inline=True
        )
        embed.add_field(name="Salon", value=message.channel.mention, inline=True)
        embed.add_field(name="Contenu", value=_truncate(message.content), inline=False)

        if message.attachments:
            files_list = "\n".join(a.filename for a in message.attachments[:5])
            embed.add_field(name="Pièces jointes", value=files_list, inline=False)

        await channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not after.guild or after.author.bot:
            return
        if before.content == after.content:
            return

        log_channel = await self._get_log_channel(after.guild, MESSAGE_LOG_CHANNEL_ID)
        if not log_channel or after.channel.id == log_channel.id:
            return

        embed = discord.Embed(
            title="✏️ Message modifié",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Auteur", value=f"{after.author.mention} (`{after.author.id}`)", inline=True
        )
        embed.add_field(
            name="Salon",
            value=f"{after.channel.mention} • [Aller au message]({after.jump_url})",
            inline=True,
        )
        embed.add_field(name="Avant", value=_truncate(before.content), inline=False)
        embed.add_field(name="Après", value=_truncate(after.content), inline=False)

        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        log_channel = await self._get_log_channel(member.guild, MEMBER_LOG_CHANNEL_ID)
        if not log_channel:
            return

        created_ts = int(member.created_at.timestamp())
        embed = discord.Embed(
            title="📥 Arrivée sur le serveur",
            color=discord.Color.green(),
            timestamp=discord.utils.utcnow(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Membre", value=f"{member.mention} (`{member.id}`)", inline=False)
        embed.add_field(name="Compte créé", value=f"<t:{created_ts}:R>", inline=True)
        embed.add_field(name="Membres total", value=str(member.guild.member_count), inline=True)

        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        log_channel = await self._get_log_channel(member.guild, MEMBER_LOG_CHANNEL_ID)
        if not log_channel:
            return

        roles = [r.mention for r in member.roles if r != member.guild.default_role]
        roles_str = ", ".join(roles[:10]) if roles else "Aucun"

        embed = discord.Embed(
            title="📤 Départ du serveur",
            color=discord.Color.dark_grey(),
            timestamp=discord.utils.utcnow(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Membre", value=f"{member} (`{member.id}`)", inline=False)
        embed.add_field(name="Rôles", value=roles_str, inline=False)
        embed.add_field(name="Membres restants", value=str(member.guild.member_count), inline=True)

        await log_channel.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Logs(bot))
