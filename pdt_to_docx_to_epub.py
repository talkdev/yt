"""
Universal PDF-to-Book Cleaner, High-Speed OCR, DOCX & EPUB 3 Pipeline (Windows Edition - v2)
Works on ANY PDF book (including scanned academic, Sanskrit, and Archive.org / PDFDrive PDFs).

Key Fixes Applied (from real-world DOCX output analysis):
1. Smart Gibberish / Wrong-Language OCR Detector:
   - Catches PDFs whose embedded OCR layer was run with the wrong language (e.g. Devanagari/
     digit-salad like "176 41107575 छु 57८") and automatically re-OCRs those pages at 300 DPI.
2. Safe Footnote-Number Stripping (No More Mangled Numbers!):
   - Fixes the bug that turned "20,000" into "20," and "18,000" into "18,". Comma-separated
     thousands and decimals are now strictly preserved.
3. Automatic Footnote Block Filtering:
   - Detects and removes bottom-of-page footnotes using font-size analysis (smaller than body
     text in the lower region of the page). Use --keep-footnotes if you want to retain them.
4. Margin-Noise & Scan-Border Stripping:
   - Crops left/right scan margins (5%) and strips stray binding-shadow artifacts ("|", "_",
     "~", "—", "©") that previously leaked into sentences.
5. Map / Diagram / Cover-Page Noise Filtering:
   - Filters out garbage blocks produced by OCRing cover art, maps, and diagrams.
6. Word-Glue & Spaced-Heading Repairs:
   - Fixes glued words like "ofKashmiri" -> "of Kashmiri", "inTibet" -> "in Tibet",
     and spaced-out headings like "I n t r o d u c t i o n" -> "Introduction".
7. Better Chapter Detection & No Duplicate Title Heading:
   - Recognizes "- 1 -", "~ 3 ~", "CHAPTER I:", Roman numerals, and front/back matter cleanly.
"""

from __future__ import annotations

import argparse
import atexit
import datetime
import html
import os
import re
import shutil
import statistics
import sys
import time
import uuid
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

# Prevent Tesseract's internal OpenMP threads from fighting across worker processes on Windows.
os.environ["OMP_THREAD_LIMIT"] = "1"

import pymupdf as fitz  # PyMuPDF
from docx import Document
from docx.shared import Inches, Pt

# Ensure Windows consoles don't crash on Sanskrit diacritics
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# =============================================================================
# CONFIGURATION
# =============================================================================

DEFAULT_MODE = "hybrid"
DEFAULT_OCR_DPI = 300

# Crop ratios (fraction of page width/height) to strip running headers, footers, & scan borders
HEADER_CUTOFF_RATIO = 0.11
FOOTER_CUTOFF_RATIO = 0.935
LEFT_CUTOFF_RATIO = 0.045
RIGHT_CUTOFF_RATIO = 0.955

WINDOWS_TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
]

# Targeted OCR fixes for recurring Sanskrit / academic scan misreads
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

# Pre-compiled regexes
RE_STANDALONE_NUM = re.compile(r"^[ivxlcdm]+$|^\d{1,4}$", re.IGNORECASE)
RE_OCR_FIXES = [(re.compile(p), r) for p, r in OCR_REPLACEMENTS]
RE_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
RE_GARBAGE_CHARS = re.compile(r"[€¢£¥§¶¤¬^~\\|<>@#*_=+]")
RE_BRACE_TOKEN = re.compile(r"\{[A-Za-z]+\}")
RE_ALPHA_WORD = re.compile(r"^[A-Za-zāīūṛṝḷḹṅñṭḍṇśṣṃḥĀĪŪṚŚṢéèêëàâäîïôöùûüç'’-]{3,}$")

# Safe footnote-number stripping: NEVER strips digits after a digit+comma (e.g. 20,000) or decimal (e.g. 3.14)
RE_FOOTNOTE_AFTER_PUNCT = re.compile(r'((?<!\d)[.,]|[;:"”’\)])(\d{1,3})(?=\s|$)')
RE_FOOTNOTE_AFTER_WORD = re.compile(r"([a-zāīūṛṝḷṅñṭḍṇśṣṃḥ])(\d{1,3})(?=\s|[.,;:]|$)")

