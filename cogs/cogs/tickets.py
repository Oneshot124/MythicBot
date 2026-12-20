from datetime import datetime, timezone
from typing import Any
import discord
from discord import app_commands
from discord.ext import commands

# IDs des co-admins / staff autorisés à voir et gérer tous les tickets
STAFF_USER_IDS: set[int] = set()
STAFF_ROLE_IDS: set[int] = set()

# Stockage partagé simple (remplaçable par SQLite/Postgres sur Render)
TICKETS_STORE: dict[str, dict[str, Any]] = {}


def _is_staff(member: discord.abc.User | discord.Member) -> bool:
    if member.id in STAFF_USER_IDS:
        return True
    if isinstance(member, discord.Member):
        return any(role.id in STAFF_ROLE_IDS for role in member.roles)
    return False


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Fermer le ticket",
        style=discord.ButtonStyle.danger,
        custom_id="mythicbot:close_ticket",
    )
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("Salon invalide.", ephemeral=True)
            return

        for ticket_id, data in TICKETS_STORE.items():
            if data.get("channel_id") == channel.id:
                data["status"] = "closed"
                data["closed_by"] = interaction.user.id
                data["closed_at"] = datetime.now(timezone.utc).isoformat()
                break

        await interaction.response.send_message("🔒 Fermeture du ticket dans 3 secondes...")
        await channel.delete(reason=f"Ticket fermé par {interaction.user}")


class OpenTicketView(discord.ui.View):
    def __init__(self, cog: "Tickets"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(
        label="Ouvrir un ticket",
        style=discord.ButtonStyle.primary,
        custom_id="mythicbot:open_ticket",
    )
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.create_ticket_channel(interaction, sujet="Demande de support")


class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._ticket_counter = 0

    async def cog_load(self):
        self.bot.add_view(CloseTicketView())
        self.bot.add_view(OpenTicketView(self))

    async def create_ticket_channel(self, interaction: discord.Interaction, sujet: str):
        guild = interaction.guild
        if not guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Utilisable uniquement sur un serveur.", ephemeral=True)
            return

        # Évite les doublons ouverts par le même membre
        for t in TICKETS_STORE.values():
            if t.get("guild_id") == guild.id and t.get("author_id") == interaction.user.id and t.get("status") == "open":
                await interaction.response.send_message(
                    f"Tu as déjà un ticket ouvert : <#{t['channel_id']}>.", ephemeral=True
                )
                return

        overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True, attach_files=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, manage_channels=True, read_message_history=True
            ),
        }

        for role_id in STAFF_ROLE_IDS:
            role = guild.get_role(role_id)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True
                )

        self._ticket_counter += 1
        ticket_id = f"T-{guild.id}-{self._ticket_counter}"
        safe_name = f"ticket-{interaction.user.name.lower()}"[:90]

        channel = await guild.create_text_channel(
            name=safe_name,
            overwrites=overwrites,
            topic=f"Ticket {ticket_id} | Auteur: {interaction.user.id} | Sujet: {sujet}",
            reason=f"Ticket ouvert par {interaction.user}",
        )

        TICKETS_STORE[ticket_id] = {
            "id": ticket_id,
            "guild_id": guild.id,
            "channel_id": channel.id,
            "author_id": interaction.user.id,
            "author_name": str(interaction.user),
            "subject": sujet,
            "status": "open",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "messages": [
                {
                    "author": str(interaction.user),
                    "source": "discord",
                    "content": sujet,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ],
        }

        embed = discord.Embed(
            title=f"🎫 Ticket {ticket_id}",
            description=f"**Sujet :** {sujet}\nExplique ton problème ici, le support va te répondre.",
            color=discord.Color.blurple(),
        )
        await channel.send(content=interaction.user.mention, embed=embed, view=CloseTicketView())
        await interaction.response.send_message(f"✅ Ticket créé : {channel.mention}", ephemeral=True)

    @app_commands.command(name="ticket-panel", description="Affiche le panneau pour ouvrir un ticket")
    async def ticket_panel(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_guild and not _is_staff(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        embed = discord.Embed(
            title="Support — Tickets",
            description="Clique sur **Ouvrir un ticket** pour créer un salon privé avec l'équipe.",
            color=discord.Color.green(),
        )
        await interaction.response.send_message(embed=embed, view=OpenTicketView(self))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        for ticket in TICKETS_STORE.values():
            if ticket.get("channel_id") == message.channel.id and ticket.get("status") == "open":
                ticket["messages"].append(
                    {
                        "author": str(message.author),
                        "source": "discord",
                        "content": message.content,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                break


async def setup(bot: commands.Bot):
    await bot.add_cog(Tickets(bot))
