import re
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member


def _slug_channel_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.strip().lower()).strip("-")
    return (slug or "nouveau-salon")[:95]


class ConfirmDeleteChannelView(discord.ui.View):
    def __init__(self, channel: discord.abc.GuildChannel, author_id: int):
        super().__init__(timeout=45)
        self.channel = channel
        self.author_id = author_id

    @discord.ui.button(label="Supprimer définitivement", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Seul l'auteur peut confirmer.", ephemeral=True)
            return
        name = self.channel.name
        channel_id = self.channel.id
        try:
            await self.channel.delete(reason=f"/salon_suppr par {interaction.user}")
            db.add_log("CHANNEL_DEL", f"#{name} ({channel_id}) par {interaction.user}")
            for item in self.children:
                item.disabled = True
            await interaction.response.edit_message(content=f"🗑️ Salon **#{name}** supprimé.", view=self)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes pour supprimer ce salon.", ephemeral=True)

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Seul l'auteur peut annuler.", ephemeral=True)
            return
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Suppression annulée.", view=self)


class SalonsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="salon_creer", description="Crée un salon texte, vocal ou une catégorie")
    @app_commands.choices(
        type=[
            app_commands.Choice(name="Texte", value="text"),
            app_commands.Choice(name="Vocal", value="voice"),
            app_commands.Choice(name="Catégorie", value="category"),
        ]
    )
    @app_commands.describe(
        nom="Nom du salon ou de la catégorie",
        type="Type à créer (texte par défaut)",
        categorie="Catégorie parente (ignorée si type = Catégorie)",
        sujet="Sujet / topic (salons texte uniquement)",
    )
    async def salon_creer(
        self,
        interaction: discord.Interaction,
        nom: str,
        type: app_commands.Choice[str] | None = None,
        categorie: discord.CategoryChannel | None = None,
        sujet: str | None = None,
    ):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        kind = type.value if type else "text"
        reason = f"/salon_creer par {interaction.user}"

        try:
            if kind == "category":
                cat = await interaction.guild.create_category(name=nom.strip()[:95], reason=reason)
                db.add_log("CAT_CREATE", f"{cat.name} ({cat.id}) par {interaction.user}")
                await interaction.response.send_message(f"📁 Catégorie **{cat.name}** créée.", ephemeral=True)
                return

            slug = _slug_channel_name(nom)
            if kind == "voice":
                ch = await interaction.guild.create_voice_channel(
                    name=nom.strip()[:95],
                    category=categorie,
                    reason=reason,
                )
            else:
                ch = await interaction.guild.create_text_channel(
                    name=slug,
                    category=categorie,
                    topic=(sujet or "")[:1024] or None,
                    reason=reason,
                )

            db.add_log("CHANNEL_CREATE", f"#{ch.name} ({kind}) par {interaction.user}")
            await interaction.response.send_message(f"✅ Salon {ch.mention} créé.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Il me manque la permission **Gérer les salons**.", ephemeral=True)

    @app_commands.command(name="salon_edit", description="Modifie un salon (nom, sujet, slowmode, nsfw, catégorie)")
    @app_commands.describe(
        salon="Salon à modifier (salon actuel par défaut)",
        nom="Nouveau nom",
        sujet="Nouveau sujet (salons texte)",
        slowmode="Délai entre messages en secondes (0 à 21600)",
        nsfw="Activer ou désactiver le mode NSFW",
        categorie="Déplacer vers cette catégorie",
    )
    async def salon_edit(
        self,
        interaction: discord.Interaction,
        salon: discord.TextChannel | None = None,
        nom: str | None = None,
        sujet: str | None = None,
        slowmode: app_commands.Range[int, 0, 21600] | None = None,
        nsfw: bool | None = None,
        categorie: discord.CategoryChannel | None = None,
    ):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        target = salon or (interaction.channel if isinstance(interaction.channel, discord.TextChannel) else None)
        if not target:
            await interaction.response.send_message("Choisis un salon texte valide.", ephemeral=True)
            return

        kwargs: dict[str, object] = {}
        if nom is not None:
            kwargs["name"] = _slug_channel_name(nom)
        if sujet is not None:
            kwargs["topic"] = sujet[:1024]
        if slowmode is not None:
            kwargs["slowmode_delay"] = int(slowmode)
        if nsfw is not None:
            kwargs["nsfw"] = nsfw
        if categorie is not None:
            kwargs["category"] = categorie

        if not kwargs:
            await interaction.response.send_message("Aucun champ à modifier.", ephemeral=True)
            return

        try:
            await target.edit(**kwargs, reason=f"/salon_edit par {interaction.user}")
            db.add_log("CHANNEL_EDIT", f"#{target.name} ({list(kwargs.keys())}) par {interaction.user}")
            await interaction.response.send_message(f"✏️ Salon {target.mention} mis à jour.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Il me manque la permission **Gérer les salons**.", ephemeral=True)

    @app_commands.command(name="salon_lock", description="Verrouille ou déverrouille un salon pour @everyone")
    async def salon_lock(
        self,
        interaction: discord.Interaction,
        verrouiller: bool = True,
        salon: discord.TextChannel | None = None,
    ):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        target = salon or (interaction.channel if isinstance(interaction.channel, discord.TextChannel) else None)
        if not target:
            await interaction.response.send_message("Salon texte introuvable.", ephemeral=True)
            return

        overwrite = target.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = False if verrouiller else None
        try:
            await target.set_permissions(
                interaction.guild.default_role,
                overwrite=overwrite,
                reason=f"/salon_lock par {interaction.user}",
            )
            state = "🔒 verrouillé" if verrouiller else "🔓 déverrouillé"
            db.add_log("CHANNEL_LOCK", f"#{target.name} -> {state} par {interaction.user}")
            await interaction.response.send_message(f"{target.mention} est maintenant {state}.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("Permissions insuffisantes.", ephemeral=True)

    @app_commands.command(name="salon_suppr", description="Supprime un salon (avec confirmation)")
    async def salon_suppr(self, interaction: discord.Interaction, salon: discord.abc.GuildChannel):
        if not interaction.guild or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        view = ConfirmDeleteChannelView(salon, interaction.user.id)
        await interaction.response.send_message(
            f"⚠️ Confirmer la suppression de **{salon.name}** (`{salon.id}`) ?",
            view=view,
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(SalonsCog(bot))
