#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal PDF -> cleaned DOCX + EPUB 3 book builder (batch edition, v3)
=======================================================================

Works on ordinary, scanned, Archive.org, and PDFDrive PDFs, in English or Hindi.
It can process one PDF or every PDF in the `books/` folder, and it is designed
to be re-run safely: finished books are skipped unless you pass --force, and
extracted text is cached so a stopped batch resumes quickly.

What "clean" means here
-----------------------
* Footnotes are removed by default: bottom-of-page blocks in a smaller font,
  blocks below a footnote rule, and superscript footnote reference marks.
  Use --keep-footnotes to retain them.
* The book's own table-of-contents pages are dropped by default (the generated
  DOCX headings and EPUB navigation replace them). Use --keep-toc to retain
  them.
* Sanskrit is removed by default: Devanagari verses, mantras, and shlokas are
  detected separately from Hindi prose, and romanized (IAST) transliteration
  blocks are dropped too. Only English (Latin) and Hindi (Devanagari
  vernacular) text is written to the DOCX/EPUB. Use --keep-sanskrit or
  --keep-iast to keep either one.
* OCR garbage, scan borders, binding shadows, running headers/footers,
  hyphenation, glued words, and spaced-out headings are repaired.
* Image-only PDFs (scans with no selectable text) are detected automatically
  and OCRed end to end when Tesseract is available. If OCR is unavailable or
  fails, the book is reported as "needs-ocr" with the reason instead of being
  written as an empty file.
* Pages whose embedded OCR layer is missing or was OCRed in the wrong language
  are re-OCRed at high DPI when Tesseract is available (hybrid mode). Hindi
  books are OCRed with eng+hin when that language pack is installed.

Choosing languages
------------------
`--langs en,hi` (default) keeps both scripts. `--langs en` produces an
English-only book, `--langs hi` a Hindi-only book. `--keep-sanskrit` and
`--keep-iast` disable the corresponding removals; `--keep-footnotes` and
`--keep-toc` keep what is otherwise discarded.

Batch usage
-----------
    python pdf_to_docx_to_epub.py                    # clean every PDF in books/
    python pdf_to_docx_to_epub.py --analyze          # only report, convert nothing
    python pdf_to_docx_to_epub.py --force            # rebuild existing outputs
    python pdf_to_docx_to_epub.py --only Dyczkowski  # one or more filename filters
    python pdf_to_docx_to_epub.py --limit 3          # first three books only
    python pdf_to_docx_to_epub.py "books/My Book.pdf" --title "My Book" --author "A. Author"

Outputs are named after the book title and written into `doc/` and `epub/`
folders next to each PDF: `books/doc/<Book Title>.docx` and
`books/epub/<Book Title>.epub`. Use --outdir to put both formats in one
chosen folder instead. A machine-readable and a Markdown report are written
for batch runs: books/_batch_report.json / .md.

Per-book customization
----------------------
    python pdf_to_docx_to_epub.py --write-config      # write books/conversion_config.json
    python pdf_to_docx_to_epub.py                     # auto-loads that config next run
    python pdf_to_docx_to_epub.py --langs en           # English-only output
    python pdf_to_docx_to_epub.py --keep-toc           # keep the source TOC pages

The config can set title, author, OCR mode, page range, languages, skip flags,
and output paths for individual files, matched by exact filename, stem, or
glob. It is loaded automatically from the books folder (or pass `--config`).
See `--write-config` output for the format.

Requirements
------------
    python -m pip install -r requirements.txt
    Tesseract OCR (optional but recommended for scanned PDFs):
      Windows: https://github.com/UB-Mannheim/tesseract/wiki
      Linux:   sudo apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-san

Exit codes: 0 = all requested work done, 1 = at least one book failed, was
            empty, or needs Tesseract OCR, 2 = invalid command line/config.
