import asyncio
import random
import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member

# (emoji, label, weight)
DEFAULT_WHEEL_ITEMS: list[tuple[str, str, int]] = [
    ("💎", "Jackpot +500 XP", 1),
    ("🔥", "Coup critique", 3),
    ("🍀", "Chance +100 XP", 6),
    ("💀", "Malédiction", 5),
    ("🛡️", "Bouclier", 6),
    ("⚡", "Éclair", 4),
    ("🪙", "Pièce +50 XP", 8),
    ("🎁", "Coffret mystère", 3),
]


def _get_guild_wheel(guild_id: int) -> list[tuple[str, str, int]]:
    rows = db.get_wheel_prizes(guild_id)
    if len(rows) >= 2:
        return [(emoji, label, weight) for _, emoji, label, weight in rows]
    return DEFAULT_WHEEL_ITEMS


def _pick_weighted_index(items: list[tuple[str, str, int]]) -> int:
    weights = [max(1, min(10, w)) for _, _, w in items]
    return random.choices(range(len(items)), weights=weights, k=1)[0]


def _render_wheel_embed(
    items: list[tuple[str, str, int]],
    index: int,
    *,
    spinning: bool,
    author: discord.abc.User,
) -> discord.Embed:
    n = len(items)
    total_weight = sum(max(1, min(10, w)) for _, _, w in items) or 1
    lines = []
    for offset in range(-2, 3):
        i = (index + offset) % n
        emoji, label, weight = items[i]
        pct = (weight / total_weight) * 100
        if offset == 0:
            lines.append(f"➡️ **{emoji} {label}** *(poids {weight}/10 · {pct:.0f}%)* ⬅️")
        else:
            lines.append(f"  {emoji} {label} *(poids {weight}/10)*")

    emoji, label, weight = items[index % n]
    pct = (weight / total_weight) * 100
    color = discord.Color.gold() if not spinning else discord.Color.blurple()
    title = "🎡 Roue de la fortune — Résultat !" if not spinning else "🎡 Roue de la fortune — Rotation..."

    embed = discord.Embed(title=title, color=color)
    embed.description = "\n".join(lines)
    embed.add_field(
        name="Résultat" if not spinning else "En cours",
        value=f"**{emoji} {label}** — rareté/poids **{weight}/10** ({pct:.1f}%)",
        inline=False,
    )
    embed.set_footer(text=f"Lancée par {author.display_name}")
    return embed