# De-glue common English prepositions/articles fused to Capitalized words (e.g. "ofKashmiri" -> "of Kashmiri")
RE_GLUED_PREP = re.compile(r"\b(of|in|to|and|the|by|for|from|with|as|at|on|that)([A-ZŚṢĀĪŪ][a-zāīūṛśṣ]{2,})\b")

# Margin noise at line boundaries (scan borders / binding shadows)
RE_LEADING_MARGIN_NOISE = re.compile(r"^[\|\_~©\s]+(?=[A-Za-z\"“'‘\(])")
RE_TRAILING_MARGIN_NOISE = re.compile(r"(?<=[A-Za-z\.\,\!\?\"”'’\)])[\|\_~©\s]+$")
RE_MIDLINE_BORDER_NOISE = re.compile(r"\s+[\|_~©]\s+")

RE_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:?!])")
RE_MULTI_SPACE = re.compile(r"\s+")
RE_PARA_SPLIT = re.compile(r"\n\s*\n")
RE_HYPHEN_NEWLINE = re.compile(r"-\s*\n\s*")
RE_SINGLE_NEWLINE = re.compile(r"\s*\n\s*")
RE_NUMBERED_ITEM = re.compile(r"^\d+[\.\)]")
RE_FOOTNOTE_START = re.compile(r"^(?:\d{1,3}|[\*†‡°])\s+[A-Za-z\"“'‘\(]")

# Generic chapter openers
RE_CHAPTER_ROMAN_ONLY = re.compile(r"^(I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII|XIII|XIV|XV|XVI|XVII|XVIII|XIX|XX)$")
RE_CHAPTER_DECORATED_NUM = re.compile(r"^[-~—–\s]*(\d{1,2}|[IVXLCDM]{1,4})[-~—–\s]*$")
RE_CHAPTER_NAMED = re.compile(
    r"^(?:CHAPTER|SECTION|PART|BOOK|AWAKENING|UNMEṢA|UNMESA)\s+"
    r"(?:[IVXLCDM]+|\d+|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE)\b.*$",
    re.IGNORECASE,
)
RE_FRONT_BACK_CHAPTER = re.compile(
    r"^(?:INTRODUCTION|PREFACE|FOREWORD|ACKNOWLEDGEMENTS|ACKNOWLEDGMENTS|"
    r"ABBREVIATIONS|NOTES|BIBLIOGRAPHY|INDEX|APPENDIX(?:\s+[A-Z0-9]+)?)$",
    re.IGNORECASE,
)

# Per-worker cached state
_WORKER_DOC: fitz.Document | None = None
_WORKER_TESSERACT: str | None = None
_WORKER_MODE: str = DEFAULT_MODE
_WORKER_DPI: int = DEFAULT_OCR_DPI
_WORKER_KEEP_FOOTNOTES: bool = False


# =============================================================================
# WINDOWS & METADATA HELPERS
# =============================================================================

def configure_tesseract() -> str | None:
    exe = shutil.which("tesseract")
    if exe:
        return exe
    for candidate in WINDOWS_TESSERACT_PATHS:
        if os.path.isfile(candidate):
            return candidate
    return None


def resolve_input_pdf(cli_path: str | None) -> Path:
    if cli_path:
        p = Path(cli_path).expanduser().resolve()
        if p.is_file():
            return p
        raise FileNotFoundError(f"PDF not found at: {p}")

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
        'Pass a PDF path as an argument, e.g.:\n'
        '  python pdf_to_book_win-v2.py "C:\\Users\\You\\Desktop\\books\\MyBook.pdf"'
    )


def infer_book_metadata(pdf_path: Path, cli_title: str | None, cli_author: str | None) -> tuple[str, str]:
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

    stem = pdf_path.stem
    stem = re.sub(r"\(\s*PDFDrive\s*\)", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"_text$", "", stem, flags=re.IGNORECASE)
    stem = stem.replace("_", " ").strip(" -")
    stem = re.sub(r"\s+", " ", stem)

    fn_title, fn_author = stem, ""
    if " - " in stem:
        parts = stem.rsplit(" - ", 1)
        fn_title, fn_author = parts[0].strip(), parts[1].strip()

    title = cli_title or (meta_title if len(meta_title) > 3 and not meta_title.lower().endswith(".pdf") else fn_title)
    author = cli_author or meta_author or fn_author or "Unknown Author"
    return title, author