"""

from __future__ import annotations

import argparse
import atexit
import datetime
import fnmatch
import hashlib
import html
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import uuid
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

# Prevent Tesseract's internal OpenMP threads from fighting across workers.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

try:  # PyMuPDF
    import pymupdf as fitz
except ImportError:  # older PyMuPDF releases only expose ``fitz``
    import fitz
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# =============================================================================
# CONFIGURATION
# =============================================================================

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_BOOKS_DIR = SCRIPT_DIR / "books"
DEFAULT_MODE = "hybrid"
DEFAULT_OCR_DPI = 300
DEFAULT_SAMPLE_PAGES = 24
CACHE_VERSION = 4

CACHE_DIR_NAME = ".book_cache"
REPORT_BASENAME = "_batch_report"

# Crop ratios (fraction of page) to strip headers, footers, and scan borders.
HEADER_CUTOFF_RATIO = 0.11
FOOTER_CUTOFF_RATIO = 0.935
LEFT_CUTOFF_RATIO = 0.045
RIGHT_CUTOFF_RATIO = 0.955

# OCR cropping: keep nearly the full scan so tightly-margined pages are not cut.
OCR_TOP_RATIO = 0.03
OCR_BOTTOM_RATIO = 0.97
OCR_LEFT_RATIO = 0.04
OCR_RIGHT_RATIO = 0.96
OCR_BLANK_MIN = 245          # a page with no pixel darker than this is blank

# Footnote detection
FOOTNOTE_BODY_LIMIT = 0.62      # body font is measured above this line
FOOTNOTE_SMALL_RATIO = 0.87     # smaller than body -> footnote candidate
FOOTNOTE_ZONE_START = 0.55      # never look for footnotes above this line

WINDOWS_TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
]

HINDI_FONTS = ("Nirmala UI", "Noto Serif Devanagari", "Mangal", "Kohinoor Devanagari", "Arial Unicode MS")
LATIN_FONTS = ("Georgia", "Palatino Linotype", "Book Antiqua", "Liberation Serif", "Times New Roman")


# =============================================================================
# UNICODE / LANGUAGE CONSTANTS
# =============================================================================

DEVANAGARI_RANGE = "\u0900-\u097F"
LATIN_RANGE = "A-Za-z\u00C0-\u024F\u1E00-\u1EFF"

RE_DEVANAGARI = re.compile(f"[{DEVANAGARI_RANGE}]")
RE_LATIN = re.compile(f"[{LATIN_RANGE}]")
RE_DEVANAGARI_RUN = re.compile(f"[{DEVANAGARI_RANGE}]+")
# A phrase of Devanagari words counts as one unit (so a whole shloka is judged together).
RE_DEVANAGARI_PHRASE = re.compile(
    f"[{DEVANAGARI_RANGE}]+(?:[ \\t\\u00a0]+[{DEVANAGARI_RANGE}]+)*"
)
RE_DEVANAGARI_WORD = re.compile(f"^[{DEVANAGARI_RANGE}][{DEVANAGARI_RANGE}\u200c\u200d]+$")
# Devanagari letters/matras/signs, but not danda or digits.
RE_DEVANAGARI_LETTER = re.compile("[\u0900-\u0963\u0971-\u097F]")
RE_LATIN_WORD = re.compile(f"[{LATIN_RANGE}][{LATIN_RANGE}'\u2019\\-]*")

DEVANAGARI_DIGITS = "०१२३४५६७८९"
RE_DEVANAGARI_DIGITS = re.compile(f"[{DEVANAGARI_DIGITS}]+")
RE_STANDALONE_NUM = re.compile(
    rf"^(?:[ivxlcdm]+|[\d{DEVANAGARI_DIGITS}]{{1,4}})$", re.IGNORECASE
)

MATRA_CHARS = frozenset("ािीुूृॄेैोौंँः्")
# Letters that essentially never occur in modern Hindi prose; they show up in
# Sanskrit, Vedic text, and in OCR that mangled Devanagari.
DEVANAGARI_RARE_CHARS = frozenset("ॊॆॣॢ॓॔ॕॖॗॺॻॼॽॾॿ")

# Words that strongly indicate Hindi / Devanagari vernacular prose.
HINDI_WORDS = frozenset(
    """
    है हैं था थी थे का के की को में से और नहीं यह वह ये वे हुआ हुई कर किया गया गई
    लिए साथ अपने मेरे तुम आप जो कि पर भी तो ही क्या कैसे क्यों जब तब अब बहुत
    कम अधिक चाहिए सकता सकते सकती रहा रही रहे द्वारा इस उस एक होना होता होती होते
    करने करता करते बात लोग या वाला वाली वाले हम उनका उनके इनके जैसे वैसे तरह सभी
    कोई कुछ अपनी अपना अपने योगी योग साधक साधना मन शरीर प्राण ध्यान चित्त गुरु
    शिष्य ज्ञान कर्म धर्म मोक्ष प्रकृति पुरुष जीव ब्रह्मांड अनुभव विचार भाव
    इच्छा शक्ति कुंडलिनी चक्र नाड़ी मंत्र तंत्र वेदांत योगाभ्यास अभ्यास समाधि
    आत्मा परमात्मा संसार सत्य असत्य अंधकार प्रकाश जीवन मरण जन्म काल देश समय
    आणि आहे नाही हे हा ही ते ती जे मध्ये करून म्हणून होते त्यांनी आपल्या
    """.split()
)

# Words that strongly indicate Sanskrit.
SANSKRIT_WORDS = frozenset(
    """
    इति एव च तत् यत् तस्य अस्य इदम् तस्मात् तस्माद् तस्मिन् यथा तथा हि वा अपि न
    स्यात् भवति अस्ति सन्ति भवेत् उक्तम् उक्तः किम् कः का कम् वेद नमः श्री ॐ
    अहम् त्वम् वयम् सः सा ते मे नः वः एतत् एषः एषा तेषाम् तेषां अत्र यत्र कुत्र
    सर्वम् सर्वे सर्वं मन्त्रः मन्त्रं शक्तिः शक्तिं परम् ब्रह्म नाम देवि देवः
    शिवः शिवं शक्तिः तत्त्वम् तत्त्वं ज्ञानम् ज्ञानं मोक्षः कर्म धर्मः धर्मं
    कालः लोकः लोकं गुरुः गुरुं शिष्यः शिष्यं सत् चित् आनन्दः आनन्दं पुनः
    एवं एवम् तत्र अतः अत एव चैव चापि तथा च इति हि किल खलु अपि उत तु
    यदा तदा यदि तर्हि अथ अत्र अधुना इह इदानीम् प्रति अनु उप अप सम
    भगवान् भगवान् देवः देवी देवता ऋषिः ऋषि मुनिः मुनि
    """.split()
)

# IAST / diacritic transliteration detection.
IAST_DIACRITICS = frozenset(
    "āīūṛṝḷḹēōṃḥśṣṭḍṇñṅĀĪŪṚṜḶḸĒŌṂḤŚṢṬḌṆÑṄ"
    "âêîôûäëïöüçÂÊÎÔÛÄËÏÖÜÇ"
)
# Romanized Sanskrit function words and word shapes (used without diacritics).
SANSKRIT_ROMAN_HINTS = frozenset(
    "cha ca iti eva tu hi api vā va syāt syat bhavet bhavati asti nāsti nāma nama "
    "atha tatra yathā tathā idam etat tad yad".split()
)
RE_SANSKRIT_ROMAN_SHAPE = re.compile(
    r"(?:sya|tv[āa]|ena|ān[āa]ṃ|āy|āḥ|īm|kt|kṣ|śc|ṣṭ|ṇ[āa]|īś|eś|ṃ|ḥ)"
)

ENGLISH_STOPWORDS = frozenset(
    """
    the of and to in is that this with for as by it are was on be or from at which
    not a an has have had were will would can could these those its his her their
    but if then than so do does did also into upon all any there here they we you
    i he she who what when where how why more most no only such some other one two
    three about after before between during through under over up down out
    """.split()
)


def _devanagari_words(text: str) -> list[str]:
    """Return Devanagari words with punctuation and digits stripped from the edges."""
    words: list[str] = []
    for raw in re.split(r"\s+", text):
        token = raw.strip("।॥.,;:!?\"'()[]{}“”‘’<>/\\|—–-0123456789" + DEVANAGARI_DIGITS)
        token = token.replace("\u200c", "").replace("\u200d", "")
        # Ignore punctuation-only tokens such as "।" and "॥".
        if token and RE_DEVANAGARI_LETTER.search(token):
            words.append(token)
    return words


def devanagari_language(text: str) -> str:
    """
    Decide whether a Devanagari passage is Sanskrit or Hindi/vernacular.

    Returns "sa", "hi", or "unknown". The test uses function words plus
    script statistics that separate the two languages well in real books:
    Sanskrit has word-final visarga (ः) and virama (्), fewer matras, and a
    higher consonant-cluster density; Hindi/Marathi almost never have either
    ending.
    """
    letters = RE_DEVANAGARI.findall(text)
    n = len(letters)
    if n < 5:
        return "unknown"

    words = _devanagari_words(text)
    if not words:
        return "unknown"

    nw = len(words)
    hi_hits = sum(1 for w in words if w in HINDI_WORDS)
    sa_hits = sum(1 for w in words if w in SANSKRIT_WORDS)

    visarga_rate = text.count("ः") / n
    virama_rate = text.count("्") / n
    matra_rate = sum(1 for c in letters if c in MATRA_CHARS) / n
    chandrabindu_rate = text.count("ँ") / n
    vir_end = sum(1 for w in words if w.endswith("्")) / nw
    vis_end = sum(1 for w in words if w.endswith("ः")) / nw

    sa_score = 3.0 * sa_hits / nw + 5.0 * vir_end + 6.0 * vis_end
    if visarga_rate >= 0.012:
        sa_score += 2.0
    elif visarga_rate >= 0.005:
        sa_score += 1.0
    if virama_rate >= 0.13:
        sa_score += 1.2
    elif virama_rate >= 0.10:
        sa_score += 0.6
    if matra_rate <= 0.21:
        sa_score += 0.6
    rare_rate = sum(1 for c in letters if c in DEVANAGARI_RARE_CHARS) / n
    if rare_rate >= 0.01:
        sa_score += 2.0

    hi_score = 3.0 * hi_hits / nw
    if chandrabindu_rate >= 0.001:
        hi_score += 1.2
    # A high matra rate only supports Hindi when Hindi function words are present;
    # on its own it also describes Sanskrit written in Devanagari.
    if hi_hits and matra_rate >= 0.26:
        hi_score += 0.8

    if sa_score >= 1.5 and sa_score >= hi_score + 0.9:
        return "sa"
    if hi_score >= 0.75 and hi_score >= sa_score + 0.5:
        return "hi"
    return "unknown"


def is_iast_transliteration(text: str) -> bool:
    """
    Detect a romanized Sanskrit passage such as
    "Iyam khalu mahāmudrā mahāsiddhaih pradarśitā".
    English prose with a few diacritics (Śaiva, Kṣemarāja) is kept because it
    contains ordinary English function words.
    """
    words = RE_LATIN_WORD.findall(text)
    if len(words) < 4:
        return False
    diacritic_words = sum(1 for w in words if any(c in IAST_DIACRITICS for c in w))
    stop_words = sum(1 for w in words if w.lower() in ENGLISH_STOPWORDS)
    return (
        diacritic_words / len(words) >= 0.45
        and stop_words / len(words) <= 0.08
    )


def _looks_romanized_sanskrit(word: str) -> bool:
    lower = word.lower()
    if lower in SANSKRIT_ROMAN_HINTS:
        return True
    if any(c in IAST_DIACRITICS for c in word):
        return True
    if RE_SANSKRIT_ROMAN_SHAPE.search(word):
        return True
    return lower.endswith(("am", "asya", "ena", "ānām", "aḥ", "īm"))


def is_romanized_sanskrit_line(text: str) -> bool:
    """Detect an ASCII/IAST transliteration line without English function words."""
    words = RE_LATIN_WORD.findall(text)
    if len(words) < 2 or len(words) > 20:
        return False
    if any(w.lower() in ENGLISH_STOPWORDS for w in words):
        return False
    if sum(_looks_romanized_sanskrit(w) for w in words) / len(words) < 0.6:
        return False
    return any(
        any(c in IAST_DIACRITICS for c in w)
        or RE_SANSKRIT_ROMAN_SHAPE.search(w)
        or w.lower() in SANSKRIT_ROMAN_HINTS
        for w in words
    )


def strip_romanized_prefix(text: str) -> str:
    """
    Remove a transliterated verse that shares a line with its English translation,
    e.g. "proktam yogamathasya lakshanamidam The room should have a small door...".
    Only a leading run of clearly Sanskrit-looking words is removed.
    """
    matches = list(RE_LATIN_WORD.finditer(text))
    if len(matches) < 3:
        return text
    stop_index = next(
        (i for i, m in enumerate(matches) if m.group(0).lower() in ENGLISH_STOPWORDS),
        None,
    )
    if stop_index is None or stop_index < 2:
        return text

    prefix = [m.group(0) for m in matches[:stop_index]]
    if any(w.lower() in ENGLISH_STOPWORDS for w in prefix):
        return text

    if sum(_looks_romanized_sanskrit(w) for w in prefix) / len(prefix) < 0.55:
        return text
    if not any(
        any(c in IAST_DIACRITICS for c in w)
        or RE_SANSKRIT_ROMAN_SHAPE.search(w)
        or w.lower() in SANSKRIT_ROMAN_HINTS
        for w in prefix
    ):
        return text

    return text[matches[stop_index].start():]


def is_iast_fragment(text: str) -> bool:
    """
    Detect a short romanized-Sanskrit fragment such as a transliterated verse
    line split by the PDF layer: "Alpadvāramarandhragartavivaram".
    Ordinary English words with one accent (café, Śiva) are kept.
    """
    words = RE_LATIN_WORD.findall(text)
    if not words or len(words) > 4:
        return False
    if any(w.lower() in ENGLISH_STOPWORDS for w in words):
        return False
    diacritic_words = [w for w in words if any(c in IAST_DIACRITICS for c in w)]
    if not diacritic_words or len(diacritic_words) / len(words) < 0.5:
        return False
    strong = any(
        sum(1 for c in w if c in IAST_DIACRITICS) >= 2
        or w.endswith(("ḥ", "ṃ", "ā", "ī", "ū", "ṛ", "ś", "ṣ", "ṇ", "ṭ", "ḍ", "am"))
        for w in diacritic_words
    )
    return strong


def script_shares(text: str) -> tuple[float, float]:
    """Return (Devanagari share, Latin share) of the letters in `text`."""
    dev = len(RE_DEVANAGARI.findall(text))
    latin = len(RE_LATIN.findall(text))
    total = dev + latin
    if total == 0:
        return 0.0, 0.0
    return dev / total, latin / total


# =============================================================================
# TEXT CLEANING PATTERNS
# =============================================================================

# Targeted OCR fixes for recurring Sanskrit / academic scan misreads.
OCR_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\ufffd", "-"),
    (r"\u00ad", ""),
    (r"\bK[§\$sṣ]emar[aā]ja\b", "Kṣemarāja"),
    (r"\bSa(?:fi|ri|ṅ|n)kara\b", "Śaṅkara"),
    (r"\bSiva\b", "Śiva"),
    (r"\bSakti\b", "Śakti"),
    (r"\bSaivism\b", "Śaivism"),
    (r"\bSaivite\b", "Śaivite"),
    (r"\bSaiva\b", "Śaiva"),
    (r"\bSakta\b", "Śākta"),
    (r"\bSpandasakti\b", "Spandaśakti"),
    (r"\bMayasakti\b", "Māyāśakti"),
    (r"\bMaya\b", "Māyā"),
    (r"\bAgamas\b", "Āgamas"),
    (r"\bAgamic\b", "Āgamic"),
    (r"\bSivasutra\b", "Śivasūtra"),
    (r"\byisarga\b", "visarga"),
    (r"\bpuryasfaka\b", "puryaṣṭaka"),
    (r"\bpurnahant[aā]\b", "pūrṇāhantā"),
    (r"\bpiirnahanta\b", "pūrṇāhantā"),
    (r"\bsdmdnyaspanda\b", "sāmānyaspanda"),
    (r"\bsamanyaspanda\b", "sāmānyaspanda"),
    (r"\bvise[sṣ]aspanda\b", "viśeṣaspanda"),
    (r"\byise\$aspanda\b", "viśeṣaspanda"),
    (r"\bmahdvydpti\b", "mahāvyāpti"),
    (r"\bciddkdsa\b", "cidākāśa"),
    (r"\bcidakasa\b", "cidākāśa"),
    (r"\bantahkararia\b", "antaḥkaraṇa"),
    (r"\bpratibha\b", "pratibhā"),
    (r"\bcamatkara\b", "camatkāra"),
    (r"\bsvatantrya\b", "svātantrya"),
    (r"\bvimarsa\b", "vimarśa"),
    (r"\bprakasa\b", "prakāśa"),
    (r"\bSomananda\b", "Somānanda"),
    (r"\bMahesvarananda\b", "Maheśvarānanda"),
    (r"\bRajanaka\b", "Rājānaka"),
    (r"\bpure\s+T\s+consciousness\b", "pure 'I' consciousness"),
    (r"\buniversal\s+T\s+consciousness\b", "universal 'I' consciousness"),
    (r"\btranscendental\s+T\s+consciousness\b", "transcendental 'I' consciousness"),
    (r"\b4I-ness'", "'I-ness'"),
    (r"\b4I\s+am'", "'I am'"),
    (r"\{([A-Za-zāīūṛṝḷḹṅñṭḍṇśṣṃḥ\-\s]+)\}", r"(\1)"),
]

RE_OCR_FIXES = [(re.compile(p), r) for p, r in OCR_REPLACEMENTS]

# Characters that are very unlikely in a clean book and signal scan noise.
RE_GARBAGE_CHARS = re.compile(r"[€¢£¥§¶¤¬^~\\|<>@#*_=+]")
RE_BRACE_TOKEN = re.compile(r"\{[A-Za-z]+\}")

RE_FOOTNOTE_START = re.compile(
    rf"^(?:\d{{1,3}}|[{DEVANAGARI_DIGITS}]{{1,3}}|[*†‡§¶°])\s+[A-Za-z\"'“(‘\u0900-\u097F]"
)
RE_NUMBERED_ITEM = re.compile(rf"^(?:\d+|[{DEVANAGARI_DIGITS}]+)[\.\)]\s")

# De-glue common English prepositions/articles fused to Capitalized words.
RE_GLUED_PREP = re.compile(
    r"\b(of|in|to|and|the|by|for|from|with|as|at|on|that)([A-ZŚṢĀĪŪ][a-zāīūṛśṣ]{2,})\b"
)

# Margin noise at line boundaries (scan borders / binding shadows).
RE_LEADING_MARGIN_NOISE = re.compile(r"^[\|_~©\s]+(?=[A-Za-z\"'“‘(]|" + f"[{DEVANAGARI_RANGE}])")
RE_TRAILING_MARGIN_NOISE = re.compile(r"(?<=[A-Za-z\.\,\!\?\"”'’\)।॥])[\|_~©\s]+$")
RE_MIDLINE_BORDER_NOISE = re.compile(r"\s+[\|_~©]\s+")

RE_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:?!।॥])")
RE_MULTI_SPACE = re.compile(r"\s+")
RE_PARA_SPLIT = re.compile(r"\n\s*\n")
RE_HYPHEN_NEWLINE = re.compile(r"-\s*\n\s*")
RE_SINGLE_NEWLINE = re.compile(r"\s*\n\s*")
RE_BRACKET_REF = re.compile(r"\[\d{1,3}\]")
RE_EMPTY_BRACKETS = re.compile(r"\(\s*\)|\[\s*\]")

# Safe (legacy) footnote-number stripping. Disabled by default because it can
# eat real numbers such as "in 1980, 12 copies".
RE_FOOTNOTE_AFTER_PUNCT = re.compile(r"((?<!\d)[.,]|[;:\"”’\)])(\d{1,3})(?=\s|$)")
RE_FOOTNOTE_AFTER_WORD = re.compile(r"([a-zāīūṛṝḷṅñṭḍṇśṣṃḥ])(\d{1,3})(?=\s|[.,;:]|$)")

# Chapter openers (English + Devanagari).
RE_CHAPTER_ROMAN_ONLY = re.compile(
    r"^(I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII|XIII|XIV|XV|XVI|XVII|XVIII|XIX|XX)$"
)
RE_CHAPTER_DECORATED_NUM = re.compile(
    rf"^[-~—–\s]*(\d{{1,2}}|[{DEVANAGARI_DIGITS}]{{1,3}}|[IVXLCDM]{{1,4}})[-~—–\s]*$"
)
RE_CHAPTER_NAMED = re.compile(
    r"^(?:CHAPTER|SECTION|PART|BOOK|Canto|CANTO|AWAKENING|UNMEṢA|UNMESA)\s+"
    r"(?:[IVXLCDM]+|\d+|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE)\b.*$",
    re.IGNORECASE,
)
DEVANAGARI_ORDINALS = (
    r"(?:प्रथम|द्वितीय|तृतीय|चतुर्थ|पंचम|षष्ठ|सप्तम|अष्टम|नवम|दशम|"
    r"एकादश|द्वादश|त्रयोदश|चतुर्दश|पंचदश|षोडश|सप्तदश|अष्टादश|नवदश|विंशति|"
    r"[\u0900-\u097F]+(?:वाँ|वां))"
)
DEV_CHAPTER_WORDS = (
    r"(?:अध्याय|प्रकरण|परिच्छेद|उल्लास|पटल|तरंग|तरङ्ग|आह्निक|खण्ड|भाग|सर्ग)"
    r"(?:ः|म्)?"
)
DEV_CHAPTER_NUM = (
    rf"(?:\d+|[{DEVANAGARI_DIGITS}]+|[IVXLCDM]+|एक|दो|तीन|चार|पाँच|पांच|छह|"
    rf"सात|आठ|नौ|दस|ग्यारह|बारह)"
)
RE_CHAPTER_NAMED_DEV = re.compile(
    rf"^(?:अथ\s+)?(?:{DEV_CHAPTER_WORDS}\s*[-–—:.]?\s*{DEV_CHAPTER_NUM}(?=\s|$|[.:])"
    rf"|{DEVANAGARI_ORDINALS}(?:ं|ः)?\s+{DEV_CHAPTER_WORDS}(?=\s|$|[.:])).*$"
)
RE_CHAPTER_PREFIX_EN = re.compile(
    r"^(?:CHAPTER|SECTION|PART|BOOK|Canto|CANTO|AWAKENING|UNMEṢA|UNMESA)\s+"
    r"(?:[IVXLCDM]+|\d+|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|"
    r"ELEVEN|TWELVE)\b[.:\s–—-]*",
    re.IGNORECASE,
)
RE_CHAPTER_PREFIX_DEV = re.compile(
    rf"^(?:अथ\s+)?(?:{DEV_CHAPTER_WORDS}\s*[-–—:.]?\s*{DEV_CHAPTER_NUM}"
    rf"|{DEVANAGARI_ORDINALS}(?:ं|ः)?\s+{DEV_CHAPTER_WORDS})"
    rf"[.:\s–—-]*"
)
RE_TOC_LEADER = re.compile(r"(?:\.\s*){3,}|(?:…\s*){2,}|(?:-\s*){4,}")
RE_CONTENTS_HEADING = re.compile(
    r"^(?:contents|table of contents|विषय[\s-]*सूची|अनुक्रमणिका)$", re.IGNORECASE
)
RE_FRONT_BACK_CHAPTER = re.compile(
    r"^(?:INTRODUCTION|PREFACE|FOREWORD|ACKNOWLEDGEMENTS|ACKNOWLEDGMENTS|"
    r"ABBREVIATIONS|NOTES|BIBLIOGRAPHY|INDEX|APPENDIX(?:\s+[A-Z0-9]+)?|"
    r"CONTENTS|ILLUSTRATIONS|GLOSSARY|"
    r"प्रस्तावना|भूमिका|आभार|अनुक्रमणिका|विषय[\s-]*सूची|परिशिष्ट|"
    r"निष्कर्ष|उपसंहार|लेखक[\s-]*परिचय|संक्षिप्तियाँ|शब्दार्थ|ग्रंथ[\s-]*सूची)$",
    re.IGNORECASE,
)


# =============================================================================
# LANGUAGE OPTIONS AND FILTER
# =============================================================================

@dataclass(frozen=True)
class LanguageOptions:
    """Which scripts/languages are allowed in the output."""

    languages: tuple[str, ...] = ("en", "hi")
    drop_sanskrit: bool = True
    drop_iast: bool = True
    keep_footnotes: bool = False
    keep_toc: bool = False

    def allows(self, code: str) -> bool:
        return code in self.languages

    def signature(self) -> str:
        return f"langs={','.join(self.languages)};sa={int(self.drop_sanskrit)};" \
               f"iast={int(self.drop_iast)};fn={int(self.keep_footnotes)};" \
               f"toc={int(self.keep_toc)}"


@dataclass
class FilterStats:
    sanskrit_blocks: int = 0
    sanskrit_spans: int = 0
    iast_blocks: int = 0
    iast_lines: int = 0
    toc_lines: int = 0
    foreign_blocks: int = 0
    footnote_blocks: int = 0
    superscript_refs: int = 0
    empty_blocks: int = 0
    pages_skipped: int = 0
    ocr_empty_pages: int = 0

    def add(self, other: "FilterStats") -> None:
        for name in self.__dataclass_fields__:  # type: ignore[attr-defined]
            setattr(self, name, getattr(self, name) + getattr(other, name))

    def as_dict(self) -> dict[str, int]:
        return {name: int(getattr(self, name)) for name in self.__dataclass_fields__}  # type: ignore[attr-defined]


class LanguageFilter:
    """
    Decides what survives: Hindi prose and English prose. Sanskrit (Devanagari
    verses and IAST transliteration) is dropped when `drop_sanskrit` is set.
    """

    def __init__(self, options: LanguageOptions, book_script: str = "en") -> None:
        self.options = options
        self.book_script = book_script
        self.stats = FilterStats()

    # -- public API ---------------------------------------------------------

    def filter_block(self, text: str) -> str | None:
        text = text.strip()
        if not text:
            return None

        dev = len(RE_DEVANAGARI.findall(text))
        latin = len(RE_LATIN.findall(text))

        if dev == 0 and latin == 0:
            # Numbers, page numbers, ornaments: keep for now, page-level checks drop them.
            return text

        if dev == 0:
            if not self.options.allows("en"):
                self.stats.foreign_blocks += 1
                return None
            if self.options.drop_iast and latin >= 20 and is_iast_transliteration(text):
                self.stats.iast_blocks += 1
                return None
            return text

        # A block mixing Devanagari verse with its IAST transliteration is still Sanskrit.
        if self.options.drop_iast and latin >= 20 and is_iast_transliteration(text):
            self.stats.iast_blocks += 1
            return None

        dev_share = dev / (dev + latin) if (dev + latin) else 0.0
        style = devanagari_language(text)
        block_lang = "sa" if style == "sa" else ("hi" if style == "hi" else "unknown")

        # Pure / mostly Devanagari block.
        if dev_share >= 0.5:
            if not self.options.allows("hi"):
                self.stats.foreign_blocks += 1
                return None
            # In a Sanskrit book every Devanagari block is Sanskrit (OCR noise often
            # fools the classifier), so drop them all.
            if (
                self.options.drop_sanskrit
                and self.book_script == "sa"
            ):
                self.stats.sanskrit_blocks += 1
                return None
            if block_lang == "sa" and self.options.drop_sanskrit:
                self.stats.sanskrit_blocks += 1
                return None
            if block_lang == "unknown":
                # Unclassifiable short Devanagari in an English/Sanskrit book is a
                # stray mantra or verse; in a Hindi book it is usually a heading or
                # a proper name, so keep only plausible words.
                if self.options.drop_sanskrit and self.book_script in ("en", "sa"):
                    self.stats.sanskrit_blocks += 1
                    return None
                if self.options.drop_sanskrit and self.book_script == "hi":
                    _latin_ratio, dev_ratio = _wordlike_ratio(text)
                    if dev < 6 or (dev_ratio < 0.6 and not is_chapter_like(text)):
                        self.stats.sanskrit_blocks += 1
                        return None
            return text

        # Mixed Latin + Devanagari: keep Hindi runs, remove Sanskrit / mantra runs.
        cleaned = self._filter_inline(text)
        if cleaned is None:
            return None
        if self.options.drop_iast and is_iast_transliteration(cleaned):
            self.stats.iast_blocks += 1
            return None
        # A substantially Devanagari block with no Hindi left is usually a Sanskrit
        # verse plus its transliteration gloss. Keep a real English sentence such as
        # "The mantra ॐ नमः शिवाय is chanted." (it has English function words).
        latin_part = RE_DEVANAGARI_PHRASE.sub(" ", text)
        latin_words = RE_LATIN_WORD.findall(latin_part)
        stop_ratio = (
            sum(1 for word in latin_words if word.lower() in ENGLISH_STOPWORDS)
            / len(latin_words)
            if latin_words else 1.0
        )
        if (
            self.options.drop_sanskrit
            and dev_share >= 0.30
            and stop_ratio <= 0.10
            and not getattr(self, "_inline_kept_hindi", False)
        ):
            self.stats.sanskrit_blocks += 1
            return None
        return cleaned

    def keep_text(self, text: str) -> bool:
        """True when a block is worth writing out after filtering."""
        if not text or not text.strip():
            return False
        if len(re.findall(r"[A-Za-z\u0900-\u097F]", text)) >= 2:
            return True
        return bool(re.fullmatch(r"[\d\s.,;:!?()\[\]„“”\"'—–-]+", text)) and bool(
            re.search(r"\d{2,}", text)
        )

    # -- internals ----------------------------------------------------------

    def _filter_inline(self, text: str) -> str | None:
        drop_sa = self.options.drop_sanskrit
        self._inline_kept_hindi = False

        def replace(match: re.Match[str]) -> str:
            run = match.group(0)
            if not self.options.allows("hi"):
                self.stats.foreign_blocks += 1
                return " "
            style = devanagari_language(run)
            if style == "sa":
                if drop_sa:
                    self.stats.sanskrit_spans += 1
                    return " "
                return run
            if style == "hi":
                self._inline_kept_hindi = True
                return run
            # Unknown short runs: keep only in a Hindi book, otherwise treat as mantra.
            if self.book_script == "hi":
                self._inline_kept_hindi = True
                return run
            if drop_sa:
                self.stats.sanskrit_spans += 1
                return " "
            return run

        cleaned = RE_DEVANAGARI_PHRASE.sub(replace, text)

        # If no Devanagari letters remain, remove orphan punctuation/digits.
        if not RE_DEVANAGARI.search(cleaned):
            cleaned = RE_DEVANAGARI_DIGITS.sub("", cleaned)
            cleaned = re.sub(r"[।॥]+", "", cleaned)
        cleaned = RE_EMPTY_BRACKETS.sub("", cleaned)
        cleaned = RE_SPACE_BEFORE_PUNCT.sub(r"\1", cleaned)
        cleaned = RE_MULTI_SPACE.sub(" ", cleaned).strip(" ,;:")
        cleaned = cleaned.strip()

        if not self.keep_text(cleaned):
            self.stats.empty_blocks += 1
            return None
        return cleaned


# =============================================================================
# GIBBERISH / OCR-QUALITY DETECTION (SCRIPT AWARE)
# =============================================================================

def _wordlike_ratio(text: str) -> tuple[float, float]:
    """Return (Latin wordlike token ratio, Devanagari token ratio)."""
    tokens = [t for t in text.split() if any(c.isalnum() for c in t)]
    if not tokens:
        return 0.0, 0.0
    latin_good = sum(
        1
        for t in tokens
        if re.fullmatch(rf"[{LATIN_RANGE}][{LATIN_RANGE}'’\-]{{2,}}", t.strip(".,;:?!\"'()[]—–-"))
    )
    dev_good = sum(
        1
        for t in tokens
        if re.fullmatch(rf"[{DEVANAGARI_RANGE}][{DEVANAGARI_RANGE}\u200c\u200d।॥\-]{{0,}}",
                        t.strip(".,;:?!\"'()[]—–-"))
    )
    return latin_good / len(tokens), dev_good / len(tokens)


def embedded_text_is_degraded(raw_text: str) -> bool:
    """
    Detect pages whose embedded text layer is missing, degraded, or was OCRed
    in the wrong language (e.g. Devanagari/digit salad over English text).
    Works for both Latin and Devanagari books.
    """
    stripped = raw_text.strip()
    if len(stripped) < 40:
        return True

    n_chars = len(stripped)
    dev_chars = len(RE_DEVANAGARI.findall(stripped))
    latin_chars = len(RE_LATIN.findall(stripped))
    dev_share = dev_chars / max(dev_chars + latin_chars, 1)

    garbage_count = len(RE_GARBAGE_CHARS.findall(stripped)) + stripped.count("\ufffd") * 2
    if garbage_count / n_chars > 0.015:
        return True

    tokens = stripped.split()
    if len(tokens) >= 15:
        latin_ratio, dev_ratio = _wordlike_ratio(stripped)
        if dev_share >= 0.5:
            # Devanagari page: genuine Hindi/Sanskrit has mostly Devanagari words.
            if dev_ratio < 0.55:
                return True
            if latin_chars / n_chars > 0.25:
                return True
        else:
            if latin_ratio < 0.45:
                return True
        digit_heavy = sum(
            1
            for t in tokens
            if sum(c in "0123456789" for c in t) >= 2
            and not re.fullmatch(r"\(?\d{1,4}[.,;:\)]?", t)
        )
        if digit_heavy / len(tokens) > 0.06:
            return True

    bad_hits = (
        stripped.count("\ufffd") * 3
        + stripped.count("§") * 3
        + stripped.count("$") * 2
        + len(RE_BRACE_TOKEN.findall(stripped)) * 2
    )
    if bad_hits / n_chars > 0.008:
        return True

    # A page with almost no letters at all is a scan/diagram, not text.
    if (dev_chars + latin_chars) / n_chars < 0.45 and n_chars > 120:
        return True

    return False


def is_gibberish_block(text: str) -> bool:
    """Filter cover-art, map-label, diagram, and OCR-noise blocks."""
    stripped = text.strip()
    if not stripped:
        return True
    if len(stripped) <= 2 and not RE_CHAPTER_ROMAN_ONLY.match(stripped):
        return True

    if RE_CHAPTER_ROMAN_ONLY.match(stripped) or RE_CHAPTER_DECORATED_NUM.match(stripped):
        return False

    dev_chars = len(RE_DEVANAGARI.findall(stripped))
    latin_chars = len(RE_LATIN.findall(stripped))
    total_letters = dev_chars + latin_chars
    garbage_chars = len(RE_GARBAGE_CHARS.findall(stripped))

    if total_letters == 0:
        return len(stripped) < 40

    dev_share = dev_chars / max(total_letters, 1)
    tokens = stripped.split()

    if len(tokens) >= 4:
        latin_ratio, dev_ratio = _wordlike_ratio(stripped)
        if dev_share >= 0.5:
            if dev_ratio < 0.35:
                return True
        else:
            if latin_ratio < 0.40:
                return True
        short_tokens = sum(1 for t in tokens if len(t.strip(".,;:?!\"'()[]—–-")) <= 2)
        if len(tokens) >= 6 and (short_tokens / len(tokens)) > 0.50:
            return True
        if (garbage_chars / max(len(stripped), 1)) > 0.08:
            return True

    return False


# =============================================================================
# TESSERACT / METADATA HELPERS
# =============================================================================

def configure_tesseract() -> str | None:
    env_exe = os.environ.get("TESSERACT_CMD")
    if env_exe and os.path.isfile(env_exe):
        return env_exe
    exe = shutil.which("tesseract")
    if exe:
        return exe
    for candidate in WINDOWS_TESSERACT_PATHS:
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def pytesseract_available() -> bool:
    try:
        import pytesseract
    except ImportError:
        return False
    return bool(pytesseract)


_TESSERACT_LANGS_CACHE: dict[str, set[str]] = {}


def available_tesseract_languages(exe: str | None) -> set[str]:
    if not exe:
        return set()
    if exe in _TESSERACT_LANGS_CACHE:
        return _TESSERACT_LANGS_CACHE[exe]
    langs: set[str] = set()
    try:
        proc = subprocess.run(
            [exe, "--list-langs"], capture_output=True, text=True, timeout=30
        )
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if line and " " not in line and not line.startswith("List"):
                langs.add(line)
    except Exception:
        pass
    _TESSERACT_LANGS_CACHE[exe] = langs
    return langs


def choose_ocr_language(
    exe: str | None, book_script: str, requested: str | None = None
) -> str:
    """Pick Tesseract languages for this book (auto = English + Hindi/Sanskrit if installed)."""
    if requested:
        return requested
    if not exe:
        return "eng"
    available = available_tesseract_languages(exe)
    if book_script in ("hi", "sa") and "hin" in available:
        # Hindi OCR also reads Devanagari Sanskrit; the language filter removes it.
        return "+".join(["eng", "hin"] + (["san"] if "san" in available else []))
    return "eng"


def resolve_input_pdf(cli_path: str | None) -> Path:
    if cli_path:
        path = Path(cli_path).expanduser().resolve()
        if path.is_file():
            return path
        raise FileNotFoundError(f"PDF not found at: {path}")

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        selected = filedialog.askopenfilename(
            title="Select a PDF Book to Clean & Convert",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        root.destroy()
        if selected:
            return Path(selected).resolve()
    except Exception:
        pass

    raise FileNotFoundError(
        "No PDF file specified.\n"
        "Pass a PDF path, or run without arguments to batch-process the books/ folder."
    )


def clean_stem_for_output(stem: str) -> str:
    stem = re.sub(r"\(\s*PDFDrive\s*\)", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"_\s*text$", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"[^\w\-\s]+", " ", stem, flags=re.UNICODE)
    stem = re.sub(r"\s+", "_", stem.strip())
    return stem.strip("_") or "book"


JUNK_TITLE_MARKERS = (
    "_", "front pages", "front page", "full page fax", "fax print", "corrected",
    "untitled", "microsoft word", "adobe acrobat", ".pdf", ".doc", ".indd",
    "http://", "https://", "book1", "new document",
)
JUNK_AUTHORS = frozenset(
    {"v", "bcd", "siva", "admin", "user", "unknown", "unknown author", "none", "-", "na", "n/a"}
)
ROLE_WORDS = frozenset(
    {"translation", "translated", "translator", "edited", "editor", "foreword",
     "preface", "introduction", "volume", "part", "text", "book", "pdf", "scan",
     "ebook", "unknown", "anonymous"}
)


def _prettify_filename_title(title: str) -> str:
    """Turn 'HathaYogaPradipika-SanskritText...' into readable words."""
    if not title:
        return title
    if " " in title and not re.search(r"[a-z][A-Z]", title):
        return title
    cleaned = re.sub(r"[-_]+", " ", title)
    cleaned = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cleaned)
    cleaned = re.sub(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned.islower():
        cleaned = cleaned.title()
    return cleaned


def _filename_author(name: str) -> str:
    name = _normalize_person_name(name)
    if name.lower() in JUNK_AUTHORS or len(name) < 3:
        return ""
    if any(role in name.lower() for role in ROLE_WORDS):
        return ""
    return name


def _clean_metadata_title(raw: str, filename_stem: str) -> str:
    title = re.sub(r"\s+", " ", (raw or "").strip())
    title = re.sub(r"\s*\(\s*\d+\s*p\s*\)$", "", title, flags=re.IGNORECASE)
    title = title.strip(" -_:;")
    if len(title) < 4:
        return ""
    lower = title.lower()
    if any(marker in lower for marker in JUNK_TITLE_MARKERS):
        return ""
    if lower == filename_stem.lower():
        return ""
    if not re.search(r"[A-Za-z\u0900-\u097F]", title):
        return ""
    return title


def _normalize_person_name(name: str) -> str:
    name = re.sub(r"^\s*by\s+", "", name.strip(), flags=re.IGNORECASE).strip(" .;")
    if not name:
        return ""
    # Catalog style "Woodroffe, John" -> "John Woodroffe"; leave "Arthur Avalon, M. P. Pandit" alone.
    if ";" in name:
        return "; ".join(
            part for part in (_normalize_person_name(p) for p in name.split(";")) if part
        )
    parts = [part.strip() for part in name.split(",") if part.strip()]
    if len(parts) >= 2 and len(parts[0].split()) == 1 and not re.search(r"\d", parts[1]):
        given = " ".join(p for p in parts[1:] if not re.search(r"\d", p))
        name = f"{given} {parts[0]}".strip()
    # Drop catalog lifespan/junk suffixes like "1865-1936. n 50047926".
    name = re.sub(r"\.?\s*n\s+\d+.*$", "", name).strip(" .;")
    name = re.sub(r"\b(?:18|19|20)\d{2}\s*-\s*\d{0,4}\.?\s*", "", name).strip(" .;")
    return re.sub(r"\s+", " ", name).strip(" .;")


def _clean_metadata_author(raw: str) -> str:
    author = _normalize_person_name(raw or "")
    if len(author) < 3 or author.lower() in JUNK_AUTHORS:
        return ""
    return author


def infer_book_metadata(
    pdf_path: Path, cli_title: str | None, cli_author: str | None
) -> tuple[str, str]:
    meta_title = ""
    meta_author = ""
    try:
        doc = fitz.open(pdf_path)
        meta = doc.metadata or {}
        meta_title = (meta.get("title") or "").strip()
        meta_author = (meta.get("author") or "").strip()
        doc.close()
    except Exception:
        pass

    stem_clean = clean_stem_for_output(pdf_path.stem)
    filename_stem = re.sub(r"\s+", " ", stem_clean.replace("_", " ")).strip()

    # A trailing " - Author" in the filename is a strong hint.
    fn_title, fn_author = filename_stem, ""
    if " - " in filename_stem:
        parts = filename_stem.rsplit(" - ", 1)
        fn_title, fn_author = parts[0].strip(), parts[1].strip()

    title = (
        cli_title
        or _clean_metadata_title(meta_title, filename_stem)
        or _prettify_filename_title(fn_title)
    )
    author = (
        cli_author
        or _clean_metadata_author(meta_author)
        or _filename_author(fn_author)
        or "Unknown Author"
    )

    # Do not repeat the author at the end of the title.
    if author != "Unknown Author" and len(author) > 4:
        pattern = re.compile(r"\s*[-–—:,]?\s*" + re.escape(author) + r"\s*$", re.IGNORECASE)
        title = pattern.sub("", title).strip(" -–—:,")
    title = re.sub(r"\s+", " ", title).strip() or filename_stem or "Untitled"
    return xml_safe_text(title), xml_safe_text(author)



# =============================================================================
# TEXT CLEANING & PARAGRAPH RECONSTRUCTION
# =============================================================================

def is_page_number_only(text: str) -> bool:
    stripped = text.strip()
    return not stripped or bool(RE_STANDALONE_NUM.fullmatch(stripped))


def fix_spaced_heading(text: str) -> str:
    """Collapse spaced-out headings like 'I n t r o d u c t i o n' -> 'Introduction'."""
    if len(text) < 45 and re.fullmatch(r"(?:[A-Za-z]\s+){4,}[A-Za-z]", text):
        return text.replace(" ", "")
    return text


def is_chapter_like(text: str) -> bool:
    stripped = text.strip()
    return bool(
        RE_CHAPTER_ROMAN_ONLY.match(stripped)
        or RE_CHAPTER_DECORATED_NUM.match(stripped)
        or RE_CHAPTER_NAMED.match(stripped)
        or RE_CHAPTER_NAMED_DEV.match(stripped)
        or RE_FRONT_BACK_CHAPTER.match(stripped)
        or RE_TOC_LEADER.search(stripped)
    )


def page_is_table_of_contents(items: list[tuple[str, bool]]) -> bool:
    """A page dominated by chapter headings and dot leaders is a TOC page."""
    if len(items) < 2:
        return False
    texts = [text.strip() for text, _quote in items]
    chapter_like = sum(1 for text in texts if is_chapter_like(text))
    leader_items = sum(1 for text in texts if RE_TOC_LEADER.search(text))
    if any(RE_CONTENTS_HEADING.match(text) for text in texts) and (
        chapter_like >= 2 or leader_items >= 1
    ):
        return True
    if leader_items >= 2 and chapter_like >= 2:
        return True
    # A page of short, heading-like lines is a TOC continuation page.
    short_items = sum(1 for text in texts if len(text.split()) <= 8)
    if (
        len(items) >= 6
        and chapter_like >= 2
        and short_items >= len(items) * 0.7
        and max(len(text.split()) for text in texts) <= 14
    ):
        return True
    return chapter_like >= max(3, int(len(items) * 0.6 + 0.999))


def is_toc_entry(text: str) -> bool:
    """A table-of-contents line with dot/line leaders and a page number."""
    stripped = text.strip()
    if len(stripped) > 300 or not RE_TOC_LEADER.search(stripped):
        return False
    # Several leader runs in one block means several TOC entries were merged.
    if len(RE_TOC_LEADER.findall(stripped)) >= 2:
        return True
    # A long dot leader is a TOC marker even when the page number sits in another block.
    if re.search(r"\.{6,}", stripped):
        return True
    return bool(re.search(rf"[\d{DEVANAGARI_DIGITS}]\s*$", stripped))


def is_section_heading(text: str, is_quote: bool) -> bool:
    stripped = text.strip()
    if is_quote or not (3 <= len(stripped) <= 78):
        return False
    if stripped.endswith((".", ",", ";", "?", "!", "।", "॥", ":", "…")):
        return False
    if RE_NUMBERED_ITEM.match(stripped) or RE_TOC_LEADER.search(stripped):
        return False
    if len(stripped.split()) > 14:
        return False
    if RE_DEVANAGARI.search(stripped):
        # Devanagari headings do not contain sentence punctuation.
        if "।" in stripped or "॥" in stripped or "?" in stripped or "!" in stripped:
            return False
        return True
    if stripped and stripped[0].islower():
        return False
    if ", " in stripped and len(stripped.split()) > 6:
        return False
    return True


XML_ILLEGAL_RE = re.compile(
    r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F\uD800-\uDFFF\uFDD0-\uFDEF\uFFFE\uFFFF]"
)


def xml_safe_text(text: str) -> str:
    """Remove control characters that make DOCX/EPUB XML invalid."""
    if not text:
        return text
    cleaned = XML_ILLEGAL_RE.sub(" ", text)
    return re.sub(r"[ \t]{2,}", " ", cleaned)


def sanitize_chapters(chapters: list["BookChapter"]) -> list["BookChapter"]:
    """Make every string that reaches the DOCX/EPUB writers XML-safe."""
    for chapter in chapters:
        chapter.label = xml_safe_text(chapter.label)
        chapter.title = xml_safe_text(chapter.title)
        chapter.elements = [
            (kind, xml_safe_text(payload)) for kind, payload in chapter.elements
        ]
        chapter.sections = [
            (sec_id, xml_safe_text(title)) for sec_id, title in chapter.sections
        ]
    return chapters


def clean_text_artifacts(text: str, strip_inline_numbers: bool = False) -> str:
    text = xml_safe_text(text)
    text = fix_spaced_heading(text)
    # PDF fonts often encode a line-break hyphen as a Unicode dash.
    text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u00ad", "")
    text = re.sub(r"(?<=[A-Za-z\u0900-\u097F])[\u2014\u2013]\s+(?=[a-z\u0900-\u097F])", "", text)

    # Strip scan-border / binding-shadow artifacts.
    text = RE_LEADING_MARGIN_NOISE.sub("", text)
    text = RE_TRAILING_MARGIN_NOISE.sub("", text)
    text = RE_MIDLINE_BORDER_NOISE.sub(" ", text)

    for pattern, repl in RE_OCR_FIXES:
        text = pattern.sub(repl, text)

    # De-glue prepositions/articles fused to Capitalized words.
    text = RE_GLUED_PREP.sub(r"\1 \2", text)

    if strip_inline_numbers:
        text = RE_FOOTNOTE_AFTER_PUNCT.sub(r"\1", text)
        text = RE_FOOTNOTE_AFTER_WORD.sub(r"\1", text)

    text = RE_BRACKET_REF.sub("", text)
    text = RE_SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = RE_MULTI_SPACE.sub(" ", text).strip()
    return text


def _span_is_footnote_ref(span: dict[str, Any], body_size: float) -> bool:
    """A superscript number/symbol used as a footnote reference inside body text."""
    text = span.get("text", "").strip()
    if not text or len(text) > 6:
        return False
    if not re.fullmatch(rf"[\d{DEVANAGARI_DIGITS}*†‡§¶a-zA-Z]{{1,5}}", text):
        return False
    if span.get("flags", 0) & 1:  # PyMuPDF superscript flag
        return True
    return span.get("size", body_size) < body_size * 0.7 and bool(
        re.fullmatch(rf"[\d{DEVANAGARI_DIGITS}]{{1,3}}", text)
    )


def _body_font_size(blocks: list[dict[str, Any]], height: float) -> float:
    sizes: list[float] = []
    for block in blocks:
        if block.get("type") != 0:
            continue
        _, y0, _, y1 = block["bbox"]
        if y1 < height * HEADER_CUTOFF_RATIO or y0 > height * FOOTNOTE_BODY_LIMIT:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span["text"].strip():
                    sizes.append(span["size"])
    return statistics.median(sizes) if sizes else 10.5


def _footnote_rule_y(page: fitz.Page) -> float | None:
    """Find a horizontal footnote rule near the bottom of the page."""
    height = page.rect.height
    width = page.rect.width
    best: float | None = None
    try:
        for drawing in page.get_drawings():
            rect = drawing.get("rect")
            if rect is None:
                continue
            if (
                rect.y0 > height * 0.5
                and rect.height <= max(height * 0.012, 3)
                and width * 0.12 <= rect.width <= width * 0.95
            ):
                best = max(best or 0.0, rect.y0)
    except Exception:
        return None
    return best


def extract_from_pdf_layer(
    page: fitz.Page,
    language_filter: LanguageFilter,
    stats: FilterStats,
    options: LanguageOptions,
    strip_inline_numbers: bool = False,
) -> list[tuple[str, bool]]:
    """Extract cleaned text blocks from a PDF page's embedded text layer."""
    height = page.rect.height
    width = page.rect.width
    top_limit = height * HEADER_CUTOFF_RATIO
    bottom_limit = height * FOOTER_CUTOFF_RATIO
    left_limit = width * LEFT_CUTOFF_RATIO
    right_limit = width * RIGHT_CUTOFF_RATIO
    quote_indent_threshold = width * 0.19

    blocks = page.get_text("dict")["blocks"]
    body_font_size = _body_font_size(blocks, height)
    footnote_size_threshold = body_font_size * FOOTNOTE_SMALL_RATIO

    footnote_zone: float | None = None
    if not options.keep_footnotes:
        footnote_zone = _footnote_rule_y(page)
        if footnote_zone is None:
            # A run of small-font blocks at the bottom that begins with a marker.
            group_start: float | None = None
            for block in sorted(
                (b for b in blocks if b.get("type") == 0),
                key=lambda b: b["bbox"][1],
                reverse=True,
            ):
                x0, y0, x1, y1 = block["bbox"]
                if y0 < height * FOOTNOTE_ZONE_START:
                    break
                sizes = [
                    span["size"]
                    for line in block.get("lines", [])
                    for span in line.get("spans", [])
                    if span["text"].strip()
                ]
                text = " ".join(
                    "".join(span["text"] for span in line.get("spans", []))
                    for line in block.get("lines", [])
                ).strip()
                is_small = bool(sizes) and statistics.median(sizes) < footnote_size_threshold
                if is_small or RE_FOOTNOTE_START.match(text):
                    group_start = y0
                else:
                    break
            # Only trust the group if its first block really looks like a footnote.
            if group_start is not None:
                first = next(
                    (
                        b
                        for b in blocks
                        if b.get("type") == 0 and abs(b["bbox"][1] - group_start) < 1
                    ),
                    None,
                )
                if first is not None:
                    first_text = " ".join(
                        "".join(s["text"] for s in line.get("spans", []))
                        for line in first.get("lines", [])
                    ).strip()
                    if RE_FOOTNOTE_START.match(first_text):
                        footnote_zone = group_start - 1.0

    results: list[tuple[str, bool]] = []

    for block in blocks:
        if block.get("type") != 0:
            continue

        x0, y0, x1, y1 = block["bbox"]
        if y1 < top_limit or y0 > bottom_limit or x1 < left_limit or x0 > right_limit:
            continue
        if footnote_zone is not None and y0 >= footnote_zone:
            stats.footnote_blocks += 1
            continue

        block_sizes: list[float] = []
        lines: list[str] = []
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            pieces: list[str] = []
            for span in spans:
                span_text = span["text"]
                if not span_text:
                    continue
                if not options.keep_footnotes and _span_is_footnote_ref(span, body_font_size):
                    stats.superscript_refs += 1
                    continue
                pieces.append(span_text)
                if span_text.strip():
                    block_sizes.append(span["size"])
            line_text = "".join(pieces).strip()
            if line_text and not is_page_number_only(line_text):
                if options.drop_iast:
                    stripped_prefix = strip_romanized_prefix(line_text)
                    if stripped_prefix != line_text:
                        stats.iast_lines += 1
                        line_text = stripped_prefix
                if options.drop_iast and (
                    is_iast_transliteration(line_text)
                    or is_iast_fragment(line_text)
                    or is_romanized_sanskrit_line(line_text)
                ):
                    stats.iast_lines += 1
                    continue
                lines.append(line_text)

        if not lines:
            continue

        # Smaller-font footnote blocks in the lower part of the page.
        if not options.keep_footnotes and block_sizes and y0 > height * FOOTNOTE_ZONE_START:
            median_size = statistics.median(block_sizes)
            if median_size < footnote_size_threshold:
                stats.footnote_blocks += 1
                continue
            merged_preview = " ".join(lines)
            if y0 > height * 0.62 and median_size < body_font_size * 0.95:
                if RE_FOOTNOTE_START.match(merged_preview) and len(merged_preview) < 600:
                    stats.footnote_blocks += 1
                    continue

        merged = ""
        for line_text in lines:
            line_text = line_text.replace("\ufffd", "-")
            if not merged:
                merged = line_text
            elif merged.endswith("-") and not merged.endswith(" -"):
                merged = merged[:-1] + line_text
            else:
                merged += " " + line_text

        merged = clean_text_artifacts(merged, strip_inline_numbers)
        if not merged or is_page_number_only(merged) or is_gibberish_block(merged):
            continue

        filtered = language_filter.filter_block(merged)
        if filtered is None or is_page_number_only(filtered) or is_gibberish_block(filtered):
            continue

        is_quote = x0 > quote_indent_threshold and len(filtered) > 40
        results.append((filtered, is_quote))

    if not options.keep_toc:
        if page_is_table_of_contents(results):
            stats.toc_lines += len(results)
            return []
        kept = [item for item in results if not is_toc_entry(item[0])]
        stats.toc_lines += len(results) - len(kept)
        results = kept

    return results


