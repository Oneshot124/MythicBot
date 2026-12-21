import discord
from discord import app_commands
from discord.ext import commands

from perme import is_staff_member


class Impersonate(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _get_webhook(self, channel: discord.TextChannel) -> discord.Webhook:
        webhooks = await channel.webhooks()
        for wh in webhooks:
            if wh.name == "MythicImpersonate" and wh.user == self.bot.user:
                return wh
        return await channel.create_webhook(name="MythicImpersonate")

    @app_commands.command(
        name="parler_comme",
        description="Envoie un message via webhook en copiant le profil d'un membre (ou un faux bot)",
    )
    @app_commands.describe(
        message="Le message a envoyer",
        membre="Membre du serveur dont copier le pseudo et l'avatar",
        nom_perso="Nom personnalise (ex: Mario) si tu ne copies pas un membre",
        avatar_url="Lien direct d'image pour l'avatar personnalise (optionnel)",
    )
    async def parler_comme(
        self,
        interaction: discord.Interaction,
        message: str,
        membre: discord.Member | None = None,
        nom_perso: str | None = None,
        avatar_url: str | None = None,
    ):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message(
                "Cette commande fonctionne uniquement dans un salon textuel de serveur.",
                ephemeral=True,
            )
            return

        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusee.", ephemeral=True)
            return

        if not membre and not nom_perso:
            await interaction.response.send_message(
                "Choisis au moins un `membre` ou indique un `nom_perso`.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)

        username = nom_perso.strip()[:80] if nom_perso else membre.display_name[:80]
        final_avatar = avatar_url.strip() if avatar_url else (
            membre.display_avatar.url if membre else None
        )

        try:
            webhook = await self._get_webhook(interaction.channel)
            await webhook.send(
                content=message[:2000],
                username=username,
                avatar_url=final_avatar,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            await interaction.followup.send(
                f"Message envoye en tant que **{username}**.",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "Il me manque la permission **Gerer les webhooks** dans ce salon.",
                ephemeral=True,
            )
        except Exception as exc:
            await interaction.followup.send(f"Erreur : {exc}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Impersonate(bot))
