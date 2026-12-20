import json
from pathlib import Path
import discord
from discord import app_commands
from discord.ext import commands

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "counting.json"


class TicTacToeButton(discord.ui.Button["TicTacToeView"]):
    def __init__(self, x: int, y: int):
        super().__init__(style=discord.ButtonStyle.secondary, label="\u200b", row=y)
        self.x = x
        self.y = y

    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if view is None:
            return

        expected_player = view.player_x if view.current_turn == "X" else view.player_o
        if interaction.user.id != expected_player.id:
            await interaction.response.send_message(
                "Ce n'est pas ton tour (ou tu ne fais pas partie de cette partie).",
                ephemeral=True,
            )
            return

        if view.board[self.y][self.x] is not None:
            return

        view.board[self.y][self.x] = view.current_turn
        self.label = view.current_turn
        self.style = (
            discord.ButtonStyle.danger
            if view.current_turn == "X"
            else discord.ButtonStyle.primary
        )
        self.disabled = True

        winner = view.check_winner()
        if winner is not None:
            for child in view.children:
                if isinstance(child, discord.ui.Button):
                    child.disabled = True
            view.stop()

            if winner == "TIE":
                content = f"🤝 Égalité entre {view.player_x.mention} et {view.player_o.mention} !"
            else:
                win_member = view.player_x if winner == "X" else view.player_o
                content = f"🏆 {win_member.mention} (**{winner}**) remporte la partie !"

            await interaction.response.edit_message(content=content, view=view)
            return

        view.current_turn = "O" if view.current_turn == "X" else "X"
        next_player = view.player_x if view.current_turn == "X" else view.player_o
        await interaction.response.edit_message(
            content=f"Morpion : {view.player_x.mention} (❌) vs {view.player_o.mention} (⭕)\nTour de {next_player.mention} (**{view.current_turn}**)",
            view=view,
        )


class TicTacToeView(discord.ui.View):
    def __init__(self, player_x: discord.Member, player_o: discord.Member):
        super().__init__(timeout=180)
        self.player_x = player_x
        self.player_o = player_o
        self.current_turn = "X"
        self.board: list[list[str | None]] = [[None] * 3 for _ in range(3)]

        for y in range(3):
            for x in range(3):
                self.add_item(TicTacToeButton(x, y))

    def check_winner(self) -> str | None:
        lines = []
        for i in range(3):
            lines.append(self.board[i])
            lines.append([self.board[0][i], self.board[1][i], self.board[2][i]])
        lines.append([self.board[0][0], self.board[1][1], self.board[2][2]])
        lines.append([self.board[0][2], self.board[1][1], self.board[2][0]])

        for line in lines:
            if line[0] is not None and line[0] == line[1] == line[2]:
                return line[0]

        if all(cell is not None for row in self.board for cell in row):
            return "TIE"

        return None