# =============================================================================
# OCR & QUALITY / GIBBERISH DETECTION
# =============================================================================

def embedded_text_is_degraded(raw_text: str) -> bool:
    """
    Detect pages where the embedded PDF OCR layer is missing, degraded, or was
    OCRed with the wrong language (e.g., Devanagari/digit-salad on English text).
    """
    stripped = raw_text.strip()
    if len(stripped) < 40:
        return True

    n_chars = len(stripped)

    # 1. Wrong-language Devanagari / garbage-symbol check
    devanagari_count = len(RE_DEVANAGARI.findall(stripped))
    if devanagari_count / n_chars > 0.015:
        return True

    garbage_count = len(RE_GARBAGE_CHARS.findall(stripped)) + stripped.count("\ufffd") * 2
    if garbage_count / n_chars > 0.015:
        return True

    # 2. Word-readability check: normal English prose has >60% clean alphabetic tokens
    tokens = stripped.split()
    if len(tokens) >= 15:
        alpha_tokens = sum(1 for t in tokens if RE_ALPHA_WORD.match(t.strip(".,;:?!\"'()[]—–-")))
        digit_heavy_tokens = sum(1 for t in tokens if sum(c.isdigit() for c in t) >= 2 and not re.fullmatch(r"\(?\d{1,4}[.,;:\)]?", t))
        if (alpha_tokens / len(tokens)) < 0.45:
            return True
        if (digit_heavy_tokens / len(tokens)) > 0.06:
            return True

    # 3. Classic PDFDrive OCR degradation markers
    bad_hits = (
        stripped.count("\ufffd") * 3
        + stripped.count("§") * 3
        + stripped.count("$") * 2
        + len(RE_BRACE_TOKEN.findall(stripped)) * 2
    )
    return (bad_hits / n_chars) > 0.008


def is_gibberish_block(text: str) -> bool:
    """Filter out cover-art, map-label, and diagram OCR garbage blocks."""
    stripped = text.strip()
    if not stripped:
        return True
    if len(stripped) <= 2 and not RE_CHAPTER_ROMAN_ONLY.match(stripped):
        return True

    # Allow valid short chapter/section titles
    if RE_CHAPTER_ROMAN_ONLY.match(stripped) or RE_CHAPTER_DECORATED_NUM.match(stripped):
        return False

    tokens = stripped.split()
    if len(tokens) >= 4:
        alpha_words = sum(1 for t in tokens if RE_ALPHA_WORD.match(t.strip(".,;:?!\"'()[]—–-")))
        short_tokens = sum(1 for t in tokens if len(t.strip(".,;:?!\"'()[]—–-")) <= 2)
        garbage_chars = len(RE_GARBAGE_CHARS.findall(stripped))
        if (alpha_words / len(tokens)) < 0.40:
            return True
        if len(tokens) >= 6 and (short_tokens / len(tokens)) > 0.50:
            return True
        if (garbage_chars / max(len(stripped), 1)) > 0.08:
            return True

    return False


def ocr_page_image(page: fitz.Page, tesseract_exe: str, dpi: int) -> str:
    import numpy as np
    import pytesseract
    from PIL import Image

    pytesseract.pytesseract.tesseract_cmd = tesseract_exe

    rect = page.rect
    clip = fitz.Rect(
        rect.x0 + rect.width * LEFT_CUTOFF_RATIO,
        rect.y0 + rect.height * HEADER_CUTOFF_RATIO,
        rect.x0 + rect.width * RIGHT_CUTOFF_RATIO,
        rect.y0 + rect.height * FOOTER_CUTOFF_RATIO,
    )
    pix = page.get_pixmap(dpi=dpi, clip=clip, colorspace=fitz.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)

    if float(np.mean(img)) > 252.5:
        return ""

    try:
        import cv2

        _, img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    except ImportError:
        pass

    pil_img = Image.fromarray(img)
    return pytesseract.image_to_string(pil_img, lang="eng", config="--oem 1 --psm 3")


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


def is_section_heading(text: str, is_quote: bool) -> bool:
    return (
        not is_quote
        and 3 <= len(text) < 78
        and not text.endswith((".", ",", ";", "?", "!"))
        and not RE_NUMBERED_ITEM.match(text)
    )


