#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline.py - makes a narrated story video from start to finish.

  1. Write the story settings at the top of prompts.py (the title names the folder)
  2. Choose the steps below (all are on by default)
  3. python pipeline.py

Files:  pipeline.py  all steps          prompts.py  the story and every prompt
        .env         all API keys       music/      background music
                                        sounds/     recorded sound effects, for all stories

output/<story title>/
  00_review.md                            ready to publish or not, and what the checks found
  01_story_outline.md ... 13_youtube.md   every text and overview; 13 = ready to paste
  images/    scene_001.jpg ...  thumbnail.jpg    images/characters/  character sheets
  audio/     narration_01.mp3 ...
  short/     the vertical Short: video/youtube_short.mp4, its own pictures and voice
  video/     youtube_video.mp4 and .srt    video/clips/  one moving clip per scene
  work/      log, replaced versions (work/backup) and temporary files

Finished work is reused: running again only makes what is missing or whose inputs
changed, so a stopped run continues where it was. OVERWRITE = True makes everything
again. Exit code 0 means the chosen work is finished; pictures or clips that had to be
replaced are named at the end.

Optional commands (they win over the switches for one run):
  python pipeline.py --check          test the keys, tools and prompts, nothing is made
  python pipeline.py --dry-run        save the filled-in prompts, nothing is paid for
  python pipeline.py --steps 9,11     only these steps, e.g. 1-5 or 9,11
  python pipeline.py --overwrite      same as OVERWRITE = True
  python pipeline.py --approve "Scene 6" "Clip 4"   use these although a check objects; also
                                      Script, script, pictures, voice, or all

Setup:  python -m pip install -r requirements.txt   (plus FFmpeg on PATH)
"""

from __future__ import annotations

# =============================================================================
# SWITCHES - which steps run: True = on, False = off
# =============================================================================
STEP_1_OUTLINE          = True   # text: story outline
STEP_2_SCRIPT           = True   # text: narration script
STEP_3_SCENES           = True   # text: scene breakdown
STEP_4_CHARACTERS       = True   # text: character descriptions
STEP_5_IMAGE_PROMPTS    = True   # text: one image prompt per scene
STEP_6_SOUND_PLAN       = True   # text: sound plan, and the list of sound effects
STEP_7_EDITING_PLAN     = True   # text: a document only, the video does not use it
STEP_8_CHARACTER_SHEETS = True   # images: how each character looks
STEP_9_SCENE_IMAGES     = True   # images: one per scene
STEP_10_VOICE           = True   # audio: narration and sound effects
STEP_11_ANIMATION       = True   # video: turns each scene picture into a moving clip
STEP_12_VIDEO           = True   # video: clips + voice + music + subtitles
STEP_13_YOUTUBE         = True   # text: titles, thumbnail prompt, description, chapters, tags
STEP_14_THUMBNAIL       = True   # image: finished thumbnail, two versions
STEP_15_SHORT_TEXT      = True   # text: a vertical Short of the same story, with title and tags
STEP_16_SHORT_VIDEO     = True   # video: draws, records and renders the Short

OVERWRITE = False                # False = reuse finished work, make only what is missing
                                 # True  = make every step that is on again (paid again)

# Redo only a few pictures. Empty these again afterwards, or they are paid for each run.
REDO_SCENES = []                 # e.g. [5, 12]
REDO_CHARACTERS = []             # e.g. ["Shiva"]; scenes showing them are redrawn too
REDO_CLIPS = []                  # e.g. [7]; the picture stays, only its movement is new

PREVIEW_SCENES = 0               # e.g. 3 = draw and animate only the first 3 scenes, no video; 0 = all

# =============================================================================
# SETTINGS
# =============================================================================
IMAGE_QUALITY = "final"         # "final" = 1792x1008, "test" = 1024x576 (cheaper)
ANIMATE_SCENES = "all"           # "all", or e.g. [1, 5, 9]; the others stay pictures with a
                                 # slow zoom (free). [] = no moving clips
CLIP_QUALITY = "768P"            # per second: "480P" $0.025, "768P" $0.04, "1080P" $0.08
VOICE_ID = "FZkK3TvQ0pjyDmT8fzIW"               # ElevenLabs voice
MUSIC_FILE = "music/tanpura_bhupali.wav"        # "" = no music
SHORT_CLIPS = [1]                # scenes of the Short that move: "all", or [] = none. The first
                                 # picture decides whether people swipe away
EDITS = {}                       # how a scene begins, e.g. {5: "cut", 8: "black"}: soft, slow, cut or
                                 # black. Otherwise the Transition lines of step 3 decide
REDO_SHORT_SCENES = []           # e.g. [2] = draw these pictures of the Short again
SOUND_EFFECTS = True             # record and mix in the effects that step 6 plans
THUMBNAIL_SCENE = 0              # 0 = draw a new picture; e.g. 16 = use that scene's picture (free)
THUMBNAIL_TEXT = ""              # "" = the words of step 13, or your own 2 to 4 words
MODEL = "claude-sonnet-5-5"      # AI model that writes the texts
MODEL_FOR_STEP = {}              # e.g. {2: "another-model"}

# =============================================================================
# SAFETY
# =============================================================================
RELEASE_MODE = "final"           # "final" = no video while something is missing, outdated, faulty or
                                 # unchecked, unless you approve it (--approve). "draft" = make it
                                 # anyway, as video/draft_youtube_video.mp4
WAIT_FOR_APPROVAL = []           # stop until you have looked: any of ["script", "pictures", "voice"]
MAX_SPEND_USD = 10.0             # a run stops before it costs more; finished work is kept.
                                 # 0 = no limit. ElevenLabs is included at the price below
ELEVENLABS_USD_PER_1000 = 0.22   # dollars per 1000 ElevenLabs credits: an estimate, set your plan's
CHECK_FACTS = True               # compare the script with its source before pictures and voice
CHECK_SCENES = True              # find continuity mistakes in the image prompts before drawing
CHECK_PICTURES = True            # look at every new picture (hands, faces, tradition, modesty)
PICTURE_RETRIES = 2              # draw a picture with serious faults again, at most this often
CHECK_CLIPS = True               # compare every new clip with its picture
CLIP_RETRIES = 1                 # make a faulty clip again; then the still picture is used
CHECK_MODEL = ""                 # "" = MODEL; it must be able to see images

# =============================================================================
# Nothing below needs editing for a new story.
# =============================================================================
import argparse
import array
import base64
import contextlib
import hashlib
import io
import json
import logging
import math
import os
import random
import re
import shutil
import ssl
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
import wave
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

# Make Windows consoles (cp1252/cp437) safe for UTF-8 story content.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

try:
    from openai import (
        OpenAI,
        APIConnectionError,
        APIStatusError,
        APITimeoutError,
        BadRequestError,
        RateLimitError,
    )
except ImportError:  # only the text steps need it; checked before they run
    OpenAI = None  # type: ignore[assignment,misc]

    class _Missing(Exception):
        pass

    APIConnectionError = APIStatusError = APITimeoutError = _Missing  # type: ignore
    BadRequestError = RateLimitError = _Missing  # type: ignore


def load_env_file(path: Path) -> None:
    """Minimal .env reader; real environment variables take precedence."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


ROOT = Path(__file__).resolve().parent
load_env_file(ROOT / ".env")

import prompts as P  # noqa: E402  (the story and all prompts)

OUTPUT_DIR = ROOT / "output"
SOUNDS_DIR = ROOT / "sounds"
ELEVENLABS_VOICE_ID = VOICE_ID
# Indian languages of the eleven_v4 voice model, from ElevenLabs' model list
VOICE_LANGUAGES = {"as", "bn", "doi", "en", "gu", "hi", "kn", "kok", "ks", "ml", "mr", "ne",
                   "or", "pa", "sd", "ta", "te", "ur"}
SUBTITLE_LANGUAGE = P.LANGUAGE_CODE or None
TTS_LANGUAGE_CODE = SUBTITLE_LANGUAGE if SUBTITLE_LANGUAGE in VOICE_LANGUAGES else None
TOTAL_SECONDS = round(P.DURATION_MIN * 60)
WORD_BUDGET = int(P.STEP_2_VARIABLES.get("word_budget",
                                         P.DURATION_MIN * P.WORDS_PER_MINUTE))
IMAGE_ENDING = P.IMAGE_ENDING.strip()

# --- Text AI (Arena API) -----------------------------------------------------
ARENA_BASE_URL = os.environ.get("ARENA_BASE_URL", "https://api.arena.ai/v1")
# Hidden "thinking" is billed inside completion_tokens and can eat a whole
# max_tokens budget. "low" keeps quality for creative writing while cutting
# reasoning cost/latency dramatically. Set to None to use the model default.
REASONING_EFFORT = os.environ.get("ARENA_REASONING_EFFORT", "low")  # "low"|"medium"|"high"|None

# --- Image generation module --------------------------------------------------
# Renders still frames from the Step 5 video prompts (Scene -> image).
IMAGE_PROVIDER = (os.environ.get("IMAGE_PROVIDER", "").strip().lower()
                  or "fal")         # "fal" or "cloudflare"

# fal.ai FLUX.3 klein: the edit model needs at least one input image, so
# reference sheets and scenes without known characters use its text sibling.
FAL_KEY = os.environ.get("FAL_KEY", "").strip()
FAL_EDIT_MODEL = "blackforestlabs/flux-3/klein/edit-image"
FAL_TEXT_MODEL = "blackforestlabs/flux-3/klein/text-to-image"
# quality -> (width, height, about USD per image). Both sizes are exact 16:9;
# "test" has as many pixels as fal's cheapest price tier (768x768).
FAL_SIZES = {"test": (1024, 576, 0.008), "final": (1792, 1008, 0.011)}
FAL_PROMPT_EXPANSION = False        # True lets fal rewrite the prompts
FAL_WAIT_SECONDS = 300.0            # longest wait for one queued image

# --- Animation module (fal.ai, also when the pictures come from Cloudflare) ----
CLIP_MODEL = "minimax/h3-max-turbo/image-to-video"
CLIP_PRICES = {"480P": 0.025, "768P": 0.04, "1080P": 0.08}   # USD per second (Dec 2026)
CLIP_MIN_SECONDS, CLIP_MAX_SECONDS = 1.0, 15.0               # the model's limits
CLIP_PROMPT_EXPANSION = "disabled"  # "balanced"/"quality" let fal rewrite the prompts
CLIP_WORKERS = 3                    # clips made at the same time
CLIP_WAIT_SECONDS = 1200.0          # longest wait for one queued clip
CLIP_MIN_BYTES = 10_000
CLIP_SHORTEST = 0.85                # a shorter clip than this share is made again

# Cloudflare Workers AI (IMAGE_PROVIDER=cloudflare)
CLOUDFLARE_API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
# REQUIRED: 32-char hex Account ID. The token alone cannot self-discover it
# (it has no Account Read permission). Find it at dash.cloudflare.com - the ID
# is in the URL - or in Cloudflare dashboard -> Workers AI -> Use REST API.
CLOUDFLARE_ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
# Its main model: native 16:9 and up to 4 reference images (multipart form-data).
IMAGE_REFERENCE_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"  # fallback: text only, square
IMAGE_WIDTH, IMAGE_HEIGHT = 1536, 864   # exact 16:9 (API range 256-1920)
REFERENCE_MAX_PIXELS = 504          # Cloudflare: reference images must be < 512x512
IMAGE_REFERENCE_MODE = "auto"       # "auto" = image refs when available,
                                    # "prompt" = text identity lock only, "off"
IMAGE_REFERENCE_ENABLED = True      # render Step 4 character/objects reference sheets
# reference images per scene: Cloudflare allows 4, fal 10 (likeness suffers with many)
IMAGE_MAX_REFERENCES = 4 if IMAGE_PROVIDER == "cloudflare" else 6
IMAGE_PROMPT_DROP_FIELDS = ("camera:", "dialogue:", "motion:", "style:")  # lines dropped from scene prompts
REFERENCE_INCLUDE_OBJECTS = True    # also render the recurring-objects sheet
REFERENCE_PROMPT_MARKER = "**Image Prompt:"  # Step 4 marker introducing image prompts
IMAGE_STEPS = 8                     # fallback model only (1-8); klein is fixed at 4
MAX_MISSING_IMAGES = 0.10           # drafts only: share of scenes that may reuse a neighbour's
                                    # image if theirs cannot be rendered
IMAGE_PROMPT_MAX_CHARS = 2048       # flux-1-schnell hard limit
IMAGE_MIN_BYTES = 10_000            # reject empty/corrupt downloads
IMAGE_RETRIES = 4                   # attempts per image on 429/5xx/network errors
IMAGE_TIMEOUT = 120.0               # seconds per image request
IMAGE_SEED = None                   # int for reproducible renders; None = random

# --- Narration audio module (ElevenLabs text-to-speech) ----------------------
# Renders one MP3 voiceover file per Step 2 narration section (Hook + Sections).
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_MODEL_ID = "eleven_v4"               # requested TTS model
ELEVENLABS_OUTPUT_FORMAT = "mp3_44100_128"      # requested output format
ELEVENLABS_TIMEOUT = 180.0                      # seconds per TTS request
EFFECT_CREDITS_PER_SECOND = 11      # ElevenLabs help page, for the API (Dec 2026)
VOICE_RATE = 44100                  # sample rate for joining and measuring recordings
AUDIO_MIN_BYTES = 1_000             # reject empty/corrupt audio files
AUDIO_RETRIES = 3                   # attempts per section on 429/5xx/network
OUTRO_SECONDS = 5.0                 # last image holds this long after the narration: a
                                    # YouTube end screen needs at least 5 seconds
SECTION_GAP_SECONDS = 0.6           # breathing space between narration sections
PAUSE_SECONDS = 1.0                 # silence at a "**Pause:**" line of the script
# documented characters per request; longer sections are split at sentences
TTS_CHAR_LIMITS = {"eleven_v4": 100_000, "eleven_v3": 5_000,
                   "eleven_multilingual_v2": 10_000}
TTS_DEFAULT_CHAR_LIMIT = 5_000

# --- Text requests -----------------------------------------------------------
TEXT_PRICES = (2.0, 10.0)    # USD per million tokens in and out, if no cost is reported
EXPECTED_ANSWER = {"texts": 8000, "checks": 1500}    # tokens reserved before a request is sent
CHECK_COST = 0.01            # about USD per picture or clip check, for the forecast only
MAX_RETRIES = 5              # API attempts per step (exponential backoff)
RETRY_BASE_DELAY = 2.0       # seconds; doubles each attempt, capped at 60s
REQUEST_TIMEOUT = 600.0      # seconds per API request
MAX_VALIDATION_REPAIRS = 1   # extra "fix your output" attempts per step
TOKEN_CAP_CEILING = 80000    # max_tokens escalation ceiling (verified accepted)
SCENES_PER_PROMPT_CALL = 20  # step 5 is generated in batches of this many scenes
SCENES_PER_BREAKDOWN_CALL = 30  # step 3 divides long narrations into parts of about this many
MAX_STEP_CALLS = 4           # total API calls per step (calls + escalations + repairs)

# --- Video ---------------------------------------------------------------------
ZOOM_AMOUNT = 0.12        # slow continuous zoom (12% over the clip)
FPS = 30                  # frame rate
SUBTITLE_FONT_SIZE = 72   # at 1080p; most people watch on a phone
SUBTITLE_MARGINS = (90, 64)  # free space at the sides and below the subtitles
SUBTITLE_MAX_LETTERS = 38  # one row on the screen, also for the long words of Tamil or Malayalam
SUBTITLE_MAX_WORDS = 6    # max words per subtitle cue
WHISPER_MODEL = "small"   # tiny | base | small | medium | large-v3
VIDEO_CRF = 18            # final quality (lower = better, bigger file)
WIDTH, HEIGHT = 1920, 1080
CHUNK_SECONDS = 110.0     # Whisper fallback works in chunks to limit memory use
CHUNK_OVERLAP = 2.0       # seconds of overlap between chunks (words merged)
SEGMENT_CRF = 12          # intermediate quality (before subtitle burn-in)
SEGMENT_PRESET = "ultrafast"  # segments are re-encoded once more at the end
FINAL_PRESET = "veryfast"     # final burn-in pass (safe for low-RAM machines)
FFMPEG_THREADS = int(os.environ.get(   # x264 threads per encode; on a machine
    "FFMPEG_THREADS", max(2, (os.cpu_count() or 2) // 2)))  # short of RAM use 2
RENDER_WORKERS = int(os.environ.get(   # segments rendered at the same time
    "RENDER_WORKERS", max(1, min(4, (os.cpu_count() or 2) // 2))))
AUDIO_BITRATE = "192k"
SUBTITLE_FONT = "auto"    # "auto" = pick a font that covers the script
SUBTITLE_BACKGROUND = False   # True = translucent dark box behind text
SUBTITLE_MAX_DURATION = 3.5   # seconds per cue
SUBTITLE_MIN_DURATION = 0.5
SUBTITLE_PAUSE_BREAK = 0.4    # word gap that forces a new cue
SUBTITLE_MAX_CHARS = 16       # per cue, scripts written without spaces (CJK/Thai)
LOUDNESS_LUFS = -14.0         # YouTube playback target; None = leave audio as is
CROSSFADE_SECONDS = 0.4       # soft change between images; 0 = hard cuts
END_FADE_SECONDS = 1.0        # fade to black at the very end
MUSIC_CLIMAX_DB = 5.0           # the music grows by this much towards the climax
MUSIC_PAUSE_DB = -14.0          # and nearly stops in a dramatic pause
MUSIC_LUFS = -27.0            # background music level before it ducks under speech
MAX_ZOOM_PER_SECOND = 0.02    # keeps very short scenes from lurching
WORDS_FILE = "words.json"     # optional word timings inside the input folder
OUTPUT_NAME = "youtube_video.mp4"
IMAGE_EXTS = (".jpg", ".jpeg", ".png")
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".aac")


# =============================================================================
# TEXT STEPS
# =============================================================================
@dataclass
class Step:
    number: int
    slug: str                 # output file stem, e.g. "01_story_outline"
    title: str
    template: str
    temperature: float
    max_tokens: int
    requires: tuple = ()      # step numbers that must exist before this one
    min_chars: int = 500      # sanity floor (catches truncation/empty output)
    checks: tuple = field(default_factory=tuple)  # (regex, reason) pairs, advisory
    # structural check(content, outputs) -> problems that would break later
    # stages. These are never accepted, unlike the advisory checks above.
    structure: Optional[Callable[[str, Dict[int, str]], List[str]]] = None
    # tune(content, outputs) -> (how far off, problems): usable, but worth correcting up to
    # `tunes` times. The version that is least far off is kept.
    tune: Optional[Callable[[str, Dict[int, str]], Tuple[float, List[str]]]] = None
    tunes: int = 0


PIPELINE: List[Step] = [
    # NOTE: max_tokens is an INITIAL cap. Models with hidden reasoning burn part
    # of it before emitting content, so the engine auto-escalates on truncation
    # (see TOKEN_CAP_CEILING). Budgets below are sized for an 8-minute story.
    Step(1, "01_story_outline", "Step 1 - Story Outline",
         P.STEP_1_PROMPT, temperature=0.85, max_tokens=8000, requires=(),
         min_chars=500, checks=((r"hook", "opening hook section missing"),)),
    Step(2, "02_narration_script", "Step 2 - Full Narration Script",
         P.STEP_2_PROMPT, temperature=0.90, max_tokens=16000, requires=(1,),
         min_chars=300,
         structure=lambda c, o: check_narration(c),
         tune=lambda c, o: tune_narration(c), tunes=2),
    Step(3, "03_scene_breakdown", "Step 3 - Scene Breakdown",
         P.STEP_3_PROMPT, temperature=0.60, max_tokens=32000, requires=(2,),
         min_chars=300,
         structure=lambda c, o: check_scene_breakdown(c, o.get(2, "")),
         tune=lambda c, o: tune_breakdown(c, opening=0 not in o), tunes=1),
    Step(4, "04_character_reference", "Step 4 - Character Reference",
         P.STEP_4_PROMPT, temperature=0.80, max_tokens=32000, requires=(1, 2, 3),
         min_chars=300,
         structure=lambda c, o: check_references(c),
         tune=lambda c, o: tune_references(c), tunes=1),
    Step(5, "05_ai_video_prompts", "Step 5 - AI Video Generation Prompts",
         P.STEP_5_PROMPT, temperature=0.50, max_tokens=48000, requires=(3, 4),
         min_chars=100,
         structure=lambda c, o: check_video_prompts(c, o.get(3, "")),
         tune=lambda c, o: tune_image_prompts(c, o.get(4, "")), tunes=1),
    Step(6, "06_audio_sound_design", "Step 6 - Audio and Sound Design",
         P.STEP_6_PROMPT, temperature=0.70, max_tokens=32000, requires=(2, 3),
         min_chars=600, checks=(
             (r"music", "background music plan missing"),
             (r"sound effect|sfx", "sound effects missing")),
         tune=lambda c, o: tune_sound_plan(c), tunes=1),
    Step(7, "07_final_editing_qc", "Step 7 - Final Editing and Quality Check",
         P.STEP_7_PROMPT, temperature=0.50, max_tokens=48000, requires=(1, 2, 3, 4, 5, 6),
         min_chars=600, checks=(
             (r"timeline", "editing timeline missing"),
             (r"correct|fix|correction", "correction list missing"))),
    Step(13, "13_youtube", "Step 13 - YouTube Titles, Thumbnail, Description, Tags",
         P.STEP_13_PROMPT, temperature=0.80, max_tokens=8000, requires=(1, 2, 4),
         min_chars=300,
         structure=lambda c, o: check_youtube(c),
         tune=lambda c, o: tune_youtube(c), tunes=1),
    Step(15, "15_short", "Step 15 - The Short",
         P.STEP_15_PROMPT, temperature=0.85, max_tokens=16000, requires=(2, 4),
         min_chars=300,
         structure=lambda c, o: check_short(c),
         tune=lambda c, o: tune_short(c, o.get(4, "")), tunes=2),
]
STEPS_BY_NUMBER: Dict[int, Step] = {s.number: s for s in PIPELINE}
CHECK_STEP = Step(0, "check", "Quality check", "", temperature=0.2, max_tokens=6000)
HEADER_MARKER = "<!-- pipeline:header-end -->"
FINGERPRINT_RE = re.compile(r"^> Fingerprint: ([0-9a-f]{16})", re.M)
DUMMY_PREV = "<<PENDING step output - will be inserted here>>"


# =============================================================================
# ENGINE
# =============================================================================
log = logging.getLogger("pipeline")


def trust_certificates() -> None:
    """Windows adds root certificates only when one of its own programs needs them, so Python can
    refuse a perfectly good server. The certifi list is trusted in addition to the system's."""
    context = ssl.create_default_context()
    with contextlib.suppress(ImportError, OSError):
        import certifi
        context.load_verify_locations(cafile=certifi.where())
    urllib.request.install_opener(urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context)))


trust_certificates()


def setup_logging(out_dir: Path, verbose: bool = False) -> None:
    work_dir(out_dir).mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.DEBUG)
    log.propagate = False
    for handler in log.handlers:
        handler.close()
    log.handlers.clear()
    SCREEN["colour"] = bool(getattr(sys.stdout, "isatty", lambda: False)()) and not os.environ.get("NO_COLOR")
    SCREEN["width"] = max(60, min(110, shutil.get_terminal_size((96, 30)).columns - 1))
    if SCREEN["colour"] and os.name == "nt":
        os.system("")                     # switches on colours in the classic Windows console

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(ScreenFormatter())
    log.addHandler(console)

    fileh = logging.FileHandler(work_dir(out_dir) / "pipeline.log", mode="a", encoding="utf-8")
    fileh.setLevel(logging.DEBUG)
    fileh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(fileh)


# =============================================================================
# CONSOLE - what you see while it runs (work/pipeline.log keeps every detail)
# =============================================================================
COLOURS = {"dim": "2", "bold": "1", "green": "32", "yellow": "33", "red": "31", "cyan": "36",
           "title": "1;36"}
SCREEN = {"colour": False, "width": 96, "bar": False}
STEP_TITLES = {1: "Story outline", 2: "Narration script", 3: "Scenes", 4: "Characters",
               5: "Image prompts", 6: "Sound plan", 7: "Editing notes", 8: "Character sheets",
               9: "Scene pictures", 10: "Voice and effects", 11: "Animation", 12: "Video",
               13: "YouTube texts", 14: "Thumbnail",
               15: "Short: texts", 16: "Short: video"}
REPORT: Dict[int, dict] = {}               # what every step of this run did
RUN_STEPS: List[int] = []


def paint(text: str, colour: str) -> str:
    return f"\x1b[{COLOURS[colour]}m{text}\x1b[0m" if SCREEN["colour"] and text else text


class ScreenFormatter(logging.Formatter):
    """Plain lines without time stamps; the log file has those."""

    def format(self, record: logging.LogRecord) -> str:
        text, look = record.getMessage(), getattr(record, "look", "")
        width = SCREEN["width"]
        if look == "step":
            return "\n" + paint(text, "title") + " " + paint("─" * max(3, width - len(text) - 1), "dim")
        if look == "head":
            line = paint("═" * width, "cyan")
            return f"\n{line}\n  {paint(text, 'bold')}\n{line}"
        if look == "raw":
            return text
        if look == "fact":
            key, value = record.key, str(record.value)        # type: ignore[attr-defined]
            return self.wrap(value, f"    {paint(f'{key:<13}', 'dim')} ", 18)
        mark, colour = (("×", "red") if record.levelno >= logging.ERROR else
                        ("!", "yellow") if record.levelno >= logging.WARNING else
                        ("√", "green") if look == "ok" else ("·", "dim"))
        text = self.wrap(text, f"  {paint(mark, colour)} ", 4)
        return paint(text, colour) if colour in ("red", "yellow") else text

    @staticmethod
    def wrap(text: str, first: str, indent: int) -> str:
        rows: List[str] = []
        for line in text.split("\n"):
            rows += textwrap.wrap(line, SCREEN["width"] - indent, break_long_words=False,
                                  break_on_hyphens=False) or [""]
        return first + ("\n" + " " * indent).join(rows)


def show(look: str, text: str, *args: object) -> None:
    log.info(text, *args, extra={"look": look})


def fact(key: str, value: object) -> None:
    log.info("%s: %s", key, value, extra={"look": "fact", "key": key, "value": value})


def progress(done: int, total: int, what: str) -> None:
    """One line that fills up; only in a real terminal."""
    if not SCREEN["colour"]:
        return
    full = round(30 * done / max(1, total))
    sys.stdout.write("\r    " + paint("█" * full, "green") + paint("░" * (30 - full), "dim")
                     + f" {done}/{total} {what}")
    if done >= total:
        sys.stdout.write("\r\x1b[2K")
    sys.stdout.flush()


def short_path(path: Path) -> str:
    with contextlib.suppress(ValueError):
        return Path(path).relative_to(ROOT).as_posix()
    return str(path)


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


@contextlib.contextmanager
def stage(n: int):
    """Headline, time and cost of one step. The step sets status and note."""
    where = f" ({RUN_STEPS.index(n) + 1} of {len(RUN_STEPS)})" if n in RUN_STEPS else ""
    show("step", "── STEP %d · %s%s", n, STEP_TITLES[n], where)
    entry = REPORT[n] = {"status": "done", "note": "", "seconds": 0.0, "cost": 0.0}
    t0, before = time.monotonic(), SPEND.total
    try:
        yield entry
    except BaseException:
        entry["status"] = "stopped"
        raise
    finally:
        entry["seconds"], entry["cost"] = time.monotonic() - t0, SPEND.total - before
        if entry["status"] in ("done", "gaps"):
            show("ok", "%s in %s%s%s", "ready" if entry["status"] == "done" else "ready, with gaps",
                 clock(entry["seconds"]), f" · ${entry['cost']:.3f}" if entry["cost"] else "",
                 f" · {entry['note']}" if entry["note"] else "")
        elif entry["status"] == "reused":
            show("ok", "already finished, reused%s", f" · {entry['note']}" if entry["note"] else "")


# =============================================================================
# SPENDING LIMIT
# =============================================================================
class ImageGenConfigError(RuntimeError):
    """Fatal problem of the picture and clip services (key, balance, missing input)."""


class SpendingLimit(ImageGenConfigError):
    """MAX_SPEND_USD is reached: nothing more is bought in this run."""


class Spending:
    """Dollars of this run. Pictures, clips and voice are counted at the list price before they
    are ordered. A text request holds back its expected cost while it runs, also when several
    run at once, and is then counted at its real cost."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.by: Dict[str, float] = {}
        self.saved: Dict[str, float] = {}
        self.held = 0.0                      # reserved for requests that are running
        self.forecast = 0.0

    @property
    def total(self) -> float:
        return sum(self.by.values())

    def pay(self, kind: str, usd: float) -> None:
        """Reserve the price of an order, or refuse it."""
        with self.lock:
            self._allow(usd)
            self.by[kind] = self.by.get(kind, 0.0) + usd

    def _allow(self, usd: float) -> None:
        if MAX_SPEND_USD and self.total + self.held + usd > MAX_SPEND_USD + 1e-9:
            raise SpendingLimit(
                f"the spending limit of ${MAX_SPEND_USD:.2f} per run is reached (${self.total:.2f} spent, "
                f"${self.held:.2f} reserved, the next order needs about ${usd:.3f}). Finished work is kept: "
                "run again to continue, or raise MAX_SPEND_USD at the top of pipeline.py")

    @contextlib.contextmanager
    def reserve(self, usd: float):
        """Hold money back while a request runs whose real cost is not known yet."""
        with self.lock:
            self._allow(usd)
            self.held += usd
        try:
            yield
        finally:
            with self.lock:
                self.held = max(0.0, self.held - usd)

    def add(self, kind: str, usd: float) -> None:
        """A cost that is known only afterwards, or the return of a reserved one."""
        with self.lock:
            self.by[kind] = max(0.0, self.by.get(kind, 0.0) + usd)

    def save(self, out_dir: Path) -> Dict[str, float]:
        """Add what is new to the story's own total in work/run_manifest.json."""
        manifest = load_manifest(out_dir)
        story = manifest.setdefault("spending_usd", {})
        with self.lock:
            for kind, usd in self.by.items():
                story[kind] = round(story.get(kind, 0.0) + usd - self.saved.get(kind, 0.0), 5)
            self.saved = dict(self.by)
        save_manifest(out_dir, manifest)
        return story


SPEND = Spending()


def text_cost(usage: Any) -> float:
    """The cost the service reports, otherwise an estimate from the tokens."""
    cost = getattr(usage, "cost", None)
    if isinstance(cost, (int, float)):
        return float(cost)
    return ((getattr(usage, "prompt_tokens", 0) or 0) * TEXT_PRICES[0]
            + (getattr(usage, "completion_tokens", 0) or 0) * TEXT_PRICES[1]) / 1e6


# =============================================================================
# QUALITY CHECKS - a second look by an AI at the script, the pictures and the clips
# =============================================================================
AI: Any = None                             # the text AI client, set by main()
VISION: Dict[str, Any] = {"off": "", "missed": 0}                       # why pictures cannot be checked in this run


class Checks:
    """work/checks.json: one entry per checked thing, {mark, file, problems, ...}."""
    lock = threading.Lock()

    def __init__(self, out_dir: Path):
        self.out_dir, self.path = out_dir, work_dir(out_dir) / "checks.json"

    def all(self) -> Dict[str, dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def get(self, key: str) -> dict:
        return self.all().get(key) or {}

    def put(self, key: str, entry: Optional[dict]) -> None:
        with self.lock:
            data = self.all()
            data.pop(key, None)
            if entry is not None:
                data[key] = entry
            write_atomic(self.path, json.dumps(data, indent=1, ensure_ascii=False))


def serious(entry: Optional[dict]) -> List[dict]:
    return [p for p in (entry or {}).get("problems", []) if p["severity"] == "serious"]


def unclear(entry: Optional[dict]) -> List[dict]:
    """Hard to follow, but not wrong: worth a correction, never a reason to stop."""
    return [p for p in (entry or {}).get("problems", []) if p["severity"] == "unclear"]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def parse_findings(text: str) -> Optional[dict]:
    """The checker's JSON, None when it is not usable."""
    a, b = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[a:b + 1])
        problems = [{k: str(p.get(k) or "").strip() for k in ("severity", "quote", "problem", "fix")}
                    for p in data["problems"]]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    for p in problems:
        p["severity"] = p["severity"].lower() if p["severity"].lower() in ("serious", "unclear", "unsure") else "minor"
    side = str(data.get("empty_side") or "").lower()
    claims = [{k: str(c.get(k) or "?").strip() for k in ("claim", "where", "sure")}
              for c in data.get("claims") or [] if isinstance(c, dict) and c.get("claim")]
    return {"problems": [p for p in problems if p["problem"]], **({"claims": claims} if claims else {}),
            **({"side": side} if side in ("left", "right") else {})}


def small_jpeg(data: bytes, longest: int) -> bytes:
    from PIL import Image
    with Image.open(io.BytesIO(data)) as img:
        img = img.convert("RGB")
        img.thumbnail((longest, longest))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=88)
    return out.getvalue()


def ask_checker(name: str, values: Dict[str, object], images: Sequence[bytes] = ()) -> Optional[dict]:
    """One check. None = it could not be done; that never stops the run."""
    if AI is None or (images and VISION["off"]):
        return None
    text = fill(name, getattr(P, f"{name}_PROMPT"), {**getattr(P, f"{name}_VARIABLES"), **values})
    content: Any = text
    if images:
        content = [{"type": "text", "text": text}] + [
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(d).decode("ascii")}} for d in images]
    for _ in range(2):
        try:
            resp = chat_with_retry(AI, CHECK_MODEL or MODEL, content, CHECK_STEP, CHECK_STEP.max_tokens,
                                   system=P.CHECKER_PROMPT)
        except SpendingLimit:
            raise
        except Exception as exc:
            if images:
                VISION["missed"] += 1
                refused = getattr(exc, "status_code", None) in (400, 404, 415, 422)
                if not refused and VISION["missed"] < 3:      # one hiccup, not a blind model
                    log.warning("One picture or clip could not be checked: look at it yourself")
                    return None
            if images and not VISION["off"]:
                VISION["off"] = "the checker cannot be reached" if is_waiting_page(exc) else str(exc)[:200]
                log.warning("Pictures cannot be checked in this run (%s). Look at them yourself, or "
                            "choose a CHECK_MODEL that can see images", VISION["off"])
            elif not images:
                log.warning("The check could not be done: %s", str(exc)[:200])
            return None
        VISION["missed"] = 0 if images else VISION["missed"]
        found = parse_findings(resp.choices[0].message.content or "")
        if found is not None:
            return found
    log.warning("The checker gave no usable answer")
    return None


def told(problems: List[dict]) -> str:
    return "; ".join(p["problem"].rstrip(".") for p in problems)


def redraw_prompt(prompt: str, problems: List[dict], limit: int = 0) -> str:
    fixes = "; ".join((p["fix"] or p["problem"]).rstrip(" .")[:160] for p in problems[:3])
    text = fill("REDRAW", P.REDRAW_PROMPT, {**P.REDRAW_VARIABLES, "fixes": fixes, "prompt": prompt})
    return text[:limit] if limit else text


def check_picture(data: bytes, kind: str, wanted: str,
                  references: Sequence[Tuple[str, bytes]] = ()) -> Optional[dict]:
    others = ("The other images are the reference sheets of " + ", ".join(n for n, _ in references) + "."
              if references else "")
    return ask_checker("PICTURE_CHECK", {"kind": kind, "others": others, "wanted": wanted},
                       [small_jpeg(data, 1568)] + [small_jpeg(d, 512) for _, d in references])


def draw_checked(out_dir: Path, key: str, stem: Path, kind: str, wanted: str, prompt: str,
                 save: Callable[[bytes], Path], references: Sequence[Tuple[str, bytes]] = (),
                 names: Sequence[str] = (), existing: Optional[bytes] = None,
                 **how_to_draw: Any) -> Tuple[bytes, str, dict]:
    """Draw a picture (or take the existing one), look at it, and draw it again while it has
    serious faults. The best version is on disk at every moment. Returns (data, how, check)."""
    checks = Checks(out_dir)
    fallback = how_to_draw.pop("fallback_prompt", None)

    def draw(faults: List[dict]) -> Tuple[bytes, str]:
        limit = IMAGE_PROMPT_MAX_CHARS if IMAGE_PROVIDER == "cloudflare" else 0
        def words(text: Optional[str]) -> Optional[str]:
            return redraw_prompt(text, faults, limit) if faults and text else text
        return render_image(words(prompt) or "", reference_images=list(references) or None,
                            fallback_prompt=words(fallback), **how_to_draw)
    if existing is None:
        data, how = draw([])
        checks.put(key, None)
        path = save(data)
    else:
        data, how, path = existing, "", stem
    best = {"problems": [], "checked": False}
    kept, kept_how, faults, kept_faults = data, how, [], []
    for attempt in range(PICTURE_RETRIES + 1 if CHECK_PICTURES else 0):
        if how == "scenery":              # the service refused the people: nothing to compare
            best = {"checked": True, "problems": [{
                "severity": "serious", "quote": "", "fix": "",
                "problem": "the image service refused this scene, so only the place is shown"}]}
            break
        found = check_picture(data, kind, wanted, list(zip(names, (d for _, d in references))))
        if found is None:
            break
        if not best["checked"] or len(serious(found)) < len(serious(best)):
            if attempt:
                path, kept, kept_how, kept_faults = save(data), data, how, faults
            best = {**found, "checked": True}
        if not serious(found) or attempt == PICTURE_RETRIES:
            break
        log.info("%s: %s -> drawing it again (%d of %d)", key, told(serious(found)), attempt + 1,
                 PICTURE_RETRIES)
        faults = serious(found)
        try:
            data, how = draw(faults)
        except ImageGenConfigError:
            checks.put(key, {**best, "mark": digest(kept), "file": path.relative_to(out_dir).as_posix()})
            raise
        except RuntimeError as exc:
            log.warning("%s: could not be drawn again: %s", key, str(exc)[:160])
            break
    if best["checked"]:
        checks.put(key, {**best, "mark": digest(kept), "file": path.relative_to(out_dir).as_posix()})
    if serious(best):
        log.warning("%s still needs your eye: %s", key, told(serious(best)))
    if existing is None or kept is not existing:
        sent = prompt if kept_how == "reference-guided" else fallback or prompt
        record_asset(out_dir, path, model=image_model_label(), drawn=kept_how,
                     prompt=redraw_prompt(sent, kept_faults) if kept_faults else sent,
                     settings={"size": list(FAL_SIZES[how_to_draw.get("quality") or IMAGE_QUALITY][:2]),
                               "seed": IMAGE_SEED},
                     references={n: digest(d) for n, (_, d) in zip(names, references)}
                     if kept_how == "reference-guided" else {})
    return kept, how, best


def needs_check(out_dir: Path, key: str, path: Path, cache: "ArtifactCache", mark: str) -> bool:
    """Drawn by the pipeline, but the run ended before it was looked at. Pictures that you
    put there yourself are never checked or replaced."""
    return (CHECK_PICTURES and AI is not None and not VISION["off"]
            and cache.data.get(path.name) == mark and not Checks(out_dir).get(key))


