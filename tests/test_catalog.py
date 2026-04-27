"""
Unit tests for catalog.py — no API key required.

Tests verify that search functions return correct, non-empty results
and that catalog data is well-formed.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from catalog import (
    get_catalog,
    search_by_genre,
    search_by_mood,
    search_by_activity,
    search_by_energy,
    keyword_search,
    get_catalog_overview,
    format_songs,
)


class TestCatalogLoading:
    def test_catalog_loads_50_songs(self):
        songs = get_catalog()
        assert len(songs) == 50

    def test_songs_have_required_fields(self):
        required = {"id", "title", "artist", "genre", "mood", "energy",
                    "tempo_bpm", "valence", "danceability", "acousticness"}
        for song in get_catalog():
            assert required.issubset(song.keys()), f"Song {song.get('id')} missing fields"

    def test_energy_values_in_range(self):
        for song in get_catalog():
            assert 0.0 <= song["energy"] <= 1.0, f"Energy out of range for song {song['id']}"

    def test_tempo_values_positive(self):
        for song in get_catalog():
            assert song["tempo_bpm"] > 0, f"Non-positive BPM for song {song['id']}"


class TestGenreSearch:
    def test_lofi_returns_results(self):
        results = search_by_genre("lofi")
        assert len(results) >= 3
        assert all("lofi" in s["genre"].lower() for s in results)

    def test_jazz_returns_results(self):
        results = search_by_genre("jazz")
        assert len(results) >= 2

    def test_unknown_genre_returns_empty(self):
        results = search_by_genre("bossa nova")
        assert results == []

    def test_case_insensitive(self):
        lower = search_by_genre("rock")
        upper = search_by_genre("ROCK")
        assert {s["id"] for s in lower} == {s["id"] for s in upper}


class TestMoodSearch:
    def test_chill_returns_results(self):
        results = search_by_mood("chill")
        assert len(results) >= 2

    def test_happy_returns_results(self):
        results = search_by_mood("happy")
        assert len(results) >= 2

    def test_unknown_mood_returns_empty(self):
        results = search_by_mood("zzzyyyxxx")
        assert results == []


class TestActivitySearch:
    def test_studying_returns_lofi_or_ambient(self):
        results = search_by_activity("studying")
        assert len(results) >= 3
        genres = {s["genre"] for s in results}
        # At least one low-energy genre expected
        assert genres & {"lofi", "ambient", "jazz", "classical", "electronic"}

    def test_working_out_returns_high_energy(self):
        results = search_by_activity("working out")
        assert len(results) >= 3
        avg_energy = sum(s["energy"] for s in results) / len(results)
        assert avg_energy >= 0.65, "Workout songs should average high energy"

    def test_partying_returns_results(self):
        assert len(search_by_activity("partying")) >= 3


class TestEnergySearch:
    def test_low_energy_below_threshold(self):
        results = search_by_energy("low")
        assert len(results) >= 5
        assert all(s["energy"] < 0.45 for s in results)

    def test_high_energy_above_threshold(self):
        results = search_by_energy("high")
        assert len(results) >= 5
        assert all(s["energy"] >= 0.75 for s in results)

    def test_medium_energy_in_range(self):
        results = search_by_energy("medium")
        assert len(results) >= 5
        assert all(0.45 <= s["energy"] < 0.75 for s in results)

    def test_three_buckets_cover_all_songs(self):
        low = len(search_by_energy("low"))
        med = len(search_by_energy("medium"))
        high = len(search_by_energy("high"))
        assert low + med + high == 50


class TestKeywordSearch:
    def test_piano_finds_classical_songs(self):
        results = keyword_search("piano")
        assert len(results) >= 1

    def test_returns_at_most_10(self):
        results = keyword_search("the a of")
        assert len(results) <= 10

    def test_empty_query_returns_empty(self):
        results = keyword_search("")
        assert results == []

    def test_very_short_words_ignored(self):
        # Words ≤ 2 chars are filtered out
        results = keyword_search("a an")
        assert results == []


class TestCatalogOverview:
    def test_overview_has_all_keys(self):
        overview = get_catalog_overview()
        assert "total_songs" in overview
        assert "genres" in overview
        assert "moods" in overview
        assert "activities" in overview

    def test_overview_total_matches_catalog(self):
        overview = get_catalog_overview()
        assert overview["total_songs"] == 50

    def test_overview_genres_non_empty(self):
        overview = get_catalog_overview()
        assert len(overview["genres"]) >= 10


class TestFormatSongs:
    def test_format_nonempty_list(self):
        songs = search_by_genre("lofi")
        text = format_songs(songs)
        assert isinstance(text, str)
        assert len(text) > 0
        assert "lofi" in text.lower()

    def test_format_empty_list(self):
        assert format_songs([]) == "No songs found."

    def test_format_caps_at_max(self):
        songs = get_catalog()   # all 50
        text = format_songs(songs, max_songs=5)
        # Should only include 5 entries
        assert text.count("[") == 5
