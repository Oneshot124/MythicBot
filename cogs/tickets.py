import discord
from discord import app_commands
from discord.ext import commands, tasks
import database as db
from perme import STAFF_ROLE_IDS, is_staff_member


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Fermer le ticket", style=discord.ButtonStyle.danger, custom_id="mythic:close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        ch = interaction.channel
        if not isinstance(ch, discord.TextChannel):
            await interaction.response.send_message("Salon invalide.", ephemeral=True)
            return
        db.close_ticket_db(channel_id=ch.id)
        db.add_log("TICKET_CLOSE", f"Ticket #{ch.name} fermé par {interaction.user}")
        await interaction.response.send_message("🔒 Fermeture du ticket...")
        await ch.delete(reason=f"Fermé par {interaction.user}")


class OpenTicketView(discord.ui.View):
    def __init__(self, cog: "Tickets"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Ouvrir un ticket", style=discord.ButtonStyle.primary, custom_id="mythic:open_ticket")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.create_ticket(interaction, "Demande de support")


class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._counter = 0

    async def cog_load(self):
        self.bot.add_view(CloseTicketView())
        self.bot.add_view(OpenTicketView(self))
        self.flush_web_replies.start()

    async def cog_unload(self):
        self.flush_web_replies.cancel()

    @tasks.loop(seconds=3)
    async def flush_web_replies(self):
        for tid, ch_id, lines in db.pop_pending_replies():
            ch = self.bot.get_channel(ch_id)
            if isinstance(ch, discord.TextChannel):
                for line in lines:
                    await ch.send(line)
                db.add_log("TICKET_SYNC", f"Réponse web envoyée sur {tid}")

    async def create_ticket(self, interaction: discord.Interaction, sujet: str):
        guild = interaction.guild
        if not guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, read_message_history=True),
        }
        for rid in STAFF_ROLE_IDS:
            role = guild.get_role(rid)
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        self._counter += 1
        tid = f"T-{guild.id}-{self._counter}"
        ch = await guild.create_text_channel(name=f"ticket-{interaction.user.name.lower()}"[:90], overwrites=overwrites)
        db.add_ticket(tid, guild.id, ch.id, interaction.user.id, str(interaction.user), sujet)
        db.add_log("TICKET_OPEN", f"{tid} ouvert par {interaction.user} : {sujet}")
        embed = discord.Embed(title=f"🎫 {tid}", description=f"**Demandeur :** {interaction.user.mention}\n**Sujet :** {sujet}", color=discord.Color.blurple())
        await ch.send(content=interaction.user.mention, embed=embed, view=CloseTicketView())
        await interaction.response.send_message(f"✅ Ticket créé : {ch.mention}", ephemeral=True)

    @app_commands.command(name="ticket-panel", description="Affiche le panneau tickets")
    async def ticket_panel(self, interaction: discord.Interaction):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return
        await interaction.response.send_message(
            embed=discord.Embed(title="Support", description="Clique pour ouvrir un ticket.", color=discord.Color.green()),
            view=OpenTicketView(self),
        )

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        db.add_ticket_message(channel_id=message.channel.id, author=str(message.author), source="discord", content=message.content)


async def setup(bot: commands.Bot):
    await bot.add_cog(Tickets(bot))