def clean_text_artifacts(text: str) -> str:
    text = fix_spaced_heading(text)

    # Strip scan-border / binding-shadow artifacts
    text = RE_LEADING_MARGIN_NOISE.sub("", text)
    text = RE_TRAILING_MARGIN_NOISE.sub("", text)
    text = RE_MIDLINE_BORDER_NOISE.sub(" ", text)

    for pattern, repl in RE_OCR_FIXES:
        text = pattern.sub(repl, text)

    # De-glue prepositions/articles fused to Capitalized words
    text = RE_GLUED_PREP.sub(r"\1 \2", text)

    # Safe footnote-number stripping (preserves 20,000 and 3.14)
    text = RE_FOOTNOTE_AFTER_PUNCT.sub(r"\1", text)
    text = RE_FOOTNOTE_AFTER_WORD.sub(r"\1", text)

    text = RE_SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = RE_MULTI_SPACE.sub(" ", text).strip()
    return text


def extract_from_pdf_layer(page: fitz.Page, keep_footnotes: bool = False) -> list[tuple[str, bool]]:
    height = page.rect.height
    width = page.rect.width
    top_limit = height * HEADER_CUTOFF_RATIO
    bottom_limit = height * FOOTER_CUTOFF_RATIO
    left_limit = width * LEFT_CUTOFF_RATIO
    right_limit = width * RIGHT_CUTOFF_RATIO
    quote_indent_threshold = width * 0.19

    blocks = page.get_text("dict")["blocks"]

    # Estimate body font size on this page for footnote detection
    all_sizes: list[float] = []
    for block in blocks:
        if block.get("type") != 0:
            continue
        _, y0, _, y1 = block["bbox"]
        if y1 < top_limit or y0 > bottom_limit:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span["text"].strip():
                    all_sizes.append(span["size"])

    body_font_size = statistics.median(all_sizes) if all_sizes else 10.5
    footnote_size_threshold = body_font_size * 0.87

    results: list[tuple[str, bool]] = []

    for block in blocks:
        if block.get("type") != 0:
            continue

        x0, y0, x1, y1 = block["bbox"]
        if y1 < top_limit or y0 > bottom_limit or x1 < left_limit or x0 > right_limit:
            continue

        block_sizes: list[float] = []
        lines: list[str] = []
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            lt = "".join(span["text"] for span in spans).strip()
            if lt and not is_page_number_only(lt):
                lines.append(lt)
                for sp in spans:
                    if sp["text"].strip():
                        block_sizes.append(sp["size"])

        if not lines:
            continue

        # Drop smaller-font footnote blocks in the lower half of the page
        if not keep_footnotes and block_sizes and y0 > (height * 0.55):
            if statistics.median(block_sizes) < footnote_size_threshold:
                continue

        merged = ""
        for lt in lines:
            lt = lt.replace("\ufffd", "-")
            if not merged:
                merged = lt
            elif merged.endswith("-") and not merged.endswith(" -"):
                merged = merged[:-1] + lt
            else:
                merged += " " + lt

        merged = clean_text_artifacts(merged)
        if not merged or is_page_number_only(merged) or is_gibberish_block(merged):
            continue

        is_quote = x0 > quote_indent_threshold and len(merged) > 40
        results.append((merged, is_quote))

    return results


# =============================================================================
# PARALLEL WORKER LIFECYCLE
# =============================================================================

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
    keep_footnotes: bool,
) -> None:
    global _WORKER_DOC, _WORKER_MODE, _WORKER_TESSERACT, _WORKER_DPI, _WORKER_KEEP_FOOTNOTES
    _WORKER_DOC = fitz.open(pdf_path_str)
    _WORKER_MODE = mode
    _WORKER_TESSERACT = tesseract_exe
    _WORKER_DPI = dpi
    _WORKER_KEEP_FOOTNOTES = keep_footnotes
    atexit.register(_close_worker_doc)


