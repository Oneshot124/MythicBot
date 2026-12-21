import asyncio
import json
import os
import re
import urllib.error
import urllib.request
from datetime import timedelta
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip().removeprefix("models/")
FALLBACK_MODELS = [
    m.strip().removeprefix("models/")
    for m in (GEMINI_MODEL, "gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash")
    if m and m.strip()
]


def _post_gemini(model: str, prompt: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={GEMINI_API_KEY}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    parts = [
        p["text"]
        for c in raw.get("candidates", [])
        for p in c.get("content", {}).get("parts", [])
        if isinstance(p, dict) and "text" in p
    ]
    return "".join(parts).strip()


def _call_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY manquante sur Render.")

    tried: list[str] = []
    last_error = ""
    for model in dict.fromkeys(FALLBACK_MODELS):
        tried.append(model)
        try:
            return _post_gemini(model, prompt)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            last_error = f"{model} -> HTTP {exc.code}: {body}"
            if exc.code != 404:
                raise RuntimeError(f"Erreur API IA ({exc.code}) : {body}") from exc

    raise RuntimeError(f"Erreur API IA (404) sur {', '.join(tried)} | {last_error}")


def _extract_plan(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    return {"reply": raw}


class ConfirmServerPlanView(discord.ui.View):
    def __init__(self, guild: discord.Guild, plan: dict[str, Any]):
        super().__init__(timeout=180)
        self.guild = guild
        self.plan = plan

    @discord.ui.button(label="Exécuter le plan serveur", style=discord.ButtonStyle.success)
    async def execute(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return

        summary: list[str] = []

        for cat_name in (self.plan.get("categories") or [])[:8]:
            clean = str(cat_name).strip()[:90]
            if clean and not discord.utils.get(self.guild.categories, name=clean):
                await self.guild.create_category(name=clean, reason=f"/ai par {interaction.user}")
                summary.append(f"catégorie `{clean}`")

        for role_name in (self.plan.get("roles") or [])[:12]:
            clean = str(role_name).strip()[:90]
            if clean and not discord.utils.get(self.guild.roles, name=clean):
                await self.guild.create_role(name=clean, reason=f"/ai par {interaction.user}")
                summary.append(f"rôle `{clean}`")

        for ch_spec in (self.plan.get("channels") or [])[:15]:
            if isinstance(ch_spec, dict):
                name = str(ch_spec.get("name", "")).lower()
                kind = str(ch_spec.get("type", "text")).lower()
            else:
                name = str(ch_spec).lower()
                kind = "text"
            slug = re.sub(r"[^a-z0-9-]+", "-", name).strip("-")[:90]
            if slug:
                if kind == "voice":
                    await self.guild.create_voice_channel(name=slug, reason=f"/ai par {interaction.user}")
                else:
                    await self.guild.create_text_channel(name=slug, reason=f"/ai par {interaction.user}")
                summary.append(f"salon `#{slug}`")

        for s_spec in (self.plan.get("sanctions") or [])[:5]:
            if not isinstance(s_spec, dict):
                continue
            try:
                uid = int(s_spec.get("user_id") or 0)
            except (TypeError, ValueError):
                uid = 0
            member = self.guild.get_member(uid) if uid else None
            if member:
                try:
                    mins = max(1, min(1440, int(s_spec.get("minutes", 15))))
                except (TypeError, ValueError):
                    mins = 15
                kind = "ordre_de_colle" if s_spec.get("type") == "colle" else "mute"
                reason = str(s_spec.get("reason", "Action IA"))[:200]
                await member.timeout(discord.utils.utcnow() + timedelta(minutes=mins), reason=reason)
                db.add_sanction(
                    kind,
                    self.guild.id,
                    member.id,
                    str(member),
                    interaction.user.id,
                    str(interaction.user),
                    reason,
                    f"{mins} min",
                )
                summary.append(f"{kind} -> {member}")

        for item in self.children:
            item.disabled = True
        report = ", ".join(summary) or "aucune modification"
        db.add_log("AI_EXEC", f"{interaction.user} : {report}")
        await interaction.response.edit_message(content=f"✅ Exécuté : {report}", view=self)


class AIAgent(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ai", description="Agent IA complet pour gérer et configurer le serveur")
    @app_commands.describe(instruction="Ce que l'IA doit faire (rôles, salons, catégories, sanctions, réponses)")
    async def ai(self, interaction: discord.Interaction, instruction: str):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return

        await interaction.response.defer()
        prompt = (
            "Tu es un agent administrateur Discord. Réponds UNIQUEMENT en JSON valide avec cette structure : "
            '{"reply":"...", "categories":["..."], "roles":["..."], '
            '"channels":[{"name":"...","type":"text|voice"}], '
            '"sanctions":[{"user_id":0,"type":"mute|colle","minutes":15,"reason":"..."}]}. '
            f"Serveur : {interaction.guild.name}. Instruction : {instruction}"
        )
        try:
            raw = await asyncio.to_thread(_call_gemini, prompt)
            plan = _extract_plan(raw)
        except Exception as exc:
            await interaction.followup.send(f"❌ {exc}", ephemeral=True)
            return

        embed = discord.Embed(
            title="🤖 Agent IA — Plan serveur",
            description=str(plan.get("reply", ""))[:1800],
            color=discord.Color.blurple(),
        )
        for field, label in [
            ("categories", "Catégories"),
            ("roles", "Rôles"),
            ("channels", "Salons"),
            ("sanctions", "Sanctions"),
        ]:
            vals = plan.get(field) or []
            if vals:
                embed.add_field(name=label, value=json.dumps(vals, ensure_ascii=False)[:950], inline=False)

        has_actions = any(plan.get(k) for k in ("categories", "roles", "channels", "sanctions"))
        view = ConfirmServerPlanView(interaction.guild, plan) if has_actions else None
        await interaction.followup.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(AIAgent(bot))
