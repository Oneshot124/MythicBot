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