def _process_page_worker(page_idx: int) -> tuple[int, list[tuple[str, bool]], bool]:
    assert _WORKER_DOC is not None
    page = _WORKER_DOC[page_idx]
    raw_embedded = page.get_text("text")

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
        raw = ocr_page_image(page, _WORKER_TESSERACT, _WORKER_DPI)
        if len(raw.strip()) < 15:
            return page_idx, [], True

        raw_paras = [x.strip() for x in RE_PARA_SPLIT.split(raw) if x.strip()]
        page_items: list[tuple[str, bool]] = []
        for idx_p, p in enumerate(raw_paras):
            p = RE_HYPHEN_NEWLINE.sub("", p)
            p = RE_SINGLE_NEWLINE.sub(" ", p)
            p = clean_text_artifacts(p)
            if not p or is_page_number_only(p) or is_gibberish_block(p):
                continue
            # Drop obvious bottom-of-page footnotes in OCR mode
            if not _WORKER_KEEP_FOOTNOTES and idx_p >= len(raw_paras) - 2 and RE_FOOTNOTE_START.match(p) and len(p) < 260:
                continue
            page_items.append((p, False))
        return page_idx, page_items, True

    return page_idx, extract_from_pdf_layer(page, _WORKER_KEEP_FOOTNOTES), False


def extract_book_blocks(
    pdf_path: Path,
    start_page: int,
    end_page: int | None,
    mode: str,
    tesseract_exe: str | None,
    dpi: int,
    workers: int,
    keep_footnotes: bool,
) -> list[tuple[str, bool]]:
    if mode == "ocr" and not tesseract_exe:
        raise RuntimeError(
            "Tesseract OCR is required for 'ocr' mode but was not found.\n"
            "Download the Windows 64-bit installer from:\n"
            "  https://github.com/UB-Mannheim/tesseract/wiki"
        )

    doc = fitz.open(pdf_path)
    last_idx = len(doc) if end_page is None else min(end_page, len(doc))
    doc.close()

    page_indices = list(range(start_page - 1, last_idx))
    total_pages = len(page_indices)
    if total_pages == 0:
        return []

    results_by_page: dict[int, list[tuple[str, bool]]] = {}
    ocr_count = 0

    if mode == "fast" or workers <= 1:
        _init_worker(str(pdf_path), mode, tesseract_exe, dpi, keep_footnotes)
        try:
            for done_count, idx in enumerate(page_indices, start=1):
                p_idx, items, used_ocr = _process_page_worker(idx)
                results_by_page[p_idx] = items
                if used_ocr:
                    ocr_count += 1
                if done_count % 25 == 0 or done_count == total_pages:
                    print(f"Processed {done_count}/{total_pages} pages (OCR: {ocr_count})...")
        finally:
            _close_worker_doc()
    else:
        print(f"Parallelizing across {workers} CPU workers (full {dpi} DPI)...")
        with ProcessPoolExecutor(
            max_workers=workers,
            initializer=_init_worker,
            initargs=(str(pdf_path), mode, tesseract_exe, dpi, keep_footnotes),
        ) as executor:
            for done_count, (p_idx, items, used_ocr) in enumerate(
                executor.map(_process_page_worker, page_indices, chunksize=2),
                start=1,
            ):
                results_by_page[p_idx] = items
                if used_ocr:
                    ocr_count += 1
                if done_count % 20 == 0 or done_count == total_pages:
                    print(f"Processed {done_count}/{total_pages} pages (OCR: {ocr_count})...")

    book_blocks: list[tuple[str, bool]] = []
    for idx in page_indices:
        for text, is_quote in results_by_page.get(idx, []):
            if (
                book_blocks
                and not is_quote
                and not book_blocks[-1][1]
                and not book_blocks[-1][0].endswith((".", "!", "?", '"', "”", "'", ":"))
                and text[0].islower()
            ):
                prev_text, prev_q = book_blocks[-1]
                if prev_text.endswith("-"):
                    book_blocks[-1] = (prev_text[:-1] + text, prev_q)
                else:
                    book_blocks[-1] = (prev_text + " " + text, prev_q)
            else:
                book_blocks.append((text, is_quote))

    return book_blocks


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
        return f"{self.label}: {self.title}" if self.label and self.title else (self.title or self.label)


