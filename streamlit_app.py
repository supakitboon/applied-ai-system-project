"""
MelodyMind — Streamlit chat demo
Run:  streamlit run streamlit_app.py
"""
import os
import sys
from pathlib import Path

# Make sure sibling modules are importable when Streamlit runs from any cwd
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

import streamlit as st

# ── Page config (must be first Streamlit call) ──────────────────────────────
st.set_page_config(
    page_title="MelodyMind — AI Music Recommender",
    page_icon="🎵",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Tighten the main column */
.block-container { max-width: 780px; padding-top: 1.5rem; }

/* Welcome card */
.welcome-card {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    border-radius: 16px;
    padding: 2rem 2rem 1.5rem;
    margin-bottom: 1.5rem;
    text-align: center;
    color: white;
}
.welcome-card h1 { font-size: 2.4rem; margin: 0; }
.welcome-card p  { color: #aaa; margin: 0.4rem 0 0; font-size: 0.95rem; }

/* Sidebar example buttons — make them look like chips */
div[data-testid="stSidebar"] .stButton > button {
    background: #1e1e2e;
    color: #c0c0d0;
    border: 1px solid #333;
    border-radius: 20px;
    font-size: 0.82rem;
    padding: 0.3rem 0.8rem;
    text-align: left;
    width: 100%;
    transition: background 0.15s;
}
div[data-testid="stSidebar"] .stButton > button:hover {
    background: #2a2a3e;
    border-color: #7c6bff;
    color: #fff;
}

/* Reset button in sidebar */
.reset-btn > button {
    background: #2d1b33 !important;
    color: #e88 !important;
    border: 1px solid #883 !important;
}
</style>
""", unsafe_allow_html=True)

# ── API key guard ────────────────────────────────────────────────────────────
if not os.getenv("OPENROUTER_API_KEY"):
    st.error(
        "**OPENROUTER_API_KEY not set.**  \n"
        "Create a `.env` file in this directory:  \n"
        "```\nOPENROUTER_API_KEY=your_key_here\n```"
    )
    st.stop()

# ── Lazy imports (after key check so import errors don't mask key errors) ────
from recommender import MusicRecommender
from guardrails import validate_input, is_music_related, sanitize
from catalog import get_catalog_overview

# ── Session state ────────────────────────────────────────────────────────────
if "recommender" not in st.session_state:
    st.session_state.recommender = MusicRecommender()

if "messages" not in st.session_state:
    st.session_state.messages = []   # [{"role": "user"|"assistant", "content": str}]

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎵 MelodyMind")
    st.caption("Agentic RAG · Claude via OpenRouter · 50 songs")

    st.divider()

    # Reset
    with st.container():
        if st.button("🔄  Reset conversation", use_container_width=True, key="reset"):
            st.session_state.recommender.reset()
            st.session_state.messages = []
            st.rerun()

    st.divider()

    # Example prompt chips
    st.markdown("**Try asking:**")
    examples = [
        "Calm music for studying late at night",
        "High energy workout songs",
        "Romantic music for a dinner date",
        "Nostalgic folk for a road trip",
        "Groovy music while cooking",
        "I want to fall asleep — very quiet",
        "Moody jazz for a rainy evening",
        "Something happy and upbeat for the morning",
    ]
    for ex in examples:
        if st.button(ex, key=f"ex__{ex}", use_container_width=True):
            st.session_state["pending_input"] = ex
            st.rerun()

    st.divider()

    # Catalog info
    overview = get_catalog_overview()
    st.markdown("**Catalog stats**")
    st.markdown(
        f"- 🎼 **{overview['total_songs']}** songs  \n"
        f"- 🎸 **{len(overview['genres'])}** genres  \n"
        f"- 😊 **{len(overview['moods'])}** moods  \n"
        f"- 🏃 **{len(overview['activities'])}** activities"
    )

# ── Header ───────────────────────────────────────────────────────────────────
st.markdown("""
<div class="welcome-card">
  <h1>🎵 MelodyMind</h1>
  <p>Tell me what you're in the mood for and I'll search the catalog and explain every pick.</p>
</div>
""", unsafe_allow_html=True)

# ── Chat history ─────────────────────────────────────────────────────────────
for msg in st.session_state.messages:
    avatar = "🎵" if msg["role"] == "assistant" else "🧑"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

# Empty-state hint
if not st.session_state.messages:
    st.markdown(
        "<p style='text-align:center;color:#666;font-size:0.9rem;margin-top:1rem;'>"
        "👈 Pick an example from the sidebar, or type your own request below."
        "</p>",
        unsafe_allow_html=True,
    )

# ── Input handling ────────────────────────────────────────────────────────────
# Sidebar button takes priority over the text box
pending    = st.session_state.pop("pending_input", None)
chat_input = st.chat_input("What kind of music are you looking for?")
user_text  = pending or chat_input

if user_text:
    # Show the user bubble immediately
    with st.chat_message("user", avatar="🧑"):
        st.markdown(user_text)
    st.session_state.messages.append({"role": "user", "content": user_text})

    # Validate
    ok, err = validate_input(user_text)
    if not ok:
        reply = f"⚠️ {err}"
        with st.chat_message("assistant", avatar="🎵"):
            st.warning(err)
        st.session_state.messages.append({"role": "assistant", "content": reply})

    elif not is_music_related(sanitize(user_text)):
        reply = (
            "I'm a music recommendation assistant — describe the kind of music "
            "you'd like (mood, activity, genre, energy…) and I'll find the perfect tracks!"
        )
        with st.chat_message("assistant", avatar="🎵"):
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})

    else:
        with st.chat_message("assistant", avatar="🎵"):
            with st.spinner("🔍 Searching the catalog…"):
                reply = st.session_state.recommender.get_recommendation(sanitize(user_text))
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
