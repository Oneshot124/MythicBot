import asyncio
import random
import discord
from discord import app_commands
from discord.ext import commands

WHEEL_ITEMS = [
    ("💎", "Jackpot +500 XP"),
    ("🔥", "Coup critique"),
    ("🍀", "Chance +100 XP"),
    ("💀", "Malédiction"),
    ("🛡️", "Bouclier"),
    ("⚡", "Éclair"),
    ("🪙", "Pièce +50 XP"),
    ("🎁", "Coffret mystère"),
]


def _render_wheel_embed(index: int, *, spinning: bool, author: discord.abc.User) -> discord.Embed:
    n = len(WHEEL_ITEMS)
    lines = []
    for offset in range(-2, 3):
        i = (index + offset) % n
        emoji, label = WHEEL_ITEMS[i]
        if offset == 0:
            lines.append(f"➡️ **{emoji} {label}** ⬅️")
        else:
            lines.append(f"  {emoji} {label}")

    emoji, label = WHEEL_ITEMS[index % n]
    color = discord.Color.gold() if not spinning else discord.Color.blurple()
    title = "🎡 Roue de la fortune — Résultat !" if not spinning else "🎡 Roue de la fortune — Rotation..."

    embed = discord.Embed(title=title, color=color)
    embed.description = "\n".join(lines)
    embed.add_field(
        name="Résultat" if not spinning else "En cours",
        value=f"**{emoji} {label}**",
        inline=False,
    )
    embed.set_footer(text=f"Lancée par {author.display_name}")
    return embed


class WheelView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=120)
        self.author_id = author_id
        self.busy = False

    @discord.ui.button(label="Relancer la roue", style=discord.ButtonStyle.primary, emoji="🎡")
    async def spin_again(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Cette roue n'est pas pour toi.", ephemeral=True)
            return
        if self.busy:
            await interaction.response.send_message("La roue tourne déjà.", ephemeral=True)
            return

        self.busy = True
        button.disabled = True
        await interaction.response.edit_message(
            embed=_render_wheel_embed(random.randrange(len(WHEEL_ITEMS)), spinning=True, author=interaction.user),
            view=self,
        )

        final_idx = await run_wheel_animation(interaction.message, interaction.user)
        button.disabled = False
        self.busy = False
        await interaction.message.edit(
            embed=_render_wheel_embed(final_idx, spinning=False, author=interaction.user),
            view=self,
        )


async def run_wheel_animation(message: discord.Message | None, author: discord.abc.User) -> int:
    n = len(WHEEL_ITEMS)
    start = random.randrange(n)
    steps = random.randint(7, 11)
    idx = start

    for step in range(steps):
        idx = (start + step + 1) % n
        if message is not None:
            delay = 0.25 + (step / steps) * 0.45
            await asyncio.sleep(delay)
            try:
                await message.edit(embed=_render_wheel_embed(idx, spinning=True, author=author))
            except discord.HTTPException:
                break
    return idx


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

    @app_commands.command(name="jeu", description="Lance un mini-jeu local (roue, pile_ou_face, devinette, rpc)")
    @app_commands.choices(
        mode=[
            app_commands.Choice(name="Roue de la fortune", value="wheel"),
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
        if mode.value == "wheel":
            view = WheelView(interaction.user.id)
            view.busy = True
            for item in view.children:
                item.disabled = True

            start_idx = random.randrange(len(WHEEL_ITEMS))
            await interaction.response.send_message(
                embed=_render_wheel_embed(start_idx, spinning=True, author=interaction.user),
                view=view,
            )
            msg = await interaction.original_response()
            final_idx = await run_wheel_animation(msg, interaction.user)

            for item in view.children:
                item.disabled = False
            view.busy = False
            await msg.edit(
                embed=_render_wheel_embed(final_idx, spinning=False, author=interaction.user),
                view=view,
            )
            return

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