def _ocr_text_score(text: str) -> float:
    """Share of tokens that look like real words, used to pick the best OCR pass."""
    tokens = [token for token in text.split() if token.strip()]
    if not tokens:
        return 0.0
    good = sum(
        1 for token in tokens if re.search(r"[A-Za-z\u0900-\u097F]{2,}", token)
    )
    return good / len(tokens)


def _ocr_once(pil_img: Any, lang: str, psm: int) -> str:
    """Run Tesseract once, falling back to English if a language pack is missing."""
    import pytesseract

    config = f"--oem 1 --psm {psm}"
    try:
        return pytesseract.image_to_string(pil_img, lang=lang, config=config)
    except pytesseract.TesseractError as exc:
        message = str(exc).lower()
        if ("failed loading language" in message or "couldn't load any languages" in message) and lang != "eng":
            return pytesseract.image_to_string(pil_img, lang="eng", config=config)
        raise


def ocr_page_image(
    page: fitz.Page, tesseract_exe: str, dpi: int, lang: str = "eng"
) -> str:
    """Render a page and OCR it, trying a couple of preprocessing/PSM variants."""
    import numpy as np
    import pytesseract
    from PIL import Image

    pytesseract.pytesseract.tesseract_cmd = tesseract_exe

    rect = page.rect
    clip = fitz.Rect(
        rect.x0 + rect.width * OCR_LEFT_RATIO,
        rect.y0 + rect.height * OCR_TOP_RATIO,
        rect.x0 + rect.width * OCR_RIGHT_RATIO,
        rect.y0 + rect.height * OCR_BOTTOM_RATIO,
    )
    pix = page.get_pixmap(dpi=dpi, clip=clip, colorspace=fitz.csGRAY, alpha=False)
    if pix.width <= 1 or pix.height <= 1 or not pix.samples:
        return ""

    samples = np.frombuffer(pix.samples, dtype=np.uint8)
    if pix.stride != pix.width:
        image = samples.reshape(pix.height, pix.stride)[:, : pix.width]
    else:
        image = samples.reshape(pix.height, pix.width)

    # A genuinely blank page has no dark pixels at all. Do not reject lightly
    # inked scans (some books are printed in light grey).
    if image.size == 0 or int(image.min()) > OCR_BLANK_MIN:
        return ""

    variants = [image]
    try:
        import cv2

        _, otsu = cv2.threshold(
            image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        variants.insert(0, otsu)
    except ImportError:
        pass

    best_text = ""
    best_score = -1.0
    # Otsu + layout analysis first, then a single-block pass, then the raw scan.
    attempts = [(variants[0], 3)]
    if len(variants) > 1:
        attempts.append((variants[0], 6))
        attempts.append((variants[1], 3))
    else:
        attempts.append((variants[0], 6))

    for array, psm in attempts:
        try:
            text = _ocr_once(Image.fromarray(array), lang, psm)
        except pytesseract.TesseractNotFoundError as exc:
            raise RuntimeError(
                "Tesseract OCR is configured but could not be started: "
                f"{tesseract_exe}"
            ) from exc
        score = _ocr_text_score(text)
        if score > best_score or (score == best_score and len(text) > len(best_text)):
            best_text, best_score = text, score
        if len(text.strip()) >= 80 and score >= 0.60:
            break
    return best_text.strip()


# =============================================================================
# PARALLEL WORKER LIFECYCLE
# =============================================================================

_WORKER_DOC: fitz.Document | None = None
_WORKER_TESSERACT: str | None = None
_WORKER_MODE: str = DEFAULT_MODE
_WORKER_DPI: int = DEFAULT_OCR_DPI
_WORKER_OCR_LANG: str = "eng"
_WORKER_OPTIONS: LanguageOptions = LanguageOptions()
_WORKER_BOOK_SCRIPT: str = "en"
_WORKER_STRIP_INLINE_NUMBERS: bool = False


def _close_worker_doc() -> None:
    global _WORKER_DOC
    if _WORKER_DOC is not None:
        try:
            _WORKER_DOC.close()
        except Exception:
            pass
        _WORKER_DOC = None


def _init_worker(
    pdf_path_str: str,
    mode: str,
    tesseract_exe: str | None,
    dpi: int,
    ocr_lang: str,
    options: LanguageOptions,
    book_script: str,
    strip_inline_numbers: bool,
) -> None:
    global _WORKER_DOC, _WORKER_MODE, _WORKER_TESSERACT, _WORKER_DPI, _WORKER_OCR_LANG
    global _WORKER_OPTIONS, _WORKER_BOOK_SCRIPT, _WORKER_STRIP_INLINE_NUMBERS
    _WORKER_DOC = fitz.open(pdf_path_str)
    _WORKER_MODE = mode
    _WORKER_TESSERACT = tesseract_exe
    _WORKER_DPI = dpi
    _WORKER_OCR_LANG = ocr_lang
    _WORKER_OPTIONS = options
    _WORKER_BOOK_SCRIPT = book_script
    _WORKER_STRIP_INLINE_NUMBERS = strip_inline_numbers
    atexit.register(_close_worker_doc)


def _process_page_worker(
    page_idx: int,
) -> tuple[int, list[tuple[str, bool]], bool, dict[str, int]]:
    assert _WORKER_DOC is not None
    page = _WORKER_DOC[page_idx]
    raw_embedded = page.get_text("text")
    stats = FilterStats()
    page_filter = LanguageFilter(_WORKER_OPTIONS, _WORKER_BOOK_SCRIPT)

    def finish(items: list[tuple[str, bool]], used_ocr: bool):
        stats.add(page_filter.stats)
        if not items and raw_embedded.strip():
            stats.pages_skipped += 1
        return page_idx, items, used_ocr, stats.as_dict()

    use_ocr = (
        _WORKER_MODE == "ocr"
        or (
            _WORKER_MODE == "hybrid"
            and _WORKER_TESSERACT is not None
            and embedded_text_is_degraded(raw_embedded)
        )
    )

    if use_ocr:
        assert _WORKER_TESSERACT is not None
        raw = ocr_page_image(page, _WORKER_TESSERACT, _WORKER_DPI, _WORKER_OCR_LANG)
        if len(raw.strip()) < 15:
            stats.ocr_empty_pages += 1
            return finish([], True)

        raw_paras = [x.strip() for x in RE_PARA_SPLIT.split(raw) if x.strip()]
        page_items: list[tuple[str, bool]] = []
        for idx_p, para in enumerate(raw_paras):
            para = RE_HYPHEN_NEWLINE.sub("", para)
            para = RE_SINGLE_NEWLINE.sub(" ", para)
            para = clean_text_artifacts(para, _WORKER_STRIP_INLINE_NUMBERS)
            if not para or is_page_number_only(para) or is_gibberish_block(para):
                continue
            if is_toc_entry(para):
                stats.toc_lines += 1
                continue
            if (
                not _WORKER_OPTIONS.keep_footnotes
                and idx_p >= len(raw_paras) - 2
                and RE_FOOTNOTE_START.match(para)
                and len(para) < 260
            ):
                stats.footnote_blocks += 1
                continue
            filtered = page_filter.filter_block(para)
            if filtered is None or is_page_number_only(filtered):
                continue
            page_items.append((filtered, False))
        if not _WORKER_OPTIONS.keep_toc:
            if page_is_table_of_contents(page_items):
                stats.toc_lines += len(page_items)
                page_items = []
            else:
                kept = [item for item in page_items if not is_toc_entry(item[0])]
                stats.toc_lines += len(page_items) - len(kept)
                page_items = kept
        return finish(page_items, True)

    items = extract_from_pdf_layer(
        page,
        page_filter,
        stats,
        _WORKER_OPTIONS,
        _WORKER_STRIP_INLINE_NUMBERS,
    )
    return finish(items, False)


def extract_book_blocks(
    pdf_path: Path,
    start_page: int,
    end_page: int | None,
    mode: str,
    tesseract_exe: str | None,
    dpi: int,
    workers: int,
    ocr_lang: str,
    options: LanguageOptions,
    book_script: str,
    strip_inline_numbers: bool,
    progress: Any = None,
) -> tuple[list[tuple[str, bool]], FilterStats, int, int]:
    """Extract and filter all requested pages. Returns blocks, stats, pages, OCR pages."""
    if mode == "ocr" and not tesseract_exe:
        raise RuntimeError(
            "Tesseract OCR is required for 'ocr' mode but was not found.\n"
            "Download it from https://github.com/UB-Mannheim/tesseract/wiki"
        )

    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    doc.close()

    if start_page < 1:
        start_page = 1
    last_idx = total_pages if end_page is None else min(end_page, total_pages)
    page_indices = list(range(start_page - 1, last_idx))
    total = len(page_indices)
    if total == 0:
        return [], FilterStats(), 0, 0

    def report(done: int, ocr_pages: int) -> None:
        if progress is not None and (done % 25 == 0 or done == total):
            progress(done, total, ocr_pages)

    results_by_page: dict[int, list[tuple[str, bool]]] = {}
    totals = FilterStats()
    ocr_count = 0

    use_parallel = mode != "fast" and workers > 1 and total > 8
    if not use_parallel:
        _init_worker(
            str(pdf_path),
            mode,
            tesseract_exe,
            dpi,
            ocr_lang,
            options,
            book_script,
            strip_inline_numbers,
        )
        try:
            for done, idx in enumerate(page_indices, start=1):
                p_idx, items, used_ocr, delta = _process_page_worker(idx)
                results_by_page[p_idx] = items
                totals.add(FilterStats(**delta))
                if used_ocr:
                    ocr_count += 1
                report(done, ocr_count)
        finally:
            _close_worker_doc()
    else:
        with ProcessPoolExecutor(
            max_workers=min(workers, total),
            initializer=_init_worker,
            initargs=(
                str(pdf_path),
                mode,
                tesseract_exe,
                dpi,
                ocr_lang,
                options,
                book_script,
                strip_inline_numbers,
            ),
        ) as executor:
            for done, (p_idx, items, used_ocr, delta) in enumerate(
                executor.map(_process_page_worker, page_indices, chunksize=2), start=1
            ):
                results_by_page[p_idx] = items
                totals.add(FilterStats(**delta))
                if used_ocr:
                    ocr_count += 1
                report(done, ocr_count)

    book_blocks: list[tuple[str, bool]] = []
    for idx in page_indices:
        for text, is_quote in results_by_page.get(idx, []):
            if (
                book_blocks
                and not is_quote
                and not book_blocks[-1][1]
                and not book_blocks[-1][0].endswith((".", "!", "?", '"', "”", "'", ":", "।", "॥"))
                and text[0].islower()
            ):
                prev_text, prev_q = book_blocks[-1]
                if prev_text.endswith("-"):
                    book_blocks[-1] = (prev_text[:-1] + text, prev_q)
                else:
                    book_blocks[-1] = (prev_text + " " + text, prev_q)
            else:
                book_blocks.append((text, is_quote))

    return book_blocks, totals, total, ocr_count


# =============================================================================
# BOOK STRUCTURE MODEL (SHARED BY DOCX & EPUB)
# =============================================================================

@dataclass
class BookChapter:
    label: str
    title: str
    filename: str
    elements: list[tuple[str, str]] = field(default_factory=list)
    sections: list[tuple[str, str]] = field(default_factory=list)

    @property
    def toc_title(self) -> str:
        if self.label and self.title:
            if self.title.casefold() == self.label.casefold():
                return self.label
            return f"{self.label}: {self.title}"
        return self.title or self.label or "Untitled"


def _open_chapter(chapters: list[BookChapter], candidate: BookChapter) -> BookChapter:
    """Append a chapter, reusing an empty shell left by a TOC list or title page."""
    if chapters and not chapters[-1].elements:
        candidate.filename = chapters[-1].filename
        chapters[-1] = candidate
    else:
        chapters.append(candidate)
    return chapters[-1]


CONTINUATION_WORDS = frozenset(
    {"be", "and", "or", "of", "on", "in", "to", "the", "a", "an", "for", "with",
     "as", "is", "are", "was", "were", "might", "may", "by", "from", "that"}
)


def _looks_like_continuation(text: str) -> bool:
    words = text.split()
    if not words or RE_DEVANAGARI.search(text):
        return False
    return words[0].lower() in CONTINUATION_WORDS


DEVANAGARI_LETTER_RE = re.compile(r"[A-Za-z\u0900-\u0965\u0970-\u097F]")


def _looks_like_title(text: str) -> bool:
    """Reject page ranges and OCR noise that sit where a chapter title belongs."""
    stripped = text.strip()
    if not stripped or len(stripped) > 140 or is_gibberish_block(stripped):
        return False
    tokens = stripped.split()
    good = sum(
        1 for token in tokens if len(DEVANAGARI_LETTER_RE.findall(token)) >= 2
    )
    return good >= max(1, len(tokens) // 2)


def _smart_heading_case(text: str) -> str:
    """Title-case an all-caps heading while keeping Roman numerals intact."""
    words = []
    for word in text.split():
        if re.fullmatch(r"[IVXLCDM]+", word):
            words.append(word)
        elif word.isupper():
            words.append(word.capitalize())
        else:
            words.append(word)
    return " ".join(words)


def _split_named_heading(text: str) -> tuple[str, str]:
    """Split 'CHAPTER II: Title' into ('Chapter II', 'Title')."""
    for regex in (RE_CHAPTER_PREFIX_DEV, RE_CHAPTER_PREFIX_EN):
        match = regex.match(text)
        if not match:
            continue
        head = re.sub(r"^अथ\s+", "", text[: match.end()].strip())
        rest = text[match.end():].strip(" \t:;,-–—।॥")
        if not head or len(head) > 90:
            continue
        return _smart_heading_case(head.rstrip(" :;,-–—।॥")), rest
    return "", text


def _split_chapter_blocks(
    blocks: list[tuple[str, bool]],
) -> list[tuple[str, bool]]:
    """Split a block that starts with a chapter heading followed by body text."""
    result: list[tuple[str, bool]] = []
    for text, is_quote in blocks:
        if not is_quote and len(text) > 85:
            match = RE_CHAPTER_PREFIX_DEV.match(text) or RE_CHAPTER_PREFIX_EN.match(text)
            if match and not RE_TOC_LEADER.search(text[: match.end()]):
                head = text[: match.end()].strip()
                rest = text[match.end():].strip(" \t:;,-–—।॥")
                if head and len(head) <= 90:
                    result.append((head, is_quote))
                    if rest:
                        result.append((rest, is_quote))
                    continue
        result.append((text, is_quote))
    return result


def _is_decorated_number(text: str) -> re.Match[str] | None:
    if len(text) > 12:
        return None
    match = RE_CHAPTER_DECORATED_NUM.match(text)
    if match and any(c in text for c in "-~—–"):
        return match
    return None


def build_chapters(book_blocks: list[tuple[str, bool]], book_title: str) -> list[BookChapter]:
    book_blocks = _split_chapter_blocks(book_blocks)
    chapters: list[BookChapter] = []
    current: BookChapter | None = None
    i = 0
    n = len(book_blocks)

    while i < n:
        text, is_quote = book_blocks[i]

        # 1. Standalone Roman / decorated chapter number ("II", "- 1 -", "~ 3 ~").
        dec_match = _is_decorated_number(text) if not is_quote else None
        if not is_quote and (RE_CHAPTER_ROMAN_ONLY.match(text) or dec_match):
            num_token = dec_match.group(1) if dec_match else text
            chap_title = ""
            if i + 1 < n and is_section_heading(book_blocks[i + 1][0], book_blocks[i + 1][1]):
                chap_title = book_blocks[i + 1][0]
                i += 1
                while (
                    i + 1 < n
                    and len(chap_title) < 110
                    and _looks_like_continuation(book_blocks[i + 1][0])
                    and is_section_heading(book_blocks[i + 1][0], book_blocks[i + 1][1])
                ):
                    chap_title += " " + book_blocks[i + 1][0]
                    i += 1
            current = _open_chapter(
                chapters,
                BookChapter(
                    label=f"Chapter {num_token}",
                    title=chap_title,
                    filename=f"ch{len(chapters):02d}.xhtml",
                ),
            )
            i += 1
            continue

        # 2. Explicit "CHAPTER I: ...", "Part II", "अध्याय १".
        if not is_quote and len(text) < 200 and not RE_TOC_LEADER.search(text) and (
            RE_CHAPTER_NAMED.match(text) or RE_CHAPTER_NAMED_DEV.match(text)
        ):
            label, rest = _split_named_heading(text)
            rest_is_heading = bool(
                rest
                and (
                    RE_CHAPTER_NAMED.match(rest)
                    or RE_CHAPTER_NAMED_DEV.match(rest)
                    or RE_CHAPTER_ROMAN_ONLY.match(rest)
                )
            )
            chap_title = (
                rest
                if rest
                and not rest_is_heading
                and len(rest) <= 100
                and rest.casefold() != label.casefold()
                and _looks_like_title(rest)
                else ""
            )
            if not chap_title:
                j = i + 1
                while j < n and is_section_heading(book_blocks[j][0], book_blocks[j][1]):
                    candidate = book_blocks[j][0]
                    cand_label, _cand_rest = _split_named_heading(candidate)
                    if cand_label and label and cand_label.casefold() == label.casefold():
                        # A repeated running head such as "CHAPTER IV" right after
                        # the real heading: consume it and keep looking for a title.
                        j += 1
                        continue
                    if cand_label:
                        break
                    if not _looks_like_title(candidate):
                        # A page range or OCR noise, not a chapter title.
                        j += 1
                        break
                    chap_title = candidate
                    j += 1
                    while (
                        j < n
                        and len(chap_title) < 110
                        and _looks_like_continuation(book_blocks[j][0])
                        and is_section_heading(book_blocks[j][0], book_blocks[j][1])
                    ):
                        chap_title += " " + book_blocks[j][0]
                        j += 1
                    break
                i = j - 1
            current = _open_chapter(
                chapters,
                BookChapter(
                    label=label,
                    title=chap_title or text,
                    filename=f"ch{len(chapters):02d}.xhtml",
                ),
            )
            i += 1
            continue

        # 3. Front/back matter (Introduction, Preface, प्रस्तावना, ...).
        if not is_quote and RE_FRONT_BACK_CHAPTER.match(text):
            current = _open_chapter(
                chapters,
                BookChapter(
                    label="",
                    title=text.title() if text.isupper() else text,
                    filename=f"ch{len(chapters):02d}.xhtml",
                ),
            )
            i += 1
            continue

        if current is None:
            current = BookChapter(label="", title="Front Matter", filename="ch00.xhtml")
            chapters.append(current)

        if is_section_heading(text, is_quote):
            sec_id = f"sec-{len(current.sections) + 1}"
            current.sections.append((sec_id, text))
            current.elements.append(("h2", f"{sec_id}||{text}"))
        elif is_quote:
            current.elements.append(("quote", text))
        else:
            current.elements.append(("p", text))

        i += 1

    return chapters


def meaningful_chapters(chapters: list[BookChapter]) -> list[BookChapter]:
    """Drop empty shells (e.g. a chapter heading with nothing under it)."""
    result: list[BookChapter] = []
    for chapter in chapters:
        if chapter.elements:
            result.append(chapter)
        elif chapter.title and chapter.title != "Front Matter" and chapter.label:
            # A heading-only chapter still communicates the structure.
            result.append(chapter)
    if not result and chapters:
        # Preserve at least one chapter if anything exists.
        result = [c for c in chapters if c.elements]
    return result


# =============================================================================
# DOCX EXPORT
# =============================================================================

def _apply_fonts_to_rpr(rpr: Any, latin_font: str, cs_font: str, bidi_lang: str = "hi-IN") -> None:
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), latin_font)
    rfonts.set(qn("w:hAnsi"), latin_font)
    rfonts.set(qn("w:cs"), cs_font)
    rfonts.set(qn("w:eastAsia"), latin_font)

    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    lang.set(qn("w:bidi"), bidi_lang)