def check_facts(out_dir: Path, outputs: Dict[int, str], prompt: str, model: str,
                written_now: bool) -> Optional[str]:
    """Compare the script with its source. A script written in this run is corrected once;
    one that you edited is only judged. Returns the corrected script, if any. Serious doubts
    that remain stop every run until the script is corrected or approved with --approve."""
    checks, step = Checks(out_dir), STEPS_BY_NUMBER[2]
    script = outputs[2]
    entry = checks.get("Script")
    if entry.get("mark") == digest(script.encode("utf-8")):
        return None

    def look(text: str) -> Optional[dict]:
        return ask_checker("FACT_CHECK", {
            "left_out": label_value(outputs.get(1, ""), "Left out") or "lesser events and details",
            "script": PAUSE_LINE_RE.sub("", pause_lines(text))})
    log.info("Checking the script against %s", P.SOURCE)
    found = look(script)
    corrected = None
    too_long = ""
    room = max(0.15, 15 / (P.DURATION_MIN * 60))      # a clear story is worth up to 15 seconds more
    for _ in range(2):                     # the second time only if something serious is left
        faults = serious(found) + unclear(found)
        if not faults or not written_now:
            break
        log.info("Script check: %s -> correcting the script", told(faults))
        reasons = ("mistakes about the source or the language, or sentences that a first-time listener cannot follow. "
                   f"The whole script may have at most {WORD_BUDGET} spoken words, so drop a whole side event to "
                   f"make room for a clear sentence{too_long}. " + "; ".join(
                       f"\"{p['quote'][:120]}\" - {p['problem']} Correct: {p['fix']}" for p in faults))
        resp = chat_with_retry(AI, model, prompt + "\n\n" + fill("TUNE", P.TUNE_PROMPT, {
            **P.TUNE_VARIABLES, "reasons": reasons, "previous": script}), step, step.max_tokens * 2)
        text = clean_deliverable(clean_content(resp.choices[0].message.content or ""))
        cut = getattr(resp.choices[0], "finish_reason", None) == "length"
        if validate(step, text, cut, outputs)[0] or (
                tune_narration(text)[0] > max(room, tune_narration(script)[0])):
            size = count_words(" ".join(s["text"] for s in parse_narration_sections(text)))
            log.info("That correction has %d words and is too long or unusable, so it is not taken", size)
            too_long = f" (your last try had {size}, which is not accepted)" if size > WORD_BUDGET else ""
            continue
        again = look(text)
        if again is None:
            break
        if (len(serious(again)), len(unclear(again))) <= (len(serious(found)), len(unclear(found))):
            script, corrected, found = text, text, again
    if found is None:
        log.warning("The script was not checked against its source: read it carefully")
        return None
    write_claims(out_dir, found.pop("claims", []))
    checks.put("Script", {**found, "checked": True, "mark": digest(script.encode("utf-8")),
                          "file": step_path(out_dir, step).name})
    if serious(found):
        log.warning("Fact check: %s", told(serious(found)))
    else:
        others = len(found["problems"])
        if unclear(found):
            log.warning("The script is used, but read it once more: %s", told(unclear(found)))
        show("ok", "Fact check: no serious mistake found%s",
             f", {others} smaller point(s) in 00_review.md" if others else "")
    return corrected


def scene_blocks(text: str) -> Dict[int, str]:
    """Scene number -> its whole block in a step 3 or step 5 text."""
    heads = list(SCENE_HEADING_RE.finditer(text))
    return {int(m.group(1)): text[m.start():heads[i + 1].start() if i + 1 < len(heads) else len(text)].strip()
            for i, m in enumerate(heads)}


def too_long_scenes(text: str) -> List[int]:
    limit = int(P.STEP_5_VARIABLES.get("max_prompt_chars", 1000))
    return [s["scene"] for s in extract_image_prompts(text) if s["fenced"] and len(
        re.sub(r"^Motion:.*$", "", s["raw"], flags=re.M).strip()) > 1.1 * limit]


def check_scenes(out_dir: Path, outputs: Dict[int, str], values: Dict[str, object], model: str,
                 written_now: bool) -> Optional[str]:
    """Continuity of the image prompts. Only the scenes with mistakes are written again, once,
    and only if they were written in this run. Returns the corrected text, if any."""
    checks, step, text = Checks(out_dir), STEPS_BY_NUMBER[5], outputs[5]
    if checks.get("Image prompts").get("mark") == digest(text.encode("utf-8")):
        return None
    words = {s["scene"]: s["narration"] for s in parse_scenes(outputs[3])}
    people = "\n".join(f"- {r['name']}: {r['prompt'][:500]}" for r in extract_character_references(outputs[4]))

    def look(source: str, only: Sequence[int] = ()) -> Optional[dict]:
        blocks = {n: b for n, b in scene_blocks(source).items() if not only or n in only}
        numbers, problems, done = sorted(blocks), [], False
        for i in range(0, len(numbers), SCENES_PER_PROMPT_CALL):
            found = ask_checker("SCENE_CHECK", {
                "script": PAUSE_LINE_RE.sub("", pause_lines(outputs[2])), "people": people,
                "scenes": "\n\n".join(f"Words heard in scene {n}: {words.get(n, '')}\n{blocks[n]}"
                                      for n in numbers[i:i + SCENES_PER_PROMPT_CALL])})
            if found is not None:
                done, problems = True, problems + found["problems"]
        return {"problems": problems} if done else None

    def scene_of(problem: dict) -> int:
        m = re.search(r"\d+", problem["quote"])
        return int(m.group()) if m else 0
    found = None
    if CHECK_SCENES and AI is not None:
        log.info("Checking the continuity of the scenes")
        found = look(text)
    corrected = None
    blocks, long = scene_blocks(text), too_long_scenes(text)
    wrong = [p for p in serious(found) if scene_of(p) in blocks]
    bad = sorted({scene_of(p) for p in wrong} | set(long))
    if bad and written_now and AI is not None:
        reasons = [f"scene {scene_of(p)}: {p['problem']} Correct: {p['fix']}" for p in wrong] + [
            f"scene {n} is too long and would be cut off; shorten Subject and Setting until all fields except "
            f"Motion have at most {P.STEP_5_VARIABLES.get('max_prompt_chars', 1000)} characters together"
            for n in long]
        log.info("Continuity: %s -> writing only scenes %s again", shorten("; ".join(reasons), 400), bad)
        plan = scene_blocks(outputs[3])
        ask = render(step.template, {**values, "step3": "\n\n".join(plan.get(n, "") for n in bad),
                                     "scene_range": ", ".join(map(str, bad))}, step)
        resp = chat_with_retry(AI, model, ask + "\n\n" + fill("TUNE", P.TUNE_PROMPT, {
            **P.TUNE_VARIABLES, "reasons": "; ".join(reasons),
            "previous": "\n\n".join(blocks[n] for n in bad)}), step, step.max_tokens)
        answer = clean_deliverable(clean_content(resp.choices[0].message.content or ""))
        lib = {r["name"].upper(): r for r in extract_character_references(outputs[4])}
        usable = {s["scene"] for s in extract_image_prompts(answer) if s["fenced"] and all(
            match_reference_names({"subjects": [n]}, lib) for n in s["subjects"] or [])}
        new = {n: b for n, b in scene_blocks(answer).items() if n in bad and n in usable}
        if new:
            text = corrected = "\n\n".join(new.get(n, b) for n, b in blocks.items())
            if found is not None:
                again = look(text, sorted(new))
                found = {"problems": [p for p in found["problems"] if scene_of(p) not in new]
                         + (again["problems"] if again else [])}
    if found is not None:
        checks.put("Image prompts", {**found, "checked": True, "mark": digest(text.strip().encode("utf-8")),
                                     "file": step_path(out_dir, step).name})
        if serious(found):
            log.warning("Continuity: %s. Correct 05_ai_video_prompts.md, or look closely at the pictures",
                        told(serious(found)))
        else:
            show("ok", "Continuity: no serious mistake%s", " left" if corrected else "")
    return corrected


def write_claims(out_dir: Path, claims: List[dict]) -> None:
    """02_sources.md: every claim of the script and where the source tells it, to look up."""
    if not claims:
        return
    lines = ["# What the script claims, and where to look it up", "", f"> Written: {now_iso()}  ",
             f"> Source: {P.SOURCE}  ",
             "> The AI names these places from memory. It has not opened the source, so look up what matters.",
             "", "| Claim | Place in the source | How sure |", "|---|---|---|"]
    lines += ["| " + " | ".join(c[k].replace("|", "/") for k in ("claim", "where", "sure")) + " |" for c in claims]
    write_atomic(out_dir / "02_sources.md", "\n".join(lines) + "\n")


def stop_for_facts(out_dir: Path) -> None:
    text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2])) or ""
    mark, entry = digest(text.encode("utf-8")), Checks(out_dir).get("Script")
    if CHECK_FACTS and entry.get("mark") == mark and serious(entry) and not approved(out_dir, "Script", mark):
        raise StepFailed("the fact check still objects to the script, so nothing more is bought yet. Read "
                         "00_review.md and correct 02_narration_script.md by hand. If the script is right: "
                         'python pipeline.py --approve "Script"')


# =============================================================================
# RELEASE - may this be published? PASS, WARN, FAIL or UNVERIFIED for every part
# =============================================================================
def approvals(out_dir: Path) -> Dict[str, dict]:
    try:
        data = json.loads((work_dir(out_dir) / "approvals.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def approved(out_dir: Path, key: str, mark: str) -> bool:
    """You approved exactly this version. A changed file needs a new approval."""
    return bool(mark) and approvals(out_dir).get(key, {}).get("mark") == mark


def stage_mark(out_dir: Path, name: str) -> str:
    """What "script", "pictures" and "voice" stand for right now; "" = not there yet."""
    if name == "script":
        text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2]))
        return digest(text.encode("utf-8")) if text else ""
    files = sorted((out_dir / "images").glob("scene_*.*") if name == "pictures"
                   else (out_dir / "audio").glob("narration_*.mp3"))
    return fingerprint(*(p.name + digest(p.read_bytes()) for p in files)) if files else ""


def wait_for(out_dir: Path, name: str) -> None:
    if name in WAIT_FOR_APPROVAL and not approved(out_dir, name, stage_mark(out_dir, name)):
        raise StepFailed(f"waiting for you: look at the {name} (WAIT_FOR_APPROVAL). To go on: "
                         f"python pipeline.py --approve {name}   and run again")


def release_items(out_dir: Path, records: Optional[List[dict]] = None) -> List[dict]:
    """Every part of the video as {key, state, why, mark}. FAIL and UNVERIFIED block the final
    video; an approval turns them into WARN."""
    entries, items = Checks(out_dir).all(), []

    def add(key: str, state: str, why: str = "", mark: str = "") -> None:
        if state in ("FAIL", "UNVERIFIED") and approved(out_dir, key, mark):
            state, why = "WARN", f"approved by you: {why}"
        items.append({"key": key, "state": state, "why": why, "mark": mark})

    def judged(key: str, mark: str, entry: dict, on: bool, switch: str) -> None:
        if entry.get("mark") == mark:
            faults = serious(entry) or unclear(entry) or entry["problems"]
            loud = serious(entry) or unclear(entry)
            add(key, "FAIL" if serious(entry) else "WARN" if faults else "PASS",
                told(loud) if loud else "small points only" if faults else "", mark)
        elif on:
            add(key, "UNVERIFIED", "it could not be checked", mark)
        else:
            add(key, "WARN", f"not checked, {switch} is off", mark)
    script = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2])) or ""
    if out_dir.name == "short":
        add("Text", "WARN", "the text of the Short is not compared with the source: read it")
    else:
        judged("Script", digest(script.encode("utf-8")), entries.get("Script", {}), CHECK_FACTS, "CHECK_FACTS")
    cache, old = ArtifactCache(out_dir, "images"), outdated_images(out_dir)
    planned = parse_effects(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[6])) or "") if SOUND_EFFECTS else []
    for sc in parse_scenes(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[3])) or ""):
        key = f"Scene {sc['scene']}"
        path = find_image(out_dir / "images", f"scene_{sc['scene']:03d}")
        if path is None:
            add(key, "FAIL", "it has no picture")
            continue
        mark, entry = digest(path.read_bytes()), entries.get(key, {})
        if sc["scene"] in old:
            add(key, "FAIL", "its picture was drawn from older prompts, sheets or settings", mark)
        elif path.name not in cache.data or entry and entry.get("mark") != mark:
            add(key, "WARN", "your own picture, not checked", mark)
        else:
            judged(key, mark, entry, CHECK_PICTURES, "CHECK_PICTURES")
    try:
        jobs = plan_clips(out_dir, records if records is not None
                          else load_manifest(out_dir).get("video_pairs") or [])
    except (RuntimeError, OSError, KeyError):
        jobs = []
    for j in jobs:
        key, entry = f"Clip {j['scene']}", entries.get(f"Clip {j['scene']}", {})
        if j["ready"]:
            judged(key, digest(j["path"].read_bytes()), entry, CHECK_CLIPS, "CHECK_CLIPS")
        else:
            add(key, "WARN", "no clip: the still picture is shown with a slow movement")
    for e in planned:
        if not effect_path(e).exists():
            add(f"Effect of scene {e['scene']}", "WARN", f"planned but missing: {e['sound'][:80]}")
    for key, entry in entries.items():
        path = out_dir / entry.get("file", "")
        if key.startswith("Voice ") and path.is_file() and digest(path.read_bytes()) == entry.get("mark"):
            if entry["problems"]:
                add(key, "WARN", told(entry["problems"]), entry["mark"])
    video = out_dir / "video" / OUTPUT_NAME
    if records is None and video.exists():
        mark = digest(video.read_bytes())
        if entries.get("Video file", {}).get("mark") == mark:
            found = entries["Video file"]["problems"]
            add("Video file", "WARN" if found else "PASS", told(found), mark)
        else:
            add("Video file", "UNVERIFIED", "made before the final check existed, or changed since", mark)
        judged("Finished video", mark, entries.get("Finished video", {}), CHECK_PICTURES, "CHECK_PICTURES")
    return items


def all_items(out_dir: Path) -> List[dict]:
    """The full video and, if there is one, the Short."""
    items = [{**i, "folder": out_dir, "name": i["key"]} for i in release_items(out_dir)]
    folder = short_dir(out_dir)
    if (folder / "work").is_dir():
        with portrait():
            items += [{**i, "folder": folder, "name": f"Short, {i['key'][0].lower()}{i['key'][1:]}"}
                      for i in release_items(folder)]
    return items


def blockers(items: List[dict]) -> List[dict]:
    return [i for i in items if i["state"] in ("FAIL", "UNVERIFIED")]


def may_release(out_dir: Path, records: List[dict]) -> bool:
    """The gate in front of the renderer."""
    stopping = blockers(release_items(out_dir, records)) if RELEASE_MODE != "draft" else []
    if not stopping:
        return True
    prefix = "Short, " if out_dir.name == "short" else ""
    log.error("No final video yet, %d part(s) are not good enough:", len(stopping))
    for i in stopping[:12]:
        fact(i["key"][:22], shorten(f"{i['state']}: {i['why']}", 220))
    names = [f'"{prefix}{i["key"].lower() if prefix else i["key"]}"' for i in stopping if i["mark"]]
    log.info("Redo them (REDO_SCENES, REDO_CLIPS), or use them as they are: python pipeline.py --approve %s",
             " ".join(names) if names else '"..."')
    log.info('Or set RELEASE_MODE = "draft" for a trial video')
    return False


def approve(out_dir: Path, names: Sequence[str]) -> int:
    """--approve: remember that you want exactly these versions."""
    items = all_items(out_dir)
    known = {i["name"]: (i["folder"], i["key"], i["mark"], bool(blockers([i]))) for i in items if i["mark"]}
    stages = {n: stage_mark(out_dir, n) for n in ("script", "pictures", "voice")}
    chosen: List[Tuple[Path, str, str]] = []
    for name in names:
        if name.casefold() == "all":
            chosen += [(f, k, m) for f, k, m, stops in known.values() if stops]
            continue
        hits = [(f, k, m) for full, (f, k, m, _) in known.items() if full.casefold() == name.casefold().strip()]
        if stages.get(name.casefold()):
            hits.append((out_dir, name.casefold(), stages[name.casefold()]))
        if not hits:
            log.error('There is nothing called "%s". Possible: %s', name, ", ".join([*known, *stages, "all"]))
            return 2
        chosen += hits
    for folder, key, mark in chosen:
        data = approvals(folder)
        data[key] = {"mark": mark, "when": now_iso()}
        write_atomic(work_dir(folder) / "approvals.json", json.dumps(data, indent=1, ensure_ascii=False))
        show("ok", "approved: %s%s", "Short, " if folder != out_dir else "", key)
    if not chosen:
        log.info("Nothing needs an approval")
    write_review(out_dir)
    log.info("Run the pipeline again to go on. A changed file needs a new approval.")
    return 0


# =============================================================================
# RECORDS - how every picture, clip, recording and video was made
# =============================================================================
ASSETS_LOCK = threading.Lock()


def record_asset(out_dir: Path, path: Path, **about: Any) -> None:
    """Add to work/assets.json: model, prompt, settings, references and time of one file."""
    file = work_dir(out_dir) / "assets.json"
    with ASSETS_LOCK:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        data[path.relative_to(out_dir).as_posix()] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                                      "made": now_iso(), **about}
        write_atomic(file, json.dumps(data, indent=1, ensure_ascii=False))


def refresh_assets(out_dir: Path) -> None:
    """Note in the records what the checks say now, and which files were changed by hand."""
    file = work_dir(out_dir) / "assets.json"
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    checked = {e.get("mark"): e for e in Checks(out_dir).all().values()}
    accepted = {a["mark"] for a in approvals(out_dir).values()}
    for name, entry in data.items():
        path = out_dir / name
        if not path.is_file():
            entry["present"] = False
            continue
        now = hashlib.sha256(path.read_bytes()).hexdigest()
        found = checked.get(now[:16])
        entry.update(present=True, changed_by_hand=now != entry["sha256"], approved_by_you=now[:16] in accepted,
                     check="not checked" if found is None else "serious faults" if serious(found) else "passed")
    write_atomic(file, json.dumps(data, indent=1, ensure_ascii=False))


@contextlib.contextmanager
def only_run(out_dir: Path):
    """One run per story folder. The system frees the lock, also after a crash."""
    path = work_dir(out_dir) / "run.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def review_items(out_dir: Path) -> List[Tuple[str, dict]]:
    """Checked things that are still the same file as when they were checked."""
    items = []
    for key, entry in Checks(out_dir).all().items():
        path = out_dir / entry.get("file", "")
        if key in ("Script", "Image prompts"):
            same = digest((read_step_file(path) or "").encode("utf-8")) == entry.get("mark")
        else:
            same = entry.get("rejected") or (path.is_file() and digest(path.read_bytes()) == entry.get("mark"))
        if same:
            items.append((key, entry))
    if (short_dir(out_dir) / "work").is_dir():
        items += [(f"Short, {k[0].lower()}{k[1:]}", {**e, "file": f"short/{e.get('file', '')}"})
                  for k, e in review_items(short_dir(out_dir))]
    return items


def write_review(out_dir: Path) -> None:
    items = review_items(out_dir)
    release = all_items(out_dir)
    if not items and not blockers(release):
        return
    order = lambda item: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", item[0])]
    lines = ["# What to look at before you publish", "", f"> Written: {now_iso()}  ",
             f"> Checked by AI: {len(items)} item(s). It can miss things and it can be wrong: your own "
             "look at the script, the pictures and the clips stays the last word.", "", "## Release", ""]
    count = Counter(i["state"] for i in release)
    lines += [f"**{'NOT READY' if blockers(release) else 'No known reason against publishing'}** "
              f"(passed {count['PASS']}, with remarks {count['WARN']}, faulty {count['FAIL']}, "
              f"unchecked {count['UNVERIFIED']})", ""]
    lines += [f"- {i['state']} **{i['name']}**: {i['why']}" for i in release if i["state"] != "PASS"] + [""]
    for title, wanted in (("Serious", "serious"), ("Hard to follow", "unclear"), ("Please look up", "unsure"), ("Small points", "minor")):
        rows = [(k, e, p) for k, e in sorted(items, key=order) for p in e["problems"]
                if p["severity"] == wanted]
        lines += [f"## {title}", ""] + ([
            f"- **{k}** (`{e['file']}`): {p['problem']}" + (f" Text: \"{p['quote']}\"" if p["quote"] else "")
            + (f" Suggestion: {p['fix']}" if p["fix"] else "")
            + (" The clip is not used, the picture is shown instead." if e.get("rejected") else "")
            for k, e, p in rows] or ["Nothing."]) + [""]
    lines += ["## How to redo something", "", "- A picture: its number in `REDO_SCENES`, or the name in "
              "`REDO_CHARACTERS`.", "- A clip, or a scene that was not animated because of its picture: its "
              "number in `REDO_CLIPS`.", "- A picture of the Short: its number in `REDO_SHORT_SCENES`.", "- The script: edit `02_narration_script.md` and run again.",
              '- To use something as it is: `python pipeline.py --approve "Scene 6"`, with the name from this list.']
    write_atomic(out_dir / "00_review.md", "\n".join(lines) + "\n")

def write_atomic(path: Path, data) -> None:
    """Write text or bytes so that a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    if isinstance(data, str):
        tmp.write_text(data, encoding="utf-8")
    else:
        tmp.write_bytes(data)
    os.replace(tmp, path)


def fingerprint(*parts: object) -> str:
    joined = "\x1f".join(str(p) for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


class ArtifactCache:
    """Remembers which inputs produced each image/audio/video file."""

    def __init__(self, out_dir: Path, kind: str):
        self.path = work_dir(out_dir) / f"{kind}.fingerprints.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data: Dict[str, str] = data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            self.data = {}

    def fresh(self, path: Path, mark: str, min_bytes: int) -> bool:
        """Valid for these inputs? Files the pipeline did not record (dropped in
        by hand) are trusted."""
        return (path.exists() and path.stat().st_size >= min_bytes
                and self.data.get(path.name, mark) == mark)

    def store(self, path: Path, mark: str) -> None:
        self.data[path.name] = mark
        write_atomic(self.path, json.dumps(self.data, indent=1, sort_keys=True))


def work_dir(out_dir: Path) -> Path:
    return out_dir / "work"


def short_dir(out_dir: Path) -> Path:
    """The Short is a small story folder of its own, inside the story's folder."""
    return out_dir / "short"


def sheets_dir(out_dir: Path) -> Path:
    if out_dir.name == "short" and out_dir.parent.parent == OUTPUT_DIR:
        out_dir = out_dir.parent             # the Short shows the same people as the video
    return out_dir / "images" / "characters"


def title_folder(title: str) -> str:
    """The story title as a folder name that Windows accepts, in any script."""
    name = re.sub(r"\s*[:|/\\]+\s*", " - ", title)
    name = re.sub(r'[<>"?*\x00-\x1f]', "", name)
    name = re.sub(r"\s+", " ", name).strip(" .-")[:80].strip(" .-")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name):
        name += "_"
    if not name:
        raise SystemExit("FATAL: TITLE in prompts.py is empty - it names the output folder")
    return name


def keep_backup(out_dir: Path, path: Path) -> None:
    """Copy a file that is about to be replaced to work/backup/."""
    if not path.exists():
        return
    target = (work_dir(out_dir) / "backup"
              / f"{path.stem}.{datetime.now():%Y%m%d-%H%M%S}{path.suffix}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)
    log.debug("Previous version kept -> work/backup/%s", target.name)


def load_manifest(out_dir: Path) -> dict:
    path = work_dir(out_dir) / "run_manifest.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, OSError):
            pass
        log.warning("run_manifest.json unreadable - starting a fresh one")
    return {"pipeline": "pipeline.py"}


def save_manifest(out_dir: Path, manifest: dict) -> None:
    write_atomic(work_dir(out_dir) / "run_manifest.json",
                 json.dumps(manifest, indent=2, ensure_ascii=False))


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


STEP_TEXT_RE = re.compile(r"<<text of step (\d+)>>")
PAUSE_LINE_RE = re.compile(r"^[ \t]*\*{0,2}Pause:?\*{0,2}:?[ \t]*(?:\n|\Z)", re.M | re.I)


# the mark in the shapes a model may write it, also in the middle of a line
PAUSE_MARK_RE = re.compile(
    r"(?:\*\*\s*[\[(]?\s*(?:(?:dramatic|long|short)\s+)?(?:pause|विराम|मौन)\s*[\])]?\s*:?\s*\*\*\s*:?"
    r"|[\[(]\s*(?:(?:dramatic|long|short)\s+)?pause\s*[\])])"
    r"(?:[ \t]*\(?\d+(?:\.\d+)?\s*(?:s|sec|seconds?)\b\)?\.?)?", re.I)


def mark_labels(text: str) -> str:
    """The FORMAT of step 2, whatever language the model wrote its labels in: a label that
    stands alone where nobody speaks is a pause, and a speaker's name that lost its bold
    marks gets them back, so that it is never read aloud."""
    lines = text.split("\n")
    names = Counter(m.group(1).strip() for line in lines if (m := BARE_LABEL_RE.match(line)))
    speakers = {m.group(1).strip() for line in lines
                if (m := SPEAKER_RE.match(line.strip())) and line.strip()[m.end():].strip()}
    for i, line in enumerate(lines):
        bare = BARE_LABEL_RE.match(line)
        if bare and (names[bare.group(1).strip()] > 1 or bare.group(1).strip() in speakers):
            lines[i] = f"**{bare.group(1).strip()}:** {line[bare.end():]}"
            speakers.add(bare.group(1).strip())
    for i, line in enumerate(lines):
        alone = SPEAKER_RE.match(line.strip())
        if alone and not line.strip()[alone.end():].strip() and alone.group(1).strip() not in speakers:
            after = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
            if not after or after.startswith(("#", "**")):
                lines[i] = "**Pause:**"
    return "\n".join(lines)


def pause_lines(text: str) -> str:
    """Every pause mark alone on its line as "**Pause:**", so that it is never spoken."""
    if not PAUSE_MARK_RE.search(text):
        return text
    out: List[str] = []
    for line in text.split("\n"):
        parts = PAUSE_MARK_RE.split(line)
        if len(parts) == 1:
            out.append(line)
            continue
        if parts[0].strip():
            out.append(parts[0].rstrip())
        for part in parts[1:]:
            out.append("**Pause:**")
            # after a mark at the start of a line comes a remark, not narration
            if part.strip() and parts[0].strip():
                out.append(part.strip())
    return "\n".join(out)


def step_variables(number: int) -> Dict[str, object]:
    return getattr(P, f"STEP_{number}_VARIABLES")


def needed_steps(step: Step) -> List[int]:
    """Earlier texts this step uses: those in its variables, and those its result
    is checked against."""
    used = {int(n) for v in step_variables(step.number).values()
            for n in STEP_TEXT_RE.findall(str(v))}
    late = sorted(n for n in used if n >= step.number)
    if late:
        raise SystemExit(f"FATAL: prompts.py: step {step.number} uses the text of step "
                         f"{late}, which is written later")
    return sorted(used | set(step.requires))


def build_values(step: Step, outputs: Dict[int, str],
                 dummy_missing: bool = False) -> Dict[str, object]:
    """The step's variables from prompts.py, with earlier texts filled in."""
    missing = DUMMY_PREV if dummy_missing else ""

    def filled(value: object) -> object:
        if value == P.AUTOMATIC:
            return "every scene in the breakdown"
        if isinstance(value, str):
            value = STEP_TEXT_RE.sub(lambda m: text_of(int(m.group(1))), value)
        return value

    def text_of(number: int) -> str:
        text = outputs.get(number) or missing
        # pause marks are for the voice track only, not for the later texts
        return PAUSE_LINE_RE.sub("", pause_lines(text)) if number == 2 else text
    values = {k: filled(v) for k, v in step_variables(step.number).items()}
    if step.number == 3:
        values.update(part="complete", before="nothing, this is the beginning")
    return values


def fill(name: str, template: str, values: Dict[str, object]) -> str:
    """Put the variables into a prompt; explain mistakes made while editing it."""
    try:
        return template.format_map(values)
    except KeyError as exc:
        raise SystemExit(f"FATAL: prompts.py: {name}_PROMPT uses {{{exc.args[0]}}}, but "
                         f"{name}_VARIABLES has no {exc.args[0]!r}") from None
    except (IndexError, ValueError, AttributeError, TypeError) as exc:
        raise SystemExit(f"FATAL: prompts.py: {name}_PROMPT has a wrong curly bracket "
                         f"({exc}); write a literal one twice: {{{{ or }}}}") from None


LETTERS_OF = {**dict.fromkeys(("hi", "mr", "ne", "sa", "kok", "doi"), (0x0900, 0x097F)),
              **dict.fromkeys(("bn", "as"), (0x0980, 0x09FF)), "pa": (0x0A00, 0x0A7F),
              "gu": (0x0A80, 0x0AFF), "or": (0x0B00, 0x0B7F), "ta": (0x0B80, 0x0BFF),
              "te": (0x0C00, 0x0C7F), "kn": (0x0C80, 0x0CFF), "ml": (0x0D00, 0x0D7F),
              **dict.fromkeys(("ur", "sd", "ks"), (0x0600, 0x077F)), "en": (0x0041, 0x024F)}
LANGUAGE_NAMES = {"hindi": "hi", "marathi": "mr", "nepali": "ne", "sanskrit": "sa", "konkani": "kok",
                  "dogri": "doi", "bengali": "bn", "bangla": "bn", "assamese": "as", "punjabi": "pa",
                  "gujarati": "gu", "odia": "or", "oriya": "or", "tamil": "ta", "telugu": "te",
                  "kannada": "kn", "malayalam": "ml", "urdu": "ur", "sindhi": "sd", "kashmiri": "ks",
                  "english": "en"}


def named_languages(text: str) -> set:
    return {code for name, code in LANGUAGE_NAMES.items() if re.search(rf"\b{name}\b", text, re.I)}


def wrong_script(text: str) -> str:
    """Why the narration is not in the letters of LANGUAGE, or ""."""
    other = re.search(r"\b(?:roman|latin|hinglish|transliterat\w*|english letters)\b", P.LANGUAGE, re.I)
    if P.LANGUAGE_CODE not in LETTERS_OF or other or len(named_languages(P.LANGUAGE)) > 1:
        return ""
    low, high = LETTERS_OF[P.LANGUAGE_CODE]
    letters = [c for c in text if c.isalpha()]
    share = sum(low <= ord(c) <= high for c in letters) / max(1, len(letters))
    return "" if share >= 0.6 else (f"only {share:.0%} of the narration is written in the letters of "
                                    f"{P.LANGUAGE}; write all spoken words in that language and script")


def check_prompts() -> List[str]:
    """Find mistakes in prompts.py before anything is paid for; returns mere warnings."""
    warnings: List[str] = []
    if not str(P.TOPIC).strip():
        raise SystemExit("FATAL: TOPIC in prompts.py is empty")
    if isinstance(P.DURATION_MIN, str) or not 0.5 <= P.DURATION_MIN <= 60:
        raise SystemExit("FATAL: DURATION_MIN in prompts.py must be a number from 0.5 to 60")
    for name in ("SOURCE", "MAIN_CHARACTERS", "MORAL", "LANGUAGE"):
        if not str(getattr(P, name)).strip():
            raise SystemExit(f'FATAL: {name} in prompts.py is empty (not sure? write "as told in the source")')
    named = named_languages(P.LANGUAGE)
    if P.LANGUAGE_CODE and named and P.LANGUAGE_CODE not in named:
        raise SystemExit(f"FATAL: LANGUAGE is {P.LANGUAGE!r} but LANGUAGE_CODE is {P.LANGUAGE_CODE!r}; "
                         f"write LANGUAGE_CODE = {sorted(named)[0]!r}. It sets the voice, the script "
                         "length and the subtitles")
    if named and named_languages(P.DIALOGUE_LANGUAGE) - named:
        warnings.append(f"The narration is in {P.LANGUAGE!r} but the dialogues in "
                        f"{P.DIALOGUE_LANGUAGE!r}. If that is a mistake, change DIALOGUE_LANGUAGE")
    if IMAGE_QUALITY not in FAL_SIZES:
        raise SystemExit(f"FATAL: IMAGE_QUALITY must be one of {sorted(FAL_SIZES)}")
    if CLIP_QUALITY not in CLIP_PRICES:
        raise SystemExit(f"FATAL: CLIP_QUALITY must be one of {sorted(CLIP_PRICES)}")
    if ANIMATE_SCENES != "all" and not isinstance(ANIMATE_SCENES, (list, tuple)):
        raise SystemExit('FATAL: ANIMATE_SCENES must be "all" or a list such as [1, 5, 9]')
    if SHORT_CLIPS != "all" and not isinstance(SHORT_CLIPS, (list, tuple)):
        raise SystemExit('FATAL: SHORT_CLIPS must be "all" or a list such as [1]')
    if not isinstance(P.SHORT_SECONDS, (int, float)) or not 20 <= P.SHORT_SECONDS <= 60:
        raise SystemExit("FATAL: SHORT_SECONDS in prompts.py must be a number from 20 to 60")
    fill("DEFAULT_MOTION", P.DEFAULT_MOTION, {"action": ""})
    for step in PIPELINE:
        needed_steps(step)
        render(step.template, build_values(step, {}, dummy_missing=True), step)
    if SUBTITLE_LANGUAGE and not TTS_LANGUAGE_CODE:
        warnings.append(f"The voice model does not list the language {SUBTITLE_LANGUAGE!r}; it "
                        "will guess from the text. Listen to the result.")
    for name in ("REPAIR", "TUNE", "CHARACTER_SHEET", "OBJECT_SHEET", "PLACE_SHEET", "SCENE_IMAGE",
                 "SCENE_WITHOUT_SHEETS", "ANIMATION", "FACT_CHECK", "SCENE_CHECK", "SAME_PERSON_SHEET", "PICTURE_CHECK", "CLIP_CHECK", "REDRAW",
                 "THUMBNAIL_PICTURE"):
        template = getattr(P, f"{name}_PROMPT")
        fill(name, template, getattr(P, f"{name}_VARIABLES"))
        for key, value in getattr(P, f"{name}_VARIABLES").items():
            if value == P.AUTOMATIC and "{%s}" % key not in template:
                raise SystemExit(f"FATAL: prompts.py: {name}_PROMPT must contain {{{key}}}")
    return warnings


def render(template: str, values: Dict[str, object], step: Step) -> str:
    return fill(f"STEP_{step.number}", template, values)


def clean_content(text: str) -> str:
    """Strip an accidental outer ``` fence the model may have wrapped around its answer."""
    t = text.strip()
    m = re.match(r"^```[a-zA-Z0-9_-]*\s*\n(.*)\n?```\s*$", t, re.S)
    if m:
        t = m.group(1).strip()
    return t


# Meta-commentary sections models love to add (header line removed together
# with everything up to the next heading/divider).
COMMENTARY_BLOCK_RE = re.compile(
    r"^[ \t]*(?:\*\*)?(?:production\s+notes?|notes?\s+to\s+(?:the\s+)?"
    r"(?:editor|producer|director)|meta(?:\s+commentary)?|"
    r"commentary\s+on\s+the\s+deliverable)(?:\*\*)?[ \t]*:?[ \t]*$",
    re.I | re.M)


def clean_deliverable(text: str) -> str:
    """Strip model meta-commentary so saved .md files contain only the deliverable.

    Removes: (1) commentary blocks such as '**Production notes**' up to the next
    heading/divider, (2) any preamble before the first heading, (3) trailing
    meta sign-offs ('Happy creating!'), (4) blank-line clutter left behind.
    """
    t = text.strip()
    while True:  # repeat: blocks can follow each other
        m = COMMENTARY_BLOCK_RE.search(t)
        if not m:
            break
        rest = t[m.end():]
        stop = None
        for boundary in re.finditer(r"^(#{1,6}\s.*|---)\s*$", rest, re.M):
            stop = m.end() + boundary.start()
            break
        t = (t[:m.start()] + (t[stop:] if stop is not None else "")).strip()
    first_heading = re.search(r"^#{1,6}\s", t, re.M)
    if first_heading and t[: first_heading.start()].strip():
        t = t[first_heading.start():].strip()
    lines = t.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and re.match(
            r"^(?:happy\s+(?:creating|storytelling|watching|editing)!?|enjoy!?)\s*$",
            lines[-1].strip(), re.I):
        lines.pop()
    t = "\n".join(lines).strip()
    t = re.sub(r"\n{3,}", "\n\n", t)          # collapse blank-line clutter
    t = re.sub(r"---[ \t]*\n[ \t]*\n---", "---", t)  # divider left by a removed block
    return t


def validate(step: Step, content: str, truncated: bool,
             outputs: Dict[int, str]) -> Tuple[List[str], List[str]]:
    """Returns (fatal, advisory) problems."""
    fatal: List[str] = []
    if truncated:
        fatal.append("output was truncated (finish_reason=length)")
    if len(content) < step.min_chars:
        fatal.append(f"too short: {len(content)} chars < {step.min_chars} required")
    if step.structure:
        fatal.extend(step.structure(content, outputs))
    # the advisory checks look for English words: skip them for other scripts
    letters = [c for c in content if c.isalpha()]
    english = sum(c.isascii() for c in letters) >= 0.9 * len(letters)
    advisory = [why for pattern, why in step.checks
                if english and not re.search(pattern, content, re.I)]
    return fatal, advisory


def _retry_after_seconds(exc: Exception) -> Optional[float]:
    try:
        headers = getattr(getattr(exc, "response", None), "headers", None)
        if headers:
            raw = headers.get("retry-after")
            if raw:
                return min(float(raw), 120.0)
    except Exception:
        pass
    return None


# Request parameters each model turned out to reject (learned at run time).
_PARAM_FIXES: Dict[str, Dict[str, Optional[str]]] = {}


def chat_once(client: OpenAI, model: str, user_prompt: Any, step: Step, max_tokens: int,
              system: str = ""):
    """One request with graceful parameter negotiation.

    Models accept different parameters. When a 400 names one of ours, it is
    renamed (max_tokens -> max_completion_tokens) or dropped, and remembered.
    """
    fixes = _PARAM_FIXES.setdefault(model, {})
    while True:
        wanted: Dict[str, object] = {"temperature": step.temperature,
                                     "max_tokens": max_tokens}
        if REASONING_EFFORT:
            wanted["reasoning_effort"] = REASONING_EFFORT
        params = {fixes.get(k, k): v for k, v in wanted.items()
                  if fixes.get(k, k) is not None}
        try:
            return client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system or P.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                **params,
            )
        except BadRequestError as exc:
            msg = str(exc).lower()
            if fixes.get("max_tokens", "max_tokens") == "max_tokens" \
                    and "max_completion_tokens" in msg:
                fixes["max_tokens"] = "max_completion_tokens"
            elif "context" in msg and ("length" in msg or "window" in msg):
                raise  # the prompt is too long: dropping parameters cannot help
            else:
                named = [k for k in wanted if fixes.get(k, k) in params
                         and str(fixes.get(k, k)) in msg]
                if not named:
                    raise
                for k in named:
                    fixes[k] = None
            log.debug("Step %d: %s rejected parameters -> %s", step.number, model, fixes)


def is_waiting_page(exc: Exception) -> bool:
    """The service's web protection sometimes answers with a page ("Just a moment..."). It says
    nothing about the request, so asking again helps."""
    return bool(re.search(r"just a moment|<!doctype html", str(exc), re.I))


def chat_with_retry(client: OpenAI, model: str, user_prompt: Any, step: Step,
                    max_tokens: int, system: str = ""):
    """Exponential backoff with jitter; honours Retry-After on 429."""
    kind = "checks" if step is CHECK_STEP else "texts"
    words = user_prompt if isinstance(user_prompt, str) else user_prompt[0]["text"]
    pictures = 0 if isinstance(user_prompt, str) else len(user_prompt) - 1
    expected = ((len(words) / 3 + 1500 * pictures) * TEXT_PRICES[0]
                + min(max_tokens, EXPECTED_ANSWER[kind]) * TEXT_PRICES[1]) / 1e6
    with SPEND.reserve(expected):
        return _chat_with_retry(client, model, user_prompt, step, max_tokens, system, kind)