class Games(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.counting_channels: dict[int, dict[str, int | None]] = self._load_counting_data()

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _load_counting_data(self) -> dict[int, dict[str, int | None]]:
        if not DATA_FILE.exists():
            return {}
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

        loaded: dict[int, dict[str, int | None]] = {}
        for channel_id_str, state in raw.items():
            try:
                cid = int(channel_id_str)
            except ValueError:
                continue
            loaded[cid] = {
                "count": int(state.get("count", 0) or 0),
                "last_user_id": (
                    int(state["last_user_id"])
                    if state.get("last_user_id") is not None
                    else None
                ),
                "record": int(state.get("record", 0) or 0),
            }
        return loaded

    def _save_counting_data(self) -> None:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        serializable = {
            str(channel_id): state
            for channel_id, state in self.counting_channels.items()
        }
        tmp_file = DATA_FILE.with_suffix(".json.tmp")
        tmp_file.write_text(
            json.dumps(serializable, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_file.replace(DATA_FILE)

    async def _start_morpion(self, author: discord.Member, opponent: discord.Member, send_func, reply_func):
        if opponent.bot:
            await reply_func("Tu ne peux pas défier un bot.")
            return
        if opponent.id == author.id:
            await reply_func("Défie un autre membre du serveur !")
            return

        view = TicTacToeView(author, opponent)
        await send_func(
            f"Morpion : {author.mention} (❌) vs {opponent.mention} (⭕)\nTour de {author.mention} (**X**)",
            view=view,
        )

    async def _activate_counting(self, channel_id: int, send_func):
        self.counting_channels[channel_id] = {
            "count": 0,
            "last_user_id": None,
            "record": 0,
        }
        self._save_counting_data()
        await send_func(
            "🔢 **Jeu du comptage activé dans ce salon !**\n"
            "Règles : envoyez `1`, puis `2`, puis `3`… Impossible de jouer deux fois d'affilée. "
            "Une erreur et ça repart à `1` !"
        )

    @commands.command(name="morpion")
    @commands.is_owner()
    async def morpion(self, ctx: commands.Context, opponent: discord.Member):
        if not isinstance(ctx.author, discord.Member):
            return
        await self._start_morpion(ctx.author, opponent, ctx.send, ctx.reply)

    @app_commands.command(name="morpion", description="Lance une partie de morpion contre un membre")
    @app_commands.describe(adversaire="Membre à défier")
    async def slash_morpion(self, interaction: discord.Interaction, adversaire: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        if not isinstance(interaction.user, discord.Member) or not interaction.channel:
            await interaction.response.send_message("Commande réservée à un salon de serveur.", ephemeral=True)
            return
        if adversaire.bot or adversaire.id == interaction.user.id:
            await self._start_morpion(
                interaction.user,
                adversaire,
                interaction.channel.send,
                lambda msg: interaction.response.send_message(msg, ephemeral=True),
            )
            return
        await interaction.response.send_message("Partie lancée !", ephemeral=True)
        await self._start_morpion(
            interaction.user,
            adversaire,
            interaction.channel.send,
            lambda msg: interaction.followup.send(msg, ephemeral=True),
        )

    @commands.command(name="setup-comptage")
    @commands.is_owner()
    async def setup_comptage(self, ctx: commands.Context):
        await self._activate_counting(ctx.channel.id, ctx.send)

    @app_commands.command(name="setup-comptage", description="Active le jeu du comptage dans ce salon")
    async def slash_setup_comptage(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.channel:
            await interaction.response.send_message("Salon introuvable.", ephemeral=True)
            return
        await interaction.response.send_message("Comptage activé.", ephemeral=True)
        await self._activate_counting(interaction.channel.id, interaction.channel.send)

    @morpion.error
    @setup_comptage.error
    async def games_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.NotOwner):
            await ctx.reply("Seul le propriétaire du bot peut utiliser cette commande.", delete_after=5)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if message.channel.id not in self.counting_channels:
            return
        if message.content.startswith("?"):
            return

        content = message.content.strip()
        if not content.isdigit():
            return

        state = self.counting_channels[message.channel.id]
        expected = (state["count"] or 0) + 1
        number = int(content)

        if number != expected or message.author.id == state["last_user_id"]:
            reason = (
                "tu ne peux pas compter deux fois de suite !"
                if message.author.id == state["last_user_id"]
                else f"le nombre attendu était **{expected}**."
            )
            state["count"] = 0
            state["last_user_id"] = None
            self._save_counting_data()
            await message.add_reaction("❌")
            await message.channel.send(
                f"💥 {message.author.mention} a cassé la chaîne ({reason})\n"
                f"Record du salon : **{state['record']}**. On repart à **1** !"
            )
            return

        state["count"] = number
        state["last_user_id"] = message.author.id
        if number > (state["record"] or 0):
            state["record"] = number
        self._save_counting_data()

        await message.add_reaction("🎉" if number % 50 == 0 else "✅")


async def setup(bot: commands.Bot):
    await bot.add_cog(Games(bot))