def _style_hindi_run(run: Any) -> None:
    rpr = run._element.get_or_add_rPr()
    _apply_fonts_to_rpr(rpr, LATIN_FONTS[0], HINDI_FONTS[0])


def _add_docx_paragraph(container: Any, text: str) -> Any:
    paragraph = container.add_paragraph()
    run = paragraph.add_run(text)
    if RE_DEVANAGARI.search(text):
        _style_hindi_run(run)
    return paragraph


def _add_docx_heading(container: Any, text: str, level: int) -> Any:
    heading = container.add_heading(text, level=level)
    if RE_DEVANAGARI.search(text):
        for run in heading.runs:
            _style_hindi_run(run)
    return heading


def write_docx(
    chapters: list[BookChapter],
    output_path: Path,
    book_title: str,
    book_author: str,
    book_language: str = "en",
) -> None:
    chapters = sanitize_chapters(chapters)
    book_title = xml_safe_text(book_title)
    book_author = xml_safe_text(book_author)
    word_doc = Document()

    normal_style = word_doc.styles["Normal"]
    normal_style.font.name = LATIN_FONTS[0]
    normal_style.font.size = Pt(11)
    normal_style.paragraph_format.space_after = Pt(6)
    normal_style.paragraph_format.line_spacing = 1.2
    _apply_fonts_to_rpr(
        normal_style.element.get_or_add_rPr(), LATIN_FONTS[0], HINDI_FONTS[0]
    )

    _add_docx_heading(word_doc, book_title, 0)
    subtitle = _add_docx_paragraph(word_doc, book_author)
    if subtitle.runs:
        subtitle.runs[0].italic = True

    for idx, chapter in enumerate(chapters):
        if idx > 0:
            word_doc.add_page_break()
        if chapter.toc_title != "Front Matter":
            _add_docx_heading(word_doc, chapter.toc_title, 1)

        for kind, payload in chapter.elements:
            if kind == "h2":
                _, section_title = payload.split("||", 1)
                _add_docx_heading(word_doc, section_title, 2)
            elif kind == "quote":
                paragraph = _add_docx_paragraph(word_doc, payload)
                paragraph.paragraph_format.left_indent = Inches(0.45)
                paragraph.paragraph_format.right_indent = Inches(0.45)
                for run in paragraph.runs:
                    run.italic = True
            else:
                _add_docx_paragraph(word_doc, payload)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    word_doc.save(str(output_path))