class WheelView(discord.ui.View):
    def __init__(self, author_id: int, guild_id: int):
        super().__init__(timeout=120)
        self.author_id = author_id
        self.guild_id = guild_id
        self.busy = False

    @discord.ui.button(label="Relancer la roue", style=discord.ButtonStyle.primary, emoji="🎡")
    async def spin_again(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Cette roue n'est pas pour toi.", ephemeral=True)
            return
        if self.busy:
            await interaction.response.send_message("La roue tourne déjà.", ephemeral=True)
            return

        items = _get_guild_wheel(self.guild_id)
        target_idx = _pick_weighted_index(items)
        self.busy = True
        button.disabled = True
        await interaction.response.edit_message(
            embed=_render_wheel_embed(items, random.randrange(len(items)), spinning=True, author=interaction.user),
            view=self,
        )

        final_idx = await run_wheel_animation(interaction.message, items, interaction.user, target_idx)
        button.disabled = False
        self.busy = False
        await interaction.message.edit(
            embed=_render_wheel_embed(items, final_idx, spinning=False, author=interaction.user),
            view=self,
        )


async def run_wheel_animation(
    message: discord.Message | None,
    items: list[tuple[str, str, int]],
    author: discord.abc.User,
    target_idx: int,
) -> int:
    n = len(items)
    steps = random.randint(7, 11)
    start = (target_idx - steps) % n
    idx = start

    for step in range(steps):
        idx = (start + step + 1) % n
        if message is not None:
            delay = 0.25 + (step / steps) * 0.45
            await asyncio.sleep(delay)
            try:
                await message.edit(embed=_render_wheel_embed(items, idx, spinning=True, author=author))
            except discord.HTTPException:
                break
    return target_idx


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

    jeu_group = app_commands.Group(name="jeu", description="Mini-jeux locaux et roue personnalisable")

    @jeu_group.command(name="roue", description="Lance la roue de la fortune en embed")
    async def roue(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return

        items = _get_guild_wheel(interaction.guild.id)
        target_idx = _pick_weighted_index(items)
        view = WheelView(interaction.user.id, interaction.guild.id)
        view.busy = True
        for item in view.children:
            item.disabled = True

        start_idx = random.randrange(len(items))
        await interaction.response.send_message(
            embed=_render_wheel_embed(items, start_idx, spinning=True, author=interaction.user),
            view=view,
        )
        msg = await interaction.original_response()
        final_idx = await run_wheel_animation(msg, items, interaction.user, target_idx)

        for item in view.children:
            item.disabled = False
        view.busy = False
        await msg.edit(
            embed=_render_wheel_embed(items, final_idx, spinning=False, author=interaction.user),
            view=view,
        )

    @jeu_group.command(name="roue_ajouter", description="Ajoute un lot avec rareté/poids (1 à 10) (staff)")
    @app_commands.describe(
        emoji="Emoji du lot (ex: 🎟️)",
        lot="Nom du lot (ex: VIP 1 jour)",
        poids="1 = très rare, 5 = normal, 10 = très fréquent",
    )
    async def roue_ajouter(
        self,
        interaction: discord.Interaction,
        emoji: str,
        lot: str,
        poids: app_commands.Range[int, 1, 10] = 5,
    ):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        prize_id = db.add_wheel_prize(interaction.guild.id, emoji.strip(), lot.strip(), int(poids))
        await interaction.response.send_message(
            f"Lot **#{prize_id}** ajouté : {emoji.strip()} **{lot.strip()}** (poids **{int(poids)}/10**).",
            ephemeral=True,
        )

    @jeu_group.command(name="roue_liste", description="Liste les lots actifs et leurs chances")
    async def roue_liste(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return

        rows = db.get_wheel_prizes(interaction.guild.id)
        if not rows:
            total = sum(w for _, _, w in DEFAULT_WHEEL_ITEMS) or 1
            txt = "\n".join(
                f"• {e} {l} — poids {w}/10 ({w / total * 100:.1f}%)"
                for e, l, w in DEFAULT_WHEEL_ITEMS
            )
            await interaction.response.send_message(f"**Lots par défaut :**\n{txt}", ephemeral=True)
            return

        total = sum(w for _, _, _, w in rows) or 1
        txt = "\n".join(
            f"• **#{pid}** {e} {l} — poids {w}/10 ({w / total * 100:.1f}%)"
            for pid, e, l, w in rows
        )
        await interaction.response.send_message(f"**Lots personnalisés :**\n{txt}", ephemeral=True)

    @jeu_group.command(name="roue_supprimer", description="Supprime un lot par son ID (staff)")
    async def roue_supprimer(self, interaction: discord.Interaction, id_lot: int):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        removed = db.remove_wheel_prize(interaction.guild.id, id_lot)
        msg = f"Lot **#{id_lot}** supprimé." if removed else f"Aucun lot **#{id_lot}** trouvé."
        await interaction.response.send_message(msg, ephemeral=True)

    @jeu_group.command(name="roue_reset", description="Revient aux lots par défaut de la roue (staff)")
    async def roue_reset(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        db.clear_wheel_prizes(interaction.guild.id)
        await interaction.response.send_message("Roue réinitialisée aux lots par défaut.", ephemeral=True)

    @jeu_group.command(name="pile_ou_face", description="Lance un pile ou face")
    async def pile_ou_face(self, interaction: discord.Interaction, choix: str = "pile"):
        pick = choix.strip().lower()
        outcome = random.choice(["pile", "face"])
        status = "Gagné !" if pick == outcome else "Raté !"
        await interaction.response.send_message(f"Résultat : **{outcome}** ({status})")

    @jeu_group.command(name="devinette", description="Devine un nombre entre 1 et 20")
    async def devinette(self, interaction: discord.Interaction, nombre: int):
        target = random.randint(1, 20)
        msg = f"Nombre secret : **{target}** — Ton essai : **{nombre}**. "
        msg += "Bravo !" if nombre == target else "Pas cette fois."
        await interaction.response.send_message(msg)

    @jeu_group.command(name="rpc", description="Pierre-Feuille-Ciseaux contre le bot")
    async def rpc(self, interaction: discord.Interaction):
        await interaction.response.send_message("Choisis ton coup :", view=RPSView(interaction.user.id))


async def setup(bot: commands.Bot):
    await bot.add_cog(JeuCog(bot))
