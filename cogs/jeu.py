import random
import discord
from discord import app_commands
from discord.ext import commands


class RPSView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=60)
        self.author_id = author_id

    async def _play(self, interaction: discord.Interaction, choice: str):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Ce jeu n'est pas pour toi.", ephemeral=True)
            return
        bot_choice = random.choice(["pierre", "feuille", "ciseaux"])
        wins = {("pierre", "ciseaux"), ("feuille", "pierre"), ("ciseaux", "feuille")}
        if choice == bot_choice:
            result = "Égalité !"
        elif (choice, bot_choice) in wins:
            result = "Tu as gagné !"
        else:
            result = "Le bot a gagné !"
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            content=f"Toi : **{choice}** | Bot : **{bot_choice}** -> **{result}**",
            view=self,
        )

    @discord.ui.button(label="Pierre", style=discord.ButtonStyle.secondary)
    async def pierre(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._play(interaction, "pierre")

    @discord.ui.button(label="Feuille", style=discord.ButtonStyle.secondary)
    async def feuille(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._play(interaction, "feuille")

    @discord.ui.button(label="Ciseaux", style=discord.ButtonStyle.secondary)
    async def ciseaux(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._play(interaction, "ciseaux")


class JeuCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="jeu", description="Lance un mini-jeu local (pile_ou_face, devinette, rpc)")
    @app_commands.choices(
        mode=[
            app_commands.Choice(name="Pile ou face", value="coin"),
            app_commands.Choice(name="Devinette (1-20)", value="guess"),
            app_commands.Choice(name="Pierre-Feuille-Ciseaux", value="rps"),
        ]
    )
    @app_commands.describe(
        mode="Type de jeu",
        proposition="Ton choix (pile/face ou un nombre de 1 à 20)",
    )
    async def jeu(
        self,
        interaction: discord.Interaction,
        mode: app_commands.Choice[str],
        proposition: str | None = None,
    ):
        if mode.value == "coin":
            pick = (proposition or "pile").strip().lower()
            outcome = random.choice(["pile", "face"])
            status = "Gagné !" if pick == outcome else "Raté !"
            await interaction.response.send_message(f"Résultat : **{outcome}** ({status})")
            return

        if mode.value == "guess":
            target = random.randint(1, 20)
            try:
                guess = int(proposition) if proposition is not None else random.randint(1, 20)
            except ValueError:
                await interaction.response.send_message("Entre un nombre entier entre 1 et 20.", ephemeral=True)
                return
            msg = f"Nombre secret : **{target}** — Ton essai : **{guess}**. "
            msg += "Bravo !" if guess == target else "Pas cette fois."
            await interaction.response.send_message(msg)
            return

        await interaction.response.send_message(
            "Choisis ton coup :",
            view=RPSView(interaction.user.id),
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(JeuCog(bot))