def build_chapters(book_blocks: list[tuple[str, bool]], book_title: str) -> list[BookChapter]:
    chapters: list[BookChapter] = []
    current: BookChapter | None = None
    i = 0
    n = len(book_blocks)

    while i < n:
        text, is_quote = book_blocks[i]

        # 1. Standalone Roman numeral or decorated chapter number (I, II, - 1 -, ~ 3 ~)
        dec_match = RE_CHAPTER_DECORATED_NUM.match(text) if not is_quote and len(text) <= 12 else None
        if not is_quote and (RE_CHAPTER_ROMAN_ONLY.match(text) or (dec_match and any(c in text for c in "-~—–"))):
            num_token = dec_match.group(1) if dec_match else text
            chap_title = ""
            if i + 1 < n and is_section_heading(book_blocks[i + 1][0], book_blocks[i + 1][1]):
                chap_title = book_blocks[i + 1][0]
                i += 1
            current = BookChapter(
                label=f"Chapter {num_token}",
                title=chap_title or f"Chapter {num_token}",
                filename=f"ch{len(chapters):02d}.xhtml",
            )
            chapters.append(current)
            i += 1
            continue

        # 2. Explicit "CHAPTER I: ...", "Section II", "Part 1", etc.
        if not is_quote and len(text) < 85 and RE_CHAPTER_NAMED.match(text):
            chap_label = text
            chap_title = ""
            if ":" not in text and i + 1 < n and is_section_heading(book_blocks[i + 1][0], book_blocks[i + 1][1]):
                chap_title = book_blocks[i + 1][0]
                i += 1
            current = BookChapter(
                label=chap_label if chap_title else "",
                title=chap_title or chap_label,
                filename=f"ch{len(chapters):02d}.xhtml",
            )
            chapters.append(current)
            i += 1
            continue

        # 3. Standard front/back matter chapters (Introduction, Preface, Notes, etc.)
        if not is_quote and RE_FRONT_BACK_CHAPTER.match(text):
            current = BookChapter(
                label="",
                title=text.title() if text.isupper() else text,
                filename=f"ch{len(chapters):02d}.xhtml",
            )
            chapters.append(current)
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


# =============================================================================
# DOCX EXPORT
# =============================================================================

def write_docx(chapters: list[BookChapter], output_path: Path, book_title: str, book_author: str) -> None:
    word_doc = Document()

    normal_style = word_doc.styles["Normal"]
    normal_style.font.name = "Georgia"
    normal_style.font.size = Pt(11)
    normal_style.paragraph_format.space_after = Pt(6)
    normal_style.paragraph_format.line_spacing = 1.2

    word_doc.add_heading(book_title, level=0)
    subtitle = word_doc.add_paragraph(book_author)
    subtitle.runs[0].italic = True

    for idx, ch in enumerate(chapters):
        if idx > 0:
            word_doc.add_page_break()
        if ch.toc_title != "Front Matter":
            word_doc.add_heading(ch.toc_title, level=1)

        for kind, payload in ch.elements:
            if kind == "h2":
                _, sec_title = payload.split("||", 1)
                word_doc.add_heading(sec_title, level=2)
            elif kind == "quote":
                p = word_doc.add_paragraph(payload)
                p.paragraph_format.left_indent = Inches(0.45)
                p.paragraph_format.right_indent = Inches(0.45)
            else:
                word_doc.add_paragraph(payload)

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


