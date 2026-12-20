from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import discord
from discord import app_commands
from discord.ext import commands

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "truces.json"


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

    if delta > timedelta(days=7):
        return None
    return delta


def _pair_key(user_a: int, user_b: int) -> str:
    low, high = sorted((user_a, user_b))
    return f"{low}:{high}"


class Treve(commands.Cog):
    """Empêche deux membres de se ping ou de se répondre pendant un temps donné."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.truces: dict[int, dict[str, str]] = self._load_data()

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _load_data(self) -> dict[int, dict[str, str]]:
        if not DATA_FILE.exists():
            return {}
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

        loaded: dict[int, dict[str, str]] = {}
        for gid_str, pairs in raw.items():
            try:
                gid = int(gid_str)
            except ValueError:
                continue
            if isinstance(pairs, dict):
                loaded[gid] = {str(k): str(v) for k, v in pairs.items()}
        return loaded

    def _save_data(self) -> None:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.truces, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(DATA_FILE)

    def _cleanup_expired(self, guild_id: int) -> None:
        guild_map = self.truces.get(guild_id)
        if not guild_map:
            return
        now = datetime.now(timezone.utc)
        expired = []
        for key, iso in guild_map.items():
            try:
                if datetime.fromisoformat(iso) <= now:
                    expired.append(key)
            except ValueError:
                expired.append(key)
        for key in expired:
            del guild_map[key]
        if not guild_map:
            self.truces.pop(guild_id, None)
        if expired:
            self._save_data()

    def _is_pair_blocked(self, guild_id: int, author_id: int, target_id: int) -> bool:
        self._cleanup_expired(guild_id)
        guild_map = self.truces.get(guild_id)
        if not guild_map:
            return False
        return _pair_key(author_id, target_id) in guild_map

    def _activate_treve(self, guild_id: int, membre_a: discord.Member, membre_b: discord.Member, duree: str) -> str:
        if membre_a.id == membre_b.id:
            return "Choisis deux membres différents."
        delta = _parse_duration(duree)
        if not delta:
            return "Durée invalide (ex. `10m`, `1h`, `2j`, max `7j`)."

        expires_at = datetime.now(timezone.utc) + delta
        guild_map = self.truces.setdefault(guild_id, {})
        guild_map[_pair_key(membre_a.id, membre_b.id)] = expires_at.isoformat()
        self._save_data()
        ts = int(expires_at.timestamp())
        return (
            f"🕊️ Trêve activée entre {membre_a.mention} et {membre_b.mention} "
            f"(plus de ping ni de réponse entre eux, expire <t:{ts}:R>)."
        )

    def _remove_treve(self, guild_id: int, membre_a: discord.Member, membre_b: discord.Member) -> str:
        guild_map = self.truces.get(guild_id)
        key = _pair_key(membre_a.id, membre_b.id)
        if not guild_map or key not in guild_map:
            return "Aucune trêve active entre ces deux membres."
        del guild_map[key]
        if not guild_map:
            self.truces.pop(guild_id, None)
        self._save_data()
        return f"✅ Trêve levée entre {membre_a.mention} et {membre_b.mention}."

    def _list_treves(self, guild_id: int) -> str:
        self._cleanup_expired(guild_id)
        guild_map = self.truces.get(guild_id, {})
        if not guild_map:
            return "Aucune trêve active sur ce serveur."
        lines = []
        for key, iso in guild_map.items():
            a_id, b_id = (int(x) for x in key.split(":"))
            ts = int(datetime.fromisoformat(iso).timestamp())
            lines.append(f"• <@{a_id}> ↔ <@{b_id}> (fin <t:{ts}:R>)")
        return "🕊️ **Trêves actives :**\n" + "\n".join(lines)

    @commands.command(name="treve", aliases=["anti-embrouille", "anti"])
    @commands.is_owner()
    async def treve_add(self, ctx: commands.Context, membre_a: discord.Member, membre_b: discord.Member, duree: str = "30m"):
        if not ctx.guild:
            return
        await ctx.send(self._activate_treve(ctx.guild.id, membre_a, membre_b, duree))

    @app_commands.command(name="treve", description="Empêche deux membres de se ping ou de se répondre")
    @app_commands.describe(membre_a="Premier membre", membre_b="Deuxième membre", duree="Durée (ex. 30m, 1h, 2j)")
    async def slash_treve_add(self, interaction: discord.Interaction, membre_a: discord.Member, membre_b: discord.Member, duree: str = "30m"):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.send_message(self._activate_treve(interaction.guild.id, membre_a, membre_b, duree))

    @commands.command(name="fin-treve", aliases=["untreve"])
    @commands.is_owner()
    async def treve_remove(self, ctx: commands.Context, membre_a: discord.Member, membre_b: discord.Member):
        if not ctx.guild:
            return
        await ctx.send(self._remove_treve(ctx.guild.id, membre_a, membre_b))

    @app_commands.command(name="fin-treve", description="Lève la trêve entre deux membres")
    @app_commands.describe(membre_a="Premier membre", membre_b="Deuxième membre")
    async def slash_treve_remove(self, interaction: discord.Interaction, membre_a: discord.Member, membre_b: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.send_message(self._remove_treve(interaction.guild.id, membre_a, membre_b))

    @commands.command(name="treves")
    @commands.is_owner()
    async def treve_list(self, ctx: commands.Context):
        if not ctx.guild:
            return
        await ctx.send(self._list_treves(ctx.guild.id))

    @app_commands.command(name="treves", description="Affiche les trêves actives sur le serveur")
    async def slash_treve_list(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.send_message(self._list_treves(interaction.guild.id))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        targets: set[int] = {m.id for m in message.mentions if not m.bot}
        ref = message.reference
        if ref and isinstance(ref.resolved, discord.Message):
            targets.add(ref.resolved.author.id)
        elif ref and ref.message_id and message.channel:
            try:
                replied = await message.channel.fetch_message(ref.message_id)
                targets.add(replied.author.id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
        targets.discard(message.author.id)
        if not targets:
            return
        if any(self._is_pair_blocked(message.guild.id, message.author.id, tid) for tid in targets):
            try:
                await message.delete()
            except discord.Forbidden:
                return
            await message.channel.send(
                f"🕊️ {message.author.mention}, une trêve est active : pas de ping ni de réponse entre vous.",
                delete_after=6,
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(Treve(bot))