# =============================================================================
# EPUB 3 EXPORT (ZERO EXTRA DEPENDENCIES)
# =============================================================================

EPUB_CSS = """\
@charset "UTF-8";
body {
  font-family: "Georgia", "Palatino Linotype", "Book Antiqua", "Liberation Serif", "Times New Roman", serif;
  line-height: 1.55;
  margin: 0;
  padding: 0 5%;
  text-align: justify;
  -webkit-hyphens: auto;
  hyphens: auto;
}
:lang(hi) {
  font-family: "Noto Serif Devanagari", "Nirmala UI", "Mangal", "Kohinoor Devanagari", serif;
  line-height: 1.75;
}
.title-page { text-align: center; margin-top: 18%; page-break-after: always; }
.title-page h1 { font-size: 2.0em; font-weight: normal; letter-spacing: 0.04em; margin: 0 0 0.6em 0; line-height: 1.2; }
.title-page .rule { width: 30%; border: 0; border-top: 1px solid currentColor; opacity: 0.4; margin: 1.5em auto; }
.title-page .author { font-size: 1.1em; letter-spacing: 0.08em; text-transform: uppercase; margin-top: 1.6em; }
.chapter-header { text-align: center; margin: 12% 0 2.2em 0; page-break-after: avoid; break-after: avoid; }
.chapter-label { font-size: 0.9em; letter-spacing: 0.16em; text-transform: uppercase; opacity: 0.7; margin: 0 0 0.5em 0; text-indent: 0; text-align: center; }
h1.chapter-title { font-size: 1.6em; font-weight: normal; line-height: 1.25; margin: 0 0 0.8em 0; text-align: center; }
.chapter-ornament { width: 24%; border: 0; border-top: 1px solid currentColor; opacity: 0.35; margin: 0.8em auto 0 auto; }
h2.section-title { font-size: 1.16em; font-weight: bold; margin: 1.8em 0 0.7em 0; text-align: left; page-break-after: avoid; break-after: avoid; }
p { margin: 0 0 0.35em 0; text-indent: 1.4em; orphans: 2; widows: 2; }
p.first-para { text-indent: 0; }
blockquote { margin: 1.1em 1.8em; padding-left: 0.9em; border-left: 2px solid currentColor; font-size: 0.94em; line-height: 1.48; text-align: left; }
blockquote p { text-indent: 0; margin: 0; }
nav#toc h1 { text-align: center; font-size: 1.5em; font-weight: normal; letter-spacing: 0.06em; margin: 1.2em 0; }
nav#toc ol { list-style-type: none; padding-left: 0; }
nav#toc > ol > li { margin: 0.55em 0; font-weight: bold; }
nav#toc ol ol { padding-left: 1.4em; margin-top: 0.25em; }
nav#toc ol ol li { font-weight: normal; font-size: 0.94em; margin: 0.25em 0; }
nav#toc a { text-decoration: none; color: inherit; }
.cover-page { margin: 0; padding: 0; text-align: center; }
.cover-page img { max-width: 100%; max-height: 100vh; height: auto; }
"""


def _lang_of(text: str) -> str:
    return "hi" if RE_DEVANAGARI.search(text) else "en"


def extract_cover_jpeg(pdf_path: Path | None) -> bytes | None:
    if pdf_path is None or not pdf_path.is_file():
        return None
    try:
        doc = fitz.open(pdf_path)
        if len(doc) == 0:
            doc.close()
            return None
        pix = doc[0].get_pixmap(dpi=150, colorspace=fitz.csRGB)
        jpg_bytes = pix.tobytes("jpeg")
        doc.close()
        return jpg_bytes
    except Exception:
        return None


def _xhtml_wrap(title: str, body_html: str, lang: str = "en") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:epub="http://www.idpf.org/2007/ops" '
        f'xml:lang="{lang}" lang="{lang}">\n'
        "<head>\n"
        '  <meta charset="UTF-8"/>\n'
        f"  <title>{html.escape(title)}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles.css"/>\n'
        "</head>\n"
        "<body>\n"
        f"{body_html}\n"
        "</body>\n"
        "</html>\n"
    )


def _render_chapter_xhtml(chapter: BookChapter, book_language: str = "en") -> str:
    parts: list[str] = ['<section epub:type="chapter">', '  <div class="chapter-header">']
    if chapter.label:
        parts.append(
            f'    <p class="chapter-label" lang="{_lang_of(chapter.label)}">'
            f"{html.escape(chapter.label)}</p>"
        )
    parts.append(
        f'    <h1 class="chapter-title" lang="{_lang_of(chapter.title)}">'
        f"{html.escape(chapter.title)}</h1>"
    )
    parts.append('    <hr class="chapter-ornament"/>')
    parts.append("  </div>")

    next_is_first = True
    for kind, payload in chapter.elements:
        if kind == "h2":
            sec_id, sec_title = payload.split("||", 1)
            parts.append(
                f'  <h2 class="section-title" id="{sec_id}" lang="{_lang_of(sec_title)}">'
                f"{html.escape(sec_title)}</h2>"
            )
            next_is_first = True
        elif kind == "quote":
            parts.append(
                f'  <blockquote lang="{_lang_of(payload)}"><p>{html.escape(payload)}</p></blockquote>'
            )
            next_is_first = True
        else:
            cls = ' class="first-para"' if next_is_first else ""
            parts.append(
                f'  <p{cls} lang="{_lang_of(payload)}">{html.escape(payload)}</p>'
            )
            next_is_first = False

    parts.append("</section>")
    return _xhtml_wrap(chapter.toc_title, "\n".join(parts), book_language)


def _render_nav_xhtml(chapters: list[BookChapter], lang: str = "en") -> str:
    li_lines: list[str] = []
    for chapter in chapters:
        chapter_link = f'<a href="{chapter.filename}">{html.escape(chapter.toc_title)}</a>'
        if chapter.sections:
            sub_items = "\n".join(
                f'        <li><a href="{chapter.filename}#{sid}">{html.escape(stitle)}</a></li>'
                for sid, stitle in chapter.sections
            )
            li_lines.append(
                f"      <li>{chapter_link}\n      <ol>\n{sub_items}\n      </ol>\n      </li>"
            )
        else:
            li_lines.append(f"      <li>{chapter_link}</li>")

    body = '<nav epub:type="toc" id="toc">\n  <h1>Contents</h1>\n  <ol>\n' + "\n".join(li_lines) + "\n  </ol>\n</nav>"
    return _xhtml_wrap("Table of Contents", body, lang)


def _render_toc_ncx(
    book_uid: str, book_title: str, chapters: list[BookChapter]
) -> str:
    nav_points = [
        f'    <navPoint id="navPoint-{idx}" playOrder="{idx}">\n'
        f"      <navLabel><text>{html.escape(chapter.toc_title)}</text></navLabel>\n"
        f'      <content src="{chapter.filename}"/>\n'
        "    </navPoint>"
        for idx, chapter in enumerate(chapters, start=1)
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        "  <head>\n"
        f'    <meta name="dtb:uid" content="{book_uid}"/>\n'
        '    <meta name="dtb:depth" content="1"/>\n'
        '    <meta name="dtb:totalPageCount" content="0"/>\n'
        '    <meta name="dtb:maxPageNumber" content="0"/>\n'
        "  </head>\n"
        f"  <docTitle><text>{html.escape(book_title)}</text></docTitle>\n"
        "  <navMap>\n" + "\n".join(nav_points) + "\n  </navMap>\n</ncx>\n"
    )