def _xhtml_wrap(title: str, body_html: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">\n'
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


def _render_chapter_xhtml(ch: BookChapter) -> str:
    parts: list[str] = ['<section epub:type="chapter">', '  <div class="chapter-header">']
    if ch.label:
        parts.append(f'    <p class="chapter-label">{html.escape(ch.label)}</p>')
    parts.append(f'    <h1 class="chapter-title">{html.escape(ch.title)}</h1>')
    parts.append('    <hr class="chapter-ornament"/>')
    parts.append("  </div>")

    next_is_first = True
    for kind, payload in ch.elements:
        if kind == "h2":
            sec_id, sec_title = payload.split("||", 1)
            parts.append(f'  <h2 class="section-title" id="{sec_id}">{html.escape(sec_title)}</h2>')
            next_is_first = True
        elif kind == "quote":
            parts.append(f"  <blockquote><p>{html.escape(payload)}</p></blockquote>")
            next_is_first = True
        else:
            cls = ' class="first-para"' if next_is_first else ""
            parts.append(f"  <p{cls}>{html.escape(payload)}</p>")
            next_is_first = False

    parts.append("</section>")
    return _xhtml_wrap(ch.toc_title, "\n".join(parts))


def _render_nav_xhtml(chapters: list[BookChapter]) -> str:
    li_lines: list[str] = []
    for ch in chapters:
        ch_link = f'<a href="{ch.filename}">{html.escape(ch.toc_title)}</a>'
        if ch.sections:
            sub_items = "\n".join(
                f'        <li><a href="{ch.filename}#{sid}">{html.escape(stitle)}</a></li>'
                for sid, stitle in ch.sections
            )
            li_lines.append(f"      <li>{ch_link}\n      <ol>\n{sub_items}\n      </ol>\n      </li>")
        else:
            li_lines.append(f"      <li>{ch_link}</li>")

    body = '<nav epub:type="toc" id="toc">\n  <h1>Contents</h1>\n  <ol>\n' + "\n".join(li_lines) + "\n  </ol>\n</nav>"
    return _xhtml_wrap("Table of Contents", body)


def _render_toc_ncx(book_uid: str, book_title: str, chapters: list[BookChapter]) -> str:
    nav_points = [
        f'    <navPoint id="navPoint-{idx}" playOrder="{idx}">\n'
        f"      <navLabel><text>{html.escape(ch.toc_title)}</text></navLabel>\n"
        f'      <content src="{ch.filename}"/>\n'
        "    </navPoint>"
        for idx, ch in enumerate(chapters, start=1)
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
        "  <navMap>\n"
        + "\n".join(nav_points)
        + "\n  </navMap>\n"
        "</ncx>\n"
    )


def write_epub(
    chapters: list[BookChapter],
    output_path: Path,
    book_title: str,
    book_author: str,
    cover_jpeg: bytes | None = None,
) -> None:
    book_uid = f"urn:uuid:{uuid.uuid4()}"
    modified_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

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
        f"  <h1>{html.escape(book_title)}</h1>\n"
        '  <hr class="rule"/>\n'
        f'  <p class="author">{html.escape(book_author)}</p>\n'
        "</section>",
    )

    cover_xhtml = _xhtml_wrap("Cover", '<div class="cover-page"><img src="cover.jpg" alt="Book Cover"/></div>')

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
        manifest_items.append('    <item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>')
        spine_items.append('    <itemref idref="cover" linear="no"/>')

    spine_items.extend(['    <itemref idref="titlepage"/>', '    <itemref idref="nav"/>'])

    for idx, ch in enumerate(chapters):
        cid = f"ch{idx:02d}"
        manifest_items.append(f'    <item id="{cid}" href="{ch.filename}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'    <itemref idref="{cid}"/>')

    cover_meta = '    <meta name="cover" content="cover-image"/>\n' if cover_jpeg else ""

    content_opf = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="BookId">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="BookId">{book_uid}</dc:identifier>\n'
        f"    <dc:title>{html.escape(book_title)}</dc:title>\n"
        f"    <dc:creator>{html.escape(book_author)}</dc:creator>\n"
        "    <dc:language>en</dc:language>\n"
        f'    <meta property="dcterms:modified">{modified_utc}</meta>\n'
        f"{cover_meta}"
        "  </metadata>\n"
        "  <manifest>\n"
        + "\n".join(manifest_items)
        + "\n  </manifest>\n"
        '  <spine toc="ncx">\n'
        + "\n".join(spine_items)
        + "\n  </spine>\n"
        "</package>\n"
    )

    with zipfile.ZipFile(output_path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        comp = zipfile.ZIP_DEFLATED
        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=comp)
        zf.writestr("OEBPS/content.opf", content_opf.encode("utf-8"), compress_type=comp)
        zf.writestr("OEBPS/styles.css", EPUB_CSS.encode("utf-8"), compress_type=comp)
        zf.writestr("OEBPS/titlepage.xhtml", titlepage_xhtml.encode("utf-8"), compress_type=comp)
        zf.writestr("OEBPS/nav.xhtml", _render_nav_xhtml(chapters).encode("utf-8"), compress_type=comp)
        zf.writestr("OEBPS/toc.ncx", _render_toc_ncx(book_uid, book_title, chapters).encode("utf-8"), compress_type=comp)

        if cover_jpeg:
            zf.writestr("OEBPS/cover.jpg", cover_jpeg, compress_type=comp)
            zf.writestr("OEBPS/cover.xhtml", cover_xhtml.encode("utf-8"), compress_type=comp)

        for ch in chapters:
            zf.writestr(f"OEBPS/{ch.filename}", _render_chapter_xhtml(ch).encode("utf-8"), compress_type=comp)


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

