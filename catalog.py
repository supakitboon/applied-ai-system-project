"""
Music catalog loader and search functions.

Each search function returns a list of song dicts.  Results are used
as context for the Claude agent — the agent decides which tools to call
and how to combine results.
"""
import csv
from pathlib import Path
from typing import List, Dict

from logger import get_logger

logger = get_logger(__name__)

CATALOG_PATH = Path(__file__).parent / "data" / "songs.csv"

# Energy thresholds (0.0–1.0 scale)
_ENERGY_LOW = 0.45
_ENERGY_HIGH = 0.75


def _load_catalog() -> List[Dict]:
    """Read songs.csv and cast numeric columns.  Cached per process run."""
    if not CATALOG_PATH.exists():
        logger.error("songs.csv not found at %s", CATALOG_PATH)
        return []

    int_fields = {"id", "tempo_bpm"}
    float_fields = {"energy", "valence", "danceability", "acousticness",
                    "instrumentalness", "speechiness"}
    songs = []
    with open(CATALOG_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for field in int_fields:
                if field in row:
                    row[field] = int(row[field])
            for field in float_fields:
                if field in row:
                    row[field] = float(row[field])
            songs.append(dict(row))

    logger.debug("Loaded %d songs from catalog", len(songs))
    return songs


# Module-level cache so we only read the file once per session
_CATALOG: List[Dict] | None = None


def get_catalog() -> List[Dict]:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = _load_catalog()
    return _CATALOG


# ──────────────────────────────────────────────
# Search functions (called by the Claude agent)
# ──────────────────────────────────────────────

def search_by_genre(genre: str) -> List[Dict]:
    """Return songs whose genre contains the query string (case-insensitive)."""
    q = genre.lower().strip()
    results = [s for s in get_catalog() if q in s["genre"].lower()]
    logger.debug("search_by_genre('%s') → %d results", genre, len(results))
    return results


def search_by_mood(mood: str) -> List[Dict]:
    """Return songs whose mood contains the query string (case-insensitive)."""
    q = mood.lower().strip()
    results = [s for s in get_catalog() if q in s["mood"].lower()]
    logger.debug("search_by_mood('%s') → %d results", mood, len(results))
    return results


def search_by_activity(activity: str) -> List[Dict]:
    """Return songs that include the activity in their pipe-separated activities field."""
    q = activity.lower().strip()
    results = [
        s for s in get_catalog()
        if any(q in act.strip().lower() for act in s.get("activities", "").split("|"))
    ]
    logger.debug("search_by_activity('%s') → %d results", activity, len(results))
    return results


def search_by_energy(level: str) -> List[Dict]:
    """Return songs bucketed by energy level: 'low', 'medium', or 'high'."""
    level = level.lower().strip()
    catalog = get_catalog()
    if level == "low":
        results = [s for s in catalog if s["energy"] < _ENERGY_LOW]
    elif level == "high":
        results = [s for s in catalog if s["energy"] >= _ENERGY_HIGH]
    else:  # medium
        results = [s for s in catalog if _ENERGY_LOW <= s["energy"] < _ENERGY_HIGH]
    logger.debug("search_by_energy('%s') → %d results", level, len(results))
    return results


def keyword_search(query: str) -> List[Dict]:
    """Score songs by keyword overlap across all text fields; return top 10."""
    words = [w for w in query.lower().split() if len(w) > 2]
    if not words:
        return []

    scored = []
    for song in get_catalog():
        blob = " ".join([
            song["title"], song["artist"], song["genre"], song["mood"],
            song.get("activities", "").replace("|", " "),
            song.get("description", ""),
        ]).lower()
        hits = sum(1 for w in words if w in blob)
        if hits:
            scored.append((hits, song))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = [s for _, s in scored[:10]]
    logger.debug("keyword_search('%s') → %d results", query, len(results))
    return results


def get_catalog_overview() -> Dict:
    """Return the distinct genres and moods in the catalog so the agent knows what to search."""
    catalog = get_catalog()
    genres = sorted({s["genre"] for s in catalog})
    moods = sorted({s["mood"] for s in catalog})
    activities = sorted({
        act.strip()
        for s in catalog
        for act in s.get("activities", "").split("|")
        if act.strip()
    })
    return {
        "total_songs": len(catalog),
        "genres": genres,
        "moods": moods,
        "activities": activities,
    }


def format_songs(songs: List[Dict], max_songs: int = 12) -> str:
    """Format a song list into a compact string for use in Claude's context."""
    if not songs:
        return "No songs found."
    lines = []
    for s in songs[:max_songs]:
        activities = s.get("activities", "").replace("|", ", ")
        lines.append(
            f"[{s['id']}] \"{s['title']}\" by {s['artist']} | "
            f"Genre: {s['genre']} | Mood: {s['mood']} | "
            f"Energy: {s['energy']:.2f} | BPM: {s['tempo_bpm']} | "
            f"Activities: {activities} | {s.get('description', '')}"
        )
    return "\n".join(lines)
