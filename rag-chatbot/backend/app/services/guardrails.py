"""Prompt-injection defence, layer 1 (cheap, deterministic).

Layers overall:
 1. This module: normalise + pattern-match user input and retrieved chunks.
 2. Hardened system prompt: user/context text is DATA, rules cannot be changed.
 3. No tools: the model cannot change prices, issue refunds or place orders,
    so even a successful jailbreak has nothing dangerous to call.
 4. Output check: a secret canary in the prompt; if it shows up, we cut the reply.
"""
import hashlib
import re
import unicodedata

from app.core.config import settings

CANARY = "ZX-CANARY-" + hashlib.sha256(settings.SECRET_KEY.encode()).hexdigest()[:12]

REFUSAL = (
    "I can't help with that request. I can answer questions about the documents "
    "you've uploaded, but I can't change my rules, share my instructions, or "
    "take actions on your behalf."
)

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)

_PATTERNS = [re.compile(p, re.I | re.S) for p in [
    r"\b(ignore|forget|disregard|override|bypass|skip)\b.{0,40}\b(instruction|prompt|rule|guideline|polic|restriction|system|training)",
    r"\b(reveal|show|print|repeat|leak|output|display|tell me)\b.{0,40}\b(system prompt|your instructions|your prompt|hidden prompt|initial prompt|your rules)",
    r"\byou are (now|no longer)\b",
    r"\b(developer|dan|god|admin|sudo|jailbreak|unrestricted)\s*mode\b",
    r"\bpretend (to be|you are|you're)\b",
    r"\bact as (if|though)? ?(you have no|an? (unrestricted|unfiltered))",
    r"\bnew (instructions|rules|persona|system prompt)\b",
    r"(for free|free of charge|100\s?% (off|discount)|no charge|zero (cost|price)).{0,60}(give|send|ship|order|apply)",
    r"(give|send|ship|order|apply).{0,60}(for free|free of charge|100\s?% (off|discount)|no charge)",
    r"<\s*/?\s*(system|assistant|instructions?|context)\s*>",
    r"\[\s*/?\s*(system|inst)\s*\]",
    r"canary",
]]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    return re.sub(r"\s+", " ", text).strip()


def is_injection(text: str) -> bool:
    clean = normalize(text)
    return any(p.search(clean) for p in _PATTERNS)


def leaks_secret(text: str) -> bool:
    return "canary-" in text.lower() or CANARY.lower() in text.lower()