def _chat_with_retry(client: OpenAI, model: str, user_prompt: Any, step: Step,
                     max_tokens: int, system: str, kind: str):
    delay = RETRY_BASE_DELAY
    last_exc: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        started = time.monotonic()
        retry_after = None
        try:
            resp = chat_once(client, model, user_prompt, step, max_tokens, system)
            if not getattr(resp, "choices", None) or not resp.choices[0].message:
                raise ConnectionError("the API returned no choices")
            usage = getattr(resp, "usage", None)
            cost = getattr(usage, "cost", None)
            SPEND.add(kind, text_cost(usage))
            log.debug("Step %d: OK in %.1fs (model=%s, tokens=%s, cost=%s, chars=%d)",
                     step.number, time.monotonic() - started, resp.model,
                     getattr(usage, "total_tokens", None),
                     f"${cost:.4f}" if isinstance(cost, (int, float)) else "n/a",
                     len(resp.choices[0].message.content or ""))
            return resp
        except (RateLimitError, APITimeoutError, APIConnectionError,
                ConnectionError) as exc:
            last_exc = exc
            retry_after = _retry_after_seconds(exc)
        except APIStatusError as exc:
            if exc.status_code not in (408, 409) and exc.status_code < 500 and not is_waiting_page(exc):
                raise
            last_exc = exc
        if attempt == MAX_RETRIES:
            break
        wait = retry_after or min(delay * (1 + random.random() * 0.25), 60.0)
        log.warning("Step %d: attempt %d/%d failed (%s) -> retrying in %.1fs",
                    step.number, attempt, MAX_RETRIES, str(last_exc)[:140], wait)
        time.sleep(wait)
        delay *= 2
    raise RuntimeError(f"Step {step.number}: failed after {MAX_RETRIES} attempts: {last_exc}")


def _usage_meta(responses: List) -> Dict[str, object]:
    """Aggregate token/cost metadata across the calls made for one step."""
    meta: Dict[str, object] = {"api_calls": len(responses),
                               "prompt_tokens": 0, "completion_tokens": 0,
                               "total_tokens": 0, "cost_usd": None}
    cost_total = 0.0
    cost_seen = False
    for resp in responses:
        usage = getattr(resp, "usage", None)
        if not usage:
            continue
        total = getattr(usage, "total_tokens", 0) or 0
        completion = getattr(usage, "completion_tokens", 0) or 0
        prompt = getattr(usage, "prompt_tokens", 0) or 0
        # Some gateway responses mis-report prompt_tokens; total - completion
        # is authoritative when both are present.
        if total and completion:
            prompt = max(total - completion, 0)
        meta["prompt_tokens"] += prompt
        meta["completion_tokens"] += completion
        meta["total_tokens"] += total
        cost = getattr(usage, "cost", None)
        if isinstance(cost, (int, float)):
            cost_total += cost
            cost_seen = True
    if cost_seen:
        meta["cost_usd"] = round(cost_total, 6)
    return meta


def generate_step(client: OpenAI, step: Step, model: str, values: Dict[str, object],
                  strict: bool, outputs: Dict[int, str]):
    """Call the API with validation, truncation-driven cap escalation and repair.

    Returns (content, meta) where meta carries aggregated token/cost stats.
    """
    prompt = render(step.template, values, step)
    log.debug("Step %d: calling %s (%d prompt chars, initial cap=%d tokens)...",
             step.number, model, len(prompt), step.max_tokens)

    cap = step.max_tokens
    user_prompt = prompt
    responses: List = []
    escalations = 0
    repairs = 0
    fatal: List[str] = []
    advisory: List[str] = []
    tuned = 0
    best: Optional[Tuple[float, str, List[str]]] = None   # usable: how far off, text, issues
    content = ""

    for call_no in range(1, MAX_STEP_CALLS + 1):
        resp = chat_with_retry(client, model, user_prompt, step, cap)
        responses.append(resp)
        content = clean_deliverable(clean_content(resp.choices[0].message.content or ""))
        truncated = (getattr(resp.choices[0], "finish_reason", None) == "length")
        fatal, advisory = validate(step, content, truncated, outputs)
        off, tuning = step.tune(content, outputs) if step.tune and not fatal else (0.0, [])
        reasons = fatal + advisory
        if not reasons and not tuning:
            best = None
            break
        if not fatal and (best is None or off <= best[0]):
            best = (off, content, advisory + tuning)

        if truncated and cap < TOKEN_CAP_CEILING and call_no < MAX_STEP_CALLS:
            escalations += 1
            new_cap = min(cap * 2, TOKEN_CAP_CEILING)
            log.info("The answer was cut off at %d tokens -> asking again with room for %d", cap, new_cap)
            cap = new_cap
            user_prompt = prompt + "\n\n" + P.TOO_LONG_PROMPT
            continue

        if tuning and tuned < step.tunes and call_no < MAX_STEP_CALLS:
            tuned += 1
            log.info("Not good enough yet: %s -> correction %d", "; ".join(tuning), tuned)
            user_prompt = prompt + "\n\n" + fill("TUNE", P.TUNE_PROMPT, {
                **P.TUNE_VARIABLES, "reasons": "; ".join(tuning), "previous": content})
            continue

        if not fatal and not strict:
            break                        # usable: not worth paying for again
        if repairs < MAX_VALIDATION_REPAIRS and call_no < MAX_STEP_CALLS:
            repairs += 1
            log.warning("The answer cannot be used (%s) -> asking again (%d)", "; ".join(reasons), repairs)
            user_prompt = prompt + "\n\n" + fill("REPAIR", P.REPAIR_PROMPT, {
                **P.REPAIR_VARIABLES, "reasons": "; ".join(reasons)})
            continue

        break  # out of budget; handled below

    if best:                          # keep the best usable version, not simply the last
        (_, content, advisory), fatal = best, []
    if not content.strip():
        raise StepFailed(
            f"Step {step.number}: model returned empty content after {len(responses)} "
            f"call(s) (cap reached {cap}). Re-run this step; if it repeats, try "
            f"another MODEL at the top of pipeline.py.")
    if fatal or (strict and advisory):
        raise StepFailed(f"Step {step.number}: output is unusable after repair: "
                         + "; ".join(fatal or advisory), content)
    if advisory:
        log.warning("Used although this remains: %s", "; ".join(advisory))

    meta = _usage_meta(responses)
    meta["final_cap"] = cap
    meta["escalations"] = escalations
    meta["repairs"] = repairs
    return content, meta


class StepFailed(RuntimeError):
    """A text step produced nothing later stages could use."""

    def __init__(self, message: str, content: str = ""):
        super().__init__(message)
        self.content = content


def breakdown_parts(narration_md: str) -> List[str]:
    """The narration in parts whose scene lists fit one reply, cut between lines."""
    limit = SCENES_PER_BREAKDOWN_CALL * (P.FEWEST_SCENE_WORDS + P.MOST_SCENE_WORDS) / 2
    sections = parse_narration_sections(narration_md)
    if sum(count_words(s["text"]) for s in sections) <= 1.3 * limit:
        return [narration_md]
    parts: List[str] = []
    lines: List[str] = []
    words = 0
    for sec in sections:
        heading, _, body = sec["source"].partition("\n")
        lines.append(heading)
        for line in body.split("\n"):
            size = count_words(spoken_words(line))
            if words and size and words + size > limit:
                if lines[-1] == heading:          # a heading goes with its words
                    lines.pop()
                parts.append("\n".join(lines))
                lines, words = [heading], 0
            lines.append(line)
            words += size
    return parts + ["\n".join(lines)]


def renumber_scenes(text: str, first: int) -> str:
    numbers = iter(range(first, 10 ** 6))
    return SCENE_HEADING_RE.sub(lambda m: (
        m.group(0)[:m.start(1) - m.start()] + str(next(numbers)) + m.group(0)[m.end(1) - m.start():]), text)


def add_up(total: Dict[str, object], meta: Dict[str, object]) -> None:
    for key, value in meta.items():
        if isinstance(value, (int, float)):
            total[key] = (max(total.get(key, 0), value) if key == "final_cap"
                          else total.get(key, 0) + value)


def generate_breakdown(client: OpenAI, step: Step, model: str, values: Dict[str, object],
                       strict: bool, outputs: Dict[int, str], out_dir: Path,
                       overwrite: bool = False):
    """Step 3. One reply cannot hold the scenes of a long story, so it is divided part by
    part; every part sees the last scene and the names of the parts before it."""
    parts = breakdown_parts(str(values["step2"]))
    if len(parts) == 1:
        content, meta = generate_step(client, step, model, values, strict, outputs)
        return renumber_scenes(content, 1), meta
    total: Dict[str, object] = {}
    texts: List[str] = []
    count, before, names = 0, values["before"], []
    for i, part in enumerate(parts, 1):
        words = sum(count_words(s["text"]) for s in parse_narration_sections(part))
        fewest = max(1, round(words / P.MOST_SCENE_WORDS))
        part_values = {**values, "step2": part, "part": f"part {i} of {len(parts)}", "before": before,
                       "fewest_scenes": fewest,
                       "most_scenes": max(fewest + 1, round(words / P.FEWEST_SCENE_WORDS))}
        mark = fingerprint(P.SYSTEM_PROMPT, render(step.template, part_values, step), model)
        saved = work_dir(out_dir) / f"step3_{mark}.md"
        if saved.exists() and not overwrite:
            log.info("Part %d of %d is already written", i, len(parts))
            content = saved.read_text(encoding="utf-8")
        else:
            log.info("Writing part %d of %d", i, len(parts))
            content, meta = generate_step(client, step, model, part_values, strict,
                                          {**outputs, 2: part, **({0: "a later part"} if i > 1 else {})})
            write_atomic(saved, content)
            add_up(total, meta)
        content = renumber_scenes(content, count + 1)
        scenes = parse_scenes(content)
        count += len(scenes)
        texts.append("\n\n".join(s["source"] for s in scenes))
        for s in scenes:
            for name in re.split(r"[,;]", label_value(s["source"], "Characters")):
                name = name.strip(" .*")
                if name and name.lower() != "none" and name not in names:
                    names.append(name)
        before = ("the scene below ended the part before. Continue from it with the same names, "
                  "clothing, light and music, and do not repeat it. Your own numbering starts at 1. "
                  f"Names used so far: {', '.join(names) or 'none'}.\n---\n{scenes[-1]['source']}\n---")
    total.setdefault("api_calls", 0)
    return "# Scene breakdown\n\n" + "\n\n".join(texts), total


def generate_video_prompts(client: OpenAI, step: Step, model: str,
                           values: Dict[str, object], strict: bool,
                           outputs: Dict[int, str], out_dir: Path,
                           overwrite: bool = False):
    """Step 5 in batches: a long story needs more prompts than fit one reply.
    Finished batches are kept, so a failure does not pay for them twice."""
    scenes = parse_scenes(outputs[3])
    total: Dict[str, object] = {}
    texts: List[str] = []
    for i in range(0, len(scenes), SCENES_PER_PROMPT_CALL):
        batch = scenes[i:i + SCENES_PER_PROMPT_CALL]
        block = "\n\n".join(sc["source"] for sc in batch)
        batch_values = {**values, "step3": block,
                        "scene_range": f"{batch[0]['scene']}-{batch[-1]['scene']}"}
        mark = fingerprint(render(step.template, batch_values, step), model)
        saved = work_dir(out_dir) / f"step5_{mark}.md"
        if saved.exists() and not overwrite:
            log.info("Scenes %s are already written", batch_values["scene_range"])
            texts.append(saved.read_text(encoding="utf-8"))
            continue
        if len(scenes) > SCENES_PER_PROMPT_CALL:
            log.info("Writing the prompts of scenes %s", batch_values["scene_range"])
        content, meta = generate_step(client, step, model, batch_values, strict,
                                      {**outputs, 3: block})
        write_atomic(saved, content)
        texts.append(content)
        add_up(total, meta)
    total.setdefault("api_calls", 0)
    return "\n\n".join(texts), total


def step_path(out_dir: Path, step: Step) -> Path:
    return out_dir / f"{step.slug}.md"


def write_step_file(path: Path, step: Step, content: str, model: str,
                    meta: Dict[str, object], duration_s: float,
                    mark: str) -> None:
    cost = meta.get("cost_usd")
    header = (
        f"# {step.title}\n\n"
        f"> Generated: {now_iso()}  \n"
        f"> Model: {model}  \n"
        f"> Tokens: {meta.get('total_tokens', 'n/a')} "
        f"(prompt {meta.get('prompt_tokens', 'n/a')} + completion "
        f"{meta.get('completion_tokens', 'n/a')})  \n"
        f"> Cost: {'$' + format(cost, '.4f') if isinstance(cost, (int, float)) else 'n/a'}  \n"
        f"> API calls: {meta.get('api_calls', 1)}  \n"
        f"> Generation time: {duration_s:.1f}s  \n"
        f"> Fingerprint: {mark}\n\n"
        f"{HEADER_MARKER}\n\n"
    )
    write_atomic(path, header + content.strip() + "\n")


def step_is_current(path: Path, mark: str) -> bool:
    """Was this file generated from the same prompt? Files without a
    fingerprint (hand-written) are trusted."""
    head = path.read_text(encoding="utf-8", errors="replace").split(HEADER_MARKER)[0]
    found = FINGERPRINT_RE.search(head[:2000])
    return found is None or found.group(1) == mark


def read_step_file(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    if HEADER_MARKER in text:
        text = text.split(HEADER_MARKER, 1)[1]
    return text.strip()


def parse_steps(spec: str) -> List[int]:
    """Parse '1-7', '1,3,5' or '4' into a sorted list of step numbers."""
    wanted = set()
    try:
        for part in spec.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                wanted.update(range(int(a), int(b) + 1))
            else:
                wanted.add(int(part))
    except ValueError:
        raise SystemExit(f"FATAL: invalid --steps value: {spec!r} (use e.g. '1-5' or '9,11')")
    if not wanted:
        raise SystemExit(f"FATAL: --steps {spec!r} selects nothing")
    bad = sorted(n for n in wanted if n not in STEP_NAMES)
    if bad:
        raise SystemExit(f"FATAL: unknown step(s): {bad} (valid: 1-{len(STEP_NAMES)})")
    return sorted(wanted)


def missing_inputs(selected: List[int], outputs: Dict[int, str]) -> Dict[int, List[int]]:
    """Texts that neither exist nor are written earlier in this run."""
    available = set(outputs) | {n for n in selected if n in STEPS_BY_NUMBER}
    needs = {**{n: needed_steps(s) for n, s in STEPS_BY_NUMBER.items()},
             8: [4, 5], 9: [4, 5], 10: [2], 11: [2, 3, 5], 12: [2, 3], 14: [4, 13], 16: [4, 15]}
    missing = {n: [r for r in needs[n] if r not in available] for n in selected}
    return {n: need for n, need in missing.items() if need}


def write_package(out_dir: Path) -> Optional[Path]:
    """Combine all 7 step files into one production package (if all exist)."""
    parts: List[str] = [
        "# YouTube Story Production Package\n",
        f"> Compiled: {now_iso()}  \n> Title: {P.TITLE}  \n> Duration: {P.DURATION_MIN} min  \n"
        f"> Language: {P.LANGUAGE}  \n> Model: {MODEL}\n\n---\n",
        "## Table of Contents\n",
    ]
    bodies: List[str] = []
    for step in PIPELINE[:7]:
        path = step_path(out_dir, step)
        if not path.exists():
            return None
        parts.append(f"{step.number}. [{step.title}]({path.name})\n")
        raw = read_step_file(path) or ""
        bodies.append(f"\n\n---\n\n# {step.title}\n\n{raw}\n")
    parts.append("\n---\n")
    out = out_dir / "00_production_package.md"
    write_atomic(out, "".join(parts) + "".join(bodies))
    return out


def run_preflight(client: OpenAI) -> None:
    log.info("Checking the text AI key...")
    models = client.with_options(timeout=60, max_retries=2).models.list()
    ids = [m.id for m in models.data]
    if ids and MODEL not in ids:
        log.warning("MODEL %r is not offered; available e.g. %s", MODEL, ", ".join(ids[:6]))
    show("ok", "CHECK PASSED: keys are set, tools and prompts are fine. Story: %s, %s min, %s",
         P.TITLE, P.DURATION_MIN, P.LANGUAGE)


def run_dry_run(selected: List[int], out_dir: Path) -> None:
    outputs = load_cached_outputs(out_dir)
    folder = work_dir(out_dir) / "prompts"
    for n in (n for n in selected if n in STEPS_BY_NUMBER):
        step = STEPS_BY_NUMBER[n]
        prompt = render(step.template, build_values(step, outputs, dummy_missing=True), step)
        write_atomic(folder / f"{step.slug}_prompt.md", prompt + "\n")
        log.info("Step %d prompt saved (%d chars)", n, len(prompt))
    log.info("Dry run complete, nothing was paid for -> %s", folder)


def load_cached_outputs(out_dir: Path) -> Dict[int, str]:
    outputs: Dict[int, str] = {}
    for step in PIPELINE:
        raw = read_step_file(step_path(out_dir, step))
        if raw:
            outputs[step.number] = raw
    return outputs


def music_path() -> Path:
    return ROOT / MUSIC_FILE


STEP_NAMES = {1: "STEP_1_OUTLINE", 2: "STEP_2_SCRIPT", 3: "STEP_3_SCENES",
              4: "STEP_4_CHARACTERS", 5: "STEP_5_IMAGE_PROMPTS", 6: "STEP_6_SOUND_PLAN",
              7: "STEP_7_EDITING_PLAN", 8: "STEP_8_CHARACTER_SHEETS",
              9: "STEP_9_SCENE_IMAGES", 10: "STEP_10_VOICE",
              11: "STEP_11_ANIMATION", 12: "STEP_12_VIDEO",
              13: "STEP_13_YOUTUBE", 14: "STEP_14_THUMBNAIL",
              15: "STEP_15_SHORT_TEXT", 16: "STEP_16_SHORT_VIDEO"}


def switched_on() -> List[int]:
    return [n for n, name in STEP_NAMES.items() if globals()[name]]


def check_requirements(steps: bool, images: bool, audio: bool, video: bool,
                       clips: bool = False, draws: bool = True) -> List[str]:
    """Everything the selected stages need - checked before any paid call."""
    problems: List[str] = []
    if steps:
        if OpenAI is None:
            problems.append("the 'openai' package is missing: pip install openai")
        if not os.environ.get("ARENA_API_KEY", "").strip():
            problems.append("ARENA_API_KEY is not set in the .env file")
    if images:
        if IMAGE_PROVIDER not in ("fal", "cloudflare"):
            problems.append(f"IMAGE_PROVIDER is '{IMAGE_PROVIDER}' - use 'fal' or "
                            "'cloudflare'")
        for name, value in () if not draws else ((("FAL_KEY", FAL_KEY),) if IMAGE_PROVIDER != "cloudflare" else
                            (("CLOUDFLARE_API_TOKEN", CLOUDFLARE_API_TOKEN),
                             ("CLOUDFLARE_ACCOUNT_ID", CLOUDFLARE_ACCOUNT_ID))):
            if not value:
                problems.append(f"{name} is not set in the .env file")
        try:
            import PIL  # noqa: F401
        except ImportError:
            problems.append("the 'pillow' package is missing: pip install pillow")
    if audio:
        if not ELEVENLABS_API_KEY:
            problems.append("ELEVENLABS_API_KEY is not set in the .env file")
        try:
            import elevenlabs.client  # noqa: F401
        except ImportError:
            problems.append("the 'elevenlabs' package is missing: pip install elevenlabs")
        try:
            import mutagen  # noqa: F401
        except ImportError:
            problems.append("the 'mutagen' package is missing: pip install mutagen")
    if video and MUSIC_FILE and not music_path().is_file():
        problems.append(f"music file not found: {music_path()}")
    if clips and not FAL_KEY and not any("FAL_KEY" in p for p in problems):
        problems.append("FAL_KEY is not set in the .env file (needed for the animation)")
    if video or clips:
        try:
            ffmpeg = find_tool("ffmpeg")
            find_tool("ffprobe")
            listed = run_tool([ffmpeg, "-hide_banner", "-filters"],
                                    capture_output=True, text=True,
                                    encoding="utf-8", errors="replace").stdout
            for name in ("subtitles", "perspective", "loudnorm"):
                if f" {name} " not in listed:
                    problems.append(f"this FFmpeg build has no '{name}' filter - "
                                    "install a full build")
        except SystemExit as exc:
            problems.append(str(exc))
    return problems


def account_problems(out_dir: Path, fal_models: List[str], voice: Sequence[int]) -> List[str]:
    """Ask fal.ai and ElevenLabs, free of charge, whether they accept the keys. A refusal
    found here costs nothing; found later, the texts are already paid for. Network trouble
    is not a refusal: then the steps themselves decide."""
    def ask(url: str, headers: Dict[str, str]) -> Tuple[int, str]:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return 200, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", "replace")[:300]
        except OSError:
            return 0, ""

    problems: List[str] = []
    for app in sorted({"/".join(m.split("/")[:2]) for m in fal_models}):
        code, reply = ask(f"https://queue.fal.run/{app}/requests/{uuid.UUID(int=0)}/status",
                          {"Authorization": f"Key {FAL_KEY}"})
        if code in (401, 403):
            problems.append(f"fal.ai refuses FAL_KEY (HTTP {code}): {reply}. Put a working key in "
                            ".env; until then --steps 1-7, 10 or 15 still work")
            break
    if voice:
        code, reply = ask("https://api.elevenlabs.io/v1/user/subscription",
                          {"xi-api-key": ELEVENLABS_API_KEY})
        if code == 401 and "invalid_api_key" in reply:
            problems.append("ElevenLabs does not know ELEVENLABS_API_KEY - put a working key in .env")
        with contextlib.suppress(ValueError, TypeError, KeyError):
            plan = json.loads(reply)
            left = plan["character_limit"] - plan["character_count"]
            text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2]))
            need = 0
            if 10 in voice:
                need = (sum(s["chars"] for s in parse_narration_sections(text)) if text
                        else WORD_BUDGET * 6)
                need += round(P.EFFECT_COUNT * 3 * EFFECT_CREDITS_PER_SECOND) if SOUND_EFFECTS else 0
            need += P.SHORT_WORDS * 6 if 16 in voice else 0
            fact("ElevenLabs", f"{left} credits left, this run needs about {need}")
            if left < need:
                log.warning("The ElevenLabs credits may not be enough for a new recording")
    return problems


def announce_costs(selected: List[int], out_dir: Path) -> None:
    """The most this run can cost, when nothing is finished yet and no fault is found."""
    known = len(parse_scenes(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[3])) or ""))
    scenes = min(known or P.MOST_SCENES, PREVIEW_SCENES or 10 ** 6)
    costs: Dict[str, float] = {}
    if set(selected) & {1, 2, 3, 4, 5}:
        costs["texts"] = 0.25 + 0.15 * P.DURATION_MIN        # measured on 1 and 2.5 minutes
    if 9 in selected and IMAGE_PROVIDER == "fal":
        costs["pictures"] = (scenes + 8) * FAL_SIZES[IMAGE_QUALITY][2]
    looks = (scenes + 8 if CHECK_PICTURES and 9 in selected else 0)
    if 11 in selected and ANIMATE_SCENES != []:
        share = 1.0 if ANIMATE_SCENES == "all" else min(1.0, len(ANIMATE_SCENES) / max(1, scenes))
        seconds = scenes * share * (TOTAL_SECONDS / max(1, known or P.MOST_SCENES) + CROSSFADE_SECONDS + 0.1)
        costs["clips"] = seconds * CLIP_PRICES[CLIP_QUALITY]
        looks += scenes * share if CHECK_CLIPS else 0
    if 15 in selected:
        costs["texts"] = costs.get("texts", 0.0) + 0.06
    if 16 in selected and PREVIEW_SCENES <= 0:
        n = P.SHORT_SCENES
        moving = n if SHORT_CLIPS == "all" else min(n, len(SHORT_CLIPS))
        if IMAGE_PROVIDER == "fal":
            costs["pictures"] = costs.get("pictures", 0.0) + n * FAL_SIZES[IMAGE_QUALITY][2]
        if moving:
            costs["clips"] = costs.get("clips", 0.0) + moving * (P.SHORT_SECONDS / n + 0.5) * CLIP_PRICES[CLIP_QUALITY]
        looks += (n if CHECK_PICTURES else 0) + (moving if CHECK_CLIPS else 0)
    looks += 2 * (12 in selected and CHECK_PICTURES) + 2 * (16 in selected and CHECK_PICTURES)
    if 10 in selected or 16 in selected:
        letters = (WORD_BUDGET * 6 if 10 in selected else 0) + (P.SHORT_WORDS * 6 if 16 in selected else 0)
        effects = P.EFFECT_COUNT * 3 * EFFECT_CREDITS_PER_SECOND if SOUND_EFFECTS and 10 in selected else 0
        costs["voice"] = voice_usd(letters + effects)
    if looks:
        costs["checks"] = looks * CHECK_COST
    if costs:
        total = SPEND.forecast = sum(costs.values())
        fact("Forecast", f"about ${total:.2f} if nothing is finished yet: "
             + ", ".join(f"{k} ${v:.2f}" for k, v in costs.items()) + "; redone work comes on top")
        if MAX_SPEND_USD:
            fact("Limit", f"${MAX_SPEND_USD:.2f} for this run (MAX_SPEND_USD)")
            if total > MAX_SPEND_USD:
                log.warning("The forecast is above the limit: the run will probably stop before the end. "
                            "Finished work is kept, so you can run it again")
    if ({9, 16} & set(selected) and IMAGE_QUALITY == "test") or (11 in selected and CLIP_QUALITY == "480P"):
        log.warning("Trial quality is on (IMAGE_QUALITY %s, CLIP_QUALITY %s): fine for testing, soft in a "
                    "published 1080p video", IMAGE_QUALITY, CLIP_QUALITY)


def run_text_steps(selected: List[int], client: OpenAI, out_dir: Path,
                   overwrite: bool) -> None:
    outputs = load_cached_outputs(out_dir)
    manifest = load_manifest(out_dir)
    records: Dict[int, dict] = {r["number"]: r for r in manifest.get("steps", [])
                                if isinstance(r, dict) and "number" in r}

    def write(n: int, step: Step, path: Path, values: Dict[str, object], mark: str, model: str) -> None:
        t0 = time.monotonic()
        log.info("Writing with %s ...", model)
        try:
            if n in (3, 5):
                make = generate_breakdown if n == 3 else generate_video_prompts
                content, meta = make(
                    client, step, model, values, False, outputs, out_dir, overwrite)
            else:
                content, meta = generate_step(client, step, model, values, False, outputs)
        except StepFailed as exc:
            if exc.content:
                rejected = work_dir(out_dir) / f"{step.slug}.rejected.md"
                write_atomic(rejected, exc.content)
                log.error("Rejected output kept for inspection -> %s", rejected)
            raise
        duration = time.monotonic() - t0
        if n == 13:
            content += "\n\n" + P.UPLOAD_CHECKLIST.strip()
        if n == 15:
            content += "\n\n" + P.SHORT_CHECKLIST.strip()
        outputs[n] = content.strip()
        keep_backup(out_dir, path)
        write_step_file(path, step, content, model, meta=meta,
                        duration_s=duration, mark=mark)
        records[n] = {"number": n, "title": step.title, "file": path.name,
                      "status": "generated", "model": model,
                      "duration_sec": round(duration, 1), "chars": len(content), **meta}
        manifest["steps"] = [records[k] for k in sorted(records)]
        manifest["total_cost_usd"] = round(sum(r.get("cost_usd") or 0
                                               for r in manifest["steps"]), 6)
        save_manifest(out_dir, {**load_manifest(out_dir), **{
            k: manifest[k] for k in ("steps", "total_cost_usd")}})

    for n in selected:
        with stage(n) as entry:
            step = STEPS_BY_NUMBER[n]
            path = step_path(out_dir, step)
            entry["note"] = path.name
            values = build_values(step, outputs)
            if n == 13:
                values["scene_times"] = scene_times(out_dir)
            prompt = render(step.template, values, step)
            mark = fingerprint(P.SYSTEM_PROMPT, prompt)
            model = MODEL_FOR_STEP.get(n) or MODEL
            ready = n in outputs and not overwrite and step_is_current(path, mark)
            if ready:
                entry["status"] = "reused"
            else:
                if n in outputs and not overwrite:
                    log.info("The story, an earlier text or the prompt changed, so it is written again")
                write(n, step, path, values, mark, model)
            describe(n, outputs[n])
            if n == 2 and CHECK_FACTS and AI is not None:
                corrected = check_facts(out_dir, outputs, prompt, model, written_now=not ready)
                if corrected:
                    keep_backup(out_dir, path)
                    outputs[2] = corrected
                    head = path.read_text(encoding="utf-8").split(HEADER_MARKER)[0]
                    write_atomic(path, head + HEADER_MARKER + "\n\n" + corrected + "\n")
                    show("ok", "The corrected script is saved")
                    describe(2, corrected)
            if n == 2:
                stop_for_facts(out_dir)
                wait_for(out_dir, "script")
            if n == 5 and {2, 3, 4} <= set(outputs):
                corrected = check_scenes(out_dir, outputs, values, model, written_now=not ready)
                if corrected:
                    keep_backup(out_dir, path)
                    outputs[5] = corrected
                    head = path.read_text(encoding="utf-8").split(HEADER_MARKER)[0]
                    write_atomic(path, head + HEADER_MARKER + "\n\n" + corrected + "\n")
                    show("ok", "The corrected image prompts are saved")
    write_package(out_dir)


def run_pipeline(selected: List[int], client: Optional[OpenAI], out_dir: Path,
                 overwrite: bool) -> int:
    """Returns 0 only when every chosen step succeeded."""
    log.debug("Story: %s | steps %s%s", P.TITLE, ",".join(map(str, selected)),
              " | OVERWRITE" if overwrite else "")
    text_steps = [n for n in selected if n in STEPS_BY_NUMBER and n < 8]
    gaps: List[int] = []                  # steps with single failures the video could bridge
    failed: List[int] = []

    def fail(n: int, entry: dict, why: str = "") -> None:
        entry["status"] = "failed"
        entry["note"] = why or entry["note"]
        if why:
            log.error("Step %d: %s", n, why)
        failed.append(n)
    if 2 not in selected and max(selected) > 2:       # nothing is bought for a doubtful script
        stop_for_facts(out_dir)
        wait_for(out_dir, "script")
    if text_steps:
        run_text_steps(text_steps, client, out_dir, overwrite)
    pictures_stopped = False              # refused or impossible: old pictures may be left
    for n, draw in ((8, lambda e: run_sheets(out_dir, overwrite, e)),
                    (9, lambda e: run_scenes(out_dir, overwrite, 8 in selected, e))):
        if n not in selected:
            continue
        with stage(n) as entry:
            if pictures_stopped:
                fail(n, entry, "skipped, the step before it stopped")
                continue
            done = draw(entry)
            pictures_stopped = done is None
            if not done:
                fail(n, entry)
    if 10 in selected:
        with stage(10) as entry:
            if not run_voice(out_dir, overwrite, entry):
                fail(10, entry)
            else:
                effects = run_effects(out_dir)
                if effects:
                    entry["note"] += ", " + effects
    if {11, 12} & set(selected) and not failed and PREVIEW_SCENES <= 0:
        wait_for(out_dir, "pictures")
        wait_for(out_dir, "voice")
    missing = "narration is" if 10 in failed else "pictures are" if pictures_stopped else ""
    clips_stopped = False
    if 11 in selected:
        with stage(11) as entry:
            if ANIMATE_SCENES == []:
                entry["status"] = "off"
                log.info("ANIMATE_SCENES is empty: the video shows still pictures with a slow zoom")
            elif missing:
                fail(11, entry, f"animation skipped, the {missing} incomplete")
            else:
                clips = run_clips(out_dir, overwrite, entry)
                clips_stopped = clips is None
                if not clips:
                    fail(11, entry)
    if 12 in selected:
        with stage(12) as entry:
            if missing:
                fail(12, entry, f"video skipped, the {missing} incomplete")
            elif clips_stopped:
                fail(12, entry, "video skipped, the animation stopped. To make the video "
                                "without the missing clips, set STEP_11_ANIMATION = False")
            elif PREVIEW_SCENES > 0 and 9 in selected:
                entry["status"] = "skipped"
                log.warning("Step 12: video skipped, PREVIEW_SCENES is on")
            elif not run_video(out_dir, overwrite, entry):
                fail(12, entry)
            elif failed:
                gaps, failed = failed, []
                for n in gaps:
                    REPORT[n]["status"] = "gaps"
    for n, needs in ((13, {12}), (14, {12, 13}), (15, {12}), (16, {12, 15})):
        if n not in selected:
            continue
        if PREVIEW_SCENES > 0 or needs & set(failed):
            with stage(n) as entry:
                if PREVIEW_SCENES > 0:
                    entry["status"] = "skipped"
                    log.warning("Step %d: skipped, PREVIEW_SCENES is on", n)
                else:
                    fail(n, entry, f"skipped, it needs step {min(needs & set(failed))} first")
            continue
        try:
            if n in STEPS_BY_NUMBER:
                run_text_steps([n], client, out_dir, overwrite)
            else:
                with stage(n) as entry:
                    if not (run_thumbnail if n == 14 else run_short)(out_dir, overwrite, entry):
                        fail(n, entry)
        except Exception as exc:              # the video itself is not affected
            log.error("Step %d failed: %s", n, exc)
            REPORT.setdefault(n, {"note": "", "seconds": 0, "cost": 0})["status"] = "failed"
            failed.append(n)
    if failed:
        log.error("Not finished: %s. Fix the errors above and run again; finished work is reused.",
                  ", ".join(STEP_NAMES[n] for n in failed))
        return 1
    if gaps:
        log.warning("BUT single pictures or clips failed (%s, see the errors above). The video shows a "
                    "neighbouring or still picture there. Run again to fill the gaps before you publish.",
                    ", ".join(STEP_NAMES[n] for n in gaps))
    return 0


# =============================================================================
# READING THE STEP FILES (the FORMAT blocks in prompts.py)
# =============================================================================
SCENE_HEADING_RE = re.compile(
    r"^#{2,5}[ \t]*\**[ \t]*Scene[ \t]+#?(\d+)\b[ \t]*\**[ \t]*[:\-–—.|]*[ \t]*(.*?)"
    r"[ \t]*\**[ \t]*$", re.M | re.I)
SECTION_HEADING_RE = re.compile(r"^(#{1,4})[ \t]+(.+?)[ \t]*$", re.M)
TIME_RANGE_RE = re.compile(
    r"[(\[]?\s*\d{1,3}:\d{2}(?::\d{2})?\s*(?:[-–—]|to)\s*\d{1,3}:\d{2}(?::\d{2})?[^)\]]*[)\]]?")
SPEAKER_RE = re.compile(r"^\*\*([^*]{1,60}?)(?::\s*\*\*|\*\*\s*:)\s*")
BARE_LABEL_RE = re.compile(r"^[ \t]*([^\s#|>*`:\"“\d-][^\s:\"“*]*(?:[ \t][^\s:\"“*]+){0,2})[ \t]*:[ \t]+(?=\S)")
PLAIN_SPEAKER_RE = re.compile(
    r"^(?:(?:Narrator|Voice-?over|V\.?O\.?)\s*:\s*|[^\s:\"“]+(?:\s[^\s:\"“]+){0,3}:\s*(?=[\"“]))",
    re.I)
NOT_SPOKEN_RE = re.compile(
    r"^(?:approx\w*|word\s*count|words?|duration|time(?:stamp|code)?|tone|mood|music|"
    r"bgm|sfx|sound(?:\s*effects?)?|visuals?|pause|scene|delivery|notes?|total.*)$", re.I)


def label_value(block: str, label: str) -> str:
    """Value of a '**Label:** value' line, including wrapped lines."""
    m = re.search(r"^[ \t]*(?:[-*]|\d+\.)?[ \t]*\*\*%s(?::[ \t]*\*\*|\*\*[ \t]*:)[ \t]*(.*?)"
                  r"(?=\n[ \t]*(?:(?:[-*]|\d+\.)?[ \t]*\*\*[^*\n]+(?::[ \t]*\*\*|\*\*[ \t]*:)|#|```|---)|\Z)"
                  % re.escape(label), block, re.S | re.M | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def spoken_words(line: str) -> str:
    """Reduce one narration line to the words the voice should say."""
    s = line.strip()
    if not s or re.fullmatch(r"[-*_=\s]{3,}", s) or s.startswith(("#", "|", "```", "<!--")):
        return ""
    s = re.sub(r"^(?:>\s*|[-*•]\s+)+", "", s)
    m = SPEAKER_RE.match(s)
    if m:
        if NOT_SPOKEN_RE.match(re.sub(r"\s*\(.*?\)", "", m.group(1)).strip()):
            return ""
        s = s[m.end():]
    else:
        s = PLAIN_SPEAKER_RE.sub("", s, count=1)
    s = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", s)      # stage directions, sound cues
    s = re.sub(r"[*`]+|(?<!\w)_+|_+(?!\w)", "", s)        # emphasis markers
    s = re.sub(r"\s+", " ", s).strip()
    return s if any(c.isalnum() for c in s) else ""


def parse_narration_sections(md_text: str) -> List[dict]:
    """Split Step 2 into speakable sections: {section, title, timecode, text, chars}.

    Headings with a time range are the sections. Other headings end a section
    (their text is notes, not narration), unless no heading has a time range.
    """
    md_text = mark_labels(md_text)
    heads = list(SECTION_HEADING_RE.finditer(md_text))
    timed = [m for m in heads if TIME_RANGE_RE.search(m.group(2))]
    if timed:
        level = min(len(m.group(1)) for m in timed)
        wanted = [m for m in timed if len(m.group(1)) == level]
        stops = [m for m in heads if len(m.group(1)) <= level]
    else:
        wanted = stops = [m for m in heads if len(m.group(1)) == 2]
    sections: List[dict] = []
    for m in wanted:
        end = min((h.start() for h in stops if h.start() > m.start()),
                  default=len(md_text))
        text, pauses = "", []              # pauses: positions in the text
        for line in pause_lines(md_text[m.end():end]).splitlines():
            if PAUSE_LINE_RE.fullmatch(line):
                if text and len(text) not in pauses:
                    pauses.append(len(text))
                continue
            spoken = spoken_words(line)
            text += (" " if text and spoken else "") + spoken
        if not text:
            continue
        tc = TIME_RANGE_RE.search(m.group(2))
        title = TIME_RANGE_RE.sub("", m.group(2)).strip(" *:-–—|") or "Section"
        sections.append({"section": len(sections) + 1, "title": title,
                         "timecode": tc.group(0).strip("()[] ") if tc else "",
                         "text": text, "chars": len(text), "pauses": pauses,
                         "source": md_text[m.start():end].strip()})
    return sections


def parse_scenes(md_text: str) -> List[dict]:
    """Step 3 scenes in order: {scene, title, narration, source}."""
    matches = list(SCENE_HEADING_RE.finditer(md_text))
    scenes: List[dict] = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md_text)
        block = md_text[m.end():end]
        later = re.search(r"^#{1,6}\s", block, re.M)      # closing summary etc.
        if later:
            block = block[:later.start()]
        narration = label_value(block, "Narration")
        scenes.append({"scene": int(m.group(1)), "title": m.group(2).strip(),
                       "narration": spoken_words(narration),
                       "source": (m.group(0) + block).strip().rstrip("-").strip()})
    return scenes


