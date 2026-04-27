"""Unit tests for guardrails.py — no API key required."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from guardrails import validate_input, is_music_related, sanitize, MAX_INPUT_LENGTH


class TestValidateInput:
    def test_empty_string_invalid(self):
        ok, err = validate_input("")
        assert not ok
        assert err

    def test_whitespace_only_invalid(self):
        ok, err = validate_input("   ")
        assert not ok

    def test_normal_request_valid(self):
        ok, err = validate_input("I want chill music for studying")
        assert ok
        assert err == ""

    def test_too_long_invalid(self):
        ok, err = validate_input("a" * (MAX_INPUT_LENGTH + 1))
        assert not ok
        assert "too long" in err.lower()

    def test_at_max_length_valid(self):
        ok, _ = validate_input("a" * MAX_INPUT_LENGTH)
        assert ok

    def test_digits_only_invalid(self):
        ok, _ = validate_input("12345 678")
        assert not ok

    def test_symbols_only_invalid(self):
        ok, _ = validate_input("!!! ??? ---")
        assert not ok


class TestIsMusicRelated:
    def test_music_query_detected(self):
        assert is_music_related("I want chill music for studying")
        assert is_music_related("recommend jazz songs")
        assert is_music_related("something happy and upbeat")

    def test_off_topic_not_detected(self):
        assert not is_music_related("what is the capital of France")
        assert not is_music_related("write me a poem about dogs")

    def test_activity_keywords_count(self):
        assert is_music_related("I'm going for a workout")
        assert is_music_related("cooking dinner tonight")


class TestSanitize:
    def test_strips_whitespace(self):
        assert sanitize("  hello  ") == "hello"

    def test_collapses_internal_spaces(self):
        assert sanitize("too   many    spaces") == "too many spaces"

    def test_preserves_normal_text(self):
        text = "I want chill lofi music"
        assert sanitize(text) == text
