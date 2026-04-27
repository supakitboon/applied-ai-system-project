"""
Agentic RAG music recommendation engine — OpenRouter edition.

Uses the OpenAI-compatible API that OpenRouter exposes, so the message
format follows the OpenAI convention (not the Anthropic SDK convention).

Key format differences vs. Anthropic SDK
  Tool definitions : {"type": "function", "function": {"name": ..., "parameters": ...}}
  Tool call result : {"role": "tool", "tool_call_id": ..., "content": ...}
  Stop signal      : finish_reason == "tool_calls"  (not "tool_use")
  System message   : prepended to messages list     (not a separate param)
"""
import json
import os
from openai import OpenAI

from catalog import (
    search_by_genre,
    search_by_mood,
    search_by_activity,
    search_by_energy,
    keyword_search,
    get_catalog_overview,
    format_songs,
)
from logger import get_logger

logger = get_logger(__name__)

MODEL = "anthropic/claude-sonnet-4.5"   # OpenRouter model ID
MAX_TOKENS = 2048
MAX_AGENT_ITERATIONS = 6

SYSTEM_PROMPT = """You are MelodyMind, an expert AI music recommendation assistant with access to a curated catalog of 50 songs.

Your job:
1. Understand what the user wants — their mood, activity, energy level, genre preference, or any combination.
2. Use your search tools to retrieve relevant songs from the catalog. Always search before recommending.
3. Pick the 3–5 best matches and explain specifically WHY each song fits the user's request, referencing its mood, energy, tempo, activities, and description.
4. Be warm, enthusiastic, and knowledgeable. Ask a follow-up question if the request is vague.

Rules:
- Never recommend a song that was not returned by a search tool.
- Use multiple tools when needed (e.g., search by mood AND by activity).
- If a search returns no results, try a different search term or tool.
- Format recommendations clearly: song title, artist, and a 1–2 sentence personalised reason."""

# ──────────────────────────────────────────────────────────
# Tool definitions in OpenAI function-calling format
# ──────────────────────────────────────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_catalog_overview",
            "description": (
                "Returns the full list of genres, moods, and activities available in the catalog. "
                "Call this first when unsure what terms to search for."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_genre",
            "description": "Search songs by genre. Returns songs whose genre matches the query.",
            "parameters": {
                "type": "object",
                "properties": {
                    "genre": {
                        "type": "string",
                        "description": "Genre to search for, e.g. 'jazz', 'lofi', 'rock', 'edm', 'classical', 'hip-hop'",
                    }
                },
                "required": ["genre"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_mood",
            "description": "Search songs by mood. Returns songs whose mood matches the query.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mood": {
                        "type": "string",
                        "description": "Mood to search for, e.g. 'happy', 'chill', 'melancholic', 'romantic', 'euphoric', 'focused'",
                    }
                },
                "required": ["mood"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_activity",
            "description": "Search songs tagged for a specific activity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "activity": {
                        "type": "string",
                        "description": "Activity to search for, e.g. 'studying', 'working out', 'driving', 'sleeping', 'cooking', 'meditation', 'partying'",
                    }
                },
                "required": ["activity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_by_energy",
            "description": "Search songs by energy level bucket.",
            "parameters": {
                "type": "object",
                "properties": {
                    "level": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                        "description": "Energy level: 'low' (calm/quiet), 'medium' (moderate), 'high' (intense/upbeat)",
                    }
                },
                "required": ["level"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "keyword_search",
            "description": (
                "Free-text search across all song fields (title, artist, genre, mood, activities, description). "
                "Use when other searches are too narrow or for unusual requests."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Free-form search query, e.g. 'piano late night reflection'",
                    }
                },
                "required": ["query"],
            },
        },
    },
]