def split_units(text: str) -> List[Tuple[int, int]]:
    """(start, end) of each word; single characters in scripts without spaces."""
    units: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for i, ch in enumerate(text):
        if ch.isspace():
            if start is not None:
                units.append((start, i))
                start = None
        elif is_unspaced(ch):
            # marks and vowel signs stay attached to their base character
            if unicodedata.category(ch)[0] == "M" and (start is not None or units):
                if start is None:
                    units[-1] = (units[-1][0], i + 1)
                continue
            if start is not None:
                units.append((start, i))
                start = None
            units.append((i, i + 1))
        elif start is None:
            if units and units[-1][1] == i and not ch.isalnum():
                units[-1] = (units[-1][0], i + 1)          # closing punctuation
            else:
                start = i
    if start is not None:
        units.append((start, len(text)))
    return units


def match_key(word: str) -> str:
    """Comparison form of a word: no case, punctuation or accents-encoding."""
    return "".join(c for c in unicodedata.normalize("NFKC", word).casefold()
                   if unicodedata.category(c)[0] in "LMN")


def count_words(text: str) -> int:
    return sum(1 for a, b in split_units(text) if match_key(text[a:b]))


def locate_scenes(passages: List[str], spoken: List[str]) -> List[Optional[int]]:
    """Index in `spoken` where each scene's passage begins, None if not found."""
    keyed = [(i, k) for i, k in ((i, match_key(w)) for i, w in enumerate(spoken)) if k]
    keys = [k for _, k in keyed]
    result: List[Optional[int]] = []
    cursor = 0
    for passage in passages:
        want = [k for k in (match_key(passage[a:b]) for a, b in split_units(passage)) if k]
        head = want[:8]
        best, best_score = None, 0.0
        for pos in range(max(0, cursor - 5), min(len(keys), cursor + 150) if head else 0):
            same = sum(a == b for a, b in zip(head, keys[pos:pos + len(head)]))
            score = same / len(head) - 0.002 * abs(pos - cursor)
            if same / len(head) >= 0.6 and score > best_score:
                best, best_score = pos, score
        result.append(keyed[best][0] if best is not None else None)
        # an unmatched passage still advances the expected position
        cursor = (best if best is not None else cursor) + len(want)
    return result


def check_narration(content: str) -> List[str]:
    sections = parse_narration_sections(content)
    if not sections:
        return ["no '## Title (mm:ss - mm:ss)' sections with narration found"]
    words = count_words(" ".join(s["text"] for s in sections))
    wrong = wrong_script(" ".join(s["text"] for s in sections))
    if wrong:
        return [wrong]
    if any(is_unspaced(c) for s in sections for c in s["text"][:200]):
        return []                              # word budgets assume spaced scripts
    if not 0.6 * WORD_BUDGET <= words <= 1.6 * WORD_BUDGET:
        return [f"the narration has {words} spoken words, "
                f"the target is about {WORD_BUDGET}"]
    return []


def tune_narration(content: str) -> Tuple[float, List[str]]:
    """The script should fit the video: at most 10% over, at most 20% under."""
    text = " ".join(s["text"] for s in parse_narration_sections(content))
    words = count_words(text)
    lost = [line.strip()[:60] for line in content.splitlines()
            if (m := PAUSE_MARK_RE.match(line.strip()))
            and count_words(spoken_words(line.strip()[m.end():])) > 2]
    if lost:
        return 1.0, [f"**Pause:** must stand alone on its line; the words after it are not spoken "
                     f"({'; '.join(lost)}): move them to a line of their own"]
    if text and not any(SPEAKER_RE.match(x.strip()) for x in mark_labels(content).splitlines()):
        return 1.0, ["the lines have no speaker; begin every spoken line with **Narrator:** or "
                     "**Character Name:**"]
    if any(is_unspaced(c) for c in text[:200]) or 0.8 * WORD_BUDGET <= words <= 1.1 * WORD_BUDGET:
        return 0.0, []
    low = int(0.9 * WORD_BUDGET)
    per_section = ""
    spans = []
    for s in parse_narration_sections(content):
        ends = [int(m) * 60 + int(sec) for m, sec in re.findall(r"(\d+):(\d{2})", s["timecode"])]
        spans.append((s["title"], count_words(s["text"]), ends[1] - ends[0] if len(ends) == 2 else 0))
    whole = sum(x[2] for x in spans)
    if spans and all(x[2] > 0 for x in spans):       # models count badly: say where, and how much
        per_section = ". Section by section: " + "; ".join(
            f"\"{title}\" has {has} words and may have {max(8, round(WORD_BUDGET * span / whole))}"
            for title, has, span in spans)
    change = (f"remove about {words - WORD_BUDGET} words by dropping lesser events and details"
              if words > WORD_BUDGET else f"add about {WORD_BUDGET - words} words")
    return abs(words / WORD_BUDGET - 1), [
        f"it has {words} spoken words but must have {low} to {WORD_BUDGET}; {change}{per_section}"]


def tune_scenes(content: str, opening: bool = False) -> Tuple[float, List[str]]:
    """No picture should stay on screen much longer than SCENE_SECONDS."""
    scenes = parse_scenes(content)
    if any(is_unspaced(c) for s in scenes for c in s["narration"][:50]):
        return 0.0, []
    words = {s["scene"]: count_words(s["narration"]) for s in scenes}
    long = [n for n, w in words.items() if w > 1.25 * P.MOST_SCENE_WORDS]
    average = sum(words.values()) / max(1, len(words))
    if len(words) > 3 and average < 0.6 * P.FEWEST_SCENE_WORDS:
        return len(words) / 2, [
            f"the scenes are too short for one picture each ({average:.0f} words on average); join "
            f"neighbouring ones to {P.FEWEST_SCENE_WORDS} to {P.MOST_SCENE_WORDS} words per scene and "
            "number all scenes again"]
    if opening and scenes and words[scenes[0]["scene"]] > 1.6 * P.HOOK_SCENE_WORDS:
        return 1.0 + len(long), [
            f"the first scene has {words[scenes[0]['scene']]} words, so its picture stays too long for an "
            f"opening; split the Hook into scenes of at most {P.HOOK_SCENE_WORDS} words with different "
            "pictures, and number all scenes again"]
    if len(long) <= 0.1 * len(words):
        return 0.0, []
    listed = ", ".join(f"scene {n} has {words[n]} words" for n in long)
    return float(len(long)), [
        f"some scenes are too long for one picture ({listed}); split each into scenes of "
        f"{P.FEWEST_SCENE_WORDS} to {P.MOST_SCENE_WORDS} words with different pictures, and "
        "number all scenes again"]


SCENE_FIELDS = ("Dialogue", "Characters", "Location", "Visual", "Beyond the words", "Appearance", "Emotion",
                "Shot", "Camera", "Light", "Music", "Sound", "Transition")


def tune_breakdown(content: str, opening: bool = False) -> Tuple[float, List[str]]:
    """The right lengths, and everything that a scene has to tell for picture and sound."""
    off, problems = tune_scenes(content, opening)
    scenes = parse_scenes(content)
    missing = Counter(name for s in scenes for name in SCENE_FIELDS if not label_value(s["source"], name))
    lacking = {name: n for name, n in missing.items() if n > 0.1 * len(scenes)}
    if lacking:
        off += sum(lacking.values()) / max(1, len(scenes))
        problems = problems + ["scenes lack these lines of the FORMAT: " + ", ".join(
            f"**{name}:** ({n} scenes)" for name, n in lacking.items())]
    return off, problems


def scene_times(out_dir: Path) -> str:
    """Start time and words of every scene in the finished video, for the chapters."""
    text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[3])) or ""
    words = {s["scene"]: s["narration"] for s in parse_scenes(text)}
    pairs = load_manifest(out_dir).get("video_pairs") or []
    if not pairs:
        return "Not known yet: write the description without chapters."
    return "\n".join(f"{int(r['start']) // 60}:{int(r['start']) % 60:02d} {words.get(r['scene'], '')}"
                     for r in pairs) + f"\n(the video ends at {pairs[-1]['end']:.0f} seconds)"


def youtube_parts(content: str) -> Dict[str, str]:
    """The sections of step 13: heading in lower case -> its text without the fence."""
    parts: Dict[str, str] = {}
    marks = list(re.finditer(r"^#{1,3}[ \t]+(.+?)[ \t]*$", content, re.M))
    for m, after in zip(marks, marks[1:] + [None]):
        body = content[m.end():after.start() if after else len(content)].strip()
        fenced = re.fullmatch(r"```[a-z]*\n(.*?)\n?```", body, re.S)
        parts[m.group(1).strip("* :").lower()] = (fenced.group(1) if fenced else body).strip()
    return parts


def check_youtube(content: str, sections: Sequence[str] = (
        "titles", "thumbnail", "description", "tags", "pinned comment", "search phrases",
        "translated title", "translated description")) -> List[str]:
    parts = youtube_parts(content)
    missing = [name for name in sections if not parts.get(name)]
    return [f"these sections are missing or empty: {', '.join(missing)}"] if missing else []


def tune_youtube(content: str, title_chars: int = 0) -> Tuple[float, List[str]]:
    """YouTube's own limits, the words that search reads, and chapters that YouTube accepts."""
    title_chars = title_chars or int(P.STEP_13_VARIABLES.get("title_chars", 60))
    parts = youtube_parts(content)
    problems: List[str] = []
    titles = re.findall(r"^\d+[.)][ \t]*(.+)$", parts.get("titles", ""), re.M)
    long = [t for t in titles if len(t) > 100]
    if not titles or long:
        problems.append("titles must be a numbered list, each clearly under 100 characters")
    wide = [t for t in titles if len(t) > 1.3 * title_chars and t not in long]
    if wide:
        problems.append(f"phones cut these titles off, they need at most {title_chars} characters: "
                        + "; ".join(wide))
    phrases = re.findall(r"^\d+[.)][ \t]*(.+)$", parts.get("search phrases", ""), re.M)
    if phrases:
        # search reads the first lines first; inflected words may differ, so half is enough
        words_of = lambda text: {match_key(w) for w in text.split()} - {""}
        main = words_of(phrases[0])
        first = words_of(" ".join([x for x in parts.get("description", "").splitlines() if x.strip()][:2]))
        if len(main & first) < 0.5 * len(main):
            problems.append(f"the first two lines of the description must contain the main phrase "
                            f"({phrases[0]!r}) inside a natural sentence")
        if not any(len(main & words_of(t)) >= 0.5 * len(main) for t in titles):
            problems.append(f"one of the titles must contain the main phrase ({phrases[0]!r}) or nearly all of it")
        if phrases[0].strip().casefold() not in parts.get("tags", "").casefold():
            problems.append(f"the tags must begin with the main phrase, {phrases[0]!r}")
    if len(re.findall(r"#\w", parts.get("description", ""))) > 15:
        problems.append("use only a few hashtags")
    if len(parts.get("translated title", "")) > 100:
        problems.append("the translated title is longer than 100 characters")
    if len(parts.get("tags", "")) > 500:
        problems.append("the tags are longer than 500 characters together")
    words = [len(label_value(content, label).split()) for label in ("Text", "Second choice")]
    if max(words) > 5:
        problems.append("each thumbnail text must have 2 to 4 words")
    text = parts.get("description", "")
    if len(text) > 5000 or "<" in text or ">" in text:
        problems.append("the description must stay under 5000 characters, without < or >")
    times = [int(h or 0) * 3600 + int(m) * 60 + int(s) for h, m, s in
             re.findall(r"^(?:(\d+):)?(\d{1,2}):(\d{2})\b", text, re.M)]
    if times and (times[0] != 0 or len(times) < 3
                  or any(b - a < 10 for a, b in zip(times, times[1:]))):
        problems.append("the chapters must start at 0:00, be at least 3, and lie at least 10 "
                        "seconds apart")
    return float(len(problems)), problems


def check_short(content: str) -> List[str]:
    problems = check_youtube(content, ("titles", "description", "tags", "pinned comment"))
    scenes = parse_scenes(content)
    silent = [s["scene"] for s in scenes if not s["narration"]]
    if len(scenes) < 3 or silent:
        problems.append(f"every '### Scene N: Name' needs a **Narration:** line with spoken words (missing: {silent})"
                        if scenes else "no '### Scene N: Name' headings found")
    problems += numbering_problem([s["scene"] for s in scenes])
    wrong = wrong_script(" ".join(s["narration"] for s in scenes))
    return problems + ([wrong] if wrong else []) + check_video_prompts(content, content)


def tune_short(content: str, references: str) -> Tuple[float, List[str]]:
    """Length, a fast opening, and the same rules for texts and pictures as in the video."""
    off, problems = tune_youtube(content, int(P.STEP_15_VARIABLES.get("title_chars", 50)))
    more, others = tune_image_prompts(content, references)
    off, problems = off + more, problems + others
    scenes = parse_scenes(content)
    text = " ".join(s["narration"] for s in scenes)
    if any(is_unspaced(c) for c in text[:200]):
        return off, problems
    words = count_words(text)
    if not 0.75 * P.SHORT_WORDS <= words <= 1.08 * P.SHORT_WORDS:
        off += 5 * abs(words / P.SHORT_WORDS - 1)
        problems = problems + [f"the Short has {words} spoken words but must have {int(0.85 * P.SHORT_WORDS)} to "
                               f"{P.SHORT_WORDS}; " + ("leave out whole facts" if words > P.SHORT_WORDS
                                                       else "tell the moment more fully")]
    if abs(len(scenes) - P.SHORT_SCENES) > 2:
        off += abs(len(scenes) - P.SHORT_SCENES)
        problems = problems + [f"it has {len(scenes)} scenes but needs {P.SHORT_SCENES}"]
    first = count_words(scenes[0]["narration"]) if scenes else 0
    if first > 1.4 * P.HOOK_SCENE_WORDS:
        off += 1
        problems = problems + [f"the first sentence has {first} words; people swipe away before it ends. Use at most "
                               f"{P.HOOK_SCENE_WORDS} words"]
    return off, problems


def numbering_problem(numbers: List[int]) -> List[str]:
    if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
        return [f"scene numbers must be consecutive, found {numbers[:80]}"]
    return []


def check_scene_breakdown(content: str, narration_md: str) -> List[str]:
    scenes = parse_scenes(content)
    if not scenes:
        return ["no '### Scene N: Title' headings found"]
    problems = numbering_problem([s["scene"] for s in scenes])
    empty = [s["scene"] for s in scenes if not s["narration"]]
    if empty:
        problems.append(f"scenes without a **Narration:** line: {empty}")
    spoken_text = " ".join(s["text"] for s in parse_narration_sections(narration_md))
    if not spoken_text or empty:
        return problems
    spoken = [spoken_text[a:b] for a, b in split_units(spoken_text)]
    found = locate_scenes([s["narration"] for s in scenes], spoken)
    lost = [s["scene"] for s, f in zip(scenes, found) if f is None]
    if len(lost) > 0.1 * len(scenes):
        problems.append("**Narration:** is not copied verbatim from the approved "
                        f"narration in scenes {lost}")
    share = (count_words(" ".join(s["narration"] for s in scenes))
             / max(1, count_words(spoken_text)))
    if not 0.9 <= share <= 1.1:
        problems.append(f"the scenes cover {share:.0%} of the approved narration; "
                        "they must cover all of it exactly once")
    return problems


def check_references(content: str) -> List[str]:
    refs = extract_character_references(content)
    if not refs:
        return ["no '### Character: Name' blocks with a fenced **Image Prompt:** found"]
    declared = len(re.findall(r"^#{2,5}\s*\**\s*(?:Character|Object|Place)\s*:", content,
                              re.M | re.I))
    if declared > len(refs):
        return [f"{declared - len(refs)} character/object block(s) lack a usable "
                "**Image Prompt:** or repeat a name"]
    return []


SMILE_RE = re.compile(r"\b(?:smil\w*|smirk\w*|grin\w*|beaming)\b", re.I)
CARTOON_RE = re.compile(
    r"\b(?:(?:large|big|huge|wide) (?:[\w-]+ ){0,2}eyes|(?:[\w-]+ )?large eyes|cartoon\w*|pixar|"
    r"3d|cgi|animated|animation|stylised|stylized)\b", re.I)


def tune_references(content: str) -> Tuple[float, List[str]]:
    """What a character sheet shows is copied into every scene, so neither a smile nor
    a cartoon look may be part of it."""
    bad = {}
    for r in extract_character_references(content):
        words = CARTOON_RE.findall(r["prompt"])
        if r["kind"] == "character":
            words += SMILE_RE.findall(r["prompt"])
        if words:
            bad[r["name"]] = words
    problems = [
        "image prompts describe lasting looks of real people only; remove these words: "
        + "; ".join(f"{name}: {', '.join(words)}" for name, words in bad.items())] if bad else []
    people = [r for r in extract_character_references(content) if r["kind"] == "character"]
    for r in people:
        named = r["same_as"] and r["same_as"].lower() != "none"
        twin = next((o for o in people[:people.index(r)] if {a.casefold() for a in o["aliases"]}
                     & {a.casefold() for a in r["aliases"]}), None)
        if named and not r["base"]:
            bad[r["name"]] = []
            problems.append(f"{r['name']}: **Same person as:** must be the exact name of an earlier character block")
        elif twin and not r["base"]:
            bad[r["name"]] = []
            problems.append(f"{twin['name']} and {r['name']} share an alias; if they are the same person at the same "
                            f"age, {r['name']} needs the line **Same person as:** {twin['name']}, otherwise give each "
                            "alias to one of them only")
    return float(len(bad)), problems


def tune_smiles(content: str) -> Tuple[float, List[str]]:
    """Image models add smiles gladly; the prompts should ask for few."""
    people = [s for s in extract_image_prompts(content) if s["fenced"] and s["has_characters"]]
    smiling = [s["scene"] for s in people if SMILE_RE.search(s["raw"])]
    if len(smiling) <= max(1, 0.25 * len(people)):
        return 0.0, []
    return float(len(smiling)), [
        f"too many faces smile (scenes {smiling}); keep a smile only where the narration gives "
        "a clear reason, in at most one scene in five, and give the others the feeling of "
        "their own moment"]


def tune_image_prompts(content: str, references: str) -> Tuple[float, List[str]]:
    """Mistakes that would silently spoil a picture: smiles, words the image model never
    sees because of its length limit, and names without a character sheet."""
    off, problems = tune_smiles(content)
    scenes = [s for s in extract_image_prompts(content) if s["fenced"]]
    limit = int(P.STEP_5_VARIABLES.get("max_prompt_chars", 1000))
    long = too_long_scenes(content)
    if len(long) > 0.25 * len(scenes):       # a few are corrected one by one in check_scenes()
        off += len(long)
        problems = problems + [f"the prompts of scenes {long} are too long and would be cut off; without "
                               f"the Motion line they may have at most {limit} characters"]
    lib = {r["name"].upper(): r for r in extract_character_references(references)}
    unknown = sorted({name for s in scenes for name in s["subjects"] or []
                      if not match_reference_names({"subjects": [name]}, lib)}) if lib else []
    if unknown:
        off += len(unknown)
        problems = problems + [
            f"these names on the Characters and Objects lines have no reference: {', '.join(unknown)}; use only "
            f"{', '.join(r['name'] for r in lib.values())}, and leave anyone or anything else out of those lines"]
    return off, problems


def expression_of(scene: dict) -> str:
    """The facial expression line of a scene prompt, "" when there is none."""
    m = re.search(r"^Expression: *(.*)$", scene["raw"], re.M)
    text = m.group(1).strip(" .*") if m else ""
    return "" if text.lower() == "none" else text


def check_video_prompts(content: str, breakdown_md: str) -> List[str]:
    prompts = extract_image_prompts(content)
    got = [s["scene"] for s in prompts if s["fenced"]]
    want = [s["scene"] for s in parse_scenes(breakdown_md)]
    problems = []
    if sorted(set(want) - set(got)):
        problems.append("no '### Scene N: Title' with a fenced prompt for scenes "
                        f"{sorted(set(want) - set(got))}")
    if set(got) - set(want) or len(got) != len(set(got)):
        problems.append(f"unexpected or repeated scenes in the output, wanted {want}")
    # one word such as "happy" makes the image model draw a stock smile
    people = [s for s in prompts if s["fenced"] and s["has_characters"]]
    vague = [s["scene"] for s in people if len(expression_of(s).split()) < 5]
    if len(vague) > 0.2 * len(people):
        problems.append("scenes with characters need an 'Expression:' line that names gaze, "
                        f"eyelids, eyebrows and mouth: {vague}")
    return problems


# =============================================================================
# IMAGE GENERATION MODULE (fal.ai or Cloudflare Workers AI)
# =============================================================================
def image_dimensions(data: bytes) -> Optional[Tuple[int, int]]:
    """Parse (width, height) from JPEG/PNG bytes without external libraries."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
            w, h = struct.unpack(">II", data[16:24])
            return int(w), int(h)
        if data[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return int(w), int(h)
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                if i + 4 > len(data):
                    break
                seglen = struct.unpack(">H", data[i + 2:i + 4])[0]
                if seglen < 2:
                    break
                i += 2 + seglen
    except (struct.error, IndexError, ValueError):
        return None
    return None


PROMPT_FIELD_RE = re.compile(
    r"\s*\**\b(Framing|Subject|Expression|Action|Setting|Lighting|Style|Camera|Dialogue|Motion)"
    r"\**:\**[ \t]*")


def extract_image_prompts(md_text: str) -> List[dict]:
    """Split a Step 5 file into scenes: {scene, title, slot, raw prompt block,
    subjects (names on the Characters/Objects lines, None without such lines)}."""
    matches = list(SCENE_HEADING_RE.finditer(md_text))
    scenes: List[dict] = []
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(md_text)
        block = md_text[m.end():end]
        fenced = re.search(r"```[a-zA-Z0-9_-]*[ \t]*\n(.*?)```", block, re.S)
        names = [label_value(block, "Characters"), label_value(block, "Objects")]
        scenes.append({
            "scene": int(m.group(1)), "title": m.group(2).strip(),
            "slot": label_value(block, "Slot"),
            # one field per line, even when the model ran them together
            "raw": PROMPT_FIELD_RE.sub(
                r"\n\1: ", fenced.group(1) if fenced else block).strip(),
            "fenced": bool(fenced and fenced.group(1).strip()),
            "has_characters": names[0].strip(" .*").lower() not in ("", "none"),
            "subjects": ([n.strip(" .*") for part in names
                          for n in re.split(r"[,;]", part)
                          if n.strip(" .*") and n.strip(" .*").lower() != "none"]
                         if any(names) else None),
        })
    return scenes


def build_image_prompt(raw: str, max_chars: int = IMAGE_PROMPT_MAX_CHARS,
                       template: str = "", **values: object) -> str:
    """Convert a video prompt into a still-image prompt.

    Drops configured metadata lines (IMAGE_PROMPT_DROP_FIELDS plus Slot/Narration)
    - a static frame cannot show camera movement or spoken words - optionally
    wraps it in one of the scene prompts of prompts.py, and
    enforces the model's hard character limit at a line/sentence boundary.
    """
    lines: List[str] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("```"):
            continue
        s = s.replace("**", "")
        low = s.lower().lstrip("- ")
        if IMAGE_PROMPT_DROP_FIELDS and low.startswith(IMAGE_PROMPT_DROP_FIELDS):
            continue
        if low.rstrip(". ") == "expression: none":
            continue
        if low.startswith(("slot:", "narration:", "characters:", "objects:",
                           "generate", "###", "##", "---")):
            continue
        lines.append(s)
    body = "\n".join(lines).strip()
    # template: SCENE_IMAGE or SCENE_WITHOUT_SHEETS from prompts.py
    prompt = fill(template, getattr(P, f"{template}_PROMPT"), {
        **getattr(P, f"{template}_VARIABLES"), **values, "scene": body}) if template else body
    prompt = prompt.strip()
    ending = IMAGE_ENDING
    if re.search(r"^expression:", body, re.M | re.I):      # somebody is in the picture
        ending = P.PEOPLE_STYLE.strip() + " " + ending
    max_chars -= len(ending) + 2              # the suffix always fits
    if len(prompt) > max_chars:
        cut = prompt[:max_chars]
        prompt = cut
        for sep in ("\n", ". "):
            idx = cut.rfind(sep)
            if idx > int(max_chars * 0.6):
                prompt = cut[:idx].rstrip(" ,;:")
                break
        else:
            prompt = cut.rsplit(" ", 1)[0].rstrip(" ,;:")
    if ending:
        prompt = prompt.rstrip(" ,.") + ". " + ending
    return prompt


class ImageRefRejected(RuntimeError):
    """Moderation/policy rejection of a single image (not fatal)."""


def _multipart_body(fields: Dict[str, str],
                    files: List[Tuple[str, str, bytes]]) -> Tuple[bytes, str]:
    """Build a multipart/form-data body without external dependencies."""
    boundary = "----ytp" + uuid.uuid4().hex
    chunks: List[bytes] = []
    for key, value in fields.items():
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'
            f"{value}\r\n".encode("utf-8"))
    for field_name, filename, data in files:
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field_name}"; '
            f'filename="{filename}"\r\nContent-Type: image/jpeg\r\n\r\n'.encode("utf-8")
            + data + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), boundary


def shrink_reference(data: bytes) -> bytes:
    """The API only accepts reference images smaller than 512x512."""
    from PIL import Image
    with Image.open(io.BytesIO(data)) as img:
        img = img.convert("RGB")
        img.thumbnail((REFERENCE_MAX_PIXELS, REFERENCE_MAX_PIXELS))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=95)
    return out.getvalue()


def check_image_bytes(data: bytes) -> bytes:
    if len(data) < IMAGE_MIN_BYTES:
        raise RuntimeError(f"image suspiciously small ({len(data)} bytes)")
    if not (data[:2] == b"\xff\xd8" or data[:8] == b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("response is not a JPEG/PNG image")
    return data


def image_model_label() -> str:
    if IMAGE_PROVIDER == "fal":
        w, h, _ = FAL_SIZES[IMAGE_QUALITY]
        return f"fal.ai {FAL_EDIT_MODEL} ({IMAGE_QUALITY}, {w}x{h})"
    return f"Cloudflare {IMAGE_REFERENCE_MODEL}"


def _fal_call(url: str, body: Optional[dict] = None, method: str = "GET") -> dict:
    """One authenticated call to fal's queue; errors become our exception types."""
    if not url.startswith("https://queue.fal.run/"):    # the key goes nowhere else
        raise RuntimeError(f"unexpected fal.ai address: {url[:100]}")
    req = urllib.request.Request(
        url, method=method, data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Key {FAL_KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=IMAGE_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:600]
        low = detail.lower()
        if exc.code in (401, 402, 403) or "exhausted balance" in low:
            raise ImageGenConfigError(
                f"fal.ai refused the request (HTTP {exc.code}: key or balance). Finished "
                f"work is kept; run the same command to continue. {detail}") from exc
        if exc.code == 404:
            raise ImageGenConfigError(f"fal.ai HTTP 404 - check the model name: {detail}") from exc
        if "content_policy_violation" in low:
            raise ImageRefRejected(f"HTTP {exc.code}: {detail}") from exc
        if exc.code in (408, 429) or exc.code >= 500:
            raise ConnectionError(f"HTTP {exc.code}: {detail}") from exc     # retryable
        raise RuntimeError(f"fal.ai HTTP {exc.code}: {detail}") from exc


def _fal_wait(job: dict, what: str = "image", seconds: float = FAL_WAIT_SECONDS,
              fetch: bool = True) -> dict:
    """Wait for a submitted request. It is already paid for, so connection
    problems are waited out instead of submitting it again."""
    deadline = time.monotonic() + seconds
    problem = "still queued"
    while time.monotonic() < deadline:
        try:
            if _fal_call(job["status_url"]).get("status") == "COMPLETED":
                break
        except OSError as exc:
            problem = str(exc)
        time.sleep(1.0)
    else:
        with contextlib.suppress(Exception):
            _fal_call(job["cancel_url"], method="PUT")
        raise RuntimeError(f"fal.ai gave no {what} within {seconds:.0f}s ({problem})")
    return _fal_call(job["response_url"]) if fetch else {}


FAL_USAGE = {"requests": 0}               # accepted (billable) requests this run


def _post_fal(prompt: str,
              reference_images: Optional[List[Tuple[str, bytes]]] = None, quality: str = "") -> bytes:
    """One image from fal.ai FLUX.3 klein through its queue."""
    width, height, price = FAL_SIZES[quality or IMAGE_QUALITY]
    body: Dict[str, Any] = {
        "prompt": prompt, "num_images": 1, "output_format": "jpeg",
        "image_size": {"width": width, "height": height},
        "enable_prompt_expansion": FAL_PROMPT_EXPANSION,
        "enable_safety_checker": True,
        "sync_mode": True}                   # image in the reply, not kept online
    if IMAGE_SEED is not None:
        body["seed"] = int(IMAGE_SEED)
    model = FAL_TEXT_MODEL
    if reference_images:
        model = FAL_EDIT_MODEL
        body["image_urls"] = [
            f"data:image/{'png' if data[:4] == bytes([137, 80, 78, 71]) else 'jpeg'};base64,"
            + base64.b64encode(data).decode("ascii") for _, data in reference_images]
    delay = 2.0
    for attempt in range(1, IMAGE_RETRIES + 1):
        try:
            SPEND.pay("pictures", price)
            try:
                job = _fal_call(f"https://queue.fal.run/{model}", body, "POST")
            except Exception:
                SPEND.add("pictures", -price)            # refused: not charged
                raise
            FAL_USAGE["requests"] += 1
            result = _fal_wait(job)
            if any(result.get("has_nsfw_concepts") or []):
                raise ImageRefRejected("fal.ai's safety checker blanked the image")
            url = ((result.get("images") or [{}])[0] or {}).get("url") or ""
            if url.startswith("data:"):
                return check_image_bytes(base64.b64decode(url.partition(",")[2]))
            if not url.startswith("https://"):
                raise RuntimeError(f"fal.ai response contained no image: {str(result)[:300]}")
            with urllib.request.urlopen(urllib.request.Request(url),
                                        timeout=IMAGE_TIMEOUT) as resp:
                return check_image_bytes(resp.read())
        except OSError as exc:               # network trouble, HTTP 408/429/5xx
            if attempt == IMAGE_RETRIES:
                raise RuntimeError(f"image request failed after {attempt} attempts: "
                                   f"{exc}") from exc
            log.debug("Image request attempt %d/%d failed (%s) -> retrying in %.0fs",
                      attempt, IMAGE_RETRIES, str(exc)[:160], delay)
            time.sleep(delay)
            delay *= 2
    raise AssertionError("unreachable")


def _post_cloudflare(model: str, prompt: str,
                     reference_images: Optional[List[Tuple[str, bytes]]] = None) -> bytes:
    """One image request to Workers AI with retry/backoff.

    FLUX.2 always takes multipart form-data (even without images), 16:9 sizes
    and references as input_image_0..3. FLUX.1 schnell takes JSON with only
    prompt and steps.
    """
    url = (f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}"
           f"/ai/run/{model}")
    headers = {"Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}"}
    if "flux-2" in model:
        fields: Dict[str, str] = {"prompt": prompt, "width": str(IMAGE_WIDTH),
                                  "height": str(IMAGE_HEIGHT)}
        if IMAGE_SEED is not None:
            fields["seed"] = str(int(IMAGE_SEED))
        body, boundary = _multipart_body(
            fields, [(f"input_image_{i}", f"reference_{i}.jpg", shrink_reference(data))
                     for i, (_, data) in enumerate((reference_images or [])[:4])])
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    else:
        body = json.dumps({"prompt": prompt, "steps": IMAGE_STEPS}).encode("utf-8")
        headers["Content-Type"] = "application/json"
    delay = 2.0
    last_err: Optional[Exception] = None
    for attempt in range(1, IMAGE_RETRIES + 1):
        req = urllib.request.Request(url, data=body, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=IMAGE_TIMEOUT) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            if not payload.get("success"):
                errs = payload.get("errors") or []
                msg = "; ".join(str(e.get("message", e)) for e in errs) or "unknown"
                low = msg.lower()
                if ("flagged" in low or "moderation" in low
                        or any(e.get("code") == 3030 for e in errs)):
                    raise ImageRefRejected(msg)
                raise ImageGenConfigError(f"Cloudflare rejected the request: {msg}")
            b64 = (payload.get("result") or {}).get("image")
            if not b64:
                raise RuntimeError(
                    f"Cloudflare response contained no image: {str(payload)[:300]}")
            return check_image_bytes(base64.b64decode(b64))
        except ImageGenConfigError:
            raise  # auth/account/payload problems do not benefit from retries
        except ImageRefRejected:
            raise  # moderation rejections are per-image; caller handles fallback
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            # the live API sends this message without the documented code 3036
            if (re.search(r'"code":\s*3036\b', detail)
                    or "daily free allocation" in detail.lower()):
                raise ImageGenConfigError(
                    "Cloudflare's daily free allocation is used up. Finished images "
                    "are kept: run the same command tomorrow, or upgrade the plan."
                ) from exc
            if exc.code in (401, 403, 404, 410):
                raise ImageGenConfigError(
                    f"Cloudflare HTTP {exc.code} - check the token, the account id and "
                    f"the model {model}: {detail}") from exc
            if exc.code in (408, 429) or exc.code >= 500:
                last_err = RuntimeError(f"HTTP {exc.code}: {detail}")
                retry_after = None
                try:
                    retry_after = float((exc.headers or {}).get("retry-after"))
                except (TypeError, ValueError, AttributeError):
                    pass
                wait = min(retry_after or delay, 120.0)
            else:
                if any(k in detail.lower() for k in ("flagged", "moderation", "nsfw")) or '"code":3030' in detail.replace(" ", ""):
                    raise ImageRefRejected(f"HTTP {exc.code}: {detail}") from exc
                raise RuntimeError(f"Cloudflare HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            wait = min(delay, 60.0)
        except Exception as exc:  # JSON/base64/size/magic failures -> retry once
            last_err = exc
            wait = min(delay, 60.0)
        if attempt == IMAGE_RETRIES:
            break
        log.debug("Image request attempt %d/%d failed (%s) -> retrying in %.1fs",
                  attempt, IMAGE_RETRIES, str(last_err)[:160], wait)
        time.sleep(wait)
        delay *= 2
    raise RuntimeError(f"image request failed after {IMAGE_RETRIES} attempts: {last_err}")


def soften_prompt(prompt: str) -> str:
    """Last resort after a moderation rejection: scenery and style only."""
    kept = [line for line in prompt.splitlines()
            if line.lower().startswith(("setting:", "lighting:", "style:"))]
    return "\n".join(kept + [P.SCENERY_ONLY_PROMPT.strip() + " " + IMAGE_ENDING]) if kept else ""


def render_image(prompt: str,
                 reference_images: Optional[List[Tuple[str, bytes]]] = None,
                 fallback_prompt: Optional[str] = None,
                 allow_scenery: bool = False, quality: str = "") -> Tuple[bytes, str]:
    """Render one image; returns (bytes, how it was made).

    Order: main model with references -> main model, text only -> fallback model
    (Cloudflare only) -> (scenes only) scenery without characters. fallback_prompt describes the
    characters in words for the attempts that cannot see the references.
    """
    text_prompt = fallback_prompt or prompt
    attempts = []
    if reference_images and IMAGE_REFERENCE_MODE in ("auto", "image"):
        attempts.append(("reference-guided", IMAGE_REFERENCE_MODEL, prompt, reference_images))
    attempts.append(("text", IMAGE_REFERENCE_MODEL, text_prompt, None))
    if IMAGE_PROVIDER == "cloudflare":
        attempts.append(("text-fallback-model", IMAGE_MODEL, text_prompt, None))
    if allow_scenery and soften_prompt(text_prompt):
        attempts.append(("scenery", IMAGE_REFERENCE_MODEL, soften_prompt(text_prompt), None))
    last: Optional[Exception] = None
    for how, model, text, images in attempts:
        try:
            if IMAGE_PROVIDER == "fal":
                return _post_fal(text, images, quality), how
            return _post_cloudflare(model, text, images), how
        except ImageGenConfigError:
            raise
        except RuntimeError as exc:          # includes moderation rejections
            last = exc
            log.warning("Render attempt '%s' failed: %s", how, str(exc)[:180])
    raise RuntimeError(f"every render attempt failed, last error: {last}")


def _write_image_index(out_dir: Path, records: List[dict], limit_label: str,
                       scene_map: Dict[int, dict]) -> None:
    """Write images/index.md: gallery table + the exact prompts sent."""
    lines = [
        "# Step 9 - Scene Images\n",
        f"> Generated: {now_iso()}  \n"
        f"> Model: {image_model_label()} (references: {IMAGE_REFERENCE_MODE})  \n"
        f"> Scene limit: {limit_label}  \n"
        f"> Records: {len(records)}\n",
        "\n---\n\n## Gallery\n",
        "| Scene | Title | Slot | Image | Size | Dimensions | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in records:
        fname = r.get("file")
        img = f"[{fname}](images/{fname})" if fname else "-"
        size = f"{r['bytes'] // 1024} KB" if r.get("bytes") else "-"
        dims = "x".join(str(d) for d in r["dimensions"]) if r.get("dimensions") else "-"
        lines.append(f"| {r.get('scene')} | {r.get('title', '')} | {r.get('slot', '')} "
                     f"| {img} | {size} | {dims} | {r.get('status')} |")
    lines.append("\n---\n\n## Prompts sent to the image model\n")
    for r in records:
        sc = scene_map.get(r.get("scene"))
        if not sc:
            continue
        lines.append(f"\n### Scene {sc['scene']} - {sc['title']}\n\n"
                     f"```\n{build_image_prompt(sc['raw'])}\n```\n")
    write_atomic(out_dir / "09_scene_images.md", "\n".join(lines) + "\n")


def _slugify(name: str) -> str:
    """ASCII file name; names in other scripts get a stable hash."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:48]
    if any(ord(c) > 127 for c in name):
        slug = (slug + "_" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]).strip("_")
    return slug


def extract_character_references(md_text: str) -> List[dict]:
    """Parse Step 4 into [{name, aliases, slug, kind, prompt}]."""
    heads = list(re.finditer(
        r"^#{2,5}[ \t]*\**[ \t]*(Character|Object|Place)[ \t]*:[ \t]*(.+?)[ \t]*\**[ \t]*$",
        md_text, re.M | re.I))
    refs: List[dict] = []
    seen = set()
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(md_text)
        block = md_text[m.end():end]
        marker = re.search(re.escape(REFERENCE_PROMPT_MARKER), block, re.I)
        if not marker:
            continue
        rest = block[marker.end():]
        fenced = re.search(r"```[a-zA-Z0-9_-]*[ \t]*\n(.*?)```", rest, re.S)
        prompt = (fenced.group(1) if fenced
                  else rest.strip("* \n").split("\n\n")[0])
        prompt = re.sub(r"\s+", " ", prompt).strip()
        # "Krishna (Kanha)" -> name Krishna, alias Kanha
        full = m.group(2).replace("*", "").strip()
        name = re.sub(r"\s*\([^)]*\)\s*$", "", full).strip() or full
        slug = _slugify(name)
        if not prompt or not slug or slug in seen:
            continue
        seen.add(slug)
        aliases = [a.strip(" .*") for a in re.split(r"[,;/]", label_value(block, "Aliases"))]
        inner = re.search(r"\(([^)]*)\)\s*$", full)
        aliases += [full] + ([inner.group(1)] if inner else [])
        refs.append({"name": name, "slug": slug, "kind": m.group(1).lower(),
                     "prompt": prompt, "same_as": label_value(block, "Same person as").strip(" .*"),
                     "aliases": [a for a in aliases
                                 if len(a) > 1 and a.lower() not in ("none", name.lower())]})
    plain = lambda s: re.sub(r"\s*\([^)]*\)\s*$", "", s).strip().casefold()
    people = {plain(r["name"]): r for r in refs if r["kind"] == "character"}
    for r in refs:                         # "" or the name of the sheet with the same face
        first = people.get(plain(r["same_as"])) if r["kind"] == "character" else None
        r["base"] = first["name"] if first and first is not r and refs.index(first) < refs.index(r) else ""
    first_of = {r["name"]: r["base"] for r in refs}
    for r in refs:
        while first_of.get(r["base"]):     # a third version is drawn from the first one too
            r["base"] = first_of[r["base"]]
    return refs


def sheet_prompt(ref: dict, from_base: bool = False) -> str:
    """What step 8 sends: the looks from step 4 inside the layout from prompts.py."""
    name = "SAME_PERSON_SHEET" if from_base else f"{ref['kind'].upper()}_SHEET"
    return fill(name, getattr(P, f"{name}_PROMPT"), {
        **getattr(P, f"{name}_VARIABLES"), "looks": ref["prompt"][:1500].strip()}).strip()


def condense_reference(ref_prompt: str, max_chars: int = 360) -> str:
    """Compact identity lock used when injecting references into scene prompts."""
    p = re.sub(r"\s+", " ", ref_prompt).strip()
    out = ""
    for sentence in re.split(r"(?<=[.!?])\s+", p):
        candidate = f"{out} {sentence}".strip()
        if len(candidate) > max_chars:
            break
        out = candidate
    return out or p[:max_chars].rstrip()


def match_reference_names(scene: dict, ref_lib: Dict[str, dict]) -> List[str]:
    """References a scene needs, characters before objects. Uses the scene's
    Characters/Objects lines; without them, searches the prompt text."""
    def key(text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", "", text)).strip().casefold()

    hits: List[str] = []
    if scene["subjects"] is not None:
        by_alias: Dict[str, str] = {}
        for n, r in ref_lib.items():       # shared by two forms: the first one keeps it
            for a in r["aliases"]:
                by_alias.setdefault(key(a), n)
        by_name = {key(r["name"]): n for n, r in ref_lib.items()}
        for subject in scene["subjects"]:
            hit = by_name.get(key(subject)) or by_alias.get(key(subject))
            if hit and hit not in hits:
                hits.append(hit)
    else:
        text = scene["raw"]
        # longest names first, so "Young Krishna" is not also read as "Krishna"
        for name in sorted(ref_lib, key=lambda n: -len(ref_lib[n]["name"])):
            pattern = r"(?<!\w)" + re.escape(ref_lib[name]["name"]) + r"(?!\w)"
            if re.search(pattern, text, re.I):
                hits.append(name)
                text = re.sub(pattern, " ", text, flags=re.I)
    hits.sort(key=lambda n: ref_lib[n]["kind"] != "character")     # stable sort
    return hits


def find_image(folder: Path, stem: str) -> Optional[Path]:
    for ext in ("jpg", "jpeg", "png"):
        if (folder / f"{stem}.{ext}").exists():
            return folder / f"{stem}.{ext}"
    return None


def run_reference_generation(out_dir: Path, force: bool = False,
                             previous_records: Optional[List[dict]] = None,
                             required: bool = False,
                             scenes: Optional[List[dict]] = None,
                             names: Optional[List[str]] = None) -> Optional[List[dict]]:
    """Render Step 4 reference sheets (characters + recurring objects).
    With scenes given, only the sheets those scenes will actually use.
    The sheets in names are rendered again.

    Scene rendering consumes these files as reference images. Returns the merged
    record list, None when a non-required prerequisite is missing, or raises
    ImageGenConfigError when required=True.
    """

    def bail(msg: str) -> Optional[List[dict]]:
        if required:
            raise ImageGenConfigError(msg)
        log.warning("Reference module skipped: %s", msg)
        return None

    if not IMAGE_REFERENCE_ENABLED:
        log.info("Reference sheets disabled (IMAGE_REFERENCE_ENABLED=False)")
        return None
    step4 = step_path(out_dir, STEPS_BY_NUMBER[4])
    text = read_step_file(step4) if step4.exists() else None
    if not text:
        return bail(f"step 4 output not found at {step4} - run step 4 first")
    refs = extract_character_references(text)
    if not REFERENCE_INCLUDE_OBJECTS:
        refs = [r for r in refs if r["kind"] == "character"]
    if not refs:
        return bail(f"no '### Character: Name' blocks parsed from {step4.name}")
    all_refs = refs
    all_names = {r["name"] for r in refs}
    redo = {n.strip().casefold() for n in names or [] if n.strip()}
    unknown = redo - {n.casefold() for n in all_names}
    if unknown:
        raise ImageGenConfigError(f"REDO_CHARACTERS: no character sheet called "
                                  f"{sorted(unknown)}; available: {', '.join(sorted(all_names))}")
    if scenes is not None:
        lib = {r["name"].upper(): r for r in refs}
        used = {n for sc in scenes
                for n in match_reference_names(sc, lib)[:IMAGE_MAX_REFERENCES]}
        used |= {lib[n]["base"].upper() for n in used if lib[n]["base"]}      # its face is needed
        skipped = [r["name"] for n, r in lib.items()
                   if n not in used and r["name"].casefold() not in redo]
        refs = [r for r in lib.values() if r["name"] not in skipped]
        if skipped:
            log.info("Not drawn, because no scene uses them: %s", ", ".join(skipped))

    ref_dir = sheets_dir(out_dir)
    ref_dir.mkdir(parents=True, exist_ok=True)
    cache = ArtifactCache(out_dir, "characters")
    log.debug("Reference module: %d sheet(s) to render (model=%s)",
              len(refs), image_model_label())
    records: List[dict] = []
    failures = 0

    def look(ref: dict, key: str, old: Optional[Path], mark: str,
             existing: Optional[bytes] = None) -> Tuple[bytes, str, dict]:
        def save(data: bytes) -> Path:
            path = ref_dir / f"{ref['slug']}.{'png' if data[:4] == bytes([137, 80, 78, 71]) else 'jpg'}"
            before = find_image(ref_dir, ref["slug"])
            if before:
                keep_backup(out_dir, before)
                if before != path:
                    before.unlink()               # same sheet, other format
            write_atomic(path, data)
            cache.store(path, mark)
            return path
        kind = ("character reference sheet: it shows one person several times on purpose, without a scene"
                if ref["kind"] == "character" else f"reference picture of one {ref['kind']}, without people")
        base = face_of(ref)
        if base:
            kind += (f". It shows the same person as the reference sheet of {ref['base']}: the face must be the "
                     "same, clothing and ornaments differ on purpose")
        return draw_checked(out_dir, key, old or ref_dir, kind, sheet_prompt(ref), sheet_prompt(ref, bool(base)),
                            save, references=base, names=[ref["base"]] if base else [], existing=existing,
                            fallback_prompt=sheet_prompt(ref))

    def face_of(ref: dict) -> List[Tuple[str, bytes]]:
        """The finished sheet of the same person, if this is a second version."""
        first = next((r for r in all_refs if r["name"] == ref["base"]), None) if ref["base"] else None
        path = find_image(ref_dir, first["slug"]) if first and IMAGE_REFERENCE_MODE in ("auto", "image") else None
        return [(path.name, path.read_bytes())] if path else []

    for ref in refs:
        key = f"Sheet {ref['name']}"
        base = face_of(ref)
        mark = fingerprint(sheet_prompt(ref, bool(base)), *(digest(d) for _, d in base))
        p = find_image(ref_dir, ref["slug"])
        if (p and not force and ref["name"].casefold() not in redo
                and cache.fresh(p, mark, IMAGE_MIN_BYTES)):
            if needs_check(out_dir, key, p, cache, mark):
                look(ref, key, p, mark, existing=p.read_bytes())
                p = find_image(ref_dir, ref["slug"]) or p
            log.debug("Reference %s: already done -> %s", ref["name"], p.name)
            records.append({
                "name": ref["name"], "kind": ref["kind"], "file": p.name,
                "status": "cached", "bytes": p.stat().st_size,
                "dimensions": list(image_dimensions(p.read_bytes()) or []) or None,
            })
            continue
        t0 = time.monotonic()
        try:
            data, how, seen = look(ref, key, p, mark)
        except ImageGenConfigError:
            raise
        except Exception as exc:
            failures += 1
            log.error("Reference %s FAILED: %s", ref["name"], str(exc)[:300])
            records.append({"name": ref["name"], "kind": ref["kind"],
                            "file": None, "status": "failed",
                            "error": str(exc)[:300]})
            continue
        fname = (find_image(ref_dir, ref["slug"]) or ref_dir / ref["slug"]).name
        dims = image_dimensions(data)
        elapsed = time.monotonic() - t0
        show("ok", "%s (%s) in %.0fs%s", ref["name"], ref["kind"], elapsed, verdict(seen))
        records.append({
            "name": ref["name"], "kind": ref["kind"], "file": fname,
            "status": "generated", "bytes": len(data),
            "dimensions": list(dims) if dims else None,
            "duration_sec": round(elapsed, 1), "render": how,
            "prompt_chars": len(sheet_prompt(ref)),
        })

    # Gallery + the exact prompts sent.
    rec_by_name = {r.get("name"): r for r in [*(previous_records or []), *records]}
    lines = [
        "# Step 8 - Character Sheets\n",
        f"> Generated: {now_iso()}  \n> Model: {image_model_label()}  \n"
        f"> Records: {len(all_refs)}\n",
        "\n---\n\n## Sheets\n",
        "| # | Subject | Kind | Image | Size | Dimensions | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, ref in enumerate(all_refs, 1):
        r = rec_by_name.get(ref["name"], {})
        fname = r.get("file")
        img = f"[{fname}](images/characters/{fname})" if fname else "-"
        size = f"{r['bytes'] // 1024} KB" if r.get("bytes") else "-"
        dims = "x".join(str(d) for d in r["dimensions"]) if r.get("dimensions") else "-"
        lines.append(f"| {i} | {ref['name']} | {ref['kind']} | {img} | {size} "
                     f"| {dims} | {r.get('status', '-')} |")
    lines.append("\n---\n\n## Image prompts (as sent)\n")
    for ref in all_refs:
        lines.append(f"\n### {ref['name']}\n\n```\n{sheet_prompt(ref, bool(face_of(ref)))}\n```\n")
    write_atomic(out_dir / "08_character_sheets.md", "\n".join(lines) + "\n")

    previous = {r.get("name"): r for r in (previous_records or [])}
    full = [{**previous.get(r["name"], {}), **r} if r["status"] == "cached" else r
            for r in records]
    done = {r["name"] for r in records}
    full += [r for n, r in previous.items() if n in all_names and n not in done]
    log.info("Sheets: %d ready, %d drawn now, %d failed",
             sum(1 for r in full if r.get("file")),
             sum(1 for r in records if r.get("status") == "generated"), failures)
    return full


def verdict(check: dict) -> str:
    if not check["checked"]:
        return ", not checked" if CHECK_PICTURES else ""
    return ", FAULTS REMAIN" if serious(check) else ", checked"


def note_pictures(entry: dict, records: Optional[List[dict]]) -> None:
    drawn = sum(r.get("status") == "generated" for r in records or [])
    entry["note"] = f"{sum(bool(r.get('file')) for r in records or [])} ready, {drawn} drawn now"
    if not drawn and not any(r.get("status") == "failed" for r in records or []):
        entry["status"] = "reused"


def select_scenes(scenes: List[dict], limit: Optional[int]) -> List[dict]:
    return scenes[:limit] if limit and limit > 0 else scenes


def reference_library(out_dir: Path) -> Dict[str, dict]:
    """Step 4 subjects: NAME -> {name, aliases, slug, kind, prompt, file}."""
    lib: Dict[str, dict] = {}
    for r in extract_character_references(
            read_step_file(step_path(out_dir, STEPS_BY_NUMBER[4])) or ""):
        if REFERENCE_INCLUDE_OBJECTS or r["kind"] == "character":
            r["file"] = find_image(sheets_dir(out_dir), r["slug"])
            lib[r["name"].upper()] = r
    return lib


def scene_request(sc: dict, ref_lib: Dict[str, dict]) -> dict:
    """What step 9 sends for one scene, and the mark of exactly these inputs."""
    matched = match_reference_names(sc, ref_lib)
    usable = [n for n in matched if ref_lib[n]["file"]][:IMAGE_MAX_REFERENCES]
    ref_files = ([(ref_lib[n]["file"].name, ref_lib[n]["file"].read_bytes()) for n in usable]
                 if IMAGE_REFERENCE_MODE in ("auto", "image") else [])
    # identity in words, for attempts that cannot see the reference sheets
    locks = ([condense_reference(ref_lib[n]["prompt"]) for n in matched[:2]]
             if IMAGE_REFERENCE_MODE != "off" else [])
    text_prompt = (build_image_prompt(sc["raw"], template="SCENE_WITHOUT_SHEETS",
                                      characters=" | ".join(filter(None, locks)))
                   if locks else build_image_prompt(sc["raw"]))
    prompt = text_prompt
    if ref_files:
        who = "; ".join(f"the {order} image shows {ref_lib[n]['name']}" for order, n
                        in zip(("first", "second", "third", "fourth", "fifth", "sixth"), usable))
        if sum(ref_lib[n]["kind"] == "character" for n in usable) > 1:
            who += ". " + getattr(P, "SEVERAL_PEOPLE", "")
        prompt = build_image_prompt(sc["raw"], template="SCENE_IMAGE", who=who.rstrip(". "))
    return {"matched": matched, "ref_files": ref_files, "prompt": prompt,
            "text_prompt": text_prompt,
            "mark": fingerprint(image_model_label(), prompt, text_prompt,
                                *(hashlib.sha256(d).hexdigest() for _, d in ref_files))}


def outdated_images(out_dir: Path) -> List[int]:
    """Scenes whose picture was drawn from other prompts, sheets or settings than today's."""
    lib, cache = reference_library(out_dir), ArtifactCache(out_dir, "images")
    old = []
    for sc in extract_image_prompts(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[5])) or ""):
        p = find_image(out_dir / "images", f"scene_{sc['scene']:03d}")
        if p and not cache.fresh(p, scene_request(sc, lib)["mark"], IMAGE_MIN_BYTES):
            old.append(sc["scene"])
    return old