def write_epub(
    chapters: list[BookChapter],
    output_path: Path,
    book_title: str,
    book_author: str,
    cover_jpeg: bytes | None = None,
    book_language: str = "en",
) -> None:
    chapters = sanitize_chapters(chapters)
    book_title = xml_safe_text(book_title)
    book_author = xml_safe_text(book_author)
    book_uid = f"urn:uuid:{uuid.uuid4()}"
    modified_utc = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    )

    titlepage_xhtml = _xhtml_wrap(
        book_title,
        '<section class="title-page" epub:type="titlepage">\n'
        f'  <h1 lang="{_lang_of(book_title)}">{html.escape(book_title)}</h1>\n'
        '  <hr class="rule"/>\n'
        f'  <p class="author" lang="{_lang_of(book_author)}">{html.escape(book_author)}</p>\n'
        "</section>",
        book_language,
    )

    cover_xhtml = _xhtml_wrap(
        "Cover",
        '<div class="cover-page"><img src="cover.jpg" alt="Book Cover"/></div>',
        book_language,
    )

    manifest_items = [
        '    <item id="css" href="styles.css" media-type="text/css"/>',
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '    <item id="titlepage" href="titlepage.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine_items: list[str] = []

    if cover_jpeg:
        manifest_items.append(
            '    <item id="cover-image" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>'
        )
        manifest_items.append(
            '    <item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>'
        )
        spine_items.append('    <itemref idref="cover" linear="no"/>')

    spine_items.extend(['    <itemref idref="titlepage"/>', '    <itemref idref="nav"/>'])

    for idx, chapter in enumerate(chapters):
        content_id = f"ch{idx:02d}"
        manifest_items.append(
            f'    <item id="{content_id}" href="{chapter.filename}" media-type="application/xhtml+xml"/>'
        )
        spine_items.append(f'    <itemref idref="{content_id}"/>')

    cover_meta = '    <meta name="cover" content="cover-image"/>\n' if cover_jpeg else ""

    content_opf = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="BookId">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="BookId">{book_uid}</dc:identifier>\n'
        f"    <dc:title>{html.escape(book_title)}</dc:title>\n"
        f"    <dc:creator>{html.escape(book_author)}</dc:creator>\n"
        f"    <dc:language>{book_language}</dc:language>\n"
        f'    <meta property="dcterms:modified">{modified_utc}</meta>\n'
        f"{cover_meta}"
        "  </metadata>\n"
        "  <manifest>\n" + "\n".join(manifest_items) + "\n  </manifest>\n"
        '  <spine toc="ncx">\n' + "\n".join(spine_items) + "\n  </spine>\n"
        "</package>\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        compression = zipfile.ZIP_DEFLATED
        archive.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=compression)
        archive.writestr("OEBPS/content.opf", content_opf.encode("utf-8"), compress_type=compression)
        archive.writestr("OEBPS/styles.css", EPUB_CSS.encode("utf-8"), compress_type=compression)
        archive.writestr("OEBPS/titlepage.xhtml", titlepage_xhtml.encode("utf-8"), compress_type=compression)
        archive.writestr(
            "OEBPS/nav.xhtml",
            _render_nav_xhtml(chapters, book_language).encode("utf-8"),
            compress_type=compression,
        )
        archive.writestr(
            "OEBPS/toc.ncx",
            _render_toc_ncx(book_uid, book_title, chapters).encode("utf-8"),
            compress_type=compression,
        )

        if cover_jpeg:
            archive.writestr("OEBPS/cover.jpg", cover_jpeg, compress_type=compression)
            archive.writestr("OEBPS/cover.xhtml", cover_xhtml.encode("utf-8"), compress_type=compression)

        for chapter in chapters:
            archive.writestr(
                f"OEBPS/{chapter.filename}",
                _render_chapter_xhtml(chapter, book_language).encode("utf-8"),
                compress_type=compression,
            )


def validate_epub(path: Path) -> None:
    """Cheap structural check that the EPUB is readable."""
    import xml.etree.ElementTree as ET

    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if not names or names[0] != "mimetype":
            raise ValueError("EPUB mimetype is not the first entry")
        if archive.read("mimetype") != b"application/epub+zip":
            raise ValueError("EPUB mimetype is wrong")
        ET.fromstring(archive.read("META-INF/container.xml"))
        opf = ET.fromstring(archive.read("OEBPS/content.opf"))
        if opf.tag.rsplit("}", 1)[-1] != "package":
            raise ValueError("EPUB content.opf is not a package document")
        for item in opf.iter():
            if item.tag.rsplit("}", 1)[-1] == "item" and item.get("media-type") == "application/xhtml+xml":
                href = item.get("href", "")
                if href and f"OEBPS/{href}" not in names:
                    raise ValueError(f"EPUB manifest points to missing file: {href}")
                if href:
                    ET.fromstring(archive.read(f"OEBPS/{href}"))


# =============================================================================
# ANALYSIS
# =============================================================================

@dataclass
class BookAnalysis:
    pages: int = 0
    sampled_pages: int = 0
    text_coverage: float = 0.0
    degraded_share: float = 0.0
    devanagari_share: float = 0.0
    latin_share: float = 0.0
    language_mix: dict[str, float] = field(default_factory=dict)
    book_script: str = "en"
    needs_ocr: bool = False
    is_scanned: bool = False
    estimated_ocr_pages: int = 0
    footnotes_detected: int = 0
    avg_words_per_page: float = 0.0
    ocr_language: str = "eng"

    def as_dict(self) -> dict[str, Any]:
        return {
            "pages": self.pages,
            "sampled_pages": self.sampled_pages,
            "text_coverage": round(self.text_coverage, 3),
            "degraded_share": round(self.degraded_share, 3),
            "devanagari_share": round(self.devanagari_share, 3),
            "latin_share": round(self.latin_share, 3),
            "language_mix": {k: round(v, 3) for k, v in self.language_mix.items()},
            "book_script": self.book_script,
            "needs_ocr": self.needs_ocr,
            "is_scanned": self.is_scanned,
            "estimated_ocr_pages": self.estimated_ocr_pages,
            "footnotes_detected": self.footnotes_detected,
            "avg_words_per_page": round(self.avg_words_per_page, 1),
            "ocr_language": self.ocr_language,
        }


def sample_page_indices(total: int, limit: int) -> list[int]:
    if total <= 0:
        return []
    if limit <= 0 or total <= limit:
        return list(range(total))
    # Always include the start and spread the rest through the book.
    indices = {0, total - 1}
    for i in range(1, limit):
        indices.add(round(i * (total - 1) / (limit - 1)))
    return sorted(i for i in indices if 0 <= i < total)


def _ocr_script_probe(page: fitz.Page, exe: str, lang: str) -> str:
    try:
        raw = ocr_page_image(page, exe, 150, lang)
    except Exception:
        return "unknown"
    dev, latin = script_shares(raw)
    if dev >= 0.5 and len(raw.strip()) > 40:
        return "hi"
    if latin >= 0.5 and len(raw.strip()) > 40:
        return "en"
    return "unknown"


def analyze_pdf(
    pdf_path: Path,
    sample_pages: int = DEFAULT_SAMPLE_PAGES,
    tesseract_exe: str | None = None,
    requested_ocr_lang: str | None = None,
) -> BookAnalysis:
    """Sample the PDF and report text quality, script mix, and OCR needs."""
    doc = fitz.open(pdf_path)
    total = len(doc)
    indices = sample_page_indices(total, sample_pages)

    text_pages = 0
    degraded_pages = 0
    dev_total = 0
    latin_total = 0
    words_total = 0
    footnote_pages = 0
    styles: dict[str, int] = {"hi": 0, "sa": 0, "unknown": 0}

    for idx in indices:
        page = doc[idx]
        raw = page.get_text("text")
        letter_count = len(re.findall(r"[A-Za-z\u0900-\u097F]", raw))
        words_total += len(raw.split())
        if letter_count >= 120:
            text_pages += 1
        if letter_count >= 40 and embedded_text_is_degraded(raw):
            degraded_pages += 1
        dev, latin = script_shares(raw)
        weight = max(letter_count, 1)
        dev_total += dev * weight
        latin_total += latin * weight

        if letter_count < 40:
            continue

        try:
            dict_blocks = page.get_text("dict")["blocks"]
        except Exception:
            dict_blocks = []

        if dev > 0:
            for block in dict_blocks:
                if block.get("type") != 0:
                    continue
                block_text = " ".join(
                    "".join(span["text"] for span in line.get("spans", []))
                    for line in block.get("lines", [])
                ).strip()
                if len(RE_DEVANAGARI.findall(block_text)) >= 8:
                    styles[devanagari_language(block_text)] += 1

        if not requested_ocr_lang and dict_blocks:
            try:
                body = _body_font_size(dict_blocks, page.rect.height)
                for block in dict_blocks:
                    if block.get("type") != 0 or block["bbox"][1] < page.rect.height * 0.62:
                        continue
                    sizes = [
                        span["size"]
                        for line in block.get("lines", [])
                        for span in line.get("spans", [])
                        if span["text"].strip()
                    ]
                    text = " ".join(
                        "".join(span["text"] for span in line.get("spans", []))
                        for line in block.get("lines", [])
                    ).strip()
                    if sizes and statistics.median(sizes) < body * 0.88 and RE_FOOTNOTE_START.match(text):
                        footnote_pages += 1
                        break
            except Exception:
                pass

    doc.close()

    sampled = max(len(indices), 1)
    weight_sum = max(dev_total + latin_total, 1e-9)
    dev_share = dev_total / weight_sum
    latin_share = latin_total / weight_sum

    dev_style_total = styles["hi"] + styles["sa"] + styles["unknown"]
    language_mix: dict[str, float] = {}
    if dev_style_total:
        language_mix = {
            "hi": styles["hi"] / dev_style_total,
            "sa": styles["sa"] / dev_style_total,
            "unknown": styles["unknown"] / dev_style_total,
        }

    sa_share = language_mix.get("sa", 0.0)
    if dev_share >= 0.50 and sa_share >= 0.55:
        # A predominantly Devanagari book whose verses are mostly Sanskrit.
        book_script = "sa"
    elif dev_share >= 0.50:
        book_script = "hi"
    elif dev_share >= 0.45 and sa_share < 0.30:
        # A Hindi book with a fair number of Latin-script references.
        book_script = "hi"
    else:
        # English (or a mixed English/Sanskrit book): Sanskrit is dropped per block.
        book_script = "en"

    text_coverage = text_pages / sampled
    degraded_share = degraded_pages / sampled
    is_scanned = bool(total and text_coverage < 0.10)
    needs_ocr = bool(total and (text_coverage < 0.6 or degraded_share > 0.35))

    # Fully scanned books have no text to classify: probe two pages by OCR.
    if needs_ocr and text_coverage < 0.25 and tesseract_exe and not requested_ocr_lang:
        doc = fitz.open(pdf_path)
        probe_lang = "hin" if "hin" in available_tesseract_languages(tesseract_exe) else "eng"
        probes = []
        for idx in sample_page_indices(total, 3):
            probes.append(_ocr_script_probe(doc[idx], tesseract_exe, probe_lang))
        doc.close()
        if any(p == "hi" for p in probes):
            book_script = "hi"
            dev_share = max(dev_share, 0.5)

    ocr_language = choose_ocr_language(tesseract_exe, book_script, requested_ocr_lang)

    if total:
        scanned_share = max(degraded_share, 1.0 - text_coverage if needs_ocr else 0.0)
        estimated_ocr_pages = int(round(total * scanned_share))
    else:
        estimated_ocr_pages = 0

    return BookAnalysis(
        pages=total,
        sampled_pages=len(indices),
        text_coverage=text_coverage,
        degraded_share=degraded_share,
        devanagari_share=dev_share,
        latin_share=latin_share,
        language_mix=language_mix,
        book_script=book_script,
        needs_ocr=needs_ocr,
        is_scanned=is_scanned,
        estimated_ocr_pages=estimated_ocr_pages,
        footnotes_detected=footnote_pages,
        avg_words_per_page=words_total / sampled,
        ocr_language=ocr_language,
    )


# =============================================================================
# PER-BOOK CONFIG, JOBS, AND DISCOVERY
# =============================================================================

@dataclass
class BookJob:
    path: Path
    title: str | None = None
    author: str | None = None
    mode: str = DEFAULT_MODE
    dpi: int = DEFAULT_OCR_DPI
    start: int = 1
    end: int | None = None
    languages: tuple[str, ...] = ("en", "hi")
    drop_sanskrit: bool = True
    drop_iast: bool = True
    keep_footnotes: bool = False
    keep_toc: bool = False
    docx_path: Path | None = None
    epub_path: Path | None = None
    docx_path_custom: bool = False
    epub_path_custom: bool = False
    skip: bool = False
    note: str = ""

    @property
    def options(self) -> LanguageOptions:
        return LanguageOptions(
            languages=self.languages,
            drop_sanskrit=self.drop_sanskrit,
            drop_iast=self.drop_iast,
            keep_footnotes=self.keep_footnotes,
            keep_toc=self.keep_toc,
        )


class ConfigError(ValueError):
    pass


_ALLOWED_BOOK_KEYS = {
    "title", "author", "mode", "dpi", "start", "end", "languages", "langs",
    "drop_sanskrit", "keep_sanskrit", "drop_iast", "keep_iast", "keep_footnotes",
    "keep_toc", "docx", "epub", "skip", "note",
}


