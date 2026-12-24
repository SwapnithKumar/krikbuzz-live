"""Two-stage multilingual chat moderation: fast deterministic filter + LLM safety verdict.

Covers English, Hindi/Hinglish, Telugu/Tenglish, Tamil/Tanglish, and Kannada abusive slang.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.core.config import get_settings
from app.services.ai.provider import LLMClient

_ABUSIVE_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        # English profanity, harassment, threats, slurs
        r"\b(fuck|fucker|fucking|shithead|bullshit|bitch|bastard|asshole|dickhead|motherfucker|cunt|slut|whore)\b",
        r"\b(idiot|moron|stupid\s+fool|dumbass|retard|loser\s+die)\b",
        r"\b(kill\s+yourself|kys|go\s+die|i\s+will\s+kill|bomb\s+threat|shoot\s+you)\b",
        r"\b(nigger|faggot|chink|paki|kike|raghead)\b",
        # Hindi / Hinglish abusive slang
        r"\b(mc|bc|bhenchod|madarchod|chutiya|harami|randi|gandu|kamina|kamine|bhosdi|bhosdike|lauda|loda|jhatu|suar|chut)\b",
        # Telugu / Tenglish abusive slang
        r"\b(howle|howla|lanja|lanjakodaka|erri|erripuka|puka|modda|dengu|dengey|koja|kojja|pichi\s+puka|gadidha|na\s+kodaka|nee\s+amma)\b",
        # Tamil / Tanglish abusive slang
        r"\b(thevdiya|punda|pundai|otha|omma|oombu|sunni|baadu|koodhi)\b",
        # Kannada abusive slang
        r"\b(soole|soolemagane|bolimaga|nan\s+maga|thika|shata|lowde)\b",
    )
)

_SPAM_PATTERN = re.compile(r"(.)\1{12,}")


@dataclass(frozen=True)
class ModerationVerdict:
    allowed: bool
    reason: str | None
    status: str  # "approved" | "fallback_approved" | "blocked"


def deterministic_moderation(text: str) -> ModerationVerdict:
    for pattern in _ABUSIVE_PATTERNS:
        if pattern.search(text):
            return ModerationVerdict(
                allowed=False,
                reason="Message violates community guidelines (abusive or disrespectful language).",
                status="blocked",
            )
    if _SPAM_PATTERN.search(text):
        return ModerationVerdict(
            allowed=False,
            reason="Message appears to be repetitive spam.",
            status="blocked",
        )
    return ModerationVerdict(allowed=True, reason=None, status="fallback_approved")


async def moderate_message(text: str, gemini: LLMClient) -> ModerationVerdict:
    """Run deterministic multilingual check first, then LLM safety verdict if configured."""
    det = deterministic_moderation(text)
    if not det.allowed:
        return det

    if not gemini.is_configured:
        return det

    settings = get_settings()
    prompt = (
        "Moderate this live Indian cricket fan chat message across ANY language including "
        "English, Hindi/Hinglish, Telugu/Tenglish, Tamil/Tanglish, and Kannada. "
        "Block slurs, insults, name-calling (e.g. 'howle', 'erri', 'chutiya', 'idiot', 'trash'), "
        "harassment, threats, severe profanity, or spam. Allow friendly sports banter, greetings "
        "('hi', 'hlo', 'super shot', 'ee sala cup namde'), and fair gameplay criticism.\n"
        f"MESSAGE_JSON: {json.dumps(text)}\n"
        'Respond strictly in JSON: {"allowed": true|false, "reason": "short reason or null"}'
    )
    parsed = await gemini.generate_json(
        prompt,
        system_instruction="You are a strict multilingual Indian sports chat moderator.",
        temperature=0.0,
        max_output_tokens=80,
        timeout=settings.gemini_moderation_timeout_seconds,
    )
    if parsed is None or "allowed" not in parsed:
        return det

    allowed = bool(parsed["allowed"])
    if not allowed:
        reason = str(parsed.get("reason") or "Message blocked by community safety filter.")
        return ModerationVerdict(allowed=False, reason=reason, status="blocked")

    return ModerationVerdict(allowed=True, reason=None, status="approved")