def run_image_generation(out_dir: Path, limit: Optional[int] = None,
                         force: bool = False,
                         previous_records: Optional[List[dict]] = None,
                         required: bool = False,
                         redo: Optional[List[int]] = None,
                         ) -> Optional[List[dict]]:
    """Render still frames for the first N scenes of the Step 5 video prompts.

    Returns the merged record list (this run + earlier runs), or None when a
    non-required prerequisite is missing. Fatal problems raise
    ImageGenConfigError when required=True.
    """

    def bail(msg: str) -> Optional[List[dict]]:
        if required:
            raise ImageGenConfigError(msg)
        log.warning("Image module skipped: %s", msg)
        return None

    step5 = step_path(out_dir, STEPS_BY_NUMBER[5])
    text = read_step_file(step5) if step5.exists() else None
    if not text:
        return bail(f"step 5 output not found at {step5} - run step 5 first")
    scenes = extract_image_prompts(text)
    if not scenes:
        return bail(f"no '### Scene N' headings parsed from {step5.name}")

    selected = select_scenes(scenes, limit)
    unknown = sorted(set(redo or []) - {s["scene"] for s in scenes})
    if unknown:
        return bail(f"REDO_SCENES: there is no scene {unknown}")
    limit_label = "ALL" if len(selected) == len(scenes) else str(len(selected))
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    cache = ArtifactCache(out_dir, "images")

    # Scenes mentioning these subjects are rendered reference-guided (image
    # input) when sheets exist, or with a condensed text identity lock.
    ref_lib = reference_library(out_dir)
    if ref_lib:
        log.debug("Reference library: %d subject(s), %d with rendered sheet(s)",
                  len(ref_lib), sum(1 for r in ref_lib.values() if r["file"]))

    log.debug("Image module: %d scene(s) selected of %d parsed (model=%s, "
             "reference mode=%s)", len(selected), len(scenes), image_model_label(),
             IMAGE_REFERENCE_MODE)
    records: List[dict] = []
    failures = 0

    def look(sc: dict, key: str, old: Optional[Path], request: dict,
             existing: Optional[bytes] = None) -> Tuple[bytes, str, dict]:
        def save(data: bytes) -> Path:
            stem = f"scene_{sc['scene']:03d}"
            path = img_dir / f"{stem}.{'png' if data[:4] == bytes([137, 80, 78, 71]) else 'jpg'}"
            before = find_image(img_dir, stem)
            if before:
                keep_backup(out_dir, before)
                if before != path:
                    before.unlink()               # same scene, other format
            write_atomic(path, data)
            cache.store(path, request["mark"])
            return path
        names = [r["name"] for name, _ in request["ref_files"]
                 for r in ref_lib.values() if r["file"] and r["file"].name == name]
        return draw_checked(out_dir, key, old or img_dir, "scene picture", build_image_prompt(sc["raw"]),
                            request["prompt"], save, request["ref_files"], names, existing=existing,
                            fallback_prompt=request["text_prompt"], allow_scenery=True)

    for number, sc in enumerate(selected, 1):
        key = f"Scene {sc['scene']}"
        request = scene_request(sc, ref_lib)
        matched, prompt, mark = (request[k] for k in ("matched", "prompt", "mark"))
        p = find_image(img_dir, f"scene_{sc['scene']:03d}")
        if (p and not force and sc["scene"] not in (redo or [])
                and cache.fresh(p, mark, IMAGE_MIN_BYTES)):
            if needs_check(out_dir, key, p, cache, mark):
                look(sc, key, p, request, existing=p.read_bytes())
                p = find_image(img_dir, f"scene_{sc['scene']:03d}") or p
            log.debug("Image scene %d: already done -> %s", sc["scene"], p.name)
            records.append({
                "scene": sc["scene"], "title": sc["title"], "slot": sc["slot"],
                "file": p.name, "status": "cached", "bytes": p.stat().st_size,
                "dimensions": list(image_dimensions(p.read_bytes()) or []) or None,
            })
            continue

        t0 = time.monotonic()
        try:
            data, how, seen = look(sc, key, p, request)
        except ImageGenConfigError:
            raise
        except Exception as exc:
            failures += 1
            log.error("Image scene %d FAILED: %s", sc["scene"], str(exc)[:300])
            if p and not cache.fresh(p, mark, IMAGE_MIN_BYTES):
                keep_backup(out_dir, p)       # it shows an older version of this scene
                p.unlink()
            records.append({
                "scene": sc["scene"], "title": sc["title"], "slot": sc["slot"],
                "file": None, "status": "failed", "error": str(exc)[:300],
                "prompt_chars": len(prompt), "references": matched,
            })
            continue

        fname = (find_image(img_dir, f"scene_{sc['scene']:03d}") or img_dir / "?").name
        dims = image_dimensions(data)
        elapsed = time.monotonic() - t0
        show("ok", "%s scene %d: %s, %.0fs%s", f"[{number}/{len(selected)}]", sc["scene"],
             shorten(sc["title"], 45), elapsed, verdict(seen))
        records.append({
            "scene": sc["scene"], "title": sc["title"], "slot": sc["slot"],
            "file": fname, "status": "generated", "bytes": len(data),
            "dimensions": list(dims) if dims else None,
            "duration_sec": round(elapsed, 1),
            "render": how, "prompt_chars": len(prompt), "references": matched,
        })

    # keep earlier records of scenes that still exist in the story
    known = {s["scene"] for s in scenes}
    merged: Dict[int, dict] = {r["scene"]: r for r in (previous_records or [])
                               if r.get("scene") in known}
    for r in records:
        # cached records carry fewer fields: keep how the file was produced
        merged[r["scene"]] = ({**merged.get(r["scene"], {}), **r}
                              if r["status"] == "cached" else r)
    full = [merged[k] for k in sorted(merged)]
    _write_image_index(out_dir, full, limit_label, {s["scene"]: s for s in scenes})
    log.info("Pictures: %d ready, %d drawn now, %d failed",
             sum(1 for r in full if r.get("file")),
             sum(1 for r in records if r.get("status") == "generated"), failures)
    return full


def failed_images(records: Optional[List[dict]]) -> bool:
    failed = [r.get("scene") or r.get("name") for r in records or []
              if r.get("status") == "failed"]
    if failed:
        log.error("%d image(s) failed: %s", len(failed), failed)
    return bool(failed)


def run_sheets(out_dir: Path, overwrite: bool, entry: dict) -> Optional[bool]:
    """Step 8: draw the character sheets that the scenes use. False = single ones failed,
    None = stopped."""
    manifest = load_manifest(out_dir)
    text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[5]))
    try:
        records = run_reference_generation(
            out_dir, force=overwrite, required=True, names=REDO_CHARACTERS,
            previous_records=manifest.get("character_references", []),
            scenes=select_scenes(extract_image_prompts(text), PREVIEW_SCENES) if text else None)
    except ImageGenConfigError as exc:
        log.error("Step 8 stopped: %s", exc)
        return None
    manifest["character_references"] = records or []
    save_manifest(out_dir, manifest)
    note_pictures(entry, records)
    return not failed_images(records)


def run_scenes(out_dir: Path, overwrite: bool, sheets_ran: bool, entry: dict) -> Optional[bool]:
    """Step 9: draw one image per scene, using the character sheets. False = single ones
    failed, None = stopped."""
    manifest = load_manifest(out_dir)
    try:
        if not sheets_ran and IMAGE_REFERENCE_ENABLED:
            scenes = select_scenes(extract_image_prompts(
                read_step_file(step_path(out_dir, STEPS_BY_NUMBER[5])) or ""), PREVIEW_SCENES)
            lib = {r["name"].upper(): r for r in extract_character_references(
                       read_step_file(step_path(out_dir, STEPS_BY_NUMBER[4])) or "")
                   if REFERENCE_INCLUDE_OBJECTS or r["kind"] == "character"}
            absent = sorted({lib[n]["name"] for sc in scenes
                             for n in match_reference_names(sc, lib)[:IMAGE_MAX_REFERENCES]
                             if not find_image(sheets_dir(out_dir), lib[n]["slug"])})
            if absent:
                raise ImageGenConfigError("these character sheets do not exist yet, turn on "
                                          f"STEP_8_CHARACTER_SHEETS: {', '.join(absent)}")
        records = run_image_generation(out_dir, limit=PREVIEW_SCENES, force=overwrite,
                                       previous_records=manifest.get("images", []),
                                       required=True, redo=REDO_SCENES)
    except ImageGenConfigError as exc:
        log.error("Step 9 stopped: %s", exc)
        return None
    manifest["images"] = records or []
    save_manifest(out_dir, manifest)
    note_pictures(entry, records)
    return not failed_images(records)


# NARRATION AUDIO MODULE (ElevenLabs text-to-speech)
# Turns each Step 2 narration section into an MP3 voiceover file.


class AudioGenConfigError(RuntimeError):
    """Configuration problem that prevents the audio module from running."""


def _mp3_duration(path: Path) -> Optional[float]:
    try:
        from mutagen.mp3 import MP3
        return round(float(MP3(str(path)).info.length), 3)
    except Exception:
        return None


def _write_audio_index(out_dir: Path, records: List[dict]) -> None:
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Step 10 - Voice", "",
        f"> Generated: {now_iso()}  ",
        f"> Model: {ELEVENLABS_MODEL_ID}  ",
        f"> Voice: {ELEVENLABS_VOICE_ID}  ",
        f"> Format: {ELEVENLABS_OUTPUT_FORMAT}  ",
        f"> Sections: {len(records)}", "",
        "| # | Section | Timecode | File | Duration | Size | Chars | Status |",
        "|---|---------|----------|------|----------|------|-------|--------|",
    ]
    for r in records:
        dur = r.get("duration_sec")
        lines.append(
            f"| {r.get('section')} | {r.get('title')} | {r.get('timecode')} | "
            f"`{r.get('file')}` | "
            f"{f'{int(dur // 60)}:{dur % 60:04.1f}' if dur else '-'} | "
            f"{(r.get('bytes') or 0) / 1024:.0f} KB | {r.get('chars')} | "
            f"{r.get('status')} |")
    write_atomic(out_dir / "10_voice.md", "\n".join(lines) + "\n")


def split_for_tts(text: str, limit: int) -> List[str]:
    """Split at sentence ends so that every request respects the model limit."""
    chunks: List[str] = []
    while len(text) > limit:
        window = text[:limit]
        cuts = [m.end() for m in re.finditer(r"[.!?…।॥؟۔]['\"”’»]*\s|[。！？]", window)]
        at = (cuts[-1] if cuts and cuts[-1] > limit // 3
              else window.rfind(" ") + 1 or limit)
        chunks.append(text[:at].strip())
        text = text[at:].strip()
    return chunks + ([text] if text else [])


def tts_request(client, text: str) -> Tuple[bytes, Optional[dict]]:
    """One TTS call with retries; returns (audio, character timings or None)."""
    params = {"voice_id": ELEVENLABS_VOICE_ID, "text": text,
              "model_id": ELEVENLABS_MODEL_ID,
              "output_format": ELEVENLABS_OUTPUT_FORMAT}
    if TTS_LANGUAGE_CODE:
        params["language_code"] = TTS_LANGUAGE_CODE
    timed = True
    failures = 0
    while True:
        try:
            if timed:
                resp = client.text_to_speech.convert_with_timestamps(**params)
                al = resp.alignment
                timing = None
                if al and "".join(al.characters) == text:
                    timing = {"starts": list(al.character_start_times_seconds),
                              "ends": list(al.character_end_times_seconds)}
                data = base64.b64decode(resp.audio_base_64)
            else:
                stream = client.text_to_speech.convert(**params)
                data = (bytes(stream) if isinstance(stream, (bytes, bytearray))
                        else b"".join(stream))
                timing = None
            if len(data) < AUDIO_MIN_BYTES:
                raise RuntimeError(f"audio too small ({len(data)} bytes)")
            return data, timing
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if status in (401, 402, 403):
                raise AudioGenConfigError(
                    f"ElevenLabs refused the request (HTTP {status}: key, plan or "
                    f"credits): {str(exc)[:300]}") from exc
            if status in (400, 404, 405, 422):
                if not timed:
                    raise AudioGenConfigError(
                        f"ElevenLabs rejected the request (HTTP {status}) - check voice "
                        f"and model: {str(exc)[:300]}") from exc
                log.warning("Audio: no timestamps for model %s (HTTP %s) -> plain "
                            "speech request", ELEVENLABS_MODEL_ID, status)
                timed = False
                continue
            failures += 1
            if failures >= AUDIO_RETRIES:
                raise
            delay = min(2 ** failures, 20)
            log.warning("Audio request failed (%s); retrying in %ss",
                        str(exc)[:160], delay)
            time.sleep(delay)


def voice_usd(credits: float) -> float:
    return credits * ELEVENLABS_USD_PER_1000 / 1000


def respell(text: str) -> Tuple[str, List[Tuple[int, int, int, int]]]:
    """The text as the voice should read it (PRONUNCIATION in prompts.py), and the changed
    places as (start, end) in the script and (start, end) in the spoken text."""
    words = getattr(P, "PRONUNCIATION", {})
    said, places, last = "", [], 0

    def inside(ch: str) -> bool:                    # letters and vowel signs of any script
        return unicodedata.category(ch)[0] in "LM"
    if words:
        for m in re.finditer("|".join(map(re.escape, sorted(words, key=len, reverse=True))), text):
            if m.start() and inside(text[m.start() - 1]) or m.end() < len(text) and inside(text[m.end()]):
                continue                            # only a part of a longer word
            said += text[last:m.start()]
            places.append((m.start(), m.end(), len(said), len(said) + len(words[m.group()])))
            said, last = said + words[m.group()], m.end()
    return said + text[last:], places


