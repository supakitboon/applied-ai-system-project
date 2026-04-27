"""
Input validation and safety guardrails.

These run before any API call to catch bad input early and log
anomalies without crashing the application.
"""
import re
from logger import get_logger

logger = get_logger(__name__)

MAX_INPUT_LENGTH = 1000

_MUSIC_KEYWORDS = {
    "song", "music", "genre", "mood", "beat", "track", "album", "artist",
    "playlist", "listen", "play", "sound", "feel", "vibe", "energy",
    "study", "workout", "relax", "drive", "dance", "sleep", "focus",
    "happy", "sad", "calm", "chill", "hype", "jazz", "rock", "pop",
    "lofi", "lo-fi", "hip-hop", "hiphop", "rap", "edm", "classical",
    "folk", "country", "r&b", "rnb", "metal", "funk", "ambient",
    "recommend", "suggestion", "want", "need", "looking", "something",
    "party", "morning", "night", "cooking", "hiking", "gaming",
    "instrumental", "vocals", "tempo", "slow", "fast", "upbeat",
}


def validate_input(text: str) -> tuple[bool, str]:
    """
    Return (is_valid, error_message).
    Empty string means no error.
    """
    if not text or not text.strip():
        return False, "Please enter a message."

    if len(text) > MAX_INPUT_LENGTH:
        return False, (
            f"Message too long ({len(text)} chars). "
            f"Please keep it under {MAX_INPUT_LENGTH} characters."
        )

    # Reject purely numeric or symbol-only input
    if re.fullmatch(r"[\d\s\W]+", text):
        return False, "Please describe what kind of music you're looking for."

    return True, ""


def is_music_related(text: str) -> bool:
    """
    Heuristic check: does the message seem music-related?
    Used to provide a gentle redirect rather than a hard block.
    """
    words = set(re.sub(r"[^\w\s&-]", "", text.lower()).split())
    overlap = words & _MUSIC_KEYWORDS
    return len(overlap) > 0


def sanitize(text: str) -> str:
    """Strip leading/trailing whitespace and collapse internal whitespace runs."""
    return re.sub(r"\s+", " ", text.strip())
