#!/usr/bin/env python3
"""
MelodyMind — Applied AI Music Recommendation System
Module 5 Final Project | CodePath AI110

Entry point for the interactive CLI.
Run: python app.py
"""
import os
import sys

# Force UTF-8 output on Windows so emoji/special chars don't crash the console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Load .env before importing anything that reads env vars
from dotenv import load_dotenv
load_dotenv()

from logger import setup_logging, get_logger

setup_logging()
logger = get_logger(__name__)

from recommender import MusicRecommender
from guardrails import validate_input, is_music_related, sanitize


BANNER = """
╔══════════════════════════════════════════════════════╗
║          MelodyMind  — AI Music Recommender          ║
║     Powered by Claude (Agentic RAG) + 50-song DB     ║
╚══════════════════════════════════════════════════════╝
Tell me what you're in the mood for and I'll search the
catalog and recommend the perfect tracks — with reasons.

Commands:  reset · help · quit
"""

HELP_TEXT = """
Example prompts:
  • "I need something calm for studying late at night"
  • "High-energy music for my morning workout"
  • "I'm feeling nostalgic — something melancholic and acoustic"
  • "Recommend jazz for a dinner party"
  • "Uplifting songs after a rough day"
  • "Something for a long road trip"
  • "Chill background music while I cook"
  • "I want to fall asleep — very quiet and slow"
"""


def main() -> None:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("Error: OPENROUTER_API_KEY is not set.")
        print("Create a .env file with:  OPENROUTER_API_KEY=your_key_here")
        sys.exit(1)

    print(BANNER)
    logger.info("MelodyMind started")

    recommender = MusicRecommender()

    while True:
        try:
            raw = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nHappy listening!")
            logger.info("Session ended by user interrupt")
            break

        # Built-in commands
        if raw.lower() == "quit":
            print("Happy listening!")
            logger.info("Session ended by quit command")
            break
        if raw.lower() == "reset":
            recommender.reset()
            print("[Conversation reset — fresh start!]\n")
            continue
        if raw.lower() == "help":
            print(HELP_TEXT)
            continue

        # Guardrail: validate input
        ok, err = validate_input(raw)
        if not ok:
            print(f"MelodyMind: {err}\n")
            continue

        text = sanitize(raw)

        # Soft redirect for clearly off-topic messages
        if not is_music_related(text):
            logger.info("Off-topic input detected: %s", text[:80])
            print(
                "MelodyMind: I'm a music recommendation assistant — "
                "tell me what kind of music you'd like and I'll find the perfect tracks!\n"
            )
            continue

        # Run the agentic RAG pipeline
        try:
            print("\nMelodyMind: ", end="", flush=True)
            response = recommender.get_recommendation(text)
            print(response + "\n")
        except Exception as exc:
            logger.error("Unexpected error: %s", exc, exc_info=True)
            print(f"\n[Something went wrong: {exc}. Please try again.]\n")


if __name__ == "__main__":
    main()