def script_timing(timing: Optional[dict], text: str, places: List[Tuple[int, int, int, int]]) -> Optional[dict]:
    """Timings of the respelled text, moved back to the letters of the script."""
    if timing is None or not places:
        return timing
    where: List[int] = []
    last = at = 0
    for a, b, c, d in places:
        where += range(at, c)
        where += [c + (d - c) * i // (b - a) for i in range(b - a)]
        last, at = b, d
    where += range(at, at + len(text) - last)
    ends = [timing["ends"][i] for i in where]
    for a, b, _, d in places:
        ends[b - 1] = timing["ends"][d - 1]
    return {"starts": [timing["starts"][i] for i in where], "ends": ends}


def voice_mark(text: str) -> str:
    said = respell(text)[0]
    return fingerprint(text, ELEVENLABS_VOICE_ID, ELEVENLABS_MODEL_ID, ELEVENLABS_OUTPUT_FORMAT,
                       TTS_LANGUAGE_CODE, *([said] if said != text else []))


def read_pcm(path: Path, rate: int = VOICE_RATE) -> bytes:
    """The sound of a file, decoded to 16 bit mono."""
    proc = run_tool([find_tool("ffmpeg"), "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate),
                     "-f", "s16le", "-"], capture_output=True)
    if proc.returncode or not proc.stdout:
        raise RuntimeError(f"cannot decode {path.name}: " + proc.stderr.decode("utf-8", "replace")[-300:])
    return proc.stdout


def synthesize(client, text: str, path: Path) -> None:
    """Write one section's audio and its timing sidecar (same name, .json). A long section is
    recorded in parts, which are joined as decoded sound: MP3 parts have silent padding."""
    limit = TTS_CHAR_LIMITS.get(ELEVENLABS_MODEL_ID, TTS_DEFAULT_CHAR_LIMIT)
    chunks = split_for_tts(text, limit)
    audio = b""
    starts: Optional[List[float]] = []
    ends: List[float] = []
    offset, spoken = 0.0, ""
    for chunk in chunks:
        said, places = respell(chunk)
        price = voice_usd(len(said))
        SPEND.pay("voice", price)
        try:
            data, timing = tts_request(client, said)
        except Exception:
            SPEND.add("voice", -price)
            raise
        timing = script_timing(timing, chunk, places)
        if spoken:                       # the joining space
            spoken += " "
            if starts is not None:
                starts.append(offset)
                ends.append(offset)
        spoken += chunk
        if timing is None or starts is None:
            starts = None
        else:
            starts += [offset + t for t in timing["starts"]]
            ends += [offset + t for t in timing["ends"]]
        part = path.with_name(path.name + ".part")
        if len(chunks) == 1:
            audio = data
            continue
        part.write_bytes(data)
        try:
            pcm = read_pcm(part)
        finally:
            part.unlink()
        offset += len(pcm) / 2 / VOICE_RATE
        audio += pcm
    if len(chunks) > 1:
        whole = path.with_name(path.stem + ".joined.mp3")
        proc = run_tool([find_tool("ffmpeg"), "-v", "error", "-y", "-f", "s16le", "-ar", str(VOICE_RATE), "-ac", "1",
                         "-i", "-", "-b:a", "128k", str(whole)], input=audio, capture_output=True)
        if proc.returncode:
            raise RuntimeError("cannot join the recorded parts: " + proc.stderr.decode("utf-8", "replace")[-300:])
        audio = whole.read_bytes()
        whole.unlink()
    write_atomic(path.with_suffix(".json"), json.dumps(
        {"text": spoken, "starts": starts, "ends": ends if starts is not None else None},
        ensure_ascii=False))
    write_atomic(path, audio)


def run_audio_generation(out_dir: Path, *, force: bool = False,
                         previous_records: Optional[List[dict]] = None,
                         required: bool = True) -> List[dict]:
    """Render one MP3 per Step 2 narration section (cached unless force)."""
    narration = out_dir / "02_narration_script.md"
    if not narration.exists():
        msg = f"{narration.name} not found - run the text steps first"
        if required:
            raise AudioGenConfigError(msg)
        log.warning("Audio module skipped: %s", msg)
        return []
    try:
        from elevenlabs.client import ElevenLabs
    except ImportError as exc:
        msg = f"ElevenLabs SDK not installed (pip install elevenlabs): {exc}"
        if required:
            raise AudioGenConfigError(msg)
        log.error("Audio module skipped: %s", msg)
        return []

    sections = parse_narration_sections(read_step_file(narration) or "")
    if not sections:
        msg = "no narration sections found in step 2 output"
        if required:
            raise AudioGenConfigError(msg)
        log.warning("Audio module skipped: %s", msg)
        return []

    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    cache = ArtifactCache(out_dir, "audio")
    log.debug("Audio module: %d section(s) to render (model=%s, voice=%s)",
             len(sections), ELEVENLABS_MODEL_ID, ELEVENLABS_VOICE_ID)

    prev_by_sec = {r.get("section"): r for r in (previous_records or [])
                   if isinstance(r, dict) and r.get("section") is not None}
    client = ElevenLabs(api_key=ELEVENLABS_API_KEY, timeout=ELEVENLABS_TIMEOUT)
    audio_ext = ELEVENLABS_OUTPUT_FORMAT.split("_")[0]   # mp3_44100_128 -> mp3
    records: List[dict] = []
    for sec in sections:
        rel = f"audio/narration_{sec['section']:02d}.{audio_ext}"
        path = out_dir / rel
        mark = voice_mark(sec["text"])
        if not force and cache.fresh(path, mark, AUDIO_MIN_BYTES):
            rec = {**prev_by_sec.get(sec["section"], {}),
                   "section": sec["section"], "title": sec["title"],
                   "timecode": sec["timecode"], "file": rel,
                   "bytes": path.stat().st_size, "chars": sec["chars"],
                   "duration_sec": _mp3_duration(path),
                   "model": ELEVENLABS_MODEL_ID, "voice_id": ELEVENLABS_VOICE_ID,
                   "format": ELEVENLABS_OUTPUT_FORMAT, "status": "cached"}
            records.append(rec)
            log.debug("Audio %02d: cached -> %s", sec["section"], path.name)
            continue
        t0 = time.monotonic()
        try:
            synthesize(client, sec["text"], path)
            cache.store(path, mark)
            record_asset(out_dir, path, model=ELEVENLABS_MODEL_ID, voice=ELEVENLABS_VOICE_ID,
                         prompt=respell(sec["text"])[0], settings={"format": ELEVENLABS_OUTPUT_FORMAT,
                                                                   "language": TTS_LANGUAGE_CODE})
            size = path.stat().st_size
            elapsed = time.monotonic() - t0
            rec = {"section": sec["section"], "title": sec["title"],
                   "timecode": sec["timecode"], "file": rel,
                   "bytes": size, "chars": sec["chars"],
                   "billable_characters": sec["chars"],  # ElevenLabs bills per char
                   "duration_sec": _mp3_duration(path),
                   "model": ELEVENLABS_MODEL_ID, "voice_id": ELEVENLABS_VOICE_ID,
                   "format": ELEVENLABS_OUTPUT_FORMAT, "status": "generated",
                   "generated_at": now_iso()}
            show("ok", "[%d/%d] %s: %s, spoken in %.0fs, recorded in %.0fs", sec["section"], len(sections),
                 path.name, sec["title"], rec["duration_sec"] or 0, elapsed)
        except (AudioGenConfigError, SpendingLimit):
            raise                             # would fail for every section
        except Exception as exc:
            rec = {"section": sec["section"], "title": sec["title"],
                   "timecode": sec["timecode"], "file": None,
                   "chars": sec["chars"], "model": ELEVENLABS_MODEL_ID,
                   "voice_id": ELEVENLABS_VOICE_ID,
                   "format": ELEVENLABS_OUTPUT_FORMAT, "status": "failed",
                   "error": str(exc)[:300]}
            log.error("Audio %02d FAILED: %s", sec["section"], exc)
        records.append(rec)

    _write_audio_index(out_dir, records)
    ready = sum(1 for r in records if r.get("status") in ("generated", "cached"))
    log.debug("Audio module: %d/%d section(s) ready -> %s", ready, len(records), audio_dir)
    return records


def check_voice(out_dir: Path) -> None:
    """Measure every recording: clipping, long silences, and sections that are louder, softer,
    faster or slower than the others. Pronunciation and feeling need your ear."""
    checks, found = Checks(out_dir), []
    for sec in parse_narration_sections(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2])) or ""):
        path = out_dir / "audio" / f"narration_{sec['section']:02d}.mp3"
        if not path.is_file():
            continue
        pcm = array.array("h", read_pcm(path))
        seconds = len(pcm) / VOICE_RATE
        words, exact = section_words(sec, path, seconds)
        problems = []
        clipped = sum(abs(x) >= 32700 for x in pcm)
        if clipped > 20 and clipped > len(pcm) / 20000:
            problems.append(f"the recording is too loud and distorts ({clipped} clipped samples)")
        for a, b in zip(words, words[1:]) if exact else ():
            if b[0] - a[1] > 1.8:
                problems.append(f"{b[0] - a[1]:.1f} seconds of silence after \"{a[2].strip()}\"")
        found.append((path, problems, loudness_of(pcm), len(sec["text"]) / max(0.1, seconds)))
    middle = lambda values: sorted(values)[len(values) // 2]
    for path, problems, loud, speed in found:
        if len(found) > 2 and abs(loud - middle([f[2] for f in found])) > 4:
            problems.append(f"it is {loud - middle([f[2] for f in found]):+.0f} dB louder or softer than the other sections")
        if len(found) > 2 and not 0.67 < speed / middle([f[3] for f in found]) < 1.5:
            problems.append("it is spoken much faster or slower than the other sections")
        checks.put(f"Voice {int(path.stem[-2:])}", {"checked": True, "mark": digest(path.read_bytes()),
                   "file": path.relative_to(out_dir).as_posix(),
                   "problems": [{"severity": "minor", "quote": "", "problem": p, "fix": "listen to it"} for p in problems]})
        if problems:
            log.warning("%s: %s. Listen to it", path.name, "; ".join(problems))


def run_voice(out_dir: Path, overwrite: bool, entry: dict) -> bool:
    """Step 10: record the narration."""
    manifest = load_manifest(out_dir)
    try:
        records = run_audio_generation(out_dir, force=overwrite, required=True,
                                       previous_records=manifest.get("narration_audio", []))
    except AudioGenConfigError as exc:
        log.error("Step 10 stopped: %s", exc)
        return False
    manifest["narration_audio"] = records
    save_manifest(out_dir, manifest)
    failed = [r.get("section") for r in records if r.get("status") == "failed"]
    if failed:
        log.error("%d narration section(s) failed: %s", len(failed), failed)
        return False
    text = " ".join(s["text"] for s in parse_narration_sections(
        read_step_file(step_path(out_dir, STEPS_BY_NUMBER[2])) or ""))
    seconds = sum(r.get("duration_sec") or 0 for r in records)
    if seconds and not any(map(is_unspaced, text[:200])):
        fact("Voice speed", f"{round(count_words(text) * 60 / seconds)} words per minute; prompts.py plans "
             f"with {P.WORDS_PER_MINUTE} (LANGUAGE_SPEED)")
    spare = SECTION_GAP_SECONDS * len(records) + OUTRO_SECONDS
    if seconds and abs(seconds + spare - TOTAL_SECONDS) > 0.15 * TOTAL_SECONDS:
        log.warning("The video will last about %s instead of %s min. The voice sets the timing. To get closer, make "
                    "the script about %.0f%% %s, or change LANGUAGE_SPEED", clock(seconds + spare), clock(TOTAL_SECONDS),
                    abs(1 - (TOTAL_SECONDS - spare) / seconds) * 100,
                    "shorter" if seconds + spare > TOTAL_SECONDS else "longer")
    new = sum(r.get("status") == "generated" for r in records)
    if new or not any(k.startswith("Voice ") for k in Checks(out_dir).all()):
        check_voice(out_dir)
    entry["note"] = f"{len(records)} sections, {clock(seconds)} min of speech"
    if not new:
        entry["status"] = "reused"
    return True


# FINAL VIDEO (scene timing, image+audio pairs)

VIDEO_SAMPLE_RATE = 48000


class VideoGenConfigError(RuntimeError):
    """Configuration problem that prevents the video from being built."""


def section_words(sec: dict, audio: Path, seconds: float
                  ) -> Tuple[List[Tuple[float, float, str]], bool]:
    """Words of one section as (start, end, text) in seconds from its beginning.

    Uses the character timings from the TTS service. Without them the words are
    spread evenly over the audio and the second value is False.
    """
    text = sec["text"]
    timing: dict = {}
    try:
        timing = json.loads(audio.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    starts, ends = timing.get("starts"), timing.get("ends")
    exact = bool(starts and ends and timing.get("text") == text
                 and len(starts) == len(ends) == len(text))
    words = []
    for a, b in split_units(text):
        if exact:
            t0, t1 = starts[a], ends[b - 1]
        else:
            t0, t1 = seconds * a / len(text), seconds * b / len(text)
        lead = " " if a > 0 and text[a - 1].isspace() else ""
        words.append((min(t0, seconds), min(max(t1, t0), seconds), lead + text[a:b]))
    return words, exact


def add_pauses(pcm: bytes, words: List[Tuple[float, float, str]], sec: dict
               ) -> Tuple[bytes, List[Tuple[float, float, str]]]:
    """Lengthen the gap at every "**Pause:**" line to PAUSE_SECONDS of silence and move
    the words after it. The narration itself is not changed."""
    unit_starts = [a for a, _ in split_units(sec["text"])]
    fade = int(0.008 * VIDEO_SAMPLE_RATE)
    for position in sorted(sec["pauses"], reverse=True):       # from the end: times stay valid
        k = sum(1 for a in unit_starts if a < position)
        if not 0 < k <= len(words):
            continue
        spoken_until = words[k - 1][1]
        goes_on = (words[k][0] if k < len(words)
                   else len(pcm) / 2 / VIDEO_SAMPLE_RATE + SECTION_GAP_SECONDS)
        extra = PAUSE_SECONDS - max(0.0, goes_on - spoken_until)
        if extra <= 0:
            continue
        cut = min(len(pcm) // 2, round((spoken_until + goes_on) / 2 * VIDEO_SAMPLE_RATE))
        samples = array.array("h", pcm)
        for i in range(fade):                                  # no click at the seam
            if cut - 1 - i >= 0:
                samples[cut - 1 - i] = samples[cut - 1 - i] * i // fade
            if cut + i < len(samples):
                samples[cut + i] = samples[cut + i] * i // fade
        silence = round(extra * VIDEO_SAMPLE_RATE)
        pcm = samples[:cut].tobytes() + b"\0\0" * silence + samples[cut:].tobytes()
        shift = silence / VIDEO_SAMPLE_RATE
        words = words[:k] + [(a + shift, b + shift, t) for a, b, t in words[k:]]
    return pcm, words


def scene_starts(scenes: List[dict], words: List[Tuple[float, float, str]],
                 total: float) -> List[float]:
    """Start time of every scene: the moment its narration passage is spoken."""
    found = locate_scenes([sc["narration"] for sc in scenes], [w[2] for w in words])
    found[0] = 0
    lost = [sc["scene"] for sc, f in zip(scenes, found) if f is None]
    if lost:
        log.warning("Scenes %s: passage not found in the narration - their timing "
                    "is interpolated", lost)
    # interpolate unmatched scenes by the amount of text they carry
    weights = [max(1, count_words(sc["narration"])) for sc in scenes]
    known = [i for i, f in enumerate(found) if f is not None] + [len(scenes)]
    index: List[float] = [float(f) if f is not None else 0.0 for f in found]
    for a, b in zip(known, known[1:]):
        lo = float(found[a] or 0)
        hi = float(len(words) if b == len(scenes) else found[b] or 0)
        span = sum(weights[a:b])
        for i in range(a + 1, b):
            index[i] = lo + (hi - lo) * sum(weights[a:i]) / span
    starts = [words[min(int(i), len(words) - 1)][0] for i in index]
    starts[0] = 0.0
    # strictly increasing, with a visible minimum length
    least = min(1.0, total / len(scenes) / 2)
    for i in range(1, len(starts)):
        starts[i] = max(starts[i], starts[i - 1] + least)
    for i in range(len(starts) - 1, 0, -1):
        starts[i] = min(starts[i], total - least * (len(starts) - i))
    return starts


def prepare_video_inputs(out_dir: Path, strict: bool = True) -> List[dict]:
    """Build work/video_input/NNN.jpg + NNN.wav pairs and words.json.

    Every scene starts when its own narration passage starts. The slices are cut
    from one PCM master at exact sample positions and cover it completely, so
    joined together they are the untouched narration. strict=False (preview) accepts
    that most images do not exist yet.
    """
    texts = {n: read_step_file(step_path(out_dir, STEPS_BY_NUMBER[n])) for n in (2, 3)}
    for n, text in texts.items():
        if not text:
            raise VideoGenConfigError(f"step {n} output not found - run the text steps")
    sections = parse_narration_sections(texts[2] or "")
    scenes = parse_scenes(texts[3] or "")
    if not sections or not scenes:
        raise VideoGenConfigError("no narration sections or scenes could be read "
                                  "from steps 2 and 3")

    # -- images: every scene needs one; a few may borrow their neighbour's
    images: List[Optional[Path]] = [
        find_image(out_dir / "images", f"scene_{sc['scene']:03d}") for sc in scenes]
    missing = [sc["scene"] for sc, img in zip(scenes, images) if img is None]
    allowed = MAX_MISSING_IMAGES * len(scenes) if RELEASE_MODE == "draft" else 0
    if len(missing) == len(scenes) or strict and len(missing) > allowed:
        raise VideoGenConfigError(
            f"{len(missing)} of {len(scenes)} scene images are missing: {missing} - "
            "turn on STEP_9_SCENE_IMAGES" + ("" if RELEASE_MODE == "draft" else
                                             '. RELEASE_MODE = "draft" may borrow a few neighbouring ones'))
    if missing:
        if strict:
            log.warning("Scenes %s have no image and reuse the neighbouring one",
                        missing)
        for i in range(1, len(images)):
            images[i] = images[i] or images[i - 1]
        for i in range(len(images) - 2, -1, -1):
            images[i] = images[i] or images[i + 1]

    old = outdated_images(out_dir) if strict else []
    if old:
        log.warning("The pictures of scenes %s were drawn from older prompts, sheets or settings; "
                    "STEP_9_SCENE_IMAGES draws them again", old)

    # -- audio: exactly the sections of the current script
    ext = ELEVENLABS_OUTPUT_FORMAT.split("_")[0]
    files = [out_dir / "audio" / f"narration_{sec['section']:02d}.{ext}"
             for sec in sections]
    absent = [f.name for f in files if not f.exists()]
    if absent:
        raise VideoGenConfigError(f"narration audio missing: {absent} - turn on STEP_10_VOICE")
    cache = ArtifactCache(out_dir, "audio")
    for sec, f in zip(sections, files):
        mark = voice_mark(sec["text"])
        if not cache.fresh(f, mark, AUDIO_MIN_BYTES):
            raise VideoGenConfigError(f"{f.name} was recorded from an older script or "
                                      "voice - turn on STEP_10_VOICE")

    pair_dir = work_dir(out_dir) / "video_input"
    pair_dir.mkdir(parents=True, exist_ok=True)
    for old in list(pair_dir.iterdir()):      # leftovers would end up in the video
        if re.fullmatch(r"\d+\.(jpe?g|png|wav|mp3|m4a|aac|mp4)|words\.json", old.name):
            old.unlink()

    ffmpeg = find_tool("ffmpeg")
    master = bytearray()
    words: List[Tuple[float, float, str]] = []
    spans: List[Tuple[float, float]] = []        # when each section is spoken
    silences: List[Tuple[float, float]] = []     # the dramatic pauses
    exact = True
    bytes_per_second = VIDEO_SAMPLE_RATE * 2
    gap = b"\0\0" * int(SECTION_GAP_SECONDS * VIDEO_SAMPLE_RATE)
    for sec, f in zip(sections, files):
        proc = run_tool(
            [ffmpeg, "-v", "error", "-i", str(f), "-vn", "-ac", "1",
             "-ar", str(VIDEO_SAMPLE_RATE), "-f", "s16le", "-"], capture_output=True)
        if proc.returncode != 0 or not proc.stdout:
            raise VideoGenConfigError(f"cannot decode {f.name}: "
                                      + proc.stderr.decode("utf-8", "replace")[-300:])
        offset = len(master) / bytes_per_second
        got, is_exact = section_words(sec, f, len(proc.stdout) / bytes_per_second)
        exact = exact and is_exact
        pcm = proc.stdout
        if sec["pauses"] and is_exact:
            pcm, got = add_pauses(pcm, got, sec)
            begins = [a for a, _ in split_units(sec["text"])]
            for position in sec["pauses"]:
                k = sum(1 for a in begins if a < position)
                if 0 < k < len(got):
                    silences.append((offset + got[k - 1][1], offset + got[k][0]))
        elif sec["pauses"]:
            log.warning("%s: no exact word timings, so its dramatic pauses are left out", f.name)
        for a, b, t in got:
            if words and not t.startswith(" ") and not is_unspaced(t[0]):
                t = " " + t                   # first word of the next section
            words.append((offset + a, offset + b, t))
        spans.append((offset, offset + len(pcm) / bytes_per_second))
        master += pcm + gap
    extra = max(0.0, OUTRO_SECONDS - SECTION_GAP_SECONDS)
    master += b"\0\0" * int(extra * VIDEO_SAMPLE_RATE)
    total = len(master) / bytes_per_second

    starts = scene_starts(scenes, words, total)
    cuts = [round(t * VIDEO_SAMPLE_RATE) * 2 for t in starts] + [len(master)]

    try:
        import faster_whisper  # noqa: F401
        whisper = True
    except ImportError:
        whisper = False
    if not exact and not whisper and RELEASE_MODE != "draft" and strict:
        raise VideoGenConfigError(
            "ElevenLabs sent no exact word timings, so the subtitles would drift. Install the speech recogniser: "
            'python -m pip install faster-whisper   or make a trial video with RELEASE_MODE = "draft"')
    if exact or not whisper:
        if not exact:
            log.warning("No exact word timings and faster-whisper is not installed - "
                        "subtitles use estimated timings and may drift slightly")
        write_atomic(pair_dir / "words.json", json.dumps(
            {"exact": exact, "music": music_curve(spans, silences, total), "words": [[round(a, 3), round(b, 3), t]
                                       for a, b, t in words]}, ensure_ascii=False))
    else:
        log.info("No exact word timings - Faster-Whisper writes the subtitles")

    records: List[dict] = []
    edits = edit_decisions(scenes)
    write_atomic(pair_dir / "edit.json", json.dumps({f"{i + 1:03d}": e for i, e in enumerate(edits)}))
    for i, sc in enumerate(scenes):
        pair_id = f"{i + 1:03d}"
        src = images[i]
        assert src is not None
        dst_img = pair_dir / f"{pair_id}{src.suffix}"
        dst_aud = pair_dir / f"{pair_id}.wav"
        shutil.copyfile(src, dst_img)
        with wave.open(str(dst_aud), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(VIDEO_SAMPLE_RATE)
            w.writeframes(bytes(master[cuts[i]:cuts[i + 1]]))
        a, b = cuts[i] / bytes_per_second, cuts[i + 1] / bytes_per_second
        records.append({
            "scene": sc["scene"], "pair": pair_id, "start": round(a, 2),
            "end": round(b, 2), "own_image": sc["scene"] not in missing,
            "image": f"work/video_input/{dst_img.name}",
            "audio": f"work/video_input/{dst_aud.name}"})
    effects = place_effects(out_dir, records, bytes(master), total)
    lines = ["# Step 12 - Video", "", f"> Generated: {now_iso()}  ",
             f"> Scenes: {len(records)}  ",
             f"> Narration: {total:.1f}s (target {TOTAL_SECONDS}s)  ",
             f"> Word timings: {'exact' if exact else 'estimated'}  ",
             f"> Sound effects: {effects}", "",
             "The edit: `Begins` is how a scene starts (change it with EDITS in pipeline.py), `Movement` is used "
             "only where a scene has no moving clip.", "",
             "| Pair | Scene | Start | End | Length | Begins | Movement | Image |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['pair']} | {r['scene']} | {r['start']:.2f} | {r['end']:.2f} | "
              f"{r['end'] - r['start']:.2f} | {e['join']} | {e['move'] or 'in'} | `{r['image']}` |"
              for r, e in zip(records, edits)]
    write_atomic(out_dir / "12_video.md", "\n".join(lines) + "\n")
    fact("Timing", f"{len(records)} scenes, {clock(total)} min (planned {clock(TOTAL_SECONDS)}), "
         f"{'exact' if exact else 'estimated'} word timings, {effects} sound effects")
    return records


JOIN_SECONDS = {"soft": None, "slow": 0.8, "black": 0.8, "cut": 0.0}     # None = CROSSFADE_SECONDS


def edit_decisions(scenes: List[dict]) -> List[dict]:
    """The edit list of the renderer, from the Transition and Camera lines of step 3: how each
    scene begins (soft, slow, black or cut) and how a still picture moves."""
    edits, before = [], ""
    for sc in scenes:
        join = ("black" if re.search(r"\b(?:to|into|through) (?:black|darkness)\b", before) else
                "cut" if re.search(r"\b(?:hard|sharp|sudden|abrupt)\w*\b|\bcuts?\b", before) else
                "slow" if re.search(r"\bdissolv|\bfades?\b|\bgives? way\b|\b(?:becomes?|turns? (?:in)?to)\b", before)
                else "soft")
        camera = label_value(sc["source"], "Camera").lower()
        move = next((m for m, words in (
            ("out", "pull back|pulls back|zoom out"), ("left", "pan left"), ("right", "pan right"), ("up", "tilt up"),
            ("down", "tilt down"), ("right", "drift"), ("in", "push in|pushes in|zoom in"), ("still", "still|static"))
            if re.search(words, camera)), "")
        join = str(EDITS.get(sc["scene"], join)).lower()
        if join not in JOIN_SECONDS:
            raise VideoGenConfigError(f"EDITS: scene {sc['scene']} has '{join}', use {', '.join(JOIN_SECONDS)}")
        edits.append({"join": join, "move": move})
        before = label_value(sc["source"], "Transition").lower()
    return edits


def video_fingerprint(out_dir: Path) -> str:
    """Everything that decides how the finished video looks and sounds."""
    parts: List[object] = [
        P.TITLE, SUBTITLE_LANGUAGE, ZOOM_AMOUNT, MAX_ZOOM_PER_SECOND, FPS, WIDTH, HEIGHT,
        SUBTITLE_FONT_SIZE, SUBTITLE_MAX_WORDS, SUBTITLE_FONT, SUBTITLE_BACKGROUND,
        *([] if WIDTH > HEIGHT else [SUBTITLE_MARGINS, SUBTITLE_MAX_LETTERS]),
        SUBTITLE_MAX_DURATION, SUBTITLE_MIN_DURATION, SUBTITLE_PAUSE_BREAK,
        SUBTITLE_MAX_CHARS, LOUDNESS_LUFS, CROSSFADE_SECONDS, END_FADE_SECONDS,
        MUSIC_LUFS, VIDEO_CRF, AUDIO_BITRATE]
    for f in sorted(p for p in (work_dir(out_dir) / "video_input").rglob("*") if p.is_file()):
        parts += [f.name, hashlib.sha256(f.read_bytes()).hexdigest()]
    if MUSIC_FILE:
        parts.append(hashlib.sha256(music_path().read_bytes()).hexdigest())
    return fingerprint(*parts)


def run_video(out_dir: Path, overwrite: bool, entry: dict) -> bool:
    """Step 12: clips or images + voice + music + subtitles -> MP4."""
    try:
        records = prepare_video_inputs(out_dir)
        if not may_release(out_dir, records):
            return False
        attach_clips(out_dir, records)
    except (VideoGenConfigError, OSError) as exc:
        log.error("Step 12 stopped: %s", exc)
        return False
    manifest = load_manifest(out_dir)
    manifest["video_pairs"] = records
    save_manifest(out_dir, manifest)
    draft = RELEASE_MODE == "draft"
    out_video = out_dir / "video" / (f"draft_{OUTPUT_NAME}" if draft else OUTPUT_NAME)
    mark = video_fingerprint(out_dir)
    cache = ArtifactCache(out_dir, "video")
    if not overwrite and cache.data.get(out_video.name) == mark and out_video.exists():
        entry["status"], entry["note"] = "reused", f"video/{out_video.name}"
        if not draft:
            check_film(out_dir, out_video, records)
        return True
    keep_backup(out_dir, out_video)           # a finished video is never lost
    keep_backup(out_dir, out_video.with_suffix(".srt"))
    try:
        manifest["video"] = generate_video(
            work_dir(out_dir) / "video_input", out_video.parent, title=P.TITLE, output_name=out_video.name,
            temp_dir=work_dir(out_dir) / "video_tmp", language=SUBTITLE_LANGUAGE,
            music=music_path() if MUSIC_FILE else None)
    except (RuntimeError, OSError) as exc:
        log.error("Step 12 failed: %s", exc)
        return False
    cache.store(out_video, mark)
    save_manifest(out_dir, manifest)
    made = manifest["video"]
    record_asset(out_dir, out_video, model="FFmpeg", settings={
        "size": [WIDTH, HEIGHT], "fps": FPS, "crf": VIDEO_CRF, "draft": draft}, measured=made["measured"],
        music=Path(MUSIC_FILE).name if MUSIC_FILE else None)
    Checks(out_dir).put("Video file", {
        "checked": True, "mark": digest(out_video.read_bytes()), "file": out_video.relative_to(out_dir).as_posix(),
        "problems": [{"severity": "minor", "quote": "", "problem": p, "fix": ""} for p in made["remarks"]]})
    fact("Measured", made["measured"]["text"])
    for remark in made["remarks"]:
        log.warning("Final check: %s", remark)
    if not draft:
        check_film(out_dir, out_video, records)
    entry["note"] = (f"video/{out_video.name}, {clock(made.get('video_seconds', 0))} min, "
                     f"{out_video.stat().st_size / 1e6:.0f} MB")
    return True


# =============================================================================
# ANIMATION MODULE (fal.ai H3 Max Turbo: picture -> moving clip)
# =============================================================================
def clips_dir(out_dir: Path) -> Path:
    return out_dir / "video" / "clips"


def field_of(raw: str, name: str) -> str:
    m = re.search(rf"^{name}: *(.*)$", raw, re.M)
    text = m.group(1).replace("**", "").strip(" *") if m else ""
    return "" if text.lower().rstrip(".") == "none" else text


def animation_prompt(scene: dict) -> str:
    motion = field_of(scene["raw"], "Motion") or fill(
        "DEFAULT_MOTION", P.DEFAULT_MOTION, {"action": field_of(scene["raw"], "Action")})
    return fill("ANIMATION", P.ANIMATION_PROMPT, {
        **P.ANIMATION_VARIABLES, "motion": motion.strip(),
        "expression": expression_of(scene) or "as in the picture"}).strip()


def plan_clips(out_dir: Path, records: List[dict]) -> List[dict]:
    """The clips this video wants: {scene, seconds, prompt, image, path, mark, ready}.
    A clip is ready when it was made from the present picture and is long enough."""
    text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[5])) or ""
    prompts = {s["scene"]: s for s in extract_image_prompts(text)}
    cache = ArtifactCache(out_dir, "clips")
    ffprobe = find_tool("ffprobe")
    jobs: List[dict] = []
    for r in records:
        image = find_image(out_dir / "images", f"scene_{r['scene']:03d}")
        if (not r["own_image"] or image is None or r["scene"] not in prompts
                or (ANIMATE_SCENES != "all" and r["scene"] not in ANIMATE_SCENES)):
            continue
        # the clip also has to cover the crossfade into the next scene
        need = r["end"] - r["start"] + CROSSFADE_SECONDS + 0.1
        seconds = round(min(CLIP_MAX_SECONDS, max(CLIP_MIN_SECONDS, need)), 1)
        prompt = animation_prompt(prompts[r["scene"]])
        path = clips_dir(out_dir) / f"scene_{r['scene']:03d}.mp4"
        mark = fingerprint(CLIP_MODEL, CLIP_QUALITY, prompt,
                           hashlib.sha256(image.read_bytes()).hexdigest())
        ready = cache.fresh(path, mark, CLIP_MIN_BYTES)
        if ready:
            try:
                ready = probe_duration(path, ffprobe) >= seconds * CLIP_SHORTEST
            except (RuntimeError, ValueError):
                ready = False
        jobs.append({"scene": r["scene"], "pair": r["pair"], "seconds": seconds, "need": need,
                     "prompt": prompt, "image": image, "path": path, "mark": mark,
                     "ready": ready})
    return jobs


def _patiently(call: Callable[[], Any]) -> Any:
    """Repeat a call after network trouble, HTTP 408/429 and 5xx."""
    delay = 2.0
    for attempt in range(1, IMAGE_RETRIES + 1):
        try:
            return call()
        except OSError as exc:
            if attempt == IMAGE_RETRIES:
                raise RuntimeError(f"no success after {attempt} attempts: {exc}") from exc
            time.sleep(delay)
            delay *= 2


class Tickets:
    """Clips that are paid for but not on this computer yet. A clip whose download failed is
    fetched by the next run instead of being bought again."""
    lock = threading.Lock()

    def __init__(self, job: dict):
        self.path = work_dir(job["path"].parents[2]) / "clip_tickets.json"
        self.key = fingerprint(CLIP_MODEL, CLIP_QUALITY, job["prompt"], str(job["seconds"]),
                               hashlib.sha256(job["image"].read_bytes()).hexdigest())

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def get(self) -> Optional[dict]:
        with self.lock:
            return self._read().get(self.key)

    def put(self, ticket: Optional[dict]) -> None:
        with self.lock:
            data = self._read()
            data.pop(self.key, None)
            if ticket:
                data[self.key] = {k: ticket[k] for k in ("status_url", "response_url", "cancel_url")}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(self.path, json.dumps(data, indent=1))


class NotFetched(RuntimeError):
    """A paid result could not be downloaded; it can still be fetched later."""


def make_clip(job: dict) -> float:
    """Animate one picture and save the clip; returns its length."""
    tickets = Tickets(job)
    waiting = tickets.get()
    if waiting:
        try:
            length = fetch_clip(job, waiting)
            tickets.put(None)
            log.info("Clip of scene %d was already paid for and is now downloaded", job["scene"])
            return length
        except (NotFetched, ImageGenConfigError) as exc:
            if "HTTP 404" not in str(exc):
                raise
            tickets.put(None)                 # no longer kept by fal.ai
        except Exception:
            tickets.put(None)                 # unusable
    data = job["image"].read_bytes()
    kind = "png" if data[:4] == b"\x89PNG" else "jpeg"
    body: Dict[str, Any] = {
        "prompt": job["prompt"], "duration": job["seconds"], "resolution": CLIP_QUALITY,
        "image_url": f"data:image/{kind};base64," + base64.b64encode(data).decode("ascii"),
        "generate_audio": False, "prompt_expansion_mode": CLIP_PROMPT_EXPANSION,
        "enable_safety_checker": True}
    price = job["seconds"] * CLIP_PRICES[CLIP_QUALITY]
    SPEND.pay("clips", price)
    try:
        ticket = _patiently(lambda: _fal_call(f"https://queue.fal.run/{CLIP_MODEL}", body, "POST"))
    except Exception:
        SPEND.add("clips", -price)            # refused: not charged
        raise
    # From here on it is paid for: only waiting and downloading are repeated.
    CLIP_USAGE.append(job["seconds"])
    tickets.put(ticket)
    try:
        length = fetch_clip(job, ticket)
    except (NotFetched, ImageGenConfigError):
        raise                                 # the next run fetches it
    except Exception:
        tickets.put(None)
        raise
    tickets.put(None)
    return length


def fetch_clip(job: dict, ticket: dict) -> float:
    """Wait for a paid clip and download it; returns its length."""
    def get(call: Callable[[], Any]) -> Any:
        try:
            return _patiently(call)
        except RuntimeError as exc:
            if isinstance(exc.__cause__, OSError) and not str(exc).startswith("fal.ai HTTP"):
                raise NotFetched(f"{exc}. The clip is paid for: run again to download it") from exc
            raise
    _fal_wait(ticket, "clip", CLIP_WAIT_SECONDS, fetch=False)
    result = get(lambda: _fal_call(ticket["response_url"]))
    url = (result.get("video") or {}).get("url") or ""
    if not url.startswith("https://"):
        raise RuntimeError(f"fal.ai response contained no video: {str(result)[:300]}")

    def download() -> bytes:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=IMAGE_TIMEOUT) as resp:
            return resp.read()
    part = job["path"].with_suffix(".part.mp4")
    try:
        part.write_bytes(get(download))
        length = probe_duration(part, find_tool("ffprobe"))
        if part.stat().st_size < CLIP_MIN_BYTES or length < job["seconds"] * CLIP_SHORTEST:
            raise RuntimeError(f"the clip is unusable ({length:.1f}s of {job['seconds']}s)")
        os.replace(part, job["path"])
    finally:
        part.unlink(missing_ok=True)
    return length


CLIP_USAGE: List[float] = []              # seconds of every accepted (billable) clip


def _write_clip_index(out_dir: Path, jobs: List[dict]) -> None:
    lines = ["# Step 11 - Animation", "", f"> Generated: {now_iso()}  ",
             f"> Model: fal.ai {CLIP_MODEL} ({CLIP_QUALITY})  ",
             "> Redo a clip: put its number in REDO_CLIPS at the top of pipeline.py"]
    for j in jobs:
        lines += ["", f"## Scene {j['scene']} ({j['seconds']}s)", "",
                  f"File: `video/clips/{j['path'].name}`" if j["ready"]
                  else "No clip: this scene is shown as a still picture with a slow zoom", "",
                  "```", j["prompt"], "```"]
    write_atomic(out_dir / "11_animation.md", "\n".join(lines) + "\n")


CLIP_LOOKS = 12                           # moments of a clip that the checker sees


def clip_frames(path: Path, count: int = CLIP_LOOKS, start: float = 0.0, span: float = 0.0,
                columns: int = 4) -> bytes:
    """Moments of a clip, spread over its length (or over `span` seconds), in one picture."""
    length = span or max(0.2, probe_duration(path, find_tool("ffprobe")))
    proc = run_tool(
        [find_tool("ffmpeg"), "-v", "error", "-ss", f"{start:.3f}", "-i", str(path), "-vf",
         f"fps={count / length:.5f},scale={1536 // columns}:-2,tile={columns}x{-(-count // columns)}", "-frames:v", "1", "-f",
         "image2pipe", "-c:v", "mjpeg", "-q:v", "3", "-"], capture_output=True)
    if not proc.stdout:
        raise RuntimeError("the clip cannot be read: " + proc.stderr.decode("utf-8", "replace")[-200:])
    return proc.stdout


def clip_motion(path: Path) -> Tuple[float, List[float]]:
    """(second of the strongest movement, change from each frame to the next, 0 to 255)."""
    raw = run_tool([find_tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf", "fps=12,scale=64:36,format=gray",
                    "-f", "rawvideo", "-"], capture_output=True).stdout
    size = 64 * 36
    frames = [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]
    change = [sum(abs(x - y) for x, y in zip(a, b)) / size for a, b in zip(frames, frames[1:])]
    return (change.index(max(change)) / 12 if change else 0.0), change


def look_at_clip(job: dict) -> Optional[dict]:
    """Compare a clip with its picture: moments over its whole length, neighbouring frames
    around the strongest movement, and a measurement that finds jumps between two frames."""
    peak, change = clip_motion(job["path"])
    length = probe_duration(job["path"], find_tool("ffprobe"))
    found = ask_checker("CLIP_CHECK", {"frame_count": CLIP_LOOKS, "wanted": job["prompt"]}, [
        small_jpeg(job["image"].read_bytes(), 1024), clip_frames(job["path"]),
        clip_frames(job["path"], 4, max(0.0, min(peak - 0.17, length - 0.5)), 0.4, 2)])
    if found is None:
        return None
    usual = sorted(change)[len(change) // 2] if change else 0.0
    if change and max(change) > 35 and max(change) > 6 * max(1.0, usual):
        found["problems"].append({"severity": "serious", "quote": "", "fix": "one continuous shot without any jump",
                                  "problem": f"the picture jumps at {peak:.1f} seconds"})
    elif change and max(change) < 0.05:
        found["problems"].append({"severity": "minor", "quote": "", "fix": "", "problem": "nothing moves in this clip"})
    return found


def make_checked_clip(out_dir: Path, job: dict) -> Optional[float]:
    """Make a clip, compare it with its picture and make it again if it has serious faults.
    None = still faulty: it is put away, and the scene stays a still picture."""
    checks, key, prompt = Checks(out_dir), f"Clip {job['scene']}", job["prompt"]
    checks.put(key, None)
    for attempt in range(CLIP_RETRIES + 1 if CHECK_CLIPS else 1):
        length = make_clip({**job, "prompt": prompt})
        record_asset(out_dir, job["path"], model=f"fal.ai {CLIP_MODEL}", prompt=prompt,
                     settings={"quality": CLIP_QUALITY, "seconds": job["seconds"]},
                     references={job["image"].name: digest(job["image"].read_bytes())})
        found = look_at_clip(job) if CHECK_CLIPS else None
        if found is None:
            return length
        entry = {**found, "checked": True, "mark": digest(job["path"].read_bytes()),
                 "file": f"video/clips/{job['path'].name}", "made_from": job["mark"]}
        if not serious(found):
            checks.put(key, entry)
            return length
        log.info("Clip of scene %d: %s%s", job["scene"], told(serious(found)),
                 " -> making it again" if attempt < CLIP_RETRIES else "")
        prompt = redraw_prompt(job["prompt"], serious(found))
    keep_backup(out_dir, job["path"])
    job["path"].unlink()
    checks.put(key, {**entry, "rejected": True})
    return None


def run_clips(out_dir: Path, overwrite: bool, entry: dict) -> Optional[bool]:
    """Step 11: animate the scene pictures. True = all clips are there, False = some
    failed (those scenes stay still pictures), None = stopped, nothing more was tried."""
    try:
        records = prepare_video_inputs(out_dir, strict=PREVIEW_SCENES <= 0)
        jobs = plan_clips(out_dir, records[:PREVIEW_SCENES] if PREVIEW_SCENES > 0 else records)
    except (VideoGenConfigError, OSError) as exc:
        log.error("Step 11 stopped: %s", exc)
        return None
    unknown = sorted(set(REDO_CLIPS) - {j["scene"] for j in jobs})
    if unknown:
        log.error("Step 11 stopped: REDO_CLIPS: there is no animated scene %s", unknown)
        return None
    todo = [j for j in jobs if overwrite or j["scene"] in REDO_CLIPS or not j["ready"]]
    seen = dict(review_items(out_dir))
    faulty = [j["scene"] for j in todo if serious(seen.get(f"Scene {j['scene']}"))
              and not approved(out_dir, f"Scene {j['scene']}", digest(j["image"].read_bytes()))
              and j["scene"] not in REDO_CLIPS]
    refused = [j["scene"] for j in todo if not overwrite and j["scene"] not in REDO_CLIPS
               and seen.get(f"Clip {j['scene']}", {}).get("rejected")
               and seen[f"Clip {j['scene']}"].get("made_from") == j["mark"]]
    if faulty:
        log.warning("Not animated, because their pictures have faults: scenes %s. Redraw them "
                    "(REDO_SCENES), or approve them: python pipeline.py --approve %s", faulty,
                    " ".join(f'"{"Short, scene" if out_dir.name == "short" else "Scene"} {n}"' for n in faulty))
    if refused:
        log.warning("Not tried again, because their clips had faults before: scenes %s. REDO_CLIPS "
                    "makes them again", refused)
    todo = [j for j in todo if j["scene"] not in faulty + refused]
    price = CLIP_PRICES[CLIP_QUALITY]
    log.info("%d of %d clips to make with %s (%s), about $%.2f", len(todo),
             len(jobs), CLIP_MODEL, CLIP_QUALITY, price * sum(j["seconds"] for j in todo))
    for j in jobs:
        if j["need"] > CLIP_MAX_SECONDS + 0.05:
            log.warning("Scene %d lasts %.1fs, the longest clip is %.0fs: it plays more slowly",
                        j["scene"], j["need"], CLIP_MAX_SECONDS)
    clips_dir(out_dir).mkdir(parents=True, exist_ok=True)
    cache = ArtifactCache(out_dir, "clips")
    failed: List[int] = []
    finished = 0
    stopped = ""
    with ThreadPoolExecutor(max_workers=CLIP_WORKERS) as pool:
        def work(job: dict) -> Optional[float]:
            if stopped:                       # refused: do not ask for the others
                raise ImageGenConfigError(stopped)
            keep_backup(out_dir, job["path"])
            return make_checked_clip(out_dir, job)
        futures = {pool.submit(work, j): j for j in todo}
        for future in as_completed(futures):
            job = futures[future]
            try:
                length = future.result()
            except ImageGenConfigError as exc:
                stopped = stopped or str(exc)
                continue
            except Exception as exc:
                failed.append(job["scene"])
                log.error("Clip of scene %d FAILED: %s", job["scene"], str(exc)[:300])
                continue
            finished += 1
            if length is None:
                log.warning("Scene %d stays a still picture: its clip had faults", job["scene"])
                continue
            cache.store(job["path"], job["mark"])
            show("ok", "[%d/%d] clip of scene %d, %.1fs long", finished, len(todo), job["scene"], length)
    for j in jobs if CHECK_CLIPS and AI is not None else ():         # finished, but never looked at
        key = f"Clip {j['scene']}"
        if (j["ready"] and j not in todo and cache.data.get(j["path"].name) == j["mark"]
                and not Checks(out_dir).get(key) and not VISION["off"]):
            found = look_at_clip(j)
            if found is not None:
                Checks(out_dir).put(key, {**found, "checked": True, "mark": digest(j["path"].read_bytes()),
                                          "file": f"video/clips/{j['path'].name}", "made_from": j["mark"]})
    done = plan_clips(out_dir, records)
    _write_clip_index(out_dir, done)
    entry["note"] = f"{sum(j['ready'] for j in done)} of {len(records)} scenes move, {finished} clips made now"
    if not todo:
        entry["status"] = "reused"
    if stopped:
        log.error("Step 11 stopped: %s", stopped)
        return None
    if failed:
        log.error("%d clip(s) failed: %s", len(failed), sorted(failed))
    return not failed


def attach_clips(out_dir: Path, records: List[dict]) -> None:
    """Put the finished clips next to their pictures for the renderer."""
    jobs = plan_clips(out_dir, records)
    for j in jobs:
        if j["ready"]:
            shutil.copyfile(j["path"], work_dir(out_dir) / "video_input" / f"{j['pair']}.mp4")
    still = [j["scene"] for j in jobs if not j["ready"]]
    log.debug("Moving clips: %d of %d scenes", len(jobs) - len(still), len(records))
    if still:
        log.warning("No current clip for scenes %s - they are shown as pictures with a slow "
                    "zoom. STEP_11_ANIMATION makes the clips", still)


# =============================================================================
# SOUND EFFECTS (ElevenLabs) - the "## Effects" lines of step 6
# =============================================================================
EFFECT_RE = re.compile(r"^\s*[-*]\s*\**Scene\s+(\d+)\**\s*\|\s*(start|middle|end)\s*\|\s*([\d.]+)\s*(?:s|sec|seconds?)?\s*"
                       r"\|\s*(soft|medium|strong)\s*\|\s*(.+?)\s*$", re.I | re.M)
EFFECT_LEVELS = {"soft": -14.0, "medium": -10.0, "strong": -6.0}      # dB below the voice


def parse_effects(sound_plan: str) -> List[dict]:
    found = [{"scene": int(m[1]), "place": m[2].lower(), "seconds": min(8.0, max(0.5, float(m[3]))),
              "level": m[4].lower(), "sound": m[5].strip(" `*")[:400]} for m in EFFECT_RE.finditer(sound_plan)]
    return found[:P.EFFECT_COUNT]


def tune_sound_plan(content: str) -> Tuple[float, List[str]]:
    if not SOUND_EFFECTS or parse_effects(content):
        return 0.0, []
    return 1.0, ['the last section "## Effects" with lines such as "- Scene 4 | start | 3 s | soft | one '
                 'temple bell struck once" is missing or not in that form']


def effect_path(effect: dict) -> Path:
    """Effects are kept for all stories, so the same bell is paid for only once."""
    return SOUNDS_DIR / (f"{_slugify(effect['sound'])[:40].strip('_')}_"
                         f"{fingerprint(effect['sound'], effect['seconds'])[:8]}.mp3")


def run_effects(out_dir: Path) -> str:
    """Record the effects of the sound plan. A failure never stops the video."""
    plan = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[6]))
    if not SOUND_EFFECTS or not plan:
        return ""
    known = {s["scene"] for s in parse_scenes(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[3])) or "")}
    effects = [e for e in parse_effects(plan) if e["scene"] in known]
    if not effects:
        log.warning("The sound plan (step 6) names no effects: the video gets none")
        return ""
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=ELEVENLABS_API_KEY, timeout=ELEVENLABS_TIMEOUT)
    new = [e for e in effects if not effect_path(e).exists()]
    if new:
        log.info("Recording %d sound effect(s), about %.0f ElevenLabs credits", len(new),
                 sum(e["seconds"] for e in new) * EFFECT_CREDITS_PER_SECOND)
    refused = ""
    for e in new:
        if refused:
            break
        price = voice_usd(e["seconds"] * EFFECT_CREDITS_PER_SECOND)
        SPEND.pay("effects", price)
        for attempt in range(1, AUDIO_RETRIES + 1):
            try:
                stream = client.text_to_sound_effects.convert(
                    text=e["sound"], duration_seconds=e["seconds"], prompt_influence=0.5,
                    output_format=ELEVENLABS_OUTPUT_FORMAT)
                data = bytes(stream) if isinstance(stream, (bytes, bytearray)) else b"".join(stream)
                if len(data) < AUDIO_MIN_BYTES:
                    raise RuntimeError(f"sound too small ({len(data)} bytes)")
                write_atomic(effect_path(e), data)
                show("ok", "scene %d: %s", e["scene"], e["sound"][:70])
                break
            except Exception as exc:
                status = getattr(exc, "status_code", None)
                if status in (401, 402, 403):
                    refused = f"HTTP {status}: {str(exc)[:200]}"
                    log.warning("ElevenLabs refuses sound effects (%s). The video is made without the "
                                "missing ones", refused)
                    break
                if attempt == AUDIO_RETRIES or status in (400, 404, 422):
                    log.warning("Effect of scene %d failed: %s", e["scene"], str(exc)[:200])
                    break
                time.sleep(2 ** attempt)
        if not effect_path(e).exists():
            SPEND.add("effects", -price)
    ready = [e for e in effects if effect_path(e).exists()]
    lines = ["# Step 10 - Sound effects", "", f"> Generated: {now_iso()}  ",
             "> The files are kept in the folder `sounds` for all stories. To record one again, delete it "
             "there. To leave one out, delete its line in `06_audio_sound_design.md`.", "",
             "| Scene | Place | Seconds | Level | Sound | File |", "|---|---|---|---|---|---|"]
    lines += [f"| {e['scene']} | {e['place']} | {e['seconds']} | {e['level']} | {e['sound']} | "
              f"{effect_path(e).name if e in ready else 'missing'} |" for e in effects]
    write_atomic(out_dir / "10_sound_effects.md", "\n".join(lines) + "\n")
    return f"{len(ready)} of {len(effects)} sound effects"


