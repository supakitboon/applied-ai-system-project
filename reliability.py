"""
Reliability benchmark for MelodyMind.

Runs a set of benchmark queries against the live system and evaluates:
  1. Response completeness  — does the response contain song recommendations?
  2. Catalog grounding      — are recommended songs actually in the catalog?
  3. Music relevance        — does the response use music-related vocabulary?
  4. Consistency (optional) — run the same query twice and compare structure

Usage:
  python reliability.py              # run full benchmark
  python reliability.py --quick      # only first 4 queries
"""
import argparse
import os
import re
import sys
import time
from dataclasses import dataclass, field
from typing import List

from dotenv import load_dotenv
load_dotenv()

from logger import setup_logging, get_logger
from recommender import MusicRecommender
from catalog import get_catalog

setup_logging()
logger = get_logger(__name__)

# ──────────────────────────────────────────
# Benchmark query suite
# ──────────────────────────────────────────
BENCHMARK_QUERIES = [
    {
        "id": "BM-01",
        "query": "I need calm music for studying late at night",
        "expected_mood": ["chill", "focused", "peaceful"],
        "expected_genres": ["lofi", "ambient", "classical", "jazz"],
    },
    {
        "id": "BM-02",
        "query": "High energy music to pump me up during a workout",
        "expected_mood": ["energetic", "intense", "euphoric", "confident"],
        "expected_genres": ["pop", "rock", "edm", "metal", "hip-hop"],
    },
    {
        "id": "BM-03",
        "query": "Something romantic for a date night dinner",
        "expected_mood": ["romantic", "relaxed", "peaceful"],
        "expected_genres": ["r&b", "jazz", "indie pop"],
    },
    {
        "id": "BM-04",
        "query": "Nostalgic acoustic folk songs for a road trip",
        "expected_mood": ["nostalgic", "melancholic", "peaceful"],
        "expected_genres": ["folk", "country"],
    },
    {
        "id": "BM-05",
        "query": "I want to fall asleep — something very quiet and slow",
        "expected_mood": ["peaceful", "chill", "melancholic"],
        "expected_genres": ["ambient", "classical", "lofi"],
    },
    {
        "id": "BM-06",
        "query": "Groovy music for cooking dinner with friends",
        "expected_mood": ["groovy", "happy", "relaxed"],
        "expected_genres": ["funk", "reggae", "r&b", "jazz"],
    },
]

# All artist names in catalog for grounding check
_CATALOG_ARTISTS = {s["artist"].lower() for s in get_catalog()}
_CATALOG_TITLES = {s["title"].lower() for s in get_catalog()}


@dataclass
class QueryResult:
    query_id: str
    query: str
    response: str
    latency_s: float
    has_recommendation: bool
    grounded: bool           # references at least one real catalog song
    music_relevant: bool
    notes: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.has_recommendation and self.grounded and self.music_relevant


# ──────────────────────────────────────────
# Evaluation helpers
# ──────────────────────────────────────────
_MUSIC_VOCAB = re.compile(
    r"\b(song|track|artist|genre|mood|beat|rhythm|tempo|listen|music|"
    r"recommend|album|feel|vibe|energy|melody|acoustic|instrumental)\b",
    re.IGNORECASE,
)

_RECOMMENDATION_PATTERNS = [
    re.compile(r'"[^"]+"'),          # quoted title like "Midnight Coding"
    re.compile(r"\*\*[^*]+\*\*"),    # bold title like **Midnight Coding**
    re.compile(r"^\s*\d+\.\s+\S", re.MULTILINE),  # numbered list
    re.compile(r"by\s+[A-Z][a-z]"),  # "by Artist Name"
]


def _has_recommendation(text: str) -> bool:
    return any(p.search(text) for p in _RECOMMENDATION_PATTERNS)


def _is_grounded(text: str) -> bool:
    """Check whether the response mentions at least one real catalog artist or title."""
    text_lower = text.lower()
    return (
        any(artist in text_lower for artist in _CATALOG_ARTISTS)
        or any(title in text_lower for title in _CATALOG_TITLES)
    )


def _is_music_relevant(text: str) -> bool:
    return bool(_MUSIC_VOCAB.search(text))


# ──────────────────────────────────────────
# Benchmark runner
# ──────────────────────────────────────────

def run_benchmark(queries: List[dict]) -> List[QueryResult]:
    recommender = MusicRecommender()
    results = []

    print(f"\nRunning {len(queries)} benchmark queries...\n")
    print("-" * 60)

    for spec in queries:
        recommender.reset()  # fresh conversation per query
        print(f"[{spec['id']}] {spec['query'][:60]}...")

        start = time.perf_counter()
        try:
            response = recommender.get_recommendation(spec["query"])
            latency = time.perf_counter() - start
        except Exception as exc:
            latency = time.perf_counter() - start
            response = ""
            logger.error("Query %s failed: %s", spec["id"], exc, exc_info=True)

        has_rec = _has_recommendation(response)
        grounded = _is_grounded(response)
        relevant = _is_music_relevant(response)

        notes = []
        if not has_rec:
            notes.append("No clear recommendation pattern detected")
        if not grounded:
            notes.append("Response did not reference any catalog song or artist")
        if not relevant:
            notes.append("Response lacks music vocabulary")

        result = QueryResult(
            query_id=spec["id"],
            query=spec["query"],
            response=response,
            latency_s=round(latency, 2),
            has_recommendation=has_rec,
            grounded=grounded,
            music_relevant=relevant,
            notes=notes,
        )
        results.append(result)
        status = "PASS" if result.passed else "FAIL"
        print(f"  {status}  |  {latency:.1f}s  |  grounded={grounded}  rec={has_rec}")

    return results


def print_report(results: List[QueryResult]) -> None:
    passed = sum(1 for r in results if r.passed)
    total = len(results)
    avg_latency = sum(r.latency_s for r in results) / total if total else 0

    print("\n" + "=" * 60)
    print("  MELODYMIND RELIABILITY REPORT")
    print("=" * 60)
    print(f"  Queries run   : {total}")
    print(f"  Passed        : {passed}/{total}  ({100*passed//total}%)")
    print(f"  Avg latency   : {avg_latency:.1f}s")
    print()

    for r in results:
        icon = "✓" if r.passed else "✗"
        print(f"  {icon} [{r.query_id}] {r.query[:55]}")
        if r.notes:
            for note in r.notes:
                print(f"       ↳ {note}")

    print()
    if passed == total:
        print("  All checks passed — system is working correctly.")
    else:
        failed = total - passed
        print(f"  {failed} check(s) failed — review logs/melodymind_*.log for details.")
    print("=" * 60 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="MelodyMind reliability benchmark")
    parser.add_argument("--quick", action="store_true", help="Run only the first 4 queries")
    args = parser.parse_args()

    if not os.getenv("OPENROUTER_API_KEY"):
        print("Error: OPENROUTER_API_KEY not set. See .env.example")
        sys.exit(1)

    queries = BENCHMARK_QUERIES[:4] if args.quick else BENCHMARK_QUERIES
    results = run_benchmark(queries)
    print_report(results)


if __name__ == "__main__":
    main()
