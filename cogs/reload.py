import discord
from discord import app_commands
from discord.ext import commands


class Reload(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _normalize_ext(self, cog_name: str) -> str:
        clean = cog_name.strip().removesuffix(".py")
        return clean if clean.startswith("cogs.") else f"cogs.{clean}"

    async def _do_reload(self, cog_name: str) -> str:
        ext = self._normalize_ext(cog_name)
        try:
            await self.bot.reload_extension(ext)
            return f"♻️ Cog `{ext}` rechargé avec succès."
        except commands.ExtensionNotLoaded:
            return f"⚠️ `{ext}` n'est pas chargé. Utilise `/load {cog_name}` si c'est un nouveau Cog."
        except commands.ExtensionNotFound:
            return f"❌ Fichier introuvable pour `{ext}`."
        except commands.ExtensionError as exc:
            return f"❌ Erreur lors du rechargement de `{ext}` :\n`{exc}`"

    async def _do_load(self, cog_name: str) -> str:
        ext = self._normalize_ext(cog_name)
        try:
            await self.bot.load_extension(ext)
            return f"✅ Cog `{ext}` chargé."
        except commands.ExtensionAlreadyLoaded:
            return f"ℹ️ `{ext}` est déjà chargé. Utilise `/reload {cog_name}`."
        except commands.ExtensionError as exc:
            return f"❌ Erreur lors du chargement de `{ext}` :\n`{exc}`"

    async def _do_unload(self, cog_name: str) -> str:
        ext = self._normalize_ext(cog_name)
        if ext == "cogs.reload":
            return "🛑 Tu ne peux pas décharger `cogs.reload` lui-même."
        try:
            await self.bot.unload_extension(ext)
            return f"🗑️ Cog `{ext}` déchargé."
        except commands.ExtensionNotLoaded:
            return f"⚠️ `{ext}` n'est pas chargé."
        except commands.ExtensionError as exc:
            return f"❌ Erreur lors du déchargement de `{ext}` :\n`{exc}`"

    @commands.command(name="reload")
    @commands.is_owner()
    async def reload_cog(self, ctx: commands.Context, cog_name: str):
        await ctx.reply(await self._do_reload(cog_name))

    @app_commands.command(name="reload", description="Recharge un Cog à chaud")
    @app_commands.describe(cog="Nom du Cog (ex. games)")
    async def slash_reload(self, interaction: discord.Interaction, cog: str):
        if not await self._is_owner_interaction(interaction):
            return
        await interaction.response.send_message(await self._do_reload(cog), ephemeral=True)

    @commands.command(name="load")
    @commands.is_owner()
    async def load_cog(self, ctx: commands.Context, cog_name: str):
        await ctx.reply(await self._do_load(cog_name))

    @app_commands.command(name="load", description="Charge un nouveau Cog")
    @app_commands.describe(cog="Nom du Cog (ex. games)")
    async def slash_load(self, interaction: discord.Interaction, cog: str):
        if not await self._is_owner_interaction(interaction):
            return
        await interaction.response.send_message(await self._do_load(cog), ephemeral=True)

    @commands.command(name="unload")
    @commands.is_owner()
    async def unload_cog(self, ctx: commands.Context, cog_name: str):
        await ctx.reply(await self._do_unload(cog_name))

    @app_commands.command(name="unload", description="Décharge un Cog")
    @app_commands.describe(cog="Nom du Cog (ex. games)")
    async def slash_unload(self, interaction: discord.Interaction, cog: str):
        if not await self._is_owner_interaction(interaction):
            return
        await interaction.response.send_message(await self._do_unload(cog), ephemeral=True)

    @reload_cog.error
    @load_cog.error
    @unload_cog.error
    async def cog_mgmt_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.NotOwner):
            await ctx.reply("Seul le propriétaire du bot peut utiliser cette commande.", delete_after=5)
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.reply("Précise le nom du Cog (ex. `?reload games`).", delete_after=5)


async def setup(bot: commands.Bot):
    await bot.add_cog(Reload(bot))