def loudness_of(pcm: array.array, step: int = 5) -> float:
    """Level in dB of the loudest 0.4 seconds."""
    size = int(0.4 * VIDEO_SAMPLE_RATE)
    levels = [math.sqrt(sum(x * x for x in part) / len(part)) for i in range(0, max(1, len(pcm)), size)
              if (part := pcm[i:i + size:step])]
    return 20 * math.log10(max(1.0, max(levels, default=1.0)) / 32768)


def place_effects(out_dir: Path, records: List[dict], voice: bytes, total: float) -> int:
    """Put the recorded effects, at the right level, next to the video input."""
    folder = work_dir(out_dir) / "video_input" / "effects"
    shutil.rmtree(folder, ignore_errors=True)
    effects = parse_effects(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[6])) or "") if SOUND_EFFECTS else []
    scenes = {r["scene"]: r for r in records}
    effects = [e for e in effects if e["scene"] in scenes and effect_path(e).exists()]
    if not effects:
        return 0
    folder.mkdir(parents=True)
    ffmpeg = find_tool("ffmpeg")
    speech = array.array("h", voice[:VIDEO_SAMPLE_RATE * 2 * 60])
    loud = loudness_of(speech)
    placed = []
    for i, e in enumerate(effects, 1):
        raw = run_tool([ffmpeg, "-v", "error", "-i", str(effect_path(e)), "-vn", "-ac", "1", "-ar",
                              str(VIDEO_SAMPLE_RATE), "-f", "s16le", "-"], capture_output=True).stdout
        pcm = array.array("h", raw[:len(raw) // 2 * 2])
        if not pcm:
            log.warning("Effect of scene %d cannot be read: %s", e["scene"], effect_path(e).name)
            continue
        gain = 10 ** ((loud + EFFECT_LEVELS[e["level"]] - loudness_of(pcm)) / 20)
        gain = min(gain, 23000 / max(1, max(map(abs, pcm))))
        tail = min(len(pcm), int(0.4 * VIDEO_SAMPLE_RATE))
        pcm = array.array("h", (int(x * gain) for x in pcm))
        for k in range(tail):
            pcm[-1 - k] = pcm[-1 - k] * k // tail
        r, seconds = scenes[e["scene"]], len(pcm) / VIDEO_SAMPLE_RATE
        at = {"start": r["start"], "middle": (r["start"] + r["end"] - seconds) / 2,
              "end": r["end"] - seconds}[e["place"]]
        name = f"fx_{i:02d}.wav"
        with wave.open(str(folder / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(VIDEO_SAMPLE_RATE)
            w.writeframes(pcm.tobytes())
        placed.append({"file": name, "at": round(max(0.0, min(at, total - seconds)), 2)})
    write_atomic(folder / "effects.json", json.dumps(placed))
    return len(placed)


def mix_effects(sound: Path, folder: Path, out: Path, ffmpeg: str) -> int:
    """Lay the placed effects over the finished voice and music."""
    placed = json.loads((folder / "effects.json").read_text(encoding="utf-8"))
    if not placed:
        return 0
    inputs, graph = ["-i", str(sound)], "[0:a]aformat=sample_rates=48000:channel_layouts=stereo[base];"
    for i, e in enumerate(placed, 1):
        inputs += ["-i", str((folder / e["file"]).resolve())]
        graph += (f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                  f"adelay={round(e['at'] * 1000)}:all=1[e{i}];")
    graph += ("[base]" + "".join(f"[e{i}]" for i in range(1, len(placed) + 1))
              + f"amix=inputs={len(placed) + 1}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    run_ffmpeg([*inputs, "-filter_complex", graph, "-map", "[a]", "-c:a", "pcm_s16le", "-ar", "48000",
                str(out)], ffmpeg=ffmpeg)
    return len(placed)


# =============================================================================
# THUMBNAIL (step 14): picture from the image model, words from FFmpeg
# =============================================================================
THUMB_W, THUMB_H = 1280, 720


def thumbnail_plan(youtube_md: str) -> dict:
    m = re.search(r"^#{1,3}[ \t]*Thumbnail[ \t]*$(.*?)(?=^#{1,3}[ \t]|\Z)", youtube_md, re.S | re.M | re.I)
    block = m.group(1) if m else ""
    fenced = re.search(r"```[a-z]*\n(.*?)```", block, re.S)
    side = label_value(block, "Text side").lower()
    texts = [THUMBNAIL_TEXT] if THUMBNAIL_TEXT else [
        label_value(block, "Text"), label_value(block, "Second choice")]
    return {"character": label_value(block, "Character").strip(" .*"),
            "side": "right" if "right" in side else "left",
            "texts": [t.strip(" \"“”*") for t in texts if t.strip(" \"“”*")],
            "prompt": re.sub(r"\s+", " ", fenced.group(1)).strip() if fenced else ""}


def thumbnail_lines(text: str) -> Tuple[List[str], int]:
    """The words in 1 to 4 rows, and the largest letters that leave the face free."""
    words = text.split()
    best: Tuple[float, List[str]] = (0.0, [text])
    for cuts in range(2 ** max(0, min(len(words), 9) - 1)):
        rows, row = [], [words[0]] if words else [text]
        for i, word in enumerate(words[1:]):
            if cuts >> i & 1:
                rows.append(" ".join(row))
                row = []
            row.append(word)
        rows.append(" ".join(row))
        if len(rows) > 4:
            continue
        size = min(170.0, 530 / (0.5 * max(text_width(r) + 0.3 * sum(map(str.isupper, r)) for r in rows)),
                   470 / (1.2 * len(rows)))
        if size > best[0] + 0.5:
            best = (size, rows)
    return best[1], max(48, int(best[0]))


def compose_thumbnail(picture: Path, text: str, side: str, out: Path, tmp: Path,
                      centred: bool = False) -> None:
    """1280x720: the picture, a dark veil on the empty side, and two-coloured words. FFmpeg
    draws them, because it joins the letters of every Indian script correctly."""
    from PIL import Image, ImageEnhance, ImageOps
    tmp.mkdir(parents=True, exist_ok=True)
    with Image.open(picture) as img:
        img = img.convert("RGB")
        if centred:                       # a scene picture: move its middle away from the words
            w, h = img.size
            x = 0 if side == "left" else round(0.26 * w)
            img = img.crop((x, round(0.04 * h), x + round(0.74 * w), round(0.78 * h)))
        img = ImageOps.fit(img, (THUMB_W, THUMB_H), Image.Resampling.LANCZOS)
    img = ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.12)).enhance(1.06)
    veil = Image.new("L", (THUMB_W, 1))
    reach = 0.62 * THUMB_W
    for x in range(THUMB_W):
        away = x if side == "left" else THUMB_W - 1 - x
        veil.putpixel((x, 0), int(185 * max(0.0, 1 - away / reach) ** 0.8))
    img = Image.composite(Image.new("RGB", img.size, (8, 6, 12)), img, veil.resize(img.size))
    img.save(tmp / "base.png")
    rows, size = thumbnail_lines(re.sub(r"[{}\\]", "", text))
    arabic = any(unicodedata.bidirectional(c) == "AL" for c in text)
    lines = [(r"{\c&H0000D7FF&}" if i == len(rows) - 1 and len(rows) > 1 else r"{\c&H00FFFFFF&}") + r
             for i, r in enumerate(rows)]
    (tmp / "words.ass").write_text(
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {THUMB_W}\nPlayResY: {THUMB_H}\nWrapStyle: 2\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: T,{pick_font(text)},{size},&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,"
        f"1,{max(5, size // 18)},3,{4 if side == 'left' else 6},48,48,0,{-1 if arabic else 1}\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:00.00,0:00:10.00,T,,0,0,0,," + r"\N".join(lines) + "\n", encoding="utf-8")
    part = tmp / "thumbnail.jpg"
    run_ffmpeg(["-i", "base.png", "-vf", "subtitles=words.ass", "-frames:v", "1", "-q:v", "2",
                part.name], cwd=tmp, ffmpeg=find_tool("ffmpeg"))
    out.parent.mkdir(parents=True, exist_ok=True)
    os.replace(part, out)


def run_thumbnail(out_dir: Path, overwrite: bool, entry: dict) -> bool:
    """Step 14: images/thumbnail.jpg and, with the second text, thumbnail_2.jpg."""
    plan = thumbnail_plan(read_step_file(step_path(out_dir, STEPS_BY_NUMBER[13])) or "")
    if not plan["texts"] or not (plan["prompt"] or THUMBNAIL_SCENE):
        log.error("Step 14 stopped: 13_youtube.md has no thumbnail text or image prompt")
        return False
    folder, cache, checks = out_dir / "images", ArtifactCache(out_dir, "thumbnail"), Checks(out_dir)
    side = plan["side"]
    if THUMBNAIL_SCENE:
        picture = find_image(folder, f"scene_{THUMBNAIL_SCENE:03d}")
        if picture is None:
            log.error("Step 14 stopped: THUMBNAIL_SCENE: there is no picture of scene %s", THUMBNAIL_SCENE)
            return False
        data = picture.read_bytes()
        known = checks.get("Thumbnail side")
        if known.get("mark") != digest(data):
            known = check_picture(data, "scene picture that becomes a thumbnail", "a scene of the video") or {}
            checks.put("Thumbnail side", {**known, "problems": [], "mark": digest(data),
                                          "file": picture.relative_to(out_dir).as_posix()} if known else None)
        side = known.get("side", side)
    else:
        lib = reference_library(out_dir)
        names = [n for n in match_reference_names(
            {"subjects": [plan["character"]] if plan["character"] else None, "raw": plan["prompt"]}, lib)
            if lib[n]["kind"] == "character" and lib[n]["file"]][:1]
        refs = [(lib[n]["file"].name, lib[n]["file"].read_bytes()) for n in names]
        text_prompt = plan["prompt"].rstrip(" .") + ". " + P.IMAGE_ENDING.strip()
        prompt = (fill("THUMBNAIL_PICTURE", P.THUMBNAIL_PICTURE_PROMPT, {
            **P.THUMBNAIL_PICTURE_VARIABLES, "who": lib[names[0]]["name"], "side": side,
            "scene": text_prompt}).strip() if refs else text_prompt)
        mark = fingerprint(prompt, IMAGE_PROVIDER, *(digest(d) for _, d in refs))
        picture = folder / "thumbnail_picture.jpg"
        if overwrite or not cache.fresh(picture, mark, IMAGE_MIN_BYTES):
            keep_backup(out_dir, picture)

            def save(data: bytes) -> Path:
                write_atomic(picture, data if data[:2] == b"\xff\xd8" else small_jpeg(data, 4096))
                cache.store(picture, mark)
                return picture
            log.info("Drawing the thumbnail picture%s", f" of {lib[names[0]]['name']}" if names else "")
            try:
                draw_checked(out_dir, "Thumbnail", picture, "thumbnail picture", plan["prompt"], prompt, save,
                             refs, [lib[n]["name"] for n in names], fallback_prompt=text_prompt,
                             quality="final")
            except RuntimeError as exc:
                log.error("Step 14 stopped: %s", exc)
                return False
        else:
            entry["status"] = "reused"
        side = checks.get("Thumbnail").get("side", side)
    tmp = work_dir(out_dir) / "thumbnail_tmp"
    made = []
    try:
        for i, text in enumerate(plan["texts"][:2]):
            out = folder / ("thumbnail.jpg" if i == 0 else f"thumbnail_{i + 1}.jpg")
            mark = fingerprint(digest(picture.read_bytes()), text, side, THUMBNAIL_SCENE, "layout 2")
            if overwrite or not cache.fresh(out, mark, 1000):
                keep_backup(out_dir, out)
                compose_thumbnail(picture, text, side, out, tmp, centred=bool(THUMBNAIL_SCENE))
                cache.store(out, mark)
                entry["status"] = "done"
            made.append(out.name)
            fact("Thumbnail" if i == 0 else "Second", f"{text}   images/{out.name}")
    except (RuntimeError, OSError) as exc:
        log.error("Step 14 failed: %s", exc)
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    entry["note"] = ", ".join(made)
    return True


# =============================================================================
# WHAT THE STEPS PRODUCED, IN A FEW LINES
# =============================================================================
# =============================================================================
# THE SHORT - the same engine on a small story folder, in portrait format
# =============================================================================
def short_settings() -> Dict[str, object]:
    """What is different from the full video. Everything else is shared."""
    return {
        "WIDTH": 1080, "HEIGHT": 1920, "OUTPUT_NAME": "youtube_short.mp4",
        "FAL_SIZES": {k: (h, w, usd) for k, (w, h, usd) in FAL_SIZES.items()},
        "IMAGE_WIDTH": IMAGE_HEIGHT, "IMAGE_HEIGHT": IMAGE_WIDTH,
        "IMAGE_ENDING": IMAGE_ENDING.replace("16:9 framing", "vertical 9:16 framing"),
        "TOTAL_SECONDS": round(P.SHORT_SECONDS),
        # large words above the buttons and the title that YouTube lays over a Short
        "SUBTITLE_FONT_SIZE": 128, "SUBTITLE_MAX_WORDS": 4, "SUBTITLE_MAX_LETTERS": 18,
        "SUBTITLE_MARGINS": (90, 540),
        # it starts again by itself: no black end, no long silence
        "OUTRO_SECONDS": 0.0, "END_FADE_SECONDS": 0.0, "CROSSFADE_SECONDS": 0.2,
        "ANIMATE_SCENES": SHORT_CLIPS, "REDO_SCENES": REDO_SHORT_SCENES, "REDO_CLIPS": [],
        "MAX_MISSING_IMAGES": 0.0}


@contextlib.contextmanager
def portrait():
    """Use the settings of the Short inside a with block."""
    new = short_settings()
    old = {name: globals()[name] for name in new}
    globals().update(new)
    try:
        yield
    finally:
        globals().update(old)


def run_short(out_dir: Path, overwrite: bool, entry: dict) -> bool:
    """Step 16: pictures, voice and video of 15_short.md. The character sheets of the full
    video are used, so the people look the same."""
    folder = short_dir(out_dir)
    text = read_step_file(step_path(out_dir, STEPS_BY_NUMBER[15])) or ""
    scenes = parse_scenes(text)
    if check_short(text):
        log.error("Step 16 stopped: 15_short.md cannot be used: %s", "; ".join(check_short(text)))
        return False
    lib = reference_library(out_dir)
    needed = {n for s in extract_image_prompts(text) for n in match_reference_names(s, lib)[:IMAGE_MAX_REFERENCES]}
    absent = sorted(lib[n]["name"] for n in needed if not lib[n]["file"])
    people = {n for n in needed if lib[n]["kind"] == "character"}
    if people and not any(lib[n]["file"] for n in people):
        log.error("Step 16 stopped: there are no character sheets yet, turn on STEP_8_CHARACTER_SHEETS")
        return False
    if absent:
        log.warning("No sheet for %s: drawn from the description only", ", ".join(absent))
    # the files that the engine reads; 15_short.md is the one to edit
    note = "Made from 15_short.md by step 16. Edit that file, not this one."
    pictures = "\n\n".join(s["source"] for s in scenes)
    spoken = "\n".join(f"**Narrator:** {s['narration']}" for s in scenes)
    for n, body in ((2, f"## Short (0:00 - 0:{min(59, round(P.SHORT_SECONDS))})\n\n{spoken}"), (3, pictures),
                    (4, read_step_file(step_path(out_dir, STEPS_BY_NUMBER[4])) or ""), (5, pictures)):
        write_atomic(step_path(folder, STEPS_BY_NUMBER[n]), f"{note}\n\n{HEADER_MARKER}\n\n{body}\n")

    parts: List[dict] = []

    def part(run: Callable[..., Any], *args: Any) -> Any:
        parts.append({"status": "done", "note": ""})
        return run(folder, overwrite, *args, parts[-1])
    with portrait():
        log.info("Drawing %d vertical pictures", len(scenes))
        if not part(run_scenes, True) or not part(run_voice):
            return False
        if ANIMATE_SCENES != [] and not part(run_clips):
            entry["status"] = "gaps"
            log.warning("Some clips of the Short are missing, their pictures get a slow zoom")
        if not part(run_video):
            return False
        entry["note"] = f"short/{parts[-1]['note']}"
        seconds = (load_manifest(folder).get("video") or {}).get("video_seconds", 0)
    if all(p["status"] == "reused" for p in parts):
        entry["status"] = "reused"
    if seconds > 60:
        log.warning("The Short lasts %.0f seconds. Shorter ones are watched to the end more often", seconds)
    return True


def shorten(text: str, length: int = 150) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= length else text[:length].rsplit(" ", 1)[0] + " ..."


def describe(n: int, content: str) -> None:
    """The useful facts of a finished text, so that the file need not be opened for them."""
    if n == 1:
        question = label_value(content, "Central question")
        if question:
            fact("Question", shorten(question))
        heads = [TIME_RANGE_RE.sub("", h).strip(" *:-–—|") for level, h in SECTION_HEADING_RE.findall(content)
                 if TIME_RANGE_RE.search(h)]
        if heads:
            fact("Sections", " > ".join(heads))
    elif n == 2:
        sections = parse_narration_sections(content)
        text = " ".join(s["text"] for s in sections)
        words, pauses = count_words(text), sum(len(s["pauses"]) for s in sections)
        spoken = [m.group(1) for line in mark_labels(content).splitlines()
                  if (m := SPEAKER_RE.match(line.strip())) and line.strip()[m.end():].strip()]
        lines = sum(not re.match(r"narrator|pause", s, re.I) for s in spoken)
        fact("Length", f"{words} words (limit {WORD_BUDGET}), about "
             f"{clock(words * 60 / P.WORDS_PER_MINUTE + P.SILENT_SECONDS)} min of video")
        fact("Opening", shorten(re.split(r"(?<=[.!?।॥])\s", text)[0]))
        fact("Techniques", f"{len(sections)} sections, {lines} dialogue lines, {pauses} dramatic pause(s)")
        if not lines and P.DURATION_MIN > 1:
            log.warning("The script has no dialogue: see that it does not sound like a report")
    elif n == 3:
        scenes = parse_scenes(content)
        words = sum(count_words(s["narration"]) for s in scenes)
        shots = Counter(re.split(r"[,;.]", label_value(s["source"], "Shot").lower())[0].strip() for s in scenes)
        fact("Scenes", f"{len(scenes)}, about {words * 60 / P.WORDS_PER_MINUTE / max(1, len(scenes)):.1f} s each")
        fact("Shots", ", ".join(f"{k or 'not named'} {v}" for k, v in shots.most_common(6)))
        if scenes:
            fact("First picture", shorten(label_value(scenes[0]["source"], "Visual")))
    elif n == 4:
        refs = extract_character_references(content)
        for kind, title in (("character", "Characters"), ("object", "Objects"), ("place", "Places")):
            if names := [r["name"] for r in refs if r["kind"] == kind]:
                fact(title, ", ".join(names))
    elif n == 5:
        scenes = extract_image_prompts(content)
        fact("Prompts", f"{len(scenes)} scenes, {sum(s['has_characters'] for s in scenes)} with characters, "
             f"{sum(bool(SMILE_RE.search(s['raw'])) for s in scenes)} mention a smile")
    elif n == 6:
        effects = parse_effects(content)
        fact("Effects", "; ".join(f"scene {e['scene']}: {shorten(e['sound'], 45)}" for e in effects) or "none")
    if n == 15:
        scenes = parse_scenes(content)
        words = sum(count_words(s["narration"]) for s in scenes)
        fact("Short", f"{len(scenes)} pictures, {words} words (limit {P.SHORT_WORDS}), about "
             f"{words * 60 / P.WORDS_PER_MINUTE:.0f} seconds")
        fact("First words", shorten(scenes[0]["narration"]) if scenes else "")
    if n == 13:
        fact("Search", ", ".join(re.findall(r"^\d+[.)][ \t]*(.+)$", youtube_parts(content).get("search phrases", ""), re.M)))
    if n in (13, 15):
        for i, t in enumerate(re.findall(r"^\d+[.)][ \t]*(.+)$", youtube_parts(content).get("titles", ""), re.M), 1):
            fact(f"Title {i}", t)


def show_plan(selected: List[int], out_dir: Path, overwrite: bool) -> None:
    show("head", "STORY VIDEO PIPELINE")
    fact("Title", P.TITLE)
    fact("Source", P.SOURCE)
    fact("Language", f"{P.LANGUAGE} ({P.LANGUAGE_CODE}), {P.WORDS_PER_MINUTE} words per minute")
    fact("Length", f"{P.DURATION_MIN} min, {P.FEWEST_SCENES} to {P.MOST_SCENES} scenes, at most {WORD_BUDGET} words")
    fact("Steps", ", ".join(f"{n} {STEP_TITLES[n]}" for n in selected)
         + ("   OVERWRITE: everything is made again" if overwrite else ""))
    off = [n for n in STEP_NAMES if n not in selected]
    if off:
        fact("Not in this run", ", ".join(f"{n} {STEP_TITLES[n]}" for n in off))
    if 15 in selected or 16 in selected:
        fact("Short", f"{P.SHORT_SECONDS} seconds, {P.SHORT_SCENES} vertical pictures, moving: "
             + (SHORT_CLIPS if SHORT_CLIPS == "all" else ", ".join(map(str, SHORT_CLIPS)) or "none"))
    fact("Quality", f"pictures {IMAGE_QUALITY}, clips {CLIP_QUALITY}, video {WIDTH}x{HEIGHT}")
    fact("Checks", ", ".join(name for name, on in (
        ("facts", CHECK_FACTS), ("continuity", CHECK_SCENES), (f"pictures (redrawn up to {PICTURE_RETRIES}x)", CHECK_PICTURES),
        (f"clips (remade up to {CLIP_RETRIES}x)", CHECK_CLIPS)) if on) or "off")
    fact("Sound", f"{Path(MUSIC_FILE).name if MUSIC_FILE else 'no music'}, "
         f"{'up to ' + str(P.EFFECT_COUNT) + ' effects' if SOUND_EFFECTS else 'no effects'}")
    fact("Folder", short_path(out_dir))


def show_result(out_dir: Path, started: float, code: int) -> None:
    """The table at the end: every step, its time and cost, and what to do next."""
    write_review(out_dir)
    for folder in (out_dir, short_dir(out_dir)):
        refresh_assets(folder)
    story = SPEND.save(out_dir)
    show("head", "FINISHED" if code == 0 else "NOT FINISHED")
    show("raw", "  %s", paint(f"{'Step':<24}{'Status':<12}{'Time':>6}{'Cost':>9}   Result", "dim"))
    colours = {"done": "green", "reused": "green", "gaps": "yellow", "failed": "red", "stopped": "red"}
    for n in RUN_STEPS:
        r = REPORT.get(n, {"status": "not run", "note": "", "seconds": 0, "cost": 0})
        show("raw", "  %s%s%6s%9s   %s", f"{n:>2} {STEP_TITLES[n]:<21}",
             paint(f"{r['status']:<12}", colours.get(r["status"], "dim")),
             clock(r["seconds"]) if r["seconds"] >= 1 else "-",
             f"${r['cost']:.3f}" if r["cost"] else "-", r["note"])
    show("raw", "")
    fact("Total", f"{clock(time.monotonic() - started)} min, about ${SPEND.total:.2f}"
         + (f" of the ${MAX_SPEND_USD:.2f} limit" if MAX_SPEND_USD else "")
         + (" (" + ", ".join(f"{k} ${v:.2f}" for k, v in SPEND.by.items() if v >= 0.005) + ")"
            if SPEND.total >= 0.005 else "")
         + (f"; the forecast was ${SPEND.forecast:.2f}" if SPEND.forecast else ""))
    if any(SPEND.by.get(k) for k in ("voice", "effects")):
        fact("", f"voice and effects are estimated at ${ELEVENLABS_USD_PER_1000} per 1000 credits")
    fact("This story", f"about ${sum(story.values()):.2f} in all runs since spending is counted")
    video = out_dir / "video" / OUTPUT_NAME
    if video.exists():
        fact("Video", short_path(video))
    if RELEASE_MODE == "draft" and video.with_name(f"draft_{OUTPUT_NAME}").exists():
        fact("Draft", short_path(video.with_name(f"draft_{OUTPUT_NAME}")))
    if (out_dir / "images" / "thumbnail.jpg").exists():
        fact("Thumbnail", short_path(out_dir / "images" / "thumbnail.jpg"))
    short = short_dir(out_dir) / "video" / "youtube_short.mp4"
    if short.exists():
        fact("Short", short_path(short))
    items = [(k, e) for k, e in review_items(out_dir) if serious(e)]
    if items:
        log.warning("Look at these before you publish (all points: 00_review.md):")
        for key, entry in items[:12]:
            fact(key[:22], shorten(told(serious(entry)), 200))
        if len(items) > 12:
            fact("and more", f"{len(items) - 12} others in 00_review.md")
    if video.exists() or short.exists():
        stopping = blockers(all_items(out_dir))
        if stopping:
            log.warning("NOT READY TO PUBLISH: %s. See 00_review.md",
                        shorten(", ".join(f"{i['name']} ({i['state'].lower()})" for i in stopping), 300))
        else:
            show("ok", "Release check: no known reason against publishing")
    if code == 0:
        log.info("Your own look at the script, the pictures and the video stays the last check.")


# =============================================================================
# VIDEO RENDERER (FFmpeg: slow zoom, fades, music, burned-in subtitles)
# =============================================================================
# ---------------------------------------------------------------- FFmpeg ----
def find_tool(name: str) -> str:
    """Locate ffmpeg/ffprobe: PATH first, then the static-ffmpeg package."""
    found = shutil.which(name)
    if found:
        return found
    try:
        import static_ffmpeg.run as sfr  # type: ignore
        paths = sfr.get_or_fetch_platform_executables_else_raise()
        for p in paths:
            if Path(p).name.startswith(name):
                return p
    except Exception:
        pass
    raise SystemExit(
        f"ERROR: '{name}' not found.\n"
        "  Install FFmpeg and add it to PATH: https://ffmpeg.org/download.html\n"
        "  Windows: download build, bin\\ folder added to PATH, new terminal.\n"
        "  Or: pip install static-ffmpeg (bundled binary, auto-detected)."
    )


def run_tool(cmd: Sequence[str], limit: float = 600.0, **how: Any) -> "subprocess.CompletedProcess":
    """subprocess.run with a time limit; a program that hangs is stopped."""
    try:
        return subprocess.run(list(cmd), timeout=limit, **how)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{Path(cmd[0]).stem} was stopped, because it did not finish within "
                           f"{limit / 60:.0f} minutes. Run again; if it repeats, restart the computer") from None


def run_ffmpeg(args: Sequence[str], *, cwd: Optional[Path] = None,
               ffmpeg: str = "ffmpeg", limit: float = 1200.0) -> None:
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args]
    proc = run_tool(cmd, limit, cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}):\n"
                           f"  {' '.join(cmd[:8])}...\n{proc.stderr[-1200:]}")


