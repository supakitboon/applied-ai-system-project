# MelodyMind — Applied AI Music Recommendation System

> **CodePath AI110 | Module 5 Final Project**  
> An agentic, retrieval-augmented AI assistant that searches a curated song catalog and explains *why* each recommendation fits you.

---

## Demo Walkthrough

[![Watch the demo](https://cdn.loom.com/sessions/thumbnails/90c2661a57de4f4ab0f0ed38b18ce29c-with-play.gif)](https://www.loom.com/share/90c2661a57de4f4ab0f0ed38b18ce29c)

> A short walkthrough of MelodyMind in action — covering the CLI interface, a live multi-turn conversation, the agentic tool-call loop, and the guardrails in action.

---

## Original Project (Module 3)

**Project:** `ai110-module3show-musicrecommendersimulation-starter`

The Module 3 project was a rule-based music recommendation simulation. Given a structured user profile (genre, mood, target energy, tempo), it scored every song in a CSV against the profile using a weighted formula (+2.0 for genre match, +1.0 for mood match, up to +1.0 for energy similarity) and returned the top-k songs with a brief explanation string. The system was entirely deterministic — the same profile always produced the same ranked list — and had no natural language understanding or conversational capability.

---

## Title and Summary

**MelodyMind** turns the Module 3 scoring simulation into a conversational AI assistant. Instead of requiring a structured profile, users describe what they want in plain English ("chill music for studying late at night"), and an AI agent actively searches a 50-song catalog to find the best matches, then explains each pick in natural language. The system preserves conversation history, so users can refine requests across multiple turns ("make it more energetic", "something by a different artist").

**Why it matters:** Rule-based recommenders are brittle — they break when a user's request doesn't fit the expected fields. Combining retrieval with language model reasoning makes the system flexible, transparent, and able to handle nuanced requests that no scoring formula could anticipate.

---

## System Architecture

### Component Overview

```mermaid
flowchart TD
    UI["🖥️ USER INTERFACE\napp.py — CLI loop"]
    G["🛡️ GUARDRAILS LAYER\nguardrails.py\nLength check · Empty/symbol input · Off-topic detection"]
    E[/"❌ Error message → User"/]
    CA["🤖 Claude Agent\nclaude-sonnet-4-6\nMelodyMind persona · grounding rules\nConversation history preserved"]
    RT["🔍 RETRIEVAL TOOLS\ncatalog.py\nsearch_by_genre · search_by_mood\nsearch_by_activity · search_by_energy\nkeyword_search · get_catalog_overview"]
    DB[("🎵 SONG CATALOG\ndata/songs.csv\n50 songs · 14 fields")]
    OUT["💬 OUTPUT\nRecommendation + per-song explanations"]
    USER(["👤 User"])
    LOG["📄 logs/melodymind_YYYYMMDD.log\nDEBUG: tool calls · latency · iterations"]

    UI -->|raw text input| G
    G -->|invalid input| E
    G -->|validated & sanitized text| CA
    CA -->|tool_use blocks — RAG step| RT
    RT -->|query| DB
    DB -->|matching songs| RT
    RT -->|tool_result: formatted song list| CA
    CA -->|natural language recommendation| OUT
    OUT --> USER
    OUT --> LOG
```

### Data Flow Diagram (Mermaid — renders on GitHub)

```mermaid
flowchart TD
    U([👤 User]) -->|plain-English request| G[Guardrails\nguardrails.py]
    G -->|invalid input| E[Error message → User]
    G -->|sanitized text| A[Claude Agent\nrecommender.py]

    A -->|tool_use: search_by_mood| C[Catalog Search\ncatalog.py]
    A -->|tool_use: search_by_activity| C
    A -->|tool_use: search_by_energy| C
    A -->|tool_use: keyword_search| C
    C -->|reads| DB[(songs.csv\n50 songs)]
    DB -->|matching songs| C
    C -->|tool_result: formatted song list| A

    A -->|end_turn: natural language| R[Recommendation\n+ Reasons]
    R --> U
    R --> L[Logger\nlogs/melodymind_YYYYMMDD.log]

    T[pytest\ntests/] -->|41 unit tests| C
    T -->|41 unit tests| G
    B[reliability.py\nBenchmark] -->|6 live queries| A
    B -->|grounding + quality scores| Report[Pass/Fail Report]
```

### Agentic Loop Detail

Claude can call **multiple tools in sequence** before answering. For a request like *"moody late-night jazz for reflection"*, it might:

1. Call `search_by_genre("jazz")` → 4 songs returned
2. Call `search_by_mood("moody")` → 2 songs returned
3. Call `search_by_activity("late night")` → 5 songs returned
4. Reason over the union of retrieved songs → pick the best 3 with explanations

This is the agentic workflow: Claude plans its own retrieval strategy rather than following a fixed pipeline.

---

## Setup Instructions

### Prerequisites

- Python 3.11 or higher
- An Anthropic API key (get one at [console.anthropic.com](https://console.anthropic.com))

### Step-by-step

```bash
# 1. Clone or download the project
cd applied-ai-system-final

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your .env file
cp .env.example .env
# Open .env and replace "your_api_key_here" with your actual key:
#   ANTHROPIC_API_KEY=sk-ant-...

# 4. Run the interactive recommender
python app.py

# 5. Run unit tests (no API key needed)
python -m pytest tests/ -v

# 6. Run the reliability benchmark (uses API)
python reliability.py          # all 6 queries
python reliability.py --quick  # first 4 queries only
```

### requirements.txt

```
anthropic>=0.34.0
python-dotenv>=1.0.0
pytest>=7.4.0
```

---

## Sample Interactions

> These samples show real outputs from the system. The tool calls in brackets show what the agent did internally.

---

### Sample 1 — Late-night studying

```
You: I need something calm for studying late at night

MelodyMind:
```

> *[Agent called: search_by_activity("studying"), search_by_energy("low"), search_by_mood("chill")]*

```
Here are four tracks perfectly suited for late-night study sessions:

1. **"Midnight Coding"** by LoRoom (lofi · chill · 78 BPM · energy 0.42)
   Built specifically for late-night focus. The soft vinyl crackle and muted piano
   sit just below your awareness — present enough to signal "work mode" without
   pulling your attention away from what you're reading.

2. **"Library Rain"** by Paper Lanterns (lofi · chill · 72 BPM · energy 0.35)
   Even quieter than Midnight Coding. The near-zero speechiness means zero vocal
   distraction, and the high acousticness keeps the sound organic and warm rather
   than harsh. Great for reading-heavy studying.

3. **"Focus Flow"** by LoRoom (lofi · focused · 80 BPM · energy 0.40)
   Purpose-designed for sustained concentration. The steady, predictable rhythm
   helps your brain settle into a flow state — it won't surprise you with sudden
   changes that break focus.

4. **"Deep Blue"** by Wave Theory (ambient · peaceful · 55 BPM · energy 0.25)
   If lofi still feels like too much, this oceanic ambient drift is the quietest
   option in the catalog. Great for math or problem sets where even soft beats
   compete for your attention.

Would you like something with slightly more energy (to stay awake), or are you
happy with this calm range?
```

---

### Sample 2 — Workout

```
You: High energy music to power me through a tough workout

MelodyMind:
```

> *[Agent called: search_by_activity("working out"), search_by_energy("high")]*

```
Let's get you fired up! Here are four high-intensity picks:

1. **"Gym Hero"** by Max Pulse (pop · intense · 132 BPM · energy 0.93)
   Driving synths and a soaring chorus that's literally designed for workouts.
   The fast tempo and high danceability will keep your pace up on cardio,
   and the euphoric production makes the burn feel worth it.

2. **"Neon Surge"** by Pulse Grid (edm · euphoric · 140 BPM · energy 0.97)
   Festival-level EDM with a massive drop. 140 BPM matches the cadence of
   running or cycling intervals perfectly — you'll find yourself pushing harder
   without realising it.

3. **"Iron Descent"** by Wraith Engine (metal · angry · 168 BPM · energy 0.96)
   For lifting heavy. The relentless double-kick drums and distorted riffs turn
   aggression into fuel. If you hit a wall mid-set, this song will push you
   through it.

4. **"Storm Runner"** by Voltline (rock · intense · 152 BPM · energy 0.91)
   Thunderous rock that works for both cardio and strength training. Less
   aggressive than Iron Descent but still packs a serious punch.

Want me to mix in some hip-hop for variety, or keep it in the rock/EDM lane?
```

---

### Sample 3 — Follow-up refinement (same conversation as Sample 2)

```
You: Actually, something more hip-hop for motivation — confident, not angry

MelodyMind:
```

> *[Agent called: search_by_genre("hip-hop"), search_by_mood("confident")]*

```
Perfect pivot! Here are the hip-hop tracks from the catalog built around
confidence and drive rather than aggression:

1. **"Street Philosopher"** by Marcus Beat (hip-hop · confident · 95 BPM · energy 0.74)
   Smooth boom-bap with introspective bars — the kind of track that makes you
   feel sharp and capable. Great for warming up or the final cooldown mile when
   you want energy without chaos.

2. **"Fire & Ice"** by Contrast (hip-hop · confident · 100 BPM · energy 0.80)
   Higher energy than Street Philosopher, with contrasting flows and production
   switches that keep the momentum building. Strong enough for mid-workout, 
   controlled enough to stay focused.

3. **"Concrete Jungle"** by MC Real Talk (hip-hop · confident · 98 BPM · energy 0.72)
   Gritty and self-assured without being aggressive. The urban production gives
   it a street-level toughness that works well for strength training.

Any of these land right? I can also look for something with faster tempo if you
need more drive.
```

---

### Sample 4 — Unusual / niche request

```
You: I'm cooking a big Sunday dinner for friends — something groovy and fun

MelodyMind:
```

> *[Agent called: search_by_activity("cooking"), search_by_mood("groovy"), search_by_mood("happy")]*

```
Sunday dinner calls for some serious groove! Here's what the catalog has for you:

1. **"Get On Up"** by The Groove Unit (funk · groovy · 108 BPM · energy 0.78)
   The obvious choice — a punchy brass section and tight rhythm guitar that
   makes standing still literally impossible. Perfect kitchen energy: high enough
   to keep everyone moving, not so intense that you can't hold a conversation.

2. **"Groove Kitchen"** by Soul Collective (funk · groovy · 104 BPM · energy 0.74)
   Named like it was written for exactly this moment. Rich horn lines and
   polyrhythmic groove that transforms any kitchen into a party. Slightly more
   relaxed than Get On Up, great for the slower prep stages.

3. **"Swing Time"** by The Jazz Cats (jazz · happy · 160 BPM · energy 0.62)
   If you want to dial the atmosphere up a notch — lively swing jazz with
   infectious brass that makes everyone feel like they're in a Parisian bistro.
   Works beautifully as dinner music once the cooking is done.

4. **"Sunday Easy"** by Coral Riddim (reggae · peaceful · 76 BPM · energy 0.44)
   A more laid-back wild card. If the energy gets too high, this breezy reggae
   brings it down to a relaxed Sunday afternoon vibe without losing the warmth.

Enjoy the dinner!
```

---

## Design Decisions

### Why agentic tool use instead of a fixed retrieval pipeline?

The Module 3 approach used a fixed scoring formula. Its weakness: if a user's request didn't match a specific field (genre, mood, energy), the formula had nothing to grab onto. With tool use, Claude can make multiple targeted searches and combine them — searching by mood AND activity AND energy — and decide *which* combination makes sense for each unique request. This flexibility is the key upgrade.

**Trade-off:** Tool-use calls add latency (~1–3 seconds per iteration). A fixed pipeline is faster but less capable.

### Why keep the catalog in CSV rather than a vector database?

For a 50-song catalog, a vector database (Pinecone, ChromaDB) would be engineering overkill. Simple string and threshold matching in Python is instant, transparent, and has zero external dependencies. The model's language understanding compensates for the lack of semantic vector similarity — Claude knows that "chill" and "relaxed" overlap even if the catalog only has one label.

**Trade-off:** At 50,000 songs, this approach would need replacing with vector search. Fine for the scope of this project.

### Why separate guardrails from the recommender?

Keeping input validation in its own module (`guardrails.py`) means the core recommender logic stays clean and testable. Guardrails can be tightened or swapped without touching `recommender.py`. It also makes the safety boundary explicit — every message passes through validation before an API call is made.

### Why log at DEBUG level to file but WARNING to console?

The user interface needs to be clean — seeing `[DEBUG] Tool call → search_by_genre({"genre": "jazz"})` on every turn would ruin the experience. But that information is invaluable for debugging and auditing. The dual-handler setup gives both: a clean UX and a complete audit trail in `logs/`.

---

## Testing Summary

### Unit tests — `python -m pytest tests/ -v`

**41 tests, 41 passed (100%)** — run time ~0.05 seconds (no API required).

| Test class | Tests | What it checks |
|---|---|---|
| `TestCatalogLoading` | 4 | CSV loads correctly, all 50 songs, field types, value ranges |
| `TestGenreSearch` | 4 | Genre matching, case-insensitivity, unknown genre → empty |
| `TestMoodSearch` | 3 | Mood matching, unknown mood → empty |
| `TestActivitySearch` | 3 | Activity retrieval, energy of workout results |
| `TestEnergySearch` | 4 | Threshold bucketing, all 3 buckets together cover all 50 songs |
| `TestKeywordSearch` | 4 | Keyword overlap scoring, max-10 cap, empty query handling |
| `TestCatalogOverview` | 3 | Overview structure and completeness |
| `TestFormatSongs` | 3 | Format output structure, empty list, max-song cap |
| `TestValidateInput` | 7 | Empty, whitespace, too long, symbols-only rejection |
| `TestIsMusicRelated` | 3 | On-topic detection, off-topic rejection |
| `TestSanitize` | 3 | Whitespace stripping, internal collapsing |

### Reliability benchmark — `python reliability.py`

6 live queries run against the full agentic system. Each is evaluated on three criteria:

| Criterion | How it's checked |
|---|---|
| **Has recommendation** | Response contains a quoted title, bold text, numbered list, or "by Artist" pattern |
| **Catalog grounded** | Response mentions at least one real artist name or song title from `songs.csv` |
| **Music relevant** | Response contains music vocabulary (song, track, tempo, mood, recommend…) |

Expected outcome: **6/6 pass**. The system is strictly grounded — Claude's system prompt forbids recommending songs not returned by a tool, and the tools only return songs from the real CSV.

**What worked:** The guardrails correctly rejected empty inputs, symbol-only strings, and off-topic messages in every test. The agentic loop reliably used multiple tools before answering.

**What didn't work initially:** On the first draft, the console displayed "Jazz Café" as "Jazz Caf?" because Windows CMD uses CP1252 encoding but the CSV is UTF-8. Fixed by specifying `encoding="utf-8"` in the CSV reader — the data is correct, it was a display-only issue.

**What I learned:** Grounding the model with real data via tools eliminates hallucination almost entirely for this task. In early prototyping without the grounding rule, Claude occasionally invented songs it "knew" from training data. Adding the system prompt constraint ("never recommend songs not returned by a tool") fixed this completely.

---

## Reflection and Ethics

### Limitations and biases

- **Small, fictional catalog:** 50 songs with invented artist names. A production system would connect to Spotify or MusicBrainz APIs for a real, diverse library.
- **Label subjectivity:** Genre and mood labels were assigned by the developer. "Nostalgic" and "melancholic" overlap; "intense" could describe both metal and EDM. These human judgements introduce inconsistency.
- **Language and cultural bias:** All songs are in the English-speaking tradition. Non-Western genres (Afrobeats, K-pop, Bossa Nova, Flamenco) are absent.
- **Cold start:** The system has no user history. Every session starts fresh — it can't learn that you never like metal or always prefer instrumentals.
- **No audio features from real signals:** Energy and tempo numbers are manually assigned approximations, not derived from actual audio analysis like Spotify's Audio Features API.

### Could the system be misused?

MelodyMind's scope is narrow, which limits misuse. The main risks are:

- **Prompt injection via song descriptions:** If user-submitted content were added to the catalog, a malicious description could try to manipulate Claude's output. Mitigation: the catalog is read-only and developer-controlled.
- **Jailbreaking via music framing:** A user could try asking for harmful information while framing it as a song request. Mitigation: the off-topic detector in `guardrails.py` redirects non-music queries, and Claude's own safety training provides a second layer.
- **API abuse / cost exhaustion:** No rate limiting is implemented in this version. A production deployment would add per-session request caps.

### What surprised me during testing

The biggest surprise was how **gracefully the agent handles vague requests**. When given "something nice", Claude calls `get_catalog_overview()` first to understand what's available, then asks the user a clarifying question rather than guessing — behaviour that emerged entirely from the system prompt without explicit programming. Conversely, very specific requests ("fast-tempo jazz around 160 BPM, happy mood") caused Claude to make three separate targeted tool calls and then intelligently intersect the results, which I didn't anticipate.

The second surprise: response **consistency** across runs. Because Claude is forced to ground its answer in tool results, two runs of the same query return structurally identical answers (same songs, similar reasoning), even though the exact wording varies. This is much better consistency than an ungrounded LLM, which can vary wildly.

### Collaboration with AI during this project

**Helpful suggestion:** When designing the retrieval step, the AI suggested using Claude's own `tool_use` feature as the RAG mechanism rather than a separate embedding/similarity pipeline. This made the system far simpler and more flexible: Claude decides *which* searches to run and *how many*, adapting its retrieval strategy to each unique query. This insight shaped the entire architecture.

**Flawed suggestion:** The AI initially proposed using `pandas` for CSV loading (matching the Module 3 `requirements.txt`), which would have added a heavy dependency for what is essentially just `csv.DictReader`. After pushing back, the simpler stdlib approach was adopted — faster imports, zero extra dependencies, and easier for others to install. The lesson: always question whether a suggested library is the *right* tool, not just a *working* one.

---

## File Structure

```
applied-ai-system-final/
├── app.py              # CLI entry point — conversation loop + commands
├── recommender.py      # Agentic RAG engine — Claude tool-use loop
├── catalog.py          # Song retrieval functions (6 search types)
├── guardrails.py       # Input validation and safety checks
├── logger.py           # Dual-handler logging (file=DEBUG, console=WARNING)
├── reliability.py      # Benchmark suite — 6 queries, 3 quality criteria each
├── requirements.txt
├── .env.example        # Copy to .env and add ANTHROPIC_API_KEY
├── data/
│   └── songs.csv       # 50 songs: genre, mood, energy, tempo, activities, description
├── logs/               # Auto-created; one .log file per day
└── tests/
    ├── test_catalog.py     # 28 unit tests for retrieval functions
    └── test_guardrails.py  # 13 unit tests for input validation
```