def load_config(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ConfigError(f"Cannot read config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("Config root must be a JSON object")
    return data


def _normalize_languages(value: Any, fallback: Sequence[str]) -> tuple[str, ...]:
    if value is None:
        return tuple(fallback)
    if isinstance(value, str):
        parts = re.split(r"[,\s\+]+", value.strip())
    elif isinstance(value, (list, tuple)):
        parts = [str(v).strip() for v in value]
    else:
        raise ConfigError(f"languages must be a list or string, got {type(value).__name__}")
    result: list[str] = []
    for part in parts:
        code = part.lower()
        if code not in ("en", "hi"):
            raise ConfigError(f"Unsupported language {part!r}; use 'en' and/or 'hi'")
        if code not in result:
            result.append(code)
    if not result:
        raise ConfigError("languages may not be empty")
    return tuple(result)


def _apply_overrides(job: BookJob, data: dict[str, Any], where: str) -> None:
    unknown = set(data) - _ALLOWED_BOOK_KEYS
    if unknown:
        raise ConfigError(f"{where}: unknown option(s): {', '.join(sorted(unknown))}")

    if "title" in data:
        job.title = str(data["title"])
    if "author" in data:
        job.author = str(data["author"])
    if "mode" in data:
        mode = str(data["mode"]).lower()
        if mode not in ("hybrid", "fast", "ocr"):
            raise ConfigError(f"{where}: mode must be hybrid, fast, or ocr")
        job.mode = mode
    if "dpi" in data:
        job.dpi = int(data["dpi"])
    if "start" in data:
        job.start = max(1, int(data["start"]))
    if "end" in data:
        job.end = None if not data["end"] else int(data["end"])
    if "languages" in data or "langs" in data:
        job.languages = _normalize_languages(
            data.get("languages", data.get("langs")), job.languages
        )
    if "drop_sanskrit" in data:
        job.drop_sanskrit = bool(data["drop_sanskrit"])
    if "keep_sanskrit" in data:
        job.drop_sanskrit = not bool(data["keep_sanskrit"])
    if "drop_iast" in data:
        job.drop_iast = bool(data["drop_iast"])
    if "keep_iast" in data:
        job.drop_iast = not bool(data["keep_iast"])
    if "keep_footnotes" in data:
        job.keep_footnotes = bool(data["keep_footnotes"])
    if "keep_toc" in data:
        job.keep_toc = bool(data["keep_toc"])
    if "docx" in data:
        job.docx_path = Path(str(data["docx"])) if data["docx"] else None
        job.docx_path_custom = bool(data["docx"])
    if "epub" in data:
        job.epub_path = Path(str(data["epub"])) if data["epub"] else None
        job.epub_path_custom = bool(data["epub"])
    if "skip" in data:
        job.skip = bool(data["skip"])
    if "note" in data:
        job.note = str(data["note"])


def _config_match(config: dict[str, Any], pdf_path: Path) -> tuple[dict[str, Any], str]:
    """Find the per-book section that applies: exact name, glob, or stem."""
    books = config.get("books", {})
    if not isinstance(books, dict):
        raise ConfigError("'books' in the config must be an object keyed by filename")
    candidates = [pdf_path.name, pdf_path.stem]
    for key, value in books.items():
        if key in candidates:
            return value, key
        if any(fnmatch.fnmatch(candidate, key) for candidate in candidates):
            return value, key
    return {}, ""


def output_book_filename(title: str | None, pdf_path: Path) -> str:
    """Turn the book title into a clean, human-readable file name."""
    name = re.sub(r"\s+", " ", title or "").strip()
    name = re.sub(r"\s*\.{2,}\s*", " ", name)          # ellipses
    name = re.sub(r"\s*:\s*", " - ", name)              # colons -> dashes
    name = re.sub(r'[\\/*?"<>|]+', " ", name)            # invalid characters
    name = re.sub(r"\s*pdf\s*$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s+-\s+", " - ", name)
    name = re.sub(r"\s+", " ", name).strip(" .-_")
    name = name[:1].upper() + name[1:]
    name = re.sub(r"(?<=- )([a-z])", lambda m: m.group(1).upper(), name)
    if len(name) > 120:
        name = name[:120].rstrip(" .-_")
    return name or clean_stem_for_output(pdf_path.stem)


def assign_output_paths(
    job: BookJob,
    out_dir: Path | None,
    no_docx: bool,
    no_epub: bool,
) -> None:
    """Fill default output paths: <books>/doc/<Title>.docx and <books>/epub/<Title>.epub."""
    if out_dir is not None:
        docx_dir = epub_dir = out_dir
    else:
        docx_dir = job.path.parent / "doc"
        epub_dir = job.path.parent / "epub"

    name = output_book_filename(job.title, job.path)

    if no_docx:
        job.docx_path = None
    elif not job.docx_path_custom:
        job.docx_path = docx_dir / f"{name}.docx"

    if no_epub:
        job.epub_path = None
    elif not job.epub_path_custom:
        job.epub_path = epub_dir / f"{name}.epub"


def _dedupe_job_output_names(jobs: list[BookJob]) -> None:
    """Keep two books with the same title from overwriting each other."""
    used: set[str] = set()
    for job in jobs:
        sample = job.docx_path or job.epub_path
        if sample is None:
            continue
        key = sample.name.casefold()
        if key in used:
            suffix = f" ({clean_stem_for_output(job.path.stem)})"
            if job.docx_path is not None:
                job.docx_path = job.docx_path.with_name(
                    f"{job.docx_path.stem}{suffix}{job.docx_path.suffix}"
                )
            if job.epub_path is not None:
                job.epub_path = job.epub_path.with_name(
                    f"{job.epub_path.stem}{suffix}{job.epub_path.suffix}"
                )
            sample = job.docx_path or job.epub_path
            key = sample.name.casefold() if sample is not None else key
        used.add(key)


def make_job(
    pdf_path: Path,
    defaults: dict[str, Any],
    config: dict[str, Any],
    out_dir: Path | None,
    no_docx: bool,
    no_epub: bool,
) -> BookJob:
    job = BookJob(path=pdf_path)
    if defaults:
        _apply_overrides(job, defaults, "defaults")
    overrides, matched_key = _config_match(config, pdf_path)
    if overrides:
        if not isinstance(overrides, dict):
            raise ConfigError(f"Config for {matched_key!r} must be an object")
        _apply_overrides(job, overrides, f"books[{matched_key!r}]")

    # Fill in title/author now so logs, config templates, and reports agree.
    if job.title is None or job.author is None:
        inferred_title, inferred_author = infer_book_metadata(
            pdf_path, job.title, job.author
        )
        job.title = job.title or inferred_title
        job.author = job.author or inferred_author

    assign_output_paths(job, out_dir, no_docx, no_epub)
    return job


def discover_pdfs(
    books_dir: Path,
    only: Sequence[str] = (),
    exclude: Sequence[str] = (),
    limit: int = 0,
    recursive: bool = True,
) -> list[Path]:
    if not books_dir.is_dir():
        raise FileNotFoundError(f"Books directory not found: {books_dir}")
    iterator = books_dir.rglob("*") if recursive else books_dir.glob("*")
    paths: list[Path] = []
    for path in sorted(iterator):
        if not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        name = path.name
        if name.endswith("_Clean.pdf") or f"{os.sep}{CACHE_DIR_NAME}{os.sep}" in str(path):
            continue
        if only and not any(
            fnmatch.fnmatch(name, pattern)
            or fnmatch.fnmatch(path.stem, pattern)
            or pattern.lower() in str(path).lower()
            for pattern in only
        ):
            continue
        if any(
            fnmatch.fnmatch(name, pattern)
            or fnmatch.fnmatch(path.stem, pattern)
            or pattern.lower() in str(path).lower()
            for pattern in exclude
        ):
            continue
        paths.append(path)
    if limit and limit > 0:
        paths = paths[:limit]
    return paths


# =============================================================================
# CACHE
# =============================================================================

def _cache_key(
    pdf_path: Path,
    mode: str,
    dpi: int,
    start: int,
    end: int | None,
    options: LanguageOptions,
    book_script: str,
    strip_inline_numbers: bool,
    ocr_lang: str,
) -> str:
    stat = pdf_path.stat()
    payload = "|".join(
        [
            str(pdf_path.resolve()),
            str(stat.st_size),
            str(stat.st_mtime_ns),
            mode,
            str(dpi),
            str(start),
            str(end),
            options.signature(),
            book_script,
            str(int(strip_inline_numbers)),
            ocr_lang,
            str(CACHE_VERSION),
        ]
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _cache_file(cache_dir: Path, key: str) -> Path:
    return cache_dir / f"{key}.json"


def load_cached_blocks(
    cache_dir: Path | None, key: str
) -> tuple[list[tuple[str, bool]], FilterStats, int, int] | None:
    if cache_dir is None:
        return None
    path = _cache_file(cache_dir, key)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("version") != CACHE_VERSION or data.get("key") != key:
            return None
        blocks = [(str(t), bool(q)) for t, q in data["blocks"]]
        stats = FilterStats(**{k: int(v) for k, v in data.get("stats", {}).items()})
        return blocks, stats, int(data.get("pages", 0)), int(data.get("ocr_pages", 0))
    except Exception:
        return None


def save_cached_blocks(
    cache_dir: Path | None,
    key: str,
    blocks: list[tuple[str, bool]],
    stats: FilterStats,
    pages: int,
    ocr_pages: int,
) -> None:
    if cache_dir is None:
        return
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        path = _cache_file(cache_dir, key)
        temp = path.with_suffix(".tmp")
        data = {
            "version": CACHE_VERSION,
            "key": key,
            "pages": pages,
            "ocr_pages": ocr_pages,
            "stats": stats.as_dict(),
            "blocks": [[text, is_quote] for text, is_quote in blocks],
        }
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)
    except Exception:
        # A cache failure must never fail the conversion.
        pass


# =============================================================================
# BOOK PROCESSING
# =============================================================================

@dataclass
class BookResult:
    file: str
    title: str = ""
    author: str = ""
    status: str = "pending"
    pages: int = 0
    processed_pages: int = 0
    blocks: int = 0
    chapters: int = 0
    docx: str = ""
    epub: str = ""
    docx_bytes: int = 0
    epub_bytes: int = 0
    seconds: float = 0.0
    analysis: dict[str, Any] = field(default_factory=dict)
    stats: dict[str, int] = field(default_factory=dict)
    error: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "title": self.title,
            "author": self.author,
            "status": self.status,
            "pages": self.pages,
            "processed_pages": self.processed_pages,
            "blocks": self.blocks,
            "chapters": self.chapters,
            "docx": self.docx,
            "epub": self.epub,
            "docx_bytes": self.docx_bytes,
            "epub_bytes": self.epub_bytes,
            "seconds": round(self.seconds, 1),
            "analysis": self.analysis,
            "stats": self.stats,
            "error": self.error,
        }


def _outputs_exist(job: BookJob) -> bool:
    wanted = [p for p in (job.docx_path, job.epub_path) if p is not None]
    return bool(wanted) and all(path.is_file() and path.stat().st_size > 0 for path in wanted)


def _record_outputs(result: BookResult, job: BookJob) -> None:
    """Remember existing output files so reports list paths for skipped books."""
    if job.docx_path is not None and job.docx_path.is_file():
        result.docx = str(job.docx_path)
        result.docx_bytes = job.docx_path.stat().st_size
    if job.epub_path is not None and job.epub_path.is_file():
        result.epub = str(job.epub_path)
        result.epub_bytes = job.epub_path.stat().st_size


def process_book(
    job: BookJob,
    *,
    force: bool,
    analyze_only: bool,
    cache_dir: Path | None,
    sample_pages: int,
    workers: int,
    tesseract_exe: str | None,
    requested_ocr_lang: str | None,
    strip_inline_numbers: bool,
    quiet: bool = False,
    refresh_cache: bool = False,
) -> BookResult:
    started = time.perf_counter()
    result = BookResult(file=str(job.path), title=job.title or "", author=job.author or "")

    if job.skip:
        result.status = "skipped"
        result.error = job.note or "skipped by config"
        result.seconds = time.perf_counter() - started
        _record_outputs(result, job)
        return result

    # Fast path for re-runs: do not even analyse a book whose outputs are done.
    if not analyze_only and not force and _outputs_exist(job):
        try:
            doc = fitz.open(job.path)
            result.pages = len(doc)
            doc.close()
        except Exception:
            pass
        result.status = "skipped"
        result.error = "output exists (use --force to rebuild)"
        result.seconds = time.perf_counter() - started
        _record_outputs(result, job)
        return result

    analysis = analyze_pdf(
        job.path, sample_pages, tesseract_exe, requested_ocr_lang
    )
    result.analysis = analysis.as_dict()
    result.pages = analysis.pages
    title, author = infer_book_metadata(job.path, job.title, job.author)
    result.title, result.author = title, author

    if analyze_only:
        result.status = "analyzed"
        result.seconds = time.perf_counter() - started
        return result

    mode = job.mode

    # An image-only PDF (no usable selectable text) must be OCRed end to end.
    # Hybrid mode only re-OCRs *degraded* pages, which is not enough here.
    if analysis.is_scanned:
        if not tesseract_exe:
            result.status = "needs-ocr"
            result.error = (
                "scanned image-only PDF (no selectable text); install Tesseract "
                "OCR with English/Hindi language data, then re-run"
            )
            result.seconds = time.perf_counter() - started
            return result
        if not pytesseract_available():
            result.status = "failed"
            result.error = (
                "scanned PDF needs OCR but the Python package 'pytesseract' is "
                "not installed (pip install pytesseract)"
            )
            result.seconds = time.perf_counter() - started
            return result
        if mode == "fast":
            result.status = "needs-ocr"
            result.error = (
                "scanned image-only PDF; --mode fast cannot read it. Re-run "
                "without --mode fast (hybrid/ocr) to use Tesseract"
            )
            result.seconds = time.perf_counter() - started
            return result
        mode = "ocr"
        if not quiet:
            print(
                f"    [scan] image-only PDF: OCRing all {analysis.pages} page(s) "
                f"with {analysis.ocr_language}"
            )

    if mode in ("hybrid", "ocr") and not tesseract_exe:
        if mode == "ocr" or analysis.needs_ocr:
            result.status = "needs-ocr"
            result.error = (
                "Tesseract OCR is required for this book "
                f"(text layer {analysis.text_coverage:.0%} usable, "
                f"{analysis.degraded_share:.0%} degraded); install Tesseract "
                "and language data, then re-run"
            )
            result.seconds = time.perf_counter() - started
            return result
        if not quiet:
            print("    [note] Tesseract not found: using embedded text layer only")
        mode = "fast"

    if (
        mode in ("hybrid", "ocr")
        and tesseract_exe
        and analysis.needs_ocr
        and not pytesseract_available()
    ):
        result.status = "failed"
        result.error = (
            "this book needs OCR but the Python package 'pytesseract' is not "
            "installed (pip install pytesseract)"
        )
        result.seconds = time.perf_counter() - started
        return result

    # An image-only book cannot be converted without Tesseract. Say so instead of
    # writing a near-empty DOCX/EPUB.
    if mode == "fast" and (
        analysis.text_coverage < 0.10 or analysis.degraded_share > 0.50
    ):
        result.status = "needs-ocr"
        result.error = (
            "scanned or badly OCRed PDF; install Tesseract OCR "
            f"(usable text {analysis.text_coverage:.0%}, degraded {analysis.degraded_share:.0%})"
        )
        result.seconds = time.perf_counter() - started
        return result

    options = job.options
    end_page = job.end

    def run_extraction(selected_mode: str):
        cache_key = _cache_key(
            job.path, selected_mode, job.dpi, job.start, end_page, options,
            analysis.book_script, strip_inline_numbers, analysis.ocr_language,
        )
        cached = None if refresh_cache else load_cached_blocks(cache_dir, cache_key)
        if cached is not None:
            if not quiet:
                print(f"    using cached extraction ({len(cached[0])} blocks)")
            return cached

        def progress(done: int, total: int, ocr_pages_done: int) -> None:
            if not quiet:
                print(f"    page {done}/{total} (OCR: {ocr_pages_done})", flush=True)

        extracted = extract_book_blocks(
            job.path,
            job.start,
            end_page,
            selected_mode,
            tesseract_exe,
            job.dpi,
            workers,
            analysis.ocr_language,
            options,
            analysis.book_script,
            strip_inline_numbers,
            progress=progress,
        )
        save_cached_blocks(
            cache_dir,
            cache_key,
            extracted[0],
            extracted[1],
            extracted[2],
            extracted[3],
        )
        return extracted

    ocr_attempted = mode == "ocr"
    try:
        blocks, filter_stats, processed_pages, ocr_pages = run_extraction(mode)

        # Some scans carry a junk text layer that the cleaner removes entirely.
        # If OCR is available and the analysis says the book is degraded, retry
        # with OCR for every page instead of returning an empty book.
        if (
            not blocks
            and tesseract_exe
            and mode != "ocr"
            and analysis.book_script != "sa"
            and pytesseract_available()
        ):
            if not quiet:
                print("    [scan] no usable text from the embedded layer; "
                      "retrying with full OCR")
            mode = "ocr"
            ocr_attempted = True
            blocks, filter_stats, processed_pages, ocr_pages = run_extraction(mode)
    except Exception as exc:
        result.status = "needs-ocr" if analysis.needs_ocr else "failed"
        result.error = (
            "OCR/extraction failed: "
            f"{type(exc).__name__}: {exc}. Check the Tesseract installation, "
            "language data, and the PDF."
        )
        result.seconds = time.perf_counter() - started
        return result

    result.processed_pages = processed_pages
    result.blocks = len(blocks)
    result.stats = filter_stats.as_dict()
    result.stats["ocr_pages"] = ocr_pages

    if not blocks:
        empty_pages = filter_stats.as_dict().get("ocr_empty_pages", 0)
        if ocr_attempted and analysis.book_script != "sa":
            result.status = "needs-ocr"
            result.error = (
                "OCR produced no usable Hindi/English text "
                f"({empty_pages} blank/failed page(s)). Check the Tesseract "
                "language data, scan orientation, and DPI."
            )
        elif analysis.is_scanned:
            result.status = "empty"
            result.error = (
                "scanned Sanskrit-only book: no Hindi/English text to keep"
            )
        else:
            result.status = "empty"
            result.error = "no Hindi/English text left after cleaning"
        result.seconds = time.perf_counter() - started
        return result

    chapters = meaningful_chapters(build_chapters(blocks, title))
    result.chapters = len(chapters)
    if not chapters:
        result.status = "empty"
        result.error = "no chapter structure could be built"
        result.seconds = time.perf_counter() - started
        return result

    book_language = "hi" if analysis.book_script == "hi" else "en"

    try:
        if job.docx_path is not None:
            write_docx(chapters, job.docx_path, title, author, book_language)
            result.docx = str(job.docx_path)
            result.docx_bytes = job.docx_path.stat().st_size
        if job.epub_path is not None:
            cover = extract_cover_jpeg(job.path)
            write_epub(
                chapters, job.epub_path, title, author,
                cover_jpeg=cover, book_language=book_language,
            )
            validate_epub(job.epub_path)
            result.epub = str(job.epub_path)
            result.epub_bytes = job.epub_path.stat().st_size
    except Exception as exc:
        # Remove partial outputs so the next run does not skip a broken book.
        for path in (job.docx_path, job.epub_path):
            try:
                if path is not None and path.exists():
                    path.unlink()
            except Exception:
                pass
        result.status = "failed"
        result.error = f"{type(exc).__name__}: {exc}"
        result.seconds = time.perf_counter() - started
        return result

    result.status = "converted"
    result.seconds = time.perf_counter() - started
    return result


# =============================================================================
# REPORTS
# =============================================================================

def _human_bytes(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _truncate(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    return text[: max(1, width - 1)] + "…"


def print_analysis(analysis: BookAnalysis) -> None:
    mix = ", ".join(f"{k}={v:.0%}" for k, v in analysis.language_mix.items()) or "n/a"
    print(f"  pages        : {analysis.pages} (sampled {analysis.sampled_pages})")
    print(f"  text layer   : {analysis.text_coverage:.0%} usable, "
          f"{analysis.degraded_share:.0%} degraded")
    if analysis.is_scanned:
        print("  scan         : image-only PDF (no selectable text; OCR required)")
    print(f"  script       : {analysis.book_script} "
          f"(Devanagari {analysis.devanagari_share:.0%}, Latin {analysis.latin_share:.0%}; {mix})")
    ocr_note = "scanned pages need OCR" if analysis.needs_ocr else "hybrid re-OCR only"
    print(f"  OCR          : ~{analysis.estimated_ocr_pages} page(s), "
          f"lang {analysis.ocr_language} ({ocr_note})")
    print(f"  footnotes    : detected on {analysis.footnotes_detected} sampled pages")


def write_reports(
    books_dir: Path,
    results: list[BookResult],
    args: argparse.Namespace,
    report_path: Path | None = None,
) -> tuple[Path, Path]:
    books_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_path or (books_dir / f"{REPORT_BASENAME}.json")
    md_path = json_path.with_suffix(".md")

    summary = {
        "books": len(results),
        "converted": sum(r.status == "converted" for r in results),
        "analyzed": sum(r.status == "analyzed" for r in results),
        "skipped": sum(r.status == "skipped" for r in results),
        "empty": sum(r.status == "empty" for r in results),
        "needs_ocr": sum(
            r.status == "needs-ocr"
            or (r.status == "analyzed" and bool(r.analysis.get("needs_ocr")))
            for r in results
        ),
        "failed": sum(r.status == "failed" for r in results),
        "pages": sum(r.pages for r in results),
        "seconds": round(sum(r.seconds for r in results), 1),
    }
    payload = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "books_dir": str(books_dir),
        "mode": "analyze" if args.analyze else "convert",
        "options": {
            "languages": list(args.langs),
            "drop_sanskrit": not args.keep_sanskrit,
            "drop_iast": not args.keep_iast,
            "keep_footnotes": args.keep_footnotes,
            "ocr_mode": args.mode,
            "dpi": args.dpi,
            "start": args.start,
            "end": args.end,
            "force": args.force,
        },
        "summary": summary,
        "books": [r.as_dict() for r in results],
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# PDF → DOCX/EPUB batch report",
        "",
        f"Generated: {payload['generated_at']}",
        f"Folder: `{books_dir}`",
        "",
        "## Summary",
        "",
        f"- Books: **{summary['books']}**",
        f"- Converted: **{summary['converted']}**",
        f"- Analyzed only: **{summary['analyzed']}**",
        f"- Skipped: **{summary['skipped']}**",
        f"- Empty (only Sanskrit/no text): **{summary['empty']}**",
        f"- Needs OCR (scanned, Tesseract missing): **{summary['needs_ocr']}**",
        f"- Failed: **{summary['failed']}**",
        f"- Pages seen: **{summary['pages']}**",
        "",
        "## Books",
        "",
        "| Book | Pages | Script | Text | OCR | Status | Blocks | Chapters | Time |",
        "|---|---:|---|---:|---:|---|---:|---:|---:|",
    ]
    for result in results:
        analysis = result.analysis or {}
        name = _truncate(Path(result.file).name, 52)
        status = result.status
        if result.error and result.status != "converted":
            status += f" ({_truncate(result.error, 40)})"
        lines.append(
            f"| {name} | {result.pages} | {analysis.get('book_script', '?')} | "
            f"{analysis.get('text_coverage', 0):.0%} | "
            f"{analysis.get('estimated_ocr_pages', 0)} | {status} | "
            f"{result.blocks} | {result.chapters} | {result.seconds:.0f}s |"
        )
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


def print_summary(results: list[BookResult]) -> None:
    print("\n" + "=" * 100)
    print(f"{'Book':52s} {'Pages':>6s} {'Script':>7s} {'Status':>10s} {'Chapters':>9s} {'Time':>7s}")
    print("-" * 100)
    for result in results:
        name = _truncate(Path(result.file).name, 52)
        script = result.analysis.get("book_script", "-") if result.analysis else "-"
        print(
            f"{name:52s} {result.pages:6d} {script:>7s} {result.status:>10s} "
            f"{result.chapters:9d} {result.seconds:7.0f}s"
        )
        if result.error and result.status in ("failed", "empty", "needs-ocr"):
            print(f"    {result.error}")
    converted = sum(r.status == "converted" for r in results)
    failed = sum(r.status == "failed" for r in results)
    empty = sum(r.status == "empty" for r in results)
    needs_ocr = sum(r.status == "needs-ocr" for r in results)
    print("-" * 100)
    print(f"Converted: {converted} | Skipped: {sum(r.status == 'skipped' for r in results)} | "
          f"Empty: {empty} | Needs OCR: {needs_ocr} | Failed: {failed}")


# =============================================================================
# CONFIG TEMPLATE
# =============================================================================

def write_config_template(books_dir: Path, path: Path, tesseract_exe: str | None) -> None:
    pdfs = discover_pdfs(books_dir)
    books: dict[str, Any] = {}
    for pdf in pdfs:
        title, author = infer_book_metadata(pdf, None, None)
        books[pdf.name] = {
            "title": title,
            "author": author,
            "mode": "hybrid",
            "languages": ["en", "hi"],
            "drop_sanskrit": True,
            "drop_iast": True,
            "keep_footnotes": False,
            "keep_toc": False,
            "start": 1,
            "end": 0,
            "skip": False,
            "note": "",
        }
    template = {
        "_comment": (
            "Per-book overrides. Keys match by exact filename, stem, or glob. "
            "Remove keys you do not need. 'end': 0 means all pages."
        ),
        "defaults": {
            "mode": "hybrid",
            "languages": ["en", "hi"],
            "drop_sanskrit": True,
            "drop_iast": True,
            "keep_footnotes": False,
            "keep_toc": False,
        },
        "books": books,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote config template with {len(books)} book(s) to {path}")
    if tesseract_exe:
        print(f"Tesseract: {tesseract_exe}")
    else:
        print("Tesseract: not found (hybrid mode will fall back to the embedded text layer)")


# =============================================================================
# CLI
# =============================================================================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Clean PDF books and convert them to DOCX + EPUB 3. "
            "With no PDF argument, every PDF in books/ is processed. "
            "Sanskrit and footnotes are removed; only Hindi and English text is kept."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python pdf_to_docx_to_epub.py\n"
            "  python pdf_to_docx_to_epub.py --analyze\n"
            "  python pdf_to_docx_to_epub.py --only Dyczkowski --force\n"
            "  python pdf_to_docx_to_epub.py books/MyBook.pdf --start 1 --end 40\n"
            "  python pdf_to_docx_to_epub.py --write-config\n"
        ),
    )
    parser.add_argument(
        "pdf", nargs="?", default=None,
        help="A single PDF to convert (omit to batch-process --books-dir)",
    )
    parser.add_argument(
        "--books-dir", default=str(DEFAULT_BOOKS_DIR),
        help=f"Folder of PDFs for batch mode (default: {DEFAULT_BOOKS_DIR})",
    )
    parser.add_argument(
        "--outdir", default=None,
        help="Write both DOCX and EPUB here instead of the default doc/ and "
             "epub/ folders next to each PDF",
    )
    parser.add_argument(
        "--analyze", action="store_true",
        help="Only analyse PDFs and write a report; convert nothing",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Rebuild outputs that already exist",
    )
    parser.add_argument(
        "--only", action="append", default=[], metavar="PATTERN",
        help="Batch only files matching this glob/substring (repeatable)",
    )
    parser.add_argument(
        "--exclude", action="append", default=[], metavar="PATTERN",
        help="Skip files matching this glob/substring (repeatable)",
    )
    parser.add_argument(
        "--limit", type=int, default=0,
        help="Process at most N books (useful for a trial run)",
    )
    parser.add_argument(
        "--config", default=None,
        help="JSON file with per-book overrides",
    )
    parser.add_argument(
        "--write-config", action="store_true",
        help="Write a per-book config template and exit",
    )
    parser.add_argument(
        "--report", default=None,
        help="Report path for batch runs (default: <books-dir>/_batch_report.json)",
    )
    parser.add_argument(
        "--no-report", action="store_true", help="Do not write a batch report",
    )
    parser.add_argument(
        "--langs", default="en,hi",
        help="Comma-separated languages to keep: en, hi (default: en,hi)",
    )
    parser.add_argument(
        "--keep-sanskrit", action="store_true",
        help="Keep Sanskrit (Devanagari verses and mantras)",
    )
    parser.add_argument(
        "--keep-iast", action="store_true",
        help="Keep romanized Sanskrit (IAST) transliteration blocks",
    )
    parser.add_argument(
        "--keep-footnotes", action="store_true",
        help="Keep bottom-of-page footnotes (removed by default)",
    )
    parser.add_argument(
        "--keep-toc", action="store_true",
        help="Keep the book's own table-of-contents pages (dropped by default; "
             "EPUB/DOCX navigation is generated)",
    )
    parser.add_argument(
        "--strip-inline-numbers", action="store_true",
        help="Also strip digit footnote markers glued to words (legacy; can eat real numbers)",
    )
    parser.add_argument(
        "--title", default=None, help="Override book title (single-PDF mode)",
    )
    parser.add_argument(
        "--author", default=None, help="Override book author (single-PDF mode)",
    )
    parser.add_argument(
        "--no-docx", action="store_true", help="Skip generating DOCX",
    )
    parser.add_argument(
        "--no-epub", action="store_true", help="Skip generating EPUB",
    )
    parser.add_argument(
        "--start", type=int, default=1,
        help="Start PDF page (1-indexed, default: 1)",
    )
    parser.add_argument(
        "--end", type=int, default=0,
        help="End PDF page (1-indexed, 0 = all pages)",
    )
    parser.add_argument(
        "--mode", choices=["hybrid", "fast", "ocr"], default=DEFAULT_MODE,
        help="hybrid (OCR degraded pages), fast (embedded text only), ocr (all pages)",
    )
    parser.add_argument(
        "--dpi", type=int, default=DEFAULT_OCR_DPI, help="OCR render DPI (default: 300)",
    )
    parser.add_argument(
        "--workers", type=int, default=max(1, (os.cpu_count() or 4) - 1),
        help="Parallel page workers (default: CPU count - 1)",
    )
    parser.add_argument(
        "--ocr-lang", default=None,
        help="Tesseract language(s), e.g. eng+hin (default: auto per book)",
    )
    parser.add_argument(
        "--sample-pages", type=int, default=DEFAULT_SAMPLE_PAGES,
        help=f"Pages sampled for analysis (default: {DEFAULT_SAMPLE_PAGES}, 0 = all)",
    )
    parser.add_argument(
        "--cache-dir", default=None,
        help=f"Extraction cache directory (default: <books-dir>/{CACHE_DIR_NAME})",
    )
    parser.add_argument(
        "--no-cache", action="store_true", help="Disable the extraction cache",
    )
    parser.add_argument(
        "--refresh-cache", action="store_true", help="Ignore existing cache entries",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Only print errors and the final summary",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    started = time.perf_counter()

    cli_langs: tuple[str, ...] | None
    try:
        cli_langs = (
            _normalize_languages(args.langs, ("en", "hi")) if args.langs else None
        )
    except ConfigError as exc:
        parser.error(str(exc))

    books_dir = Path(args.books_dir).expanduser().resolve()
    config: dict[str, Any] = {}
    defaults: dict[str, Any] = {}
    config_path = (
        Path(args.config).expanduser()
        if args.config
        else books_dir / "conversion_config.json"
    )
    if config_path.exists() and not (args.write_config and not args.config):
        try:
            config = load_config(config_path)
            defaults = config.get("defaults", {}) or {}
            if not isinstance(defaults, dict):
                raise ConfigError("'defaults' must be an object")
            unknown = set(defaults) - _ALLOWED_BOOK_KEYS
            if unknown:
                raise ConfigError(
                    f"defaults: unknown option(s): {', '.join(sorted(unknown))}"
                )
        except (ConfigError, OSError) as exc:
            print(f"Config error: {exc}", file=sys.stderr)
            return 2

    tesseract_exe = configure_tesseract()

    if args.write_config:
        out_path = Path(args.config) if args.config else books_dir / "conversion_config.json"
        try:
            write_config_template(books_dir, out_path, tesseract_exe)
        except Exception as exc:
            print(f"Could not write config: {exc}", file=sys.stderr)
            return 2
        return 0

    out_dir = Path(args.outdir).expanduser().resolve() if args.outdir else None
    cli_start = args.start
    cli_end = None if args.end in (None, 0) else args.end
    cli_mode = args.mode
    cli_dpi = args.dpi

    def apply_cli_overrides(job: BookJob) -> None:
        """CLI switches win over config; unset switches leave config alone."""
        if cli_mode:
            job.mode = cli_mode
        if cli_dpi is not None:
            job.dpi = cli_dpi
        if cli_start is not None:
            job.start = max(1, cli_start)
        if args.end is not None:
            job.end = cli_end
        if cli_langs:
            job.languages = cli_langs
        if args.keep_footnotes:
            job.keep_footnotes = True
        if args.keep_toc:
            job.keep_toc = True
        if args.keep_sanskrit:
            job.drop_sanskrit = False
        if args.keep_iast:
            job.drop_iast = False

    # ---------------- single-file mode ----------------
    if args.pdf:
        try:
            pdf_path = resolve_input_pdf(args.pdf)
        except FileNotFoundError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        try:
            job = make_job(
                pdf_path, defaults, config, out_dir, args.no_docx, args.no_epub
            )
        except ConfigError as exc:
            print(f"Config error: {exc}", file=sys.stderr)
            return 2
        apply_cli_overrides(job)
        if args.title is not None:
            job.title = args.title
        if args.author is not None:
            job.author = args.author
        assign_output_paths(job, out_dir, args.no_docx, args.no_epub)

        cache_dir = None
        if not args.no_cache:
            cache_dir = (
                Path(args.cache_dir).expanduser().resolve()
                if args.cache_dir
                else pdf_path.parent / CACHE_DIR_NAME
            )

        if not args.quiet:
            print(f"Input PDF : {pdf_path}")
            print(f"Book meta : {job.title or '?'} — {job.author or '?'}")
            if job.docx_path:
                print(f"DOCX out  : {job.docx_path}")
            if job.epub_path:
                print(f"EPUB out  : {job.epub_path}")
            print(
                f"Mode      : {job.mode} | Pages: {job.start} to {job.end or 'end'} "
                f"| DPI: {job.dpi} | Workers: {args.workers}"
            )
            print(
                f"Filter    : languages={','.join(job.languages)} | "
                f"footnotes={'keep' if job.keep_footnotes else 'strip'} | "
                f"sanskrit={'keep' if not job.drop_sanskrit else 'strip'} | "
                f"iast={'keep' if not job.drop_iast else 'strip'}"
            )
            if tesseract_exe:
                print(f"Tesseract : {tesseract_exe}")
            print("-" * 60)

        result = process_book(
            job,
            force=args.force,
            analyze_only=args.analyze,
            cache_dir=cache_dir,
            sample_pages=args.sample_pages,
            workers=args.workers,
            tesseract_exe=tesseract_exe,
            requested_ocr_lang=args.ocr_lang,
            strip_inline_numbers=args.strip_inline_numbers,
            quiet=args.quiet,
            refresh_cache=args.refresh_cache,
        )

        if not args.quiet and result.analysis:
            print("-" * 60)
            print_analysis(BookAnalysis(**result.analysis))
            print("-" * 60)

        if result.status == "converted":
            print(
                f"\nDone in {time.perf_counter() - started:.1f}s: "
                f"{result.blocks} blocks, {result.chapters} chapters."
            )
            if result.docx:
                print(f"  DOCX : {result.docx} ({_human_bytes(result.docx_bytes)})")
            if result.epub:
                print(f"  EPUB : {result.epub} ({_human_bytes(result.epub_bytes)})")
            dropped_sa = result.stats.get("sanskrit_blocks", 0) + result.stats.get("sanskrit_spans", 0)
            if dropped_sa:
                print(
                    f"  Removed Sanskrit: {result.stats.get('sanskrit_blocks', 0)} blocks, "
                    f"{result.stats.get('sanskrit_spans', 0)} inline runs"
                )
            if result.stats.get("footnote_blocks"):
                print(f"  Removed footnotes: {result.stats['footnote_blocks']} blocks")
        elif result.status == "skipped":
            print(f"\nSkipped: {result.error}")
        elif result.status == "analyzed":
            print("\nAnalysis only: nothing was converted.")
        elif result.status == "empty":
            print(f"\nNothing to write: {result.error}")
        elif result.status == "needs-ocr":
            print(f"\nNeeds OCR: {result.error}")
        else:
            print(f"\nFailed: {result.error}", file=sys.stderr)

        if args.report:
            args.langs = cli_langs or ("en", "hi")
            args.mode = cli_mode or DEFAULT_MODE
            args.dpi = cli_dpi or DEFAULT_OCR_DPI
            args.start = cli_start or 1
            args.end = args.end or 0
            write_reports(books_dir, [result], args, Path(args.report))
        return 0 if result.status in ("converted", "skipped", "analyzed") else 1

    # ---------------- batch mode ----------------
    if not books_dir.is_dir():
        print(f"Books directory not found: {books_dir}", file=sys.stderr)
        print("Pass a PDF path instead, or create the folder.", file=sys.stderr)
        return 2

    try:
        pdfs = discover_pdfs(books_dir, args.only, args.exclude, args.limit)
    except Exception as exc:
        print(f"Cannot scan {books_dir}: {exc}", file=sys.stderr)
        return 2

    if not pdfs:
        print(f"No PDF files matched in {books_dir}", file=sys.stderr)
        return 2

    jobs: list[BookJob] = []
    for pdf in pdfs:
        try:
            job = make_job(pdf, defaults, config, out_dir, args.no_docx, args.no_epub)
            apply_cli_overrides(job)
            jobs.append(job)
        except ConfigError as exc:
            print(f"Config error for {pdf.name}: {exc}", file=sys.stderr)
            return 2
    _dedupe_job_output_names(jobs)

    cache_dir = None
    if not args.no_cache:
        cache_dir = (
            Path(args.cache_dir).expanduser().resolve()
            if args.cache_dir
            else books_dir / CACHE_DIR_NAME
        )

    action = "Analysing" if args.analyze else "Converting"
    print(f"{action} {len(jobs)} PDF(s) in {books_dir}")
    if tesseract_exe:
        print(f"Tesseract: {tesseract_exe}")
    else:
        print("Tesseract: not found (hybrid mode uses the embedded text layer only)")
    print(
        f"Filter   : languages={','.join(cli_langs or ('en', 'hi'))} | "
        f"footnotes={'keep' if args.keep_footnotes else 'strip'} | "
        f"sanskrit={'keep' if args.keep_sanskrit else 'strip'} | "
        f"iast={'keep' if args.keep_iast else 'strip'}"
    )

    results: list[BookResult] = []
    report_json: Path | None = None
    report_md: Path | None = None
    interrupted = False

    for index, job in enumerate(jobs, start=1):
        print(f"\n[{index}/{len(jobs)}] {job.path.name}", flush=True)
        if not args.quiet:
            print(f"    -> {job.path}")

        try:
            result = process_book(
                job,
                force=args.force,
                analyze_only=args.analyze,
                cache_dir=cache_dir,
                sample_pages=args.sample_pages,
                workers=args.workers,
                tesseract_exe=tesseract_exe,
                requested_ocr_lang=args.ocr_lang,
                strip_inline_numbers=args.strip_inline_numbers,
                quiet=args.quiet,
                refresh_cache=args.refresh_cache,
            )
        except KeyboardInterrupt:
            interrupted = True
            print("\nInterrupted by user; writing report with completed books.", file=sys.stderr)
            break
        except Exception as exc:  # one broken book must not stop the batch
            result = BookResult(
                file=str(job.path),
                title=job.title or "",
                author=job.author or "",
                status="failed",
                error=f"{type(exc).__name__}: {exc}",
            )

        results.append(result)

        if args.analyze and result.analysis:
            print_analysis(BookAnalysis(**result.analysis))
        elif result.status == "converted":
            print(
                f"    done in {result.seconds:.0f}s: {result.blocks} blocks, "
                f"{result.chapters} chapters"
            )
            if result.docx:
                print(f"    DOCX {_human_bytes(result.docx_bytes)}")
            if result.epub:
                print(f"    EPUB {_human_bytes(result.epub_bytes)}")
            dropped_sa = result.stats.get("sanskrit_blocks", 0) + result.stats.get("sanskrit_spans", 0)
            if dropped_sa:
                print(f"    Sanskrit removed: {dropped_sa} pieces")
            if result.stats.get("footnote_blocks"):
                print(f"    Footnotes removed: {result.stats['footnote_blocks']} blocks")
        elif result.status == "skipped":
            print(f"    skipped: {result.error}")
        elif result.status == "empty":
            print(f"    nothing to write: {result.error}")
        elif result.status == "needs-ocr":
            print(f"    needs OCR: {result.error}")
        else:
            print(f"    FAILED: {result.error}", file=sys.stderr)

    args.langs = cli_langs or ("en", "hi")
    args.mode = cli_mode or DEFAULT_MODE
    args.dpi = cli_dpi or DEFAULT_OCR_DPI
    args.start = cli_start or 1
    args.end = args.end or 0

    if not args.no_report:
        report_json, report_md = write_reports(
            books_dir, results, args, Path(args.report) if args.report else None
        )

    print_summary(results)
    if not args.no_report and report_json is not None:
        print(f"\nReport: {report_json}")
        print(f"        {report_md}")
    print(f"Total time: {time.perf_counter() - started:.1f}s")

    if interrupted:
        return 130
    if any(r.status in ("failed", "empty", "needs-ocr") for r in results):
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())