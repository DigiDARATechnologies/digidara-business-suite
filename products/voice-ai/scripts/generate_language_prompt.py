"""Render the bilingual DTMF language-menu clip once (paid ElevenLabs call).

    python scripts/generate_language_prompt.py

Writes static/language_prompt_v3.wav (or $LANGUAGE_PROMPT_DIR). Listen to it, then
commit it (the .gitignore allows exactly this file) or mount the directory as a
volume, so no container ever has to synthesize it on a live call (BUG-019).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from app.api import plivo  # noqa: E402

path = plivo._ensure_language_prompt_audio(allow_synthesis=True)
print(f"language prompt ready: {path} ({path.stat().st_size} bytes)")
