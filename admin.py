from datetime import timedelta
import re
import discord
from discord import app_commands
from discord.ext import commands


def _parse_duration(raw: str) -> timedelta | None:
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


class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    async def _run_mute(
        self,
        guild: discord.Guild | None,
        member: discord.Member,
        duration: str,
        reason: str,
    ) -> str:
        if not guild:
            return "Commande utilisable uniquement sur un serveur."
        if member.id == guild.me.id:
            return "Je ne peux pas me mute moi-même."
        if member.guild_permissions.administrator:
            return "Impossible de mute un membre administrateur."
        if member.top_role >= guild.me.top_role and guild.owner_id != guild.me.id:
            return "Je ne peux pas mute ce membre : son rôle est au-dessus ou au même niveau que le mien."

        delta = _parse_duration(duration)
        if not delta:
            return "Durée invalide. Utilise un format comme `30s`, `10m`, `2h` ou `1j` (maximum **28 jours**)."

        until = discord.utils.utcnow() + delta
        try:
            await member.timeout(until, reason=reason)
            return f"🔇 {member.mention} a été mute pendant **{duration}**.\n**Raison :** {reason}"
        except discord.Forbidden:
            return "Permission refusée : vérifie que le bot a **Modérer les membres** et un rôle assez haut."

    @commands.command(name="say")
    @commands.is_owner()
    async def say(self, ctx: commands.Context, *, text: str):
        try:
            await ctx.message.delete()
        except discord.Forbidden:
            pass
        await ctx.send(text)

    @app_commands.command(name="say", description="Fait parler le bot dans ce salon")
    @app_commands.describe(texte="Le message à envoyer")
    async def slash_say(self, interaction: discord.Interaction, texte: str):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.channel or not isinstance(interaction.channel, discord.abc.Messageable):
            await interaction.response.send_message("Salon invalide.", ephemeral=True)
            return
        await interaction.channel.send(texte)
        await interaction.response.send_message("Message envoyé.", ephemeral=True)

    @commands.command(name="clear")
    @commands.is_owner()
    async def clear(self, ctx: commands.Context, amount: int):
        if amount < 1 or amount > 100:
            await ctx.reply("Choisis un nombre entre **1** et **100**.", delete_after=5)
            return
        try:
            await ctx.message.delete()
        except discord.Forbidden:
            pass
        deleted = await ctx.channel.purge(limit=amount)
        msg = await ctx.send(f"🧹 **{len(deleted)}** message(s) supprimé(s).")
        await msg.delete(delay=4)

    @app_commands.command(name="clear", description="Supprime entre 1 et 100 messages dans ce salon")
    @app_commands.describe(nombre="Nombre de messages à supprimer (1 à 100)")
    async def slash_clear(
        self, interaction: discord.Interaction, nombre: app_commands.Range[int, 1, 100]
    ):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.channel or not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Commande utilisable dans un salon textuel.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=nombre)
        await interaction.followup.send(f"🧹 **{len(deleted)}** message(s) supprimé(s).", ephemeral=True)

    @commands.command(name="mute")
    @commands.is_owner()
    async def mute(
        self,
        ctx: commands.Context,
        member: discord.Member,
        duration: str = "10m",
        *,
        reason: str = "Aucune raison précisée",
    ):
        result = await self._run_mute(ctx.guild, member, duration, reason)
        await ctx.send(result)

    @app_commands.command(name="mute", description="Mute temporairement un membre (ex. 10m, 2h, 1j)")
    @app_commands.describe(
        membre="Membre à mute",
        duree="Durée (ex. 30s, 10m, 2h, 1j — défaut : 10m)",
        raison="Raison du mute",
    )
    async def slash_mute(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        duree: str = "10m",
        raison: str = "Aucune raison précisée",
    ):
        if not await self._is_owner_interaction(interaction):
            return
        result = await self._run_mute(interaction.guild, membre, duree, raison)
        await interaction.response.send_message(result)

    @commands.command(name="unmute")
    @commands.is_owner()
    async def unmute(self, ctx: commands.Context, member: discord.Member):
        try:
            await member.timeout(None, reason="Unmute manuel")
            await ctx.send(f"🔊 {member.mention} n'est plus mute.")
        except discord.Forbidden:
            await ctx.reply("Permission refusée : vérifie que le bot a **Modérer les membres**.")

    @app_commands.command(name="unmute", description="Retire le mute d'un membre")
    @app_commands.describe(membre="Membre à unmute")
    async def slash_unmute(self, interaction: discord.Interaction, membre: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        try:
            await membre.timeout(None, reason="Unmute manuel")
            await interaction.response.send_message(f"🔊 {membre.mention} n'est plus mute.")
        except discord.Forbidden:
            await interaction.response.send_message(
                "Permission refusée : vérifie que le bot a **Modérer les membres**.", ephemeral=True
            )

    @say.error
    @clear.error
    @mute.error
    @unmute.error
    async def admin_error(self, ctx: commands.Context, error):
        if isinstance(error, (commands.NotOwner, commands.MissingPermissions)):
            await ctx.reply("Seul le propriétaire du bot peut utiliser cette commande.", delete_after=5)
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.reply("Il manque un argument à ta commande.", delete_after=5)
        elif isinstance(error, commands.BadArgument):
            await ctx.reply("Argument invalide (vérifie le membre ou la valeur saisie).", delete_after=5)


@commands.command(name="unmute", aliases=["unkick", "untimeout"])
@commands.is_owner()
async def unmute_member(
    self,
    ctx: commands.Context,
    member: discord.Member,
    *,
    raison: str = "Fin de l'exclusion / mute",
):
    if not ctx.guild:
        return
    try:
        await member.timeout(None, reason=raison)
        await ctx.send(f"🔊 L'exclusion/mute de {member.mention} a été levée. **Raison :** {raison}")
    except discord.Forbidden:
        await ctx.send(
            "❌ Impossible de lever l'exclusion : vérifie la permission **Modérer les membres** et la hiérarchie des rôles."
        )
    except discord.HTTPException as e:
        await ctx.send(f"❌ Erreur Discord (`{e.status}`) : {e.text}")

import discord
from discord.ext import commands

# Optionnel : ajoute d'autres IDs si tu veux autoriser un co-admin en MP.
ALLOWED_DM_UNMUTE_IDS: set[int] = set()


class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _can_use_dm_unmute(self, user: discord.User | discord.abc.User) -> bool:
        if user.id in ALLOWED_DM_UNMUTE_IDS:
            return True
        return await self.bot.is_owner(user)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        # Uniquement les messages privés (hors bots)
        if message.author.bot or message.guild is not None:
            return

        content = message.content.strip()
        if not content.lower().startswith("!unmute"):
            return

        if not await self._can_use_dm_unmute(message.author):
            await message.channel.send("❌ Seul le propriétaire du bot peut utiliser cette commande en MP.")
            return

        # Formats acceptés :
        # !unmute <guild_id> [raison...]
        # !unmute <guild_id> <user_id> [raison...]
        parts = content.split()
        if len(parts) < 2:
            await message.channel.send(
                "Usage : `!unmute <id_serveur> [id_membre] [raison]`"
            )
            return

        try:
            guild_id = int(parts[1])
        except ValueError:
            await message.channel.send("❌ ID de serveur invalide.")
            return

        guild = self.bot.get_guild(guild_id)
        if guild is None:
            await message.channel.send("❌ Serveur introuvable ou le bot n'y est pas présent.")
            return

        target_id = message.author.id
        reason_start_index = 2

        if len(parts) >= 3:
            try:
                target_id = int(parts[2])
                reason_start_index = 3
            except ValueError:
                target_id = message.author.id
                reason_start_index = 2

        raison = " ".join(parts[reason_start_index:]).strip() or "Levée du timeout via MP"

        member = guild.get_member(target_id)
        if member is None:
            try:
                member = await guild.fetch_member(target_id)
            except discord.NotFound:
                await message.channel.send("❌ Membre introuvable sur ce serveur.")
                return
            except discord.Forbidden:
                await message.channel.send("❌ Impossible de récupérer le membre (permissions manquantes).")
                return

        try:
            await member.timeout(None, reason=raison)
            await message.channel.send(
                f"🔊 Timeout retiré pour **{member}** (`{member.id}`) sur **{guild.name}**.\n"
                f"**Raison :** {raison}"
            )
        except discord.Forbidden:
            await message.channel.send(
                "❌ Permission refusée : vérifie **Modérer les membres** et la hiérarchie des rôles du bot."
            )
        except discord.HTTPException as e:
            await message.channel.send(f"❌ Erreur Discord (`{e.status}`) : {e.text}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Admin(bot))
