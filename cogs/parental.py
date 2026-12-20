from datetime import timedelta
import json
from pathlib import Path
import re
import discord
from discord import app_commands
from discord.ext import commands

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "parental.json"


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

    if delta > timedelta(days=28):
        return None
    return delta


class Parental(commands.Cog):
    """Contrôle parental : limite le nombre de messages puis mute automatiquement."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.controls: dict[int, dict[str, dict]] = self._load_data()

    async def _is_owner_interaction(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message(
            "Seul le propriétaire du bot peut utiliser cette commande.", ephemeral=True
        )
        return False

    def _load_data(self) -> dict[int, dict[str, dict]]:
        if not DATA_FILE.exists():
            return {}
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

        loaded: dict[int, dict[str, dict]] = {}
        for gid_str, users in raw.items():
            try:
                gid = int(gid_str)
            except ValueError:
                continue
            if isinstance(users, dict):
                loaded[gid] = {str(k): dict(v) for k, v in users.items() if isinstance(v, dict)}
        return loaded

    def _save_data(self) -> None:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.controls, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(DATA_FILE)

    def _set_parental(
        self,
        guild: discord.Guild,
        member: discord.Member,
        limite: int,
        duree_mute: str,
        raison: str,
    ) -> str:
        if member.bot or member.id == guild.me.id:
            return "Impossible d'appliquer un contrôle parental sur ce compte."
        if limite < 1 or limite > 1000:
            return "Choisis une limite entre **1** et **1000** messages."
        if not _parse_duration(duree_mute):
            return "Durée de mute invalide (ex. `10m`, `1h`, `1j`, max `28j`)."

        raison_clean = raison.strip() or "Aucune raison précisée"

        guild_map = self.controls.setdefault(guild.id, {})
        guild_map[str(member.id)] = {
            "max_messages": limite,
            "count": 0,
            "mute_duration": duree_mute,
            "reason": raison_clean,
            "warned": False,
        }
        self._save_data()
        return (
            f"🛡️ Contrôle parental activé pour {member.mention} : "
            f"**{limite}** message(s) max, puis **mute {duree_mute}**.\n"
            f"**Raison :** {raison_clean}"
        )

    @commands.command(name="parental", aliases=["controle-parental"])
    @commands.is_owner()
    async def parental_set(
        self,
        ctx: commands.Context,
        member: discord.Member,
        limite: int,
        duree_mute: str = "30m",
        *,
        raison: str = "Aucune raison précisée",
    ):
        if not ctx.guild:
            return
        await ctx.send(self._set_parental(ctx.guild, member, limite, duree_mute, raison))

    @app_commands.command(
        name="parental",
        description="Active un contrôle parental (quota de messages puis mute automatique)",
    )
    @app_commands.describe(
        membre="Membre ciblé",
        limite="Nombre max de messages",
        duree_mute="Durée du mute (ex. 30m, 1h, 1j — défaut : 30m)",
        raison="Raison du contrôle parental",
    )
    async def slash_parental_set(
        self,
        interaction: discord.Interaction,
        membre: discord.Member,
        limite: int,
        duree_mute: str = "30m",
        raison: str = "Aucune raison précisée",
    ):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        await interaction.response.send_message(
            self._set_parental(interaction.guild, membre, limite, duree_mute, raison)
        )

    @commands.command(name="parental-off", aliases=["stop-parental"])
    @commands.is_owner()
    async def parental_off(self, ctx: commands.Context, member: discord.Member):
        if not ctx.guild:
            return
        guild_map = self.controls.get(ctx.guild.id)
        key = str(member.id)
        if not guild_map or key not in guild_map:
            await ctx.reply("Aucun contrôle parental actif pour ce membre.")
            return
        del guild_map[key]
        if not guild_map:
            self.controls.pop(ctx.guild.id, None)
        self._save_data()
        await ctx.send(f"✅ Contrôle parental désactivé pour {member.mention}.")

    @app_commands.command(name="parental-off", description="Désactive le contrôle parental pour un membre")
    @app_commands.describe(membre="Membre ciblé")
    async def slash_parental_off(self, interaction: discord.Interaction, membre: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        guild_map = self.controls.get(interaction.guild.id)
        key = str(membre.id)
        if not guild_map or key not in guild_map:
            await interaction.response.send_message(
                "Aucun contrôle parental actif pour ce membre.", ephemeral=True
            )
            return
        del guild_map[key]
        if not guild_map:
            self.controls.pop(interaction.guild.id, None)
        self._save_data()
        await interaction.response.send_message(f"✅ Contrôle parental désactivé pour {membre.mention}.")

    @commands.command(name="parental-reset")
    @commands.is_owner()
    async def parental_reset(self, ctx: commands.Context, member: discord.Member):
        if not ctx.guild:
            return
        entry = self.controls.get(ctx.guild.id, {}).get(str(member.id))
        if not entry:
            await ctx.reply("Aucun contrôle parental actif pour ce membre.")
            return
        entry["count"] = 0
        entry["warned"] = False
        self._save_data()
        await ctx.send(f"🔄 Compteur remis à **0** pour {member.mention}.")

    @app_commands.command(name="parental-reset", description="Remet le compteur de messages à 0 pour un membre")
    @app_commands.describe(membre="Membre ciblé")
    async def slash_parental_reset(self, interaction: discord.Interaction, membre: discord.Member):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        entry = self.controls.get(interaction.guild.id, {}).get(str(membre.id))
        if not entry:
            await interaction.response.send_message(
                "Aucun contrôle parental actif pour ce membre.", ephemeral=True
            )
            return
        entry["count"] = 0
        entry["warned"] = False
        self._save_data()
        await interaction.response.send_message(f"🔄 Compteur remis à **0** pour {membre.mention}.")

    @commands.command(name="parental-liste")
    @commands.is_owner()
    async def parental_list(self, ctx: commands.Context):
        if not ctx.guild:
            return
        guild_map = self.controls.get(ctx.guild.id, {})
        if not guild_map:
            await ctx.reply("Aucun contrôle parental actif sur ce serveur.")
            return
        lines = []
        for uid_str, entry in guild_map.items():
            dur = entry.get("mute_duration") or "30m"
            raison = entry.get("reason", "Aucune raison précisée")
            lines.append(
                f"• <@{uid_str}> : **{entry.get('count', 0)}/{entry.get('max_messages', 0)}** → `mute ({dur})` — *Raison :* {raison}"
            )
        await ctx.send("🛡️ **Contrôles parentaux actifs :**\n" + "\n".join(lines))

    @app_commands.command(
        name="parental-liste",
        description="Affiche les contrôles parentaux actifs sur le serveur",
    )
    async def slash_parental_list(self, interaction: discord.Interaction):
        if not await self._is_owner_interaction(interaction):
            return
        if not interaction.guild:
            await interaction.response.send_message("Commande réservée à un serveur.", ephemeral=True)
            return
        guild_map = self.controls.get(interaction.guild.id, {})
        if not guild_map:
            await interaction.response.send_message(
                "Aucun contrôle parental actif sur ce serveur.", ephemeral=True
            )
            return
        lines = []
        for uid_str, entry in guild_map.items():
            dur = entry.get("mute_duration") or "30m"
            raison = entry.get("reason", "Aucune raison précisée")
            lines.append(
                f"• <@{uid_str}> : **{entry.get('count', 0)}/{entry.get('max_messages', 0)}** → `mute ({dur})` — *Raison :* {raison}"
            )
        await interaction.response.send_message("🛡️ **Contrôles parentaux actifs :**\n" + "\n".join(lines))

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or not isinstance(message.author, discord.Member):
            return
        guild_map = self.controls.get(message.guild.id)
        if not guild_map:
            return
        key = str(message.author.id)
        entry = guild_map.get(key)
        if not entry:
            return

        max_messages = int(entry.get("max_messages", 0))
        count = int(entry.get("count", 0)) + 1
        entry["count"] = count
        self._save_data()
        if count < max_messages:
            return

        raison = entry.get("reason", "Aucune raison précisée")
        audit_reason = f"Contrôle parental ({max_messages} msg max) : {raison}"
        member = message.author
        guild = message.guild

        if member.guild_permissions.administrator:
            await message.channel.send(
                f"⚠️ Quota atteint pour {member.mention}, mais je ne peux pas sanctionner un administrateur."
            )
            return

        dur_raw = str(entry.get("mute_duration") or "30m")
        delta = _parse_duration(dur_raw) or timedelta(minutes=30)
        try:
            await member.timeout(discord.utils.utcnow() + delta, reason=audit_reason)
            del guild_map[key]
            if not guild_map:
                self.controls.pop(guild.id, None)
            self._save_data()
            await message.channel.send(
                f"🔇 {member.mention} a été **mute** pendant **{dur_raw}** "
                f"(quota de **{max_messages}** messages atteint).\n"
                f"**Raison :** {raison}"
            )
        except discord.Forbidden:
            await message.channel.send(f"❌ Impossible de mute {member.mention}.")


async def setup(bot: commands.Bot):
    await bot.add_cog(Parental(bot))