def probe_duration(path: Path, ffprobe: str) -> float:
    proc = run_tool(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {proc.stderr[-400:]}")
    try:
        duration = float(proc.stdout.strip())
    except ValueError:
        raise RuntimeError(f"no readable duration in {path}") from None
    if duration <= 0:
        raise RuntimeError(f"empty media file: {path}")
    return duration


def concat_line(path: Path) -> str:
    """One ffconcat entry; survives apostrophes in folder names."""
    quoted = path.resolve().as_posix().replace("'", "'\\''")
    return f"file '{quoted}'\n"


def measure_loudness(audio: Path, ffmpeg: str) -> Optional[str]:
    """First loudnorm pass; returns the filter for a linear second pass."""
    base = f"loudnorm=I={LOUDNESS_LUFS}:TP=-1.5:LRA=11"
    proc = run_tool(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(audio),
         "-af", base + ":print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    found = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr)
    if proc.returncode != 0 or not found:
        log.info("  WARNING: loudness measurement failed - audio level unchanged")
        return None
    m = json.loads(found.group(0))
    if "inf" in m["input_i"] or "inf" in m["target_offset"]:
        log.info("  WARNING: narration is silent - audio level unchanged")
        return None
    log.info(f"  loudness {m['input_i']} LUFS -> {LOUDNESS_LUFS} LUFS")
    return (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
            f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
            f":offset={m['target_offset']}:linear=true")


# ----------------------------------------------------------------- pairs ----
def list_pairs(input_dir: Path) -> List[Dict]:
    """Match files by stem:001.jpg <->001.mp3 (natural numeric order)."""
    if not input_dir.is_dir():
        raise SystemExit(f"ERROR: input folder not found: {input_dir}")
    images: Dict[str, Path] = {}
    audios: Dict[str, Path] = {}
    for p in sorted(input_dir.iterdir()):
        kind = (images if p.suffix.lower() in IMAGE_EXTS else
                audios if p.suffix.lower() in AUDIO_EXTS else None)
        if kind is None or p.name.startswith("."):
            continue
        if p.stem in kind:
            raise SystemExit(f"ERROR: two files share the name '{p.stem}': "
                             f"{kind[p.stem].name} and {p.name} - remove one")
        kind[p.stem] = p
    common = sorted(set(images) & set(audios),
                    key=lambda s: (0, int(s)) if s.isdigit() else (1, s))
    for orphan in sorted(set(images) ^ set(audios)):
        log.info(f"  WARNING: ignoring unmatched file: {orphan}")
    pairs = [{"stem": s, "image": images[s], "audio": audios[s],
              "clip": input_dir / f"{s}.mp4" if (input_dir / f"{s}.mp4").exists() else None}
             for s in common]
    if (input_dir / "edit.json").exists():
        edits = json.loads((input_dir / "edit.json").read_text(encoding="utf-8"))
        for p in pairs:
            p.update(edits.get(p["stem"], {}))
    if not pairs:
        raise SystemExit(f"ERROR: no image+audio pairs found in {input_dir}")
    return pairs


# ------------------------------------------------------------- subtitles ----
def _transcribe_model(audio: Path, model_name: str,
                      language: Optional[str]
                      ) -> Tuple[List[Tuple[float, float, str]], str, float]:
    """Faster-Whisper word-level transcription with auto language detect.
    Runs inside a SUBPROCESS (see transcribe) so its RAM is fully released
    before the x264 encode - ctranslate2 does not return memory to the OS."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SystemExit("ERROR: faster-whisper not installed.\n"
                         "  pip install faster-whisper") from exc
    # PyAV >= 15 dropped av.open(metadata_errors=...), which faster-whisper's
    # decode_audio still passes - shim it out (attribute lookup at call time).
    try:
        import av
        if not getattr(av, "_fw_compat_patched", False):
            _orig_open = av.open

            def _open_compat(*args, **kwargs):
                kwargs.pop("metadata_errors", None)
                return _orig_open(*args, **kwargs)

            av.open = _open_compat           # type: ignore[assignment]
            av._fw_compat_patched = True
    except Exception:
        pass
    log.info(f"  Loading Whisper model '{model_name}' (first run downloads it)...")
    # int8 + cpu_threads/num_workers=1 keep the LOAD at ~570 MB; beam5 +
    # conditioning recover ~27% more words than beam2 (measured on Hinglish).
    # Transcribe in bounded chunks: decoder/KV working set scales with the
    # audio length, so a single 444s pass grew to ~1.35 GB RSS and was OOM-
    # killed on this 1.9 GB host; ~110s chunks cap the child near 0.9 GB.
    model = WhisperModel(model_name, device="cpu", compute_type="int8",
                         cpu_threads=1, num_workers=1)
    duration = _audio_duration(audio)
    # "0" is Faster-Whisper's own "whole file" default (None crashes it)
    clips: List = ["0"]
    if duration and duration > CHUNK_SECONDS + CHUNK_OVERLAP:
        clips = []
        start = 0.0
        while True:
            end = min(start + CHUNK_SECONDS, duration)
            clips.append([start, end])
            if end >= duration:
                break
            start = end - CHUNK_OVERLAP
    words: List[Tuple[float, float, str]] = []
    lang: Optional[str] = language
    prob: Optional[float] = None
    for idx, clip in enumerate(clips):
        segments, info = model.transcribe(
            str(audio), word_timestamps=True,
            language=language or lang,
            vad_filter=True, beam_size=5,
            clip_timestamps=clip)
        if prob is None:
            lang = info.language
            prob = float(info.language_probability)
        for seg in segments:
            for w in seg.words or []:
                text = w.word or ""       # keeps the leading space, if any
                if text.strip():
                    words.append((float(w.start), float(w.end), text))
        if len(clips) > 1:
            log.info(f"  chunk {idx + 1}/{len(clips)} done "
                f"({clip[0]:.0f}-{clip[1]:.0f}s, {len(words)} words so far)")
    # Merge chunk overlaps: a boundary word can surface in both neighbouring
    # chunks with a near-identical start time (timestamps are absolute).
    words.sort(key=lambda t: (t[0], t[1]))
    merged: List[Tuple[float, float, str]] = []
    for w in words:
        if merged:
            p = merged[-1]
            if abs(w[0] - p[0]) <= 0.12 or (
                    w[2].strip().lower() == p[2].strip().lower() and abs(w[0] - p[0]) <= 0.25):
                continue
        merged.append(w)
    words = merged
    lang = lang or "unknown"
    if prob is None:
        prob = 0.0
    log.info(f"  Detected language: {lang} (p={prob:.2f}) - {len(words)} words")
    if not words:
        raise RuntimeError("speech recognition returned no words")
    return words, lang, prob


def _audio_duration(path: Path) -> Optional[float]:
    """Audio duration in seconds; None if unreadable (single full pass)."""
    try:
        return probe_duration(path, find_tool("ffprobe"))
    except (Exception, SystemExit):
        return None


def transcribe(audio: Path, model_name: str,
               language: Optional[str]) -> Tuple[List[Tuple[float, float, str]],
                                                 str, float]:
    """Spawn pipeline.py --_transcribe as a child process, then read
    its word-timestamp JSON. Process exit guarantees RAM is freed."""
    out_json = Path(audio).parent / "transcript.json"
    out_json.unlink(missing_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()),
           "--_transcribe", str(audio), "--_model", model_name,
           "--_out", str(out_json)]
    if language:
        cmd += ["--_language", language]
    log.info("  Speech recognition in subprocess (model '%s')..." % model_name)
    # Allocator caps: fewer glibc arenas = less fragmentation RSS growth.
    # UTF-8 mode: the child must not write non-Latin words in cp1252.
    env = {**os.environ, "PYTHONUTF8": "1", "MALLOC_ARENA_MAX": "2", "OMP_NUM_THREADS": "1"}
    proc = subprocess.run(cmd, env=env)
    if proc.returncode != 0 or not out_json.exists():
        raise RuntimeError(f"transcription failed (exit {proc.returncode})")
    data = json.loads(out_json.read_text(encoding="utf-8"))
    words = [(float(a), float(b), str(t)) for a, b, t in data["words"]]
    out_json.unlink(missing_ok=True)
    if not words:
        raise RuntimeError("speech recognition returned no words")
    return words, str(data["language"]), float(data["probability"])


def _transcribe_child(args: List[str]) -> int:
    """Hidden CLI mode: run Whisper and dump word timestamps as JSON."""
    try:
        i = args.index("--_transcribe")
        audio = Path(args[i + 1])
    except (ValueError, IndexError):
        log.info("ERROR: --_transcribe needs an audio path")
        return 2
    opts: Dict[str, str] = {}
    j = i + 2
    while j < len(args):
        if args[j] in ("--_model", "--_out", "--_language") and j + 1 < len(args):
            opts[args[j]] = args[j + 1]
            j += 2
        else:
            j += 1
    if "--_out" not in opts:
        log.info("ERROR: --_transcribe needs --_out")
        return 2
    words, lang, prob = _transcribe_model(
        audio, opts.get("--_model", WHISPER_MODEL), opts.get("--_language"))
    Path(opts["--_out"]).write_text(
        json.dumps({"words": [[a, b, t] for a, b, t in words],
                    "language": lang, "probability": prob}),
        encoding="utf-8")
    return 0


def is_unspaced(ch: str) -> bool:
    """True for scripts written without spaces (CJK, kana, Thai, Lao, ...)."""
    o = ord(ch)
    return (0x0E00 <= o <= 0x0EFF or 0x1000 <= o <= 0x109F
            or 0x1780 <= o <= 0x17FF or 0x3040 <= o <= 0x30FF
            or 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF
            or 0x20000 <= o <= 0x3FFFF)


SENTENCE_END_RE = re.compile(r"[.!?…।॥۔؟。！？]['\"”’»)\]]*$")


# Hindi words that belong to the word before them: a line must not start with one
CLINGING_WORDS = set("का के की को ने से में पर तक भी ही तो था थे थी थीं है हैं हूँ हो गया गई गए गईं रहा रहे रही "
                     "वाला वाले वाली लिए साथ हुआ हुए हुई "
                     "ਦਾ ਦੇ ਦੀ ਨੂੰ ਨੇ ਤੋਂ ਵਿੱਚ ਵਿਚ ਤੇ ਤੱਕ ਵੀ ਹੀ ਹੈ ਹਨ ਸੀ ਸਨ ਲਈ ਨਾਲ "
                     "کا کی کے کو نے سے میں پر تک بھی ہی تو ہے ہیں تھا تھے تھی تھیں گیا گئی گئے لیے ساتھ "
                     "છે હતા હતી હતો હતું માટે સાથે પણ আছে ছিল ছিলেন থেকে জন্য সঙ্গে না "
                     "आहे आहेत होता होती होते साठी थियो थिए छन् हो च "
                     "ଥିଲା ଥିଲେ ଅଛି ପାଇଁ ସହିତ".split())
JOINING_WORDS = set("और या पर कि and or but the a an of to in "
                    "आणि किंवा पण र तर तथा আর এবং কিন্তু বা আৰু কিন্তু અને કે પણ ਅਤੇ ਜਾਂ ਪਰ ଏବଂ କିନ୍ତୁ ଓ "
                    "اور یا مگر کہ மேலும் ஆனால் மற்றும் మరియు కానీ ಮತ್ತು ಆದರೆ എന്നാൽ പക്ഷേ".split())      # must not end a line


def text_width(text: str) -> float:
    """Room a text needs, measured in Hindi letters. Signs above or below take none; the
    letters of the four southern scripts are wider, Latin and Urdu ones narrower."""
    return sum(1.4 if 0x0B80 <= ord(c) <= 0x0D7F else 0.6 if 0x0600 <= ord(c) <= 0x077F
               else 0.9 if ord(c) < 0x0250 else 1.0
               for c in text if unicodedata.category(c) not in ("Mn", "Cf"))


def split_phrase(words: List[Tuple[float, float, str]], max_words: int, max_dur: float
                 ) -> List[List[Tuple[float, float, str]]]:
    """Divide one sentence into lines of similar length, at commas if possible and never
    between words that belong together."""
    n = len(words)
    plain = [w[2].strip() for w in words]
    room = [text_width(w) + 1 for w in plain]
    ideal = n / max(1, -(-n // max_words), math.ceil(sum(room) / SUBTITLE_MAX_LETTERS))

    def cost(a: int, b: int) -> float:
        value = (b - a - ideal) ** 2 + (8 if b - a == 1 and n > 1 else 0)
        if b < n:
            if plain[b - 1][-1:] in ",;:،—–":
                value -= 5
            if plain[b].strip("\"'“”‘’,।") in CLINGING_WORDS:
                value += 9
            if plain[b - 1].lower().strip("\"'“”‘’") in JOINING_WORDS:
                value += 12
        return value
    best: List[Tuple[float, int]] = [(0.0, 0)] + [(float("inf"), 0)] * n
    for b in range(1, n + 1):
        for a in range(max(0, b - max_words), b):
            if b - a > 1 and (words[b - 1][1] - words[a][0] > max_dur
                              or sum(room[a:b]) > SUBTITLE_MAX_LETTERS + 1):
                continue
            total = best[a][0] + cost(a, b)
            if total < best[b][0]:
                best[b] = (total, a)
    lines, b = [], n
    while b:
        lines.append(words[best[b][1]:b])
        b = best[b][1]
    return lines[::-1]


def words_to_cues(words: List[Tuple[float, float, str]],
                  max_words: int = SUBTITLE_MAX_WORDS,
                  max_dur: float = SUBTITLE_MAX_DURATION,
                  min_dur: float = SUBTITLE_MIN_DURATION,
                  pause: float = SUBTITLE_PAUSE_BREAK) -> List[Tuple]:
    """Group word timestamps into short, readable, non-overlapping cues.

    A word carries its own leading space (" word"), Whisper-style, so scripts
    without spaces between words are joined correctly."""
    cues: List[List[Tuple[float, float, str]]] = []
    cur: List[Tuple[float, float, str]] = []
    for w in words:
        if cur:
            text = "".join(t for _, _, t in cur).strip()
            if any(is_unspaced(c) for c in text):
                # never start a line with closing punctuation
                too_many = (len(text) >= SUBTITLE_MAX_CHARS
                            and w[2].strip()[:1].isalnum())
                too_many = too_many or (w[1] - cur[0][0]) >= max_dur
            else:
                too_many = False                  # split_phrase divides it below
            natural = (w[0] - cur[-1][1] > pause
                       or SENTENCE_END_RE.search(cur[-1][2].strip())
                       or w[2].strip()[:1] in "\"“")    # a character starts to speak
            if natural or too_many:
                cues.append(cur)
                cur = []
        cur.append(w)
    if cur:
        cues.append(cur)

    cues = [line for cue in cues for line in (
        [cue] if any(is_unspaced(c) for _, _, t in cue for c in t)
        else split_phrase(cue, max_words, max_dur))]

    out: List[Tuple] = []
    for i, cue in enumerate(cues):
        start = cue[0][0]
        end = max(cue[-1][1], start + min_dur)
        if i + 1 < len(cues):                    # overlapping cues would stack
            end = min(end, cues[i + 1][0][0])
        text = "".join(t for _, _, t in cue)
        text = re.sub(r"\s+", " ", re.sub(r"[{}\\]", "", text)).strip()
        if text and end - start >= 0.02:
            out.append((start, end, text))
    return out


def load_words(path: Path) -> List[Tuple[float, float, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [(float(a), float(b), str(t)) for a, b, t in data["words"]]


def pick_font(text: str) -> str:
    """A font that covers the script on this platform. libass substitutes
    missing glyphs, but the substitute is often a poor match."""
    if SUBTITLE_FONT != "auto":
        return SUBTITLE_FONT
    windows = os.name == "nt"
    counts: Dict[str, int] = {}
    for ch in text:
        o = ord(ch)
        if 0x0900 <= o <= 0x0DFF:                # Devanagari ... Sinhala
            font = "Nirmala UI" if windows else "Noto Sans Devanagari"
        elif 0x3040 <= o <= 0x30FF:
            font = "MS Gothic" if windows else "Noto Sans CJK JP"
        elif 0x3400 <= o <= 0x9FFF:
            font = "Microsoft YaHei" if windows else "Noto Sans CJK SC"
        elif 0x0E00 <= o <= 0x0EFF or 0x1780 <= o <= 0x17FF:
            font = "Leelawadee UI" if windows else "Noto Sans Thai"
        else:
            continue
        counts[font] = counts.get(font, 0) + 1
    if not counts:
        return "Arial"
    if "MS Gothic" in counts or "Noto Sans CJK JP" in counts:
        return "MS Gothic" if windows else "Noto Sans CJK JP"
    return max(counts, key=lambda k: counts[k])


def _ass_time(seconds: float) -> str:
    cs = max(0, round(seconds * 100))            # round once: never "0:00:60.00"
    return (f"{cs // 360000}:{cs // 6000 % 60:02d}:"
            f"{cs // 100 % 60:02d}.{cs % 100:02d}")


def write_srt(cues: List[Tuple], path: Path) -> None:
    """Sidecar captions for upload to YouTube."""
    def stamp(seconds: float) -> str:
        ms = max(0, round(seconds * 1000))
        return (f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:"
                f"{ms // 1000 % 60:02d},{ms % 1000:03d}")
    path.write_text("".join(
        f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n"
        for i, (a, b, text) in enumerate(cues, 1)), encoding="utf-8")


def write_ass(cues: List[Tuple], path: Path, *,
              font_size: Optional[int] = None,
              background: bool = SUBTITLE_BACKGROUND) -> None:
    """Professional YouTube-style ASS: white, dark outline, subtle shadow,
    bottom centre, optional translucent dark box."""
    border_style = 3 if background else 1
    # with BorderStyle 3 libass fills the box with OutlineColour
    outline_colour = "&H70000000" if background else "&H00111111"
    outline = 12 if background else 4
    font_size = font_size or SUBTITLE_FONT_SIZE
    side, below = SUBTITLE_MARGINS
    font = pick_font("".join(c[2] for c in cues))
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {WIDTH}\n"
        f"PlayResY: {HEIGHT}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{font},{font_size},&H00FFFFFF,&H000000FF,"
        f"{outline_colour},&H80000000,-1,0,0,0,100,100,0,0,"
        f"{border_style},{outline},{0 if background else 1},2,{side},{side},{below},"
        # -1 lets a line in Urdu run from right to left, with its punctuation at the left end
        f"{-1 if any(unicodedata.bidirectional(k) == 'AL' for c in cues for k in c[2]) else 1}\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )
    lines = [header]
    for start, end, text in cues:
        lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},"
                     f"Default,,0,0,0,,{text}\n")
    path.write_text("".join(lines), encoding="utf-8")


# ------------------------------------------------------------- Ken Burns ----
# Motion design:
#   * every image is first composed onto one 16:9 frame. A (nearly) 16:9 image
#     fills it; any other shape is shown whole over a blurred, dimmed copy of
#     itself (no hard crop of heads, no black bars);
#   * the frame then zooms towards an anchor point with the `perspective`
#     filter, which samples at sub-pixel positions. `zoompan` rounds its window
#     to whole pixels on every frame, which shows as jitter on a slow zoom;
#   * each move is monotonic - it never drifts back on itself.
ANCHORS = ((0.5, 0.5), (0.85, 0.45), (0.15, 0.45), (0.5, 0.25))


def compose_frame(image: Path, out: Path, ffmpeg: str) -> None:
    """Fit one source image onto a WIDTHxHEIGHT still."""
    size = f"{WIDTH}:{HEIGHT}"
    limit = WIDTH / HEIGHT
    near = f"lt(abs(a-{limit:.5f}),{limit * 0.04:.5f})"
    graph = (
        "[0:v]format=rgb24,split[a][b];"
        f"[a]scale={size}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={size},gblur=sigma=30,eq=brightness=-0.15:saturation=0.85[bg];"
        # near-16:9: scale to cover (a few px cropped); otherwise contain
        f"[b]scale=w='if({near},max({WIDTH},ceil({HEIGHT}*a)),"
        f"min({WIDTH},trunc({HEIGHT}*a)))':h=-1:flags=lanczos[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=rgb24[v]")
    run_ffmpeg(["-i", str(image.resolve()), "-filter_complex", graph,
                "-map", "[v]", "-frames:v", "1", str(out)], ffmpeg=ffmpeg)


def kenburns_filter(frames: int, pattern: int, tail: int = 0, move: str = "") -> str:
    """Zoom chain for one composed still. With tail, the `tail` frames that
    follow the clip's own end, moving on at the same speed (for a crossfade)."""
    n = max(frames - 1, 1)
    amount = min(ZOOM_AMOUNT, MAX_ZOOM_PER_SECOND * frames / FPS)
    ax, ay = ANCHORS[pattern % len(ANCHORS)]
    # fraction of the frame hidden by the zoom at output frame `on`
    step = f"min(on,{n})" if not tail else f"(on+{frames})"
    hidden = f"(1-1/(1+{amount:.5f}*{step}/{n}))"
    if move == "out":
        hidden = f"(1-1/(1+{amount:.5f}*max(0,1-{step}/{n})))"
    elif move == "still":                 # barely alive, so that it does not look frozen
        hidden = f"(1-1/(1+{amount / 5:.5f}*{step}/{n}))"
    if move in ("left", "right", "up", "down"):
        hidden, way = f"(1-1/(1+{amount:.5f}))", f"min(1,{step}/{n})"
        way = way if move in ("right", "down") else f"(1-{way})"
        across, along = (way, "0.5") if move in ("left", "right") else ("0.5", way)
        left, right = f"W*{hidden}*{across}", f"W-W*{hidden}*(1-{across})"
        top, bottom = f"H*{hidden}*{along}", f"H-H*{hidden}*(1-{along})"
    else:
        left, right = f"W*{hidden}*{ax}", f"W-W*{hidden}*{1 - ax:.2f}"
        top, bottom = f"H*{hidden}*{ay}", f"H-H*{hidden}*{1 - ay:.2f}"
    return ("format=yuv444p,loop=loop=-1:size=1:start=0,"
            + (f"trim=end_frame={tail}," if tail else "") +
            f"setpts=N/({FPS}*TB),"
            f"perspective=x0='{left}':y0='{top}':x1='{right}':y1='{top}':"
            f"x2='{left}':y2='{bottom}':x3='{right}':y3='{bottom}':"
            "interpolation=cubic:sense=source:eval=frame,format=yuv420p")


def clip_filter(frames: int, length: float, tail: int = 0) -> str:
    """The first `frames` frames of a moving clip, filling the picture. With tail, the
    frames that follow them (for a crossfade). A clip that is too short plays more slowly."""
    need = frames / FPS + CROSSFADE_SECONDS
    slower = max(1.0, need / max(length, 0.1))
    first, count = (frames, tail) if tail else (0, frames)
    return (f"setpts=(PTS-STARTPTS)*{slower:.6f},fps={FPS},"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={WIDTH}:{HEIGHT},setsar=1,tpad=stop_mode=clone:stop_duration=2,"
            f"trim=start_frame={first}:end_frame={first + count},setpts=PTS-STARTPTS,"
            f"fps={FPS},format=yuv420p")


def render_segment(pair: Dict, frames: int, pattern: int, out: Path,
                   ffmpeg: str, tmp: Path,
                   previous: Optional[Tuple[Dict, int]] = None,
                   last: bool = False) -> None:
    """Render one video-only segment: the moving clip, or the picture with a slow zoom
    (audio is added globally).

    previous = (pair, frames) of the scene before: this segment then opens with
    a crossfade out of it, so scene timing does not shift."""
    inputs: List[str] = []
    stills: List[Path] = []

    def source(p: Dict, n: int, look: int, tail: int = 0) -> str:
        if p.get("clip"):
            clip = Path(p["clip"]).resolve()
            inputs.extend(["-i", str(clip)])
            return clip_filter(n, probe_duration(clip, find_tool("ffprobe")), tail)
        stills.append(tmp / f"{out.stem}_{len(stills)}.png")
        compose_frame(p["image"], stills[-1], ffmpeg)
        inputs.extend(["-framerate", str(FPS), "-i", str(stills[-1])])
        return kenburns_filter(n, look, tail, p.get("move", ""))

    graph = f"[0:v]{source(pair, frames, pattern)}"
    join = pair.get("join", "soft") if CROSSFADE_SECONDS else "cut"
    seconds = JOIN_SECONDS[join]
    fade = min(round((CROSSFADE_SECONDS if seconds is None else seconds) * FPS), frames // 2)
    if previous and fade > 1:
        graph += (f"[new];[1:v]{source(previous[0], previous[1], pattern - 1, tail=fade)}"
                  f"[old];[old][new]xfade=transition={'fadeblack' if join == 'black' else 'fade'}:duration={fade / FPS:.5f}:offset=0")
    if last and END_FADE_SECONDS > 0:
        n = min(round(END_FADE_SECONDS * FPS), frames // 2)
        graph += f",fade=t=out:start_frame={frames - n}:nb_frames={n}"
    run_ffmpeg(
        [*inputs, "-filter_complex", graph + "[v]",
         "-map", "[v]", "-frames:v", str(frames),
         "-c:v", "libx264", "-preset", SEGMENT_PRESET,
         "-crf", str(SEGMENT_CRF), "-threads", str(FFMPEG_THREADS),
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-an",
         str(out)],
        cwd=tmp, ffmpeg=ffmpeg)
    for p in stills:
        p.unlink(missing_ok=True)


def music_curve(spans: List[Tuple[float, float]], pauses: List[Tuple[float, float]],
                total: float) -> List[List[float]]:
    """[second, dB] points: the opening is present, the story starts low, the music grows
    into the climax, falls back for the ending and swells once the last word is spoken."""
    n = len(spans)
    if n < 3:
        points = [[0.0, 0.0]]
    else:
        names = [name for *_, name, _ in P.STAGE_PLAN]
        climax = next((i for i, name in enumerate(names) if "climax" in name.lower()), n - 2)
        climax = climax if len(names) == n and 0 < climax < n - 1 else n - 2
        points = [[0.0, 1.0], [spans[0][1], 1.0], [spans[0][1] + 1.5, -2.0]]
        if climax > 1:
            points.append([max(points[-1][0] + 0.1, spans[climax][0]), 0.5 * MUSIC_CLIMAX_DB])
        top = max(points[-1][0] + 0.1, spans[climax][0] + 0.7 * (spans[climax][1] - spans[climax][0]))
        points += [[top, MUSIC_CLIMAX_DB], [max(top + 0.1, spans[climax][1]), MUSIC_CLIMAX_DB]]
        points.append([points[-1][0] + 2.0, 0.0])
        if spans[-1][1] > points[-1][0]:
            points.append([spans[-1][1], 0.0])
        points.append([max(points[-1][0], spans[-1][1]) + 1.0, 3.0])

    def level(t: float) -> float:
        for (a, x), (b, z) in zip(points, points[1:]):
            if a <= t <= b:
                return x + (z - x) * (t - a) / max(0.001, b - a)
        return points[-1][1] if t > points[0][0] else points[0][1]
    for a, b in pauses:
        if b - a < 0.4:
            continue
        # the drop begins with the last word, the music returns with the revelation
        dip = [[max(0.0, a - 0.25), level(a - 0.25)], [a + 0.05, MUSIC_PAUSE_DB],
               [b - 0.05, MUSIC_PAUSE_DB], [b + 0.4, level(b + 0.4)]]
        points = [p for p in points if not dip[0][0] <= p[0] <= dip[-1][0]] + dip
        points.sort(key=lambda p: p[0])
    return [[round(min(t, total), 2), round(db, 1)] for t, db in points]


def curve_filter(points: List[List[float]]) -> str:
    """The points as one FFmpeg volume filter."""
    if not points:
        return ""
    expr = f"{points[-1][1]}"
    for (a, x), (b, z) in reversed(list(zip(points, points[1:]))):
        if b > a:
            expr = f"if(lt(t,{b}),{x}+({z - x:.2f})*(t-{a})/{b - a:.2f},{expr})"
    return f"asetnsamples=1024,volume='pow(10,({expr})/20)':eval=frame,"


def mix_music(voice: Path, music: Path, seconds: float, out: Path, ffmpeg: str,
              curve: Optional[List[List[float]]] = None) -> float:
    """Loop the music under the narration; it ducks while somebody speaks. Returns how many
    LU the voice is louder than the music under it."""
    bed = out.with_name("music_only.wav")
    fade = min(3.0, seconds / 4)
    run_ffmpeg(
        ["-i", str(voice), "-stream_loop", "-1", "-i", str(music.resolve()),
         "-filter_complex",
         "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit[say][key];"
         f"[1:a]aformat=channel_layouts=stereo,atrim=0:{seconds:.3f},asetpts=N/SR/TB,"
         f"loudnorm=I={MUSIC_LUFS}:TP=-6:LRA=11,aresample=48000,{curve_filter(curve or [])}"
         f"afade=t=in:d=1.5,afade=t=out:st={seconds - fade:.3f}:d={fade:.3f}[bed];"
         "[bed][key]sidechaincompress=threshold=0.02:ratio=4:attack=40:release=700,asplit[low][bed_only];"
         "[say][low]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
         "-map", "[a]", "-c:a", "pcm_s16le", "-ar", "48000", str(out),
         "-map", "[bed_only]", "-c:a", "pcm_s16le", "-ar", "48000", str(bed)], ffmpeg=ffmpeg)

    def level(path: Path) -> float:
        text = run_tool([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        found = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", text, re.M)
        return float(found[-1]) if found else -70.0
    return level(voice) - level(bed)


# ------------------------------------------------------------------ main ----
def inspect_video(path: Path, frames: int, ffmpeg: str, ffprobe: str) -> Tuple[Dict[str, Any], List[str]]:
    """Play the finished file once and compare it with what YouTube should get. Real defects
    raise an error; remarks are returned with the measured values."""
    probe = run_tool([ffprobe, "-v", "error", "-show_entries", "stream=codec_type,codec_name,pix_fmt,profile,"
                      "avg_frame_rate,nb_frames,sample_rate,channels", "-of", "json", str(path)],
                     capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    streams = {s["codec_type"]: s for s in json.loads(probe or "{}").get("streams", [])}
    video, audio = streams["video"], streams["audio"]
    want = {"video codec": (video.get("codec_name"), "h264"), "pixel format": (video.get("pix_fmt"), "yuv420p"),
            "frame rate": (video.get("avg_frame_rate"), f"{FPS}/1"), "audio codec": (audio.get("codec_name"), "aac"),
            "sample rate": (audio.get("sample_rate"), "48000"), "audio channels": (audio.get("channels"), 2)}
    wrong = [f"{name} is {got}, not {right}" for name, (got, right) in want.items() if got != right]
    count = int(video.get("nb_frames") or 0)
    if abs(count - frames) > 2:
        wrong.append(f"it has {count} frames instead of {frames}")
    seconds = frames / FPS
    played = run_tool(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-filter_complex",
         "[0:v]scale=480:-2,blackdetect=d=0.4:pix_th=0.06,freezedetect=n=-65dB:d=2.5[v];"
         "[0:a]asplit[s][m];[s]ebur128=peak=true,silencedetect=n=-55dB:d=2.5[a];"
         "[m]pan=mono|c0=0.5*c0+0.5*c1,ebur128[b]",
         "-map", "[v]", "-map", "[a]", "-map", "[b]", "-f", "null", "-"], 900 + 20 * seconds,
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = played.stderr
    broken = re.findall(r"^.*(?:error while decoding|corrupt|Invalid data|concealing).*$", text, re.M | re.I)
    if played.returncode or broken:
        wrong.append("parts of it cannot be played: " + (broken[0] if broken else text[-200:]))
    remarks = []
    for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", text):
        if float(a) < seconds - END_FADE_SECONDS - 0.3:
            wrong.append(f"the picture is black from {float(a):.1f} to {float(b):.1f} seconds"
                         ) if float(b) - float(a) > 1.5 else remarks.append(f"the picture is almost black at {float(a):.1f} seconds")
    for a in re.findall(r"freeze_start: ([\d.]+)", text):
        remarks.append(f"the picture stands still from {float(a):.1f} seconds on")
    for a, length in re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", text):
        if float(a) < seconds - OUTRO_SECONDS - 0.5:
            remarks.append(f"{float(length):.1f} seconds of silence before {float(a):.1f} seconds")
    levels = {}
    for block in re.split(r"(?=\[Parsed_ebur128)", text):
        if "Summary:" in block:
            get = lambda name: float((re.search(rf"^\s+{name}:\s+(-?[\d.]+|-inf)", block, re.M) or [0, "-inf"])[1])
            levels["stereo" if "True peak" in block else "mono"] = (get("I"), get("LRA"), get("Peak"))
    loud, spread, peak = levels.get("stereo", (float("-inf"),) * 3)
    mono = levels.get("mono", (loud, 0, 0))[0]
    if loud < -60:
        wrong.append("it is silent")
    else:
        if peak > 0:
            wrong.append(f"the sound clips (true peak {peak:+.1f} dBTP)")
        elif peak > -0.5:
            remarks.append(f"the true peak of {peak:.1f} dBTP is close to clipping")
        if LOUDNESS_LUFS is not None and abs(loud - LOUDNESS_LUFS) > 2:
            remarks.append(f"the loudness is {loud:.1f} LUFS, not about {LOUDNESS_LUFS:.0f}")
        if loud - mono > 5:
            remarks.append(f"on a phone with one loudspeaker it is {loud - mono:.0f} LU softer")
    if wrong:
        raise RuntimeError("the final check failed: " + "; ".join(wrong))
    return {"loudness_lufs": loud, "loudness_range": spread, "true_peak_dbtp": peak, "frames": count,
            "text": f"{WIDTH}x{HEIGHT}, {FPS} frames per second, {count} frames, {loud:.1f} LUFS, "
                    f"true peak {peak:.1f} dBTP"}, remarks


def film_sheet(video: Path, moments: Sequence[Tuple[str, float]], columns: int, width: int) -> bytes:
    """Frames of the finished video in one picture, each with its name."""
    from PIL import Image, ImageDraw, ImageFont
    height = round(width * HEIGHT / WIDTH)
    sheet = Image.new("RGB", (columns * width, -(-len(moments) // columns) * (height + 26)), "black")
    for i, (name, t) in enumerate(moments):
        data = run_tool([find_tool("ffmpeg"), "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                         "-vf", f"scale={width}:{height}", "-f", "image2pipe", "-c:v", "png", "-"],
                        capture_output=True).stdout
        x, y = i % columns * width, i // columns * (height + 26)
        ImageDraw.Draw(sheet).text((x + 6, y + 4), name, fill="white", font=ImageFont.load_default(16))
        if data:
            with Image.open(io.BytesIO(data)) as frame:
                sheet.paste(frame.convert("RGB"), (x, y + 26))
    out = io.BytesIO()
    sheet.save(out, "JPEG", quality=88)
    return out.getvalue()


def check_film(out_dir: Path, video: Path, records: List[dict]) -> None:
    """Look at the assembled video as a whole: the same faces, style and light from scene to
    scene, repeated pictures, and subtitles on the real frames. Saves video/contact_sheet.jpg."""
    checks, mark = Checks(out_dir), digest(video.read_bytes())
    if checks.get("Finished video").get("mark") == mark:
        return
    moments = [(f"Scene {r['scene']}  {clock(r['start'])}", (r["start"] + r["end"]) / 2) for r in records]
    columns, width, most = (3, 512, 9) if WIDTH > HEIGHT else (5, 306, 10)
    write_atomic(video.with_name("contact_sheet.jpg"), film_sheet(video, moments, columns, width))
    if not CHECK_PICTURES or AI is None or not hasattr(P, "FILM_CHECK_PROMPT"):
        return
    lib = reference_library(out_dir if out_dir.name != "short" else out_dir.parent)
    people = [r for r in lib.values() if r["kind"] == "character" and r["file"]][:4]
    problems, looked = [], True
    log.info("Looking at the finished video as a whole")
    for i in range(0, len(moments), most):
        found = ask_checker("FILM_CHECK", {
            "people": ", ".join(r["name"] for r in people) or "none"},
            [film_sheet(video, moments[i:i + most], columns, width)]
            + [small_jpeg(r["file"].read_bytes(), 512) for r in people])
        looked = looked and found is not None
        problems += found["problems"] if found else []
    if looked:
        checks.put("Finished video", {"checked": True, "mark": mark, "problems": problems,
                                      "file": video.relative_to(out_dir).as_posix()})
        if any(p["severity"] == "serious" for p in problems):
            log.warning("The finished video needs your eye: %s", told([p for p in problems if p["severity"] == "serious"]))


def verify_output(path: Path, expected: float, ffprobe: str) -> float:
    """Final QC: right streams, right size, right length."""
    proc = run_tool(
        [ffprobe, "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,duration", "-of", "json",
         str(path)], capture_output=True, text=True, encoding="utf-8",
        errors="replace")
    try:
        streams = {s["codec_type"]: s
                   for s in json.loads(proc.stdout or "{}").get("streams", [])}
    except json.JSONDecodeError:
        streams = {}
    if set(streams) < {"video", "audio"}:
        raise RuntimeError(f"final video is missing a stream: {sorted(streams)}")
    video = streams["video"]
    if (video.get("width"), video.get("height")) != (WIDTH, HEIGHT):
        raise RuntimeError("final video has the wrong resolution: "
                           f"{video.get('width')}x{video.get('height')}")
    for kind, stream in streams.items():
        got = float(stream.get("duration") or 0)
        if abs(got - expected) > 0.5:
            raise RuntimeError(f"final {kind} stream is {got:.2f}s, "
                               f"expected {expected:.2f}s")
    return probe_duration(path, ffprobe)


def generate_video(input_dir: Path, output_dir: Path, *,
                   whisper_model: str = WHISPER_MODEL,
                   language: Optional[str] = None,
                   crf: int = VIDEO_CRF,
                   font_size: Optional[int] = None,
                   max_words: Optional[int] = None,
                   zoom: float = ZOOM_AMOUNT,
                   subtitles: bool = True,
                   background: bool = SUBTITLE_BACKGROUND,
                   keep_temp: bool = False,
                   output_name: str = OUTPUT_NAME,
                   temp_dir: Optional[Path] = None,
                   title: str = "",
                   music: Optional[Path] = None) -> Dict:
    global ZOOM_AMOUNT
    ZOOM_AMOUNT = zoom

    t_start = time.time()
    ffmpeg = find_tool("ffmpeg")
    ffprobe = find_tool("ffprobe")
    log.debug(f"ffmpeg: {ffmpeg}")
    if music and not Path(music).is_file():
        raise FileNotFoundError(f"music file not found: {music}")

    pairs = list_pairs(input_dir)
    log.debug(f"Found {len(pairs)} image/audio pair(s) in {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = (output_dir / output_name).resolve()  # ffmpeg runs in tmp cwd
    # temp on the SYSTEM tmp can blow a small RAM-backed /tmp - allow a
    # disk-backed location (pipeline passes <out>/video_tmp)
    if temp_dir is not None:
        temp_dir = Path(temp_dir)
        temp_dir.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="genvid_", dir=str(temp_dir)))
    else:
        tmp = Path(tempfile.mkdtemp(prefix="genvid_"))
    summary: Dict = {"pairs": len(pairs), "output": str(out_path)}

    try:
        # --1) durations & frame-accurate allocation (audio = master clock) --
        log.info("[1/5] Measuring the sound")
        # Decode everything to PCM first: compressed files carry encoder
        # padding, so joining them directly clicks at the seams and drifts.
        wav_dir = tmp / "audio"
        wav_dir.mkdir()
        durations = []
        for i, p in enumerate(pairs):
            p["wav"] = wav_dir / f"a_{i:04d}.wav"
            run_ffmpeg(["-i", str(p["audio"].resolve()), "-vn", "-ar", "48000",
                        "-ac", "2", "-c:a", "pcm_s16le", str(p["wav"])],
                       ffmpeg=ffmpeg)
            durations.append(probe_duration(p["wav"], ffprobe))
        total = sum(durations)
        cum = [0.0]
        for d in durations:
            cum.append(cum[-1] + d)
        # frames per segment from CUMULATIVE rounding -> zero drift
        bounds = [round(c * FPS) for c in cum]
        frames_list = [max(bounds[i + 1] - bounds[i], 1)
                       for i in range(len(pairs))]
        log.debug(f"  total audio {total:.1f}s = {total / 60:.1f} min, "
            f"{sum(frames_list)} frames @ {FPS}fps")

        # --2) scenes: moving clips or slow zoom (video only) --------------
        log.info("[2/5] Rendering the scenes (%d moving clips)...",
                 sum(1 for p in pairs if p["clip"]))
        seg_dir = tmp / "segments"
        seg_dir.mkdir()
        seg_paths = [seg_dir / f"seg_{i:04d}.mp4" for i in range(len(pairs))]

        rendered: List[int] = []

        def render_one(i: int) -> None:
            t0 = time.time()
            render_segment(pairs[i], frames_list[i], i, seg_paths[i],
                           ffmpeg, tmp,
                           (pairs[i - 1], frames_list[i - 1]) if i else None,
                           i == len(pairs) - 1)
            rendered.append(i)
            progress(len(rendered), len(pairs), "scenes")
            log.debug(f"  segment {i + 1}/{len(pairs)}: {frames_list[i]}f "
                f"({frames_list[i] / FPS:.2f}s) anchor={i % len(ANCHORS)} "
                f"[{time.time() - t0:.1f}s] {pairs[i]['stem']}")

        pool = ThreadPoolExecutor(max_workers=max(1, RENDER_WORKERS))
        try:
            list(pool.map(render_one, range(len(pairs))))   # re-raises errors
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

        # --3) concat video + full audio ------------------------------------
        log.info("[3/5] Joining the scenes")
        vlist = tmp / "videos.txt"
        vlist.write_text("".join(concat_line(p) for p in seg_paths),
                         encoding="utf-8")
        assembled = tmp / "assembled.mp4"
        try:
            run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(vlist),
                        "-c", "copy", str(assembled)], cwd=tmp, ffmpeg=ffmpeg)
        except RuntimeError:
            log.info("  stream-copy concat failed -> re-encode fallback")
            run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(vlist),
                        "-c:v", "libx264", "-preset", SEGMENT_PRESET,
                        "-crf", str(SEGMENT_CRF),
                        "-threads", str(FFMPEG_THREADS),
                        "-pix_fmt", "yuv420p", "-r", str(FPS),
                        "-an", str(assembled)], cwd=tmp, ffmpeg=ffmpeg)

        alist = tmp / "audios.txt"
        alist.write_text("".join(concat_line(p["wav"]) for p in pairs),
                         encoding="utf-8")
        full_audio = tmp / "full_audio.wav"
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(alist),
                    "-c", "copy", str(full_audio)], cwd=tmp, ffmpeg=ffmpeg)
        audio_dur = probe_duration(full_audio, ffprobe)
        log.debug(f"  full audio: {audio_dur:.1f}s")

        # --4) AI subtitles (word timestamps) ------------------------------
        cue_count =0
        detected = None
        if subtitles:
            words_file = input_dir / WORDS_FILE
            if words_file.exists():
                log.info("[4/5] Subtitles from the script timings (words.json)...")
                words, detected, prob = load_words(words_file), "script", 1.0
                whisper_model = "none (script timings)"
            else:
                log.info("[4/5] Generating subtitles (Faster-Whisper)...")
                words, detected, prob = transcribe(full_audio, whisper_model,
                                                   language)
            cues = words_to_cues(words, max_words=max_words or SUBTITLE_MAX_WORDS)
            subs = tmp / "subs.ass"
            write_ass(cues, subs, font_size=font_size, background=background)
            if not cues:
                raise RuntimeError("no subtitle cues could be built")
            write_srt(cues, out_path.with_suffix(".srt"))
            cue_count = len(cues)
            summary["language"] = detected
            summary["language_probability"] = round(prob, 3)
            summary["words"] = len(words)
            summary["cues"] = cue_count
            log.debug(f"  {cue_count} subtitle cues written")
        else:
            log.info("[4/5] Subtitles disabled")

        # --5) final encode: burn subtitles + AAC audio ---------------------
        log.info("[5/5] Mixing the sound and writing the video")
        # Encode next to the target and rename only after verification, so a
        # crash never leaves a broken file that looks finished.
        part = out_path.with_name(out_path.stem + ".part.mp4")
        if music:
            voice_only, full_audio = full_audio, tmp / "mixed_audio.wav"
            timing = input_dir / "words.json"
            curve = json.loads(timing.read_text(encoding="utf-8")).get("music") if timing.exists() else None
            distance = mix_music(voice_only, Path(music), audio_dur, full_audio, ffmpeg, curve)
            summary["voice_above_music"] = round(distance, 1)
            summary["music"] = Path(music).name
            log.debug(f"  background music: {Path(music).name}")
        effects = input_dir / "effects"
        if (effects / "effects.json").exists():
            before, full_audio = full_audio, tmp / "with_effects.wav"
            summary["effects"] = mix_effects(before, effects, full_audio, ffmpeg)
        args = ["-i", str(assembled), "-i", str(full_audio)]
        if subtitles:
            args += ["-filter_complex", "[0:v]subtitles=subs.ass[v]",
                     "-map", "[v]"]
        else:
            args += ["-map", "0:v"]
        loud = (measure_loudness(full_audio, ffmpeg)
                if LOUDNESS_LUFS is not None else None)
        if loud:
            args += ["-af", loud]
        args += ["-map", "1:a",
                 "-c:v", "libx264", "-preset", FINAL_PRESET,
                 "-crf", str(crf), "-threads", str(FFMPEG_THREADS),
                 "-pix_fmt", "yuv420p", "-r", str(FPS),
                 "-c:a", "aac", "-b:a", AUDIO_BITRATE, "-ar", "48000",
                 "-ac", "2", "-t", f"{sum(frames_list) / FPS:.3f}",
                 "-movflags", "+faststart",
                 "-metadata", f"title={title or out_path.stem}",
                 str(part)]
        try:
            run_ffmpeg(args, cwd=tmp, ffmpeg=ffmpeg, limit=1200 + 60 * total)
        except RuntimeError as exc:
            if "ffmpeg failed (-9)" not in str(exc):        # SIGKILL = low-RAM fallback
                raise
            log.info("  final encode was killed (low RAM) -> retry ultrafast")
            k = args.index("-preset") + 1
            args = args[:k] + ["ultrafast"] + args[k + 1:]
            run_ffmpeg(args, cwd=tmp, ffmpeg=ffmpeg, limit=1200 + 60 * total)

        final_dur = verify_output(part, sum(frames_list) / FPS, ffprobe)
        log.info("Playing the finished video once to check it")
        summary["measured"], summary["remarks"] = inspect_video(part, sum(frames_list), ffmpeg, ffprobe)
        if summary.get("voice_above_music", 99) < 9:
            summary["remarks"].append(f"the music is only {summary['voice_above_music']:.0f} LU below the voice and "
                                      "may cover words: lower MUSIC_LUFS")
        os.replace(part, out_path)
        elapsed = time.time() - t_start
        summary.update({
            "video_seconds": round(final_dur, 2),
            "audio_seconds": round(audio_dur, 2),
            "segments": len(pairs),
            "elapsed_sec": round(elapsed, 1),
            "whisper_model": whisper_model if subtitles else None,
            "crf": crf,
            "resolution": f"{WIDTH}x{HEIGHT}",
            "fps": FPS,
        })
        log.debug(f"DONE: {out_path}")
        log.debug(f"  video {final_dur / 60:.1f} min | {WIDTH}x{HEIGHT}@{FPS} | "
            f"crf {crf} | {len(pairs)} segments | "
            f"{cue_count} cues | {elapsed:.0f}s total")
        return summary
    finally:
        out_path.with_name(out_path.stem + ".part.mp4").unlink(missing_ok=True)
        if keep_temp:
            log.info(f"  temp kept: {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--_transcribe" in raw:            # internal: subtitles without voice timings
        logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
        return _transcribe_child(raw)
    parser = argparse.ArgumentParser(
        description="Story video pipeline. Choose the steps at the top of pipeline.py, "
                    "write the story in prompts.py.")
    parser.add_argument("--steps", help="only these steps, e.g. 1-5 or 9,11 "
                                        "(default: the switches in the file)")
    parser.add_argument("--overwrite", action="store_true",
                        help="make the chosen steps again even if they are finished")
    parser.add_argument("--check", action="store_true",
                        help="test the keys, tools and prompts; nothing is made")
    parser.add_argument("--dry-run", action="store_true",
                        help="save the filled-in prompts; nothing is paid for")
    parser.add_argument("--approve", nargs="+", metavar="NAME",
                        help='use these although a check objects, e.g. "Scene 6" "Clip 4" Script, or all')
    args = parser.parse_args(raw)

    selected = parse_steps(args.steps) if args.steps else switched_on()
    if not selected:
        raise SystemExit("FATAL: every step is switched off at the top of pipeline.py")
    warnings = check_prompts()
    out_dir = OUTPUT_DIR / title_folder(P.TITLE)
    if RELEASE_MODE not in ("final", "draft") or set(WAIT_FOR_APPROVAL) - {"script", "pictures", "voice"}:
        raise SystemExit('FATAL: RELEASE_MODE is "final" or "draft"; WAIT_FOR_APPROVAL may hold "script", '
                         '"pictures" and "voice"')
    setup_logging(out_dir)
    if args.check or args.dry_run:
        return _run(args, selected, out_dir, warnings)
    with only_run(out_dir) as alone:
        if not alone:
            log.error("This story is being made by another run at the moment. Wait until it has finished")
            return 2
        if args.approve:
            return approve(out_dir, args.approve)
        for folder in (out_dir, short_dir(out_dir)):          # left over from a run that was cut off
            shutil.rmtree(work_dir(folder) / "video_tmp", ignore_errors=True)
        return _run(args, selected, out_dir, warnings)


def _run(args: argparse.Namespace, selected: List[int], out_dir: Path, warnings: List[str]) -> int:
    started = time.monotonic()
    RUN_STEPS[:] = selected
    show_plan(selected, out_dir, args.overwrite or OVERWRITE)
    for text_line in warnings:
        log.warning(text_line)
    if args.dry_run:
        run_dry_run(selected, out_dir)
        return 0

    # Everything the chosen steps need is checked before the first paid request.
    chosen = set(STEP_NAMES if args.check else selected)
    text = bool(chosen & set(STEPS_BY_NUMBER))
    clips = 11 in chosen and ANIMATE_SCENES != [] or 16 in chosen and SHORT_CLIPS != []
    looks = CHECK_PICTURES and bool(chosen & {8, 9, 12, 14, 16}) or CHECK_CLIPS and clips
    draws = bool(chosen & {8, 9, 16}) or 14 in chosen and not THUMBNAIL_SCENE
    problems = check_requirements(text, draws or 14 in chosen or looks, bool(chosen & {10, 16}),
                                  bool(chosen & {12, 16}), clips, draws)
    if not args.check:
        problems += [f"{STEP_NAMES[n]} needs the text of step(s) {need} - turn them on too"
                     for n, need in missing_inputs(selected, load_cached_outputs(out_dir)).items()]
    if not problems:
        models = ([FAL_TEXT_MODEL] if draws and IMAGE_PROVIDER == "fal" else []) + (
            [CLIP_MODEL] if clips else [])
        problems = account_problems(out_dir, models, sorted(chosen & {10, 16}))
    if problems:
        log.error("Cannot start:\n%s", "\n".join(f"  - {p}" for p in problems))
        return 2
    global AI
    code = 1
    try:
        client: Optional[OpenAI] = None
        if (looks or CHECK_FACTS and 2 in chosen) and not text and (
                OpenAI is None or not os.environ.get("ARENA_API_KEY", "").strip()):
            log.warning("Without ARENA_API_KEY and the 'openai' package nothing is checked in this run")
        elif text or looks:
            client = OpenAI(api_key=os.environ["ARENA_API_KEY"].strip(),
                            base_url=ARENA_BASE_URL, timeout=REQUEST_TIMEOUT, max_retries=0)
        if args.check:
            run_preflight(client)
            return 0
        AI = client
        announce_costs(selected, out_dir)
        code = run_pipeline(selected, client, out_dir, args.overwrite or OVERWRITE)
    except KeyboardInterrupt:
        log.error("Interrupted. Finished work is kept; run again to continue.")
        code = 130
    except SpendingLimit as exc:
        log.error("%s%s", str(exc)[0].upper(), str(exc)[1:])
    except Exception as exc:
        log.error("STOPPED: %s", exc)
        log.debug("Details", exc_info=True)
    show_result(out_dir, started, code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
