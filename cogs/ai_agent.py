import asyncio
import json
import os
import re
import time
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

_MODELS_CACHE: tuple[float, list[str]] = (0.0, [])


def _list_generate_models() -> list[str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    models: list[str] = []
    for item in data.get("models", []):
        methods = item.get("supportedGenerationMethods") or []
        if "generateContent" in methods:
            name = str(item.get("name", "")).removeprefix("models/").strip()
            if name:
                models.append(name)
    return models


def _get_cached_models() -> list[str]:
    now = time.monotonic()
    ts, cached = _MODELS_CACHE
    if cached and (now - ts) < 900:
        return cached
    try:
        models = _list_generate_models()
    except Exception:
        return cached
    if models:
        globals()["_MODELS_CACHE"] = (now, models)
    return models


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
    with urllib.request.urlopen(req, timeout=45) as resp:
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

    candidates = list(dict.fromkeys(FALLBACK_MODELS))
    available = _get_cached_models()
    ordered = [m for m in candidates if not available or m in available]
    for m in available:
        if m not in ordered:
            ordered.append(m)
    ordered = (ordered or candidates)[:2]

    errors: list[str] = []
    for model in ordered:
        for attempt in range(2):
            try:
                return _post_gemini(model, prompt)
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")[:200]
                errors.append(f"{model}:HTTP {exc.code}")
                if exc.code in (429, 503) and attempt == 0:
                    time.sleep(1.5)
                    continue
                if exc.code in (400, 404, 429, 503):
                    break
                raise RuntimeError(f"Erreur API IA ({exc.code}) : {body}") from exc
            except (TimeoutError, urllib.error.URLError):
                errors.append(f"{model}:timeout/reseau")
                if attempt == 0:
                    time.sleep(1.5)
                    continue
                break

    raise RuntimeError("Gemini indisponible ou trop lent (" + ", ".join(errors) + ").")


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

    @discord.ui.button(label="Executer le plan serveur", style=discord.ButtonStyle.success)
    async def execute(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusee.", ephemeral=True)
            return

        summary: list[str] = []

        for cat_name in (self.plan.get("categories") or [])[:8]:
            clean = str(cat_name).strip()[:90]
            if clean and not discord.utils.get(self.guild.categories, name=clean):
                await self.guild.create_category(name=clean, reason=f"/ai par {interaction.user}")
                summary.append(f"categorie `{clean}`")

        for role_name in (self.plan.get("roles") or [])[:12]:
            clean = str(role_name).strip()[:90]
            if clean and not discord.utils.get(self.guild.roles, name=clean):
                await self.guild.create_role(name=clean, reason=f"/ai par {interaction.user}")
                summary.append(f"role `{clean}`")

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
                try:
                    await member.timeout(discord.utils.utcnow() + timedelta(minutes=mins), reason=reason)
                except discord.Forbidden:
                    summary.append(f"{kind} refuse (permissions) -> {member}")
                    continue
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
        await interaction.response.edit_message(content=f"Execute : {report}", view=self)


class AIAgent(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ai", description="Agent IA complet pour gerer et configurer le serveur")
    @app_commands.describe(instruction="Ce que l'IA doit faire (roles, salons, categories, sanctions, reponses)")
    async def ai(self, interaction: discord.Interaction, instruction: str):
        if not interaction.guild:
            await interaction.response.send_message("Serveur uniquement.", ephemeral=True)
            return

        await interaction.response.defer()
        prompt = (
            "Tu es un agent administrateur Discord. Reponds UNIQUEMENT en JSON valide avec cette structure : "
            '{"reply":"...", "categories":["..."], "roles":["..."], '
            '"channels":[{"name":"...","type":"text|voice"}], '
            '"sanctions":[{"user_id":0,"type":"mute|colle","minutes":15,"reason":"..."}]}. '
            f"Serveur : {interaction.guild.name}. Instruction : {instruction}"
        )
        try:
            raw = await asyncio.to_thread(_call_gemini, prompt)
            plan = _extract_plan(raw)
        except Exception as exc:
            await interaction.followup.send(f"Erreur : {exc}", ephemeral=True)
            return

        embed = discord.Embed(
            title="Agent IA - Plan serveur",
            description=str(plan.get("reply", ""))[:1800],
            color=discord.Color.blurple(),
        )
        for field, label in [
            ("categories", "Categories"),
            ("roles", "Roles"),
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