def main() -> None:
    t0 = time.perf_counter()
    default_workers = max(1, (os.cpu_count() or 4) - 1)

    parser = argparse.ArgumentParser(
        description="Universal high-speed PDF cleaner & OCR -> DOCX + EPUB 3 (Windows v2)"
    )
    parser.add_argument("pdf", nargs="?", default=None, help="Path to any input PDF book")
    parser.add_argument("-o", "--output", default=None, help="Custom output .docx path")
    parser.add_argument("--epub", default=None, help="Custom output .epub path")
    parser.add_argument("--title", default=None, help="Override book title")
    parser.add_argument("--author", default=None, help="Override book author")
    parser.add_argument("--no-docx", action="store_true", help="Skip generating the .docx file")
    parser.add_argument("--no-epub", action="store_true", help="Skip generating the .epub file")
    parser.add_argument("--keep-footnotes", action="store_true", help="Keep bottom-of-page footnotes")
    parser.add_argument("--start", type=int, default=1, help="Start PDF page (1-indexed, default: 1)")
    parser.add_argument("--end", type=int, default=0, help="End PDF page (1-indexed, 0 = all pages)")
    parser.add_argument(
        "--mode",
        choices=["hybrid", "fast", "ocr"],
        default=DEFAULT_MODE,
        help="hybrid (default: OCR degraded/garbled pages only), fast (embedded text only), ocr (all pages)",
    )
    parser.add_argument("--dpi", type=int, default=DEFAULT_OCR_DPI, help="OCR render DPI (default: 300)")
    parser.add_argument("--workers", type=int, default=default_workers, help=f"Parallel CPU workers (default: {default_workers})")
    args = parser.parse_args()

    pdf_path = resolve_input_pdf(args.pdf)
    end_page = None if args.end == 0 else args.end
    book_title, book_author = infer_book_metadata(pdf_path, args.title, args.author)

    clean_stem = re.sub(r"[^\w\-\s]+", "", pdf_path.stem).strip()
    clean_stem = re.sub(r"\s+", "_", clean_stem)
    docx_path = Path(args.output).resolve() if args.output else pdf_path.with_name(f"{clean_stem}_Clean.docx")
    epub_path = Path(args.epub).resolve() if args.epub else pdf_path.with_name(f"{clean_stem}_Clean.epub")

    tesseract_exe = configure_tesseract()
    if args.mode in ("hybrid", "ocr") and not tesseract_exe:
        print(
            "[Note] Tesseract OCR was not found on this Windows machine.\n"
            "       Download the 64-bit installer from: https://github.com/UB-Mannheim/tesseract/wiki"
        )
        if args.mode == "hybrid":
            print("       Falling back to 'fast' mode (cleaning embedded PDF text layer).")
            args.mode = "fast"

    print(f"Input PDF : {pdf_path}")
    print(f"Book Meta : {book_title} — {book_author}")
    if not args.no_docx:
        print(f"DOCX Out  : {docx_path}")
    if not args.no_epub:
        print(f"EPUB Out  : {epub_path}")
    print(
        f"Mode      : {args.mode} | Pages: {args.start} to {end_page or 'end'} "
        f"| DPI: {args.dpi} | Footnotes: {'keep' if args.keep_footnotes else 'strip'}"
    )
    if tesseract_exe:
        print(f"Tesseract : {tesseract_exe}")

    blocks = extract_book_blocks(
        pdf_path,
        args.start,
        end_page,
        args.mode,
        tesseract_exe,
        args.dpi,
        args.workers,
        args.keep_footnotes,
    )
    chapters = build_chapters(blocks, book_title)

    if not args.no_docx:
        write_docx(chapters, docx_path, book_title, book_author)
    if not args.no_epub:
        cover_jpeg = extract_cover_jpeg(pdf_path)
        write_epub(chapters, epub_path, book_title, book_author, cover_jpeg=cover_jpeg)

    elapsed = time.perf_counter() - t0
    print(f"\nDone in {elapsed:.1f}s! Structured {len(blocks)} blocks into {len(chapters)} chapters.")
    if not args.no_docx:
        print(f"  DOCX : {docx_path}")
    if not args.no_epub:
        print(f"  EPUB : {epub_path}")


if __name__ == "__main__":
    main()