def _execute_tool(name: str, arguments_str: str) -> str:
    """Parse the JSON arguments string and dispatch to the catalog function."""
    try:
        args = json.loads(arguments_str) if arguments_str.strip() else {}
    except json.JSONDecodeError:
        logger.warning("Could not parse tool arguments: %s", arguments_str[:200])
        args = {}

    logger.info("Tool call → %s(%s)", name, arguments_str[:120])
    try:
        if name == "get_catalog_overview":
            return json.dumps(get_catalog_overview())
        elif name == "search_by_genre":
            songs = search_by_genre(args["genre"])
            return format_songs(songs) if songs else "No songs found for that genre."
        elif name == "search_by_mood":
            songs = search_by_mood(args["mood"])
            return format_songs(songs) if songs else "No songs found for that mood."
        elif name == "search_by_activity":
            songs = search_by_activity(args["activity"])
            return format_songs(songs) if songs else "No songs found for that activity."
        elif name == "search_by_energy":
            songs = search_by_energy(args["level"])
            return format_songs(songs) if songs else "No songs found for that energy level."
        elif name == "keyword_search":
            songs = keyword_search(args["query"])
            return format_songs(songs) if songs else "No songs matched those keywords."
        else:
            logger.warning("Unknown tool requested: %s", name)
            return f"Unknown tool: {name}"

    except Exception as exc:
        logger.error("Tool '%s' raised %s: %s", name, type(exc).__name__, exc, exc_info=True)
        return f"Tool error: {exc}"


class MusicRecommender:
    """
    Conversational music recommender backed by an agentic Claude loop
    running via OpenRouter's OpenAI-compatible API.

    conversation_history stores only user / assistant / tool messages.
    The system message is prepended fresh on every API call so it is
    never accidentally duplicated in history.
    """

    def __init__(self) -> None:
        self.client = OpenAI(
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api/v1",
            default_headers={
                "HTTP-Referer": "https://github.com/codepath-ai110",
                "X-Title": "MelodyMind",
            },
        )
        self.conversation_history: list[dict] = []
        logger.info("MusicRecommender initialised (model=%s via OpenRouter)", MODEL)

    def reset(self) -> None:
        self.conversation_history = []
        logger.info("Conversation history cleared")

    def get_recommendation(self, user_message: str) -> str:
        """
        Run the full agentic RAG pipeline for one user turn.

        Loop continues while the model requests tool calls (finish_reason ==
        "tool_calls").  When it returns finish_reason == "stop", the text
        content is extracted and returned to the caller.
        """
        self.conversation_history.append({"role": "user", "content": user_message})
        logger.info("User message: %s", user_message[:120])

        for iteration in range(1, MAX_AGENT_ITERATIONS + 1):
            logger.debug("Agent iteration %d", iteration)

            # System message is always first; never stored in history
            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.conversation_history

            response = self.client.chat.completions.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
            )

            choice = response.choices[0]
            message = choice.message
            finish_reason = choice.finish_reason
            logger.debug("finish_reason=%s", finish_reason)

            if finish_reason == "tool_calls" and message.tool_calls:
                # Store the assistant turn with its tool_calls block
                self.conversation_history.append({
                    "role": "assistant",
                    "content": message.content,   # may be None when only tools are called
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message.tool_calls
                    ],
                })

                # Execute each tool and append a separate tool-role message per call
                for tc in message.tool_calls:
                    tool_output = _execute_tool(tc.function.name, tc.function.arguments)
                    self.conversation_history.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_output,
                    })

                continue  # give Claude the results and let it decide next step

            # finish_reason == "stop" — the model has finished
            final_text = message.content or ""

            if not final_text.strip():
                logger.warning("Empty final response from model")
                final_text = (
                    "I wasn't able to find a good recommendation. "
                    "Could you describe what you're looking for in more detail?"
                )

            self.conversation_history.append({"role": "assistant", "content": final_text})
            logger.info("Recommendation delivered (%d chars)", len(final_text))
            return final_text

        # Safety fallback — should never reach this with well-formed queries
        logger.error("Agent loop hit max iterations (%d) without stop", MAX_AGENT_ITERATIONS)
        fallback = "I'm having trouble with that request. Could you rephrase what you're looking for?"
        self.conversation_history.append({"role": "assistant", "content": fallback})
        return fallback
