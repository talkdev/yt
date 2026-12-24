"""Tests for the PDF -> DOCX/EPUB cleaner (pdf_to_docx_to_epub.py).

Run with:
    python -m unittest discover -s tests -v

Only PyMuPDF and python-docx are needed; OCR is not exercised here.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF releases only expose ``fitz``
    import fitz
from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pdf_to_docx_to_epub as book  # noqa: E402


class LanguageTests(unittest.TestCase):
    def test_hindi_is_recognised(self):
        samples = [
            "योग पब्लिकेशन्स ट्रस्ट, मुंगेर, बिहार, भारत",
            "मिलंकर यह व्यक्ति को अहंवादी प्रकृति का बना देता है और तब",
            "आप दृश्य-दर्शन की भी चेष्टा कर रहे हैं ।",
            "विज्ञान, आत्मा और ध्यान १९",
        ]
        for sample in samples:
            self.assertEqual(book.devanagari_language(sample), "hi", sample)

    def test_sanskrit_is_recognised(self):
        samples = [
            "तस्मान्मन्तमिदं देवि पराप्रासादसंज्ञकम् ।",
            "राजते जंपमाला (१) स्यात् पूर्वं पृवं फलेट्गुरः ।",
            "शिवशक्तिमयत्वाच्च मुक्तिमुक्तिप्रदानतः।",
            "अनुलोमविलोमाभ्यां माढकान्तरितां जपेत् ।",
        ]
        for sample in samples:
            self.assertEqual(book.devanagari_language(sample), "sa", sample)

    def test_iast_detection_keeps_english(self):
        self.assertTrue(book.is_iast_transliteration(
            "Iyam khalu mahāmudrā mahāsiddhaih pradarśitā"))
        self.assertTrue(book.is_iast_transliteration(
            "Mahākleśādayo doshāh kshīyante maranādayah"))
        self.assertFalse(book.is_iast_transliteration(
            "The Śaiva traditions of Kashmir describe Śiva's five powers."))
        self.assertFalse(book.is_iast_transliteration(
            "Kṣemarāja was a great philosopher of recognition."))

    def test_romanized_prefix_removed_but_english_kept(self):
        line = "proktam yogamathasya lakshanamidam The room should have a small door."
        self.assertEqual(book.strip_romanized_prefix(line),
                         "The room should have a small door.")
        english = "The practice of yoga should be done in a small room."
        self.assertEqual(book.strip_romanized_prefix(english), english)

    def test_filter_hindi_book(self):
        filt = book.LanguageFilter(book.LanguageOptions(), "hi")
        self.assertIsNotNone(filt.filter_block("यह एक सामान्य हिन्दी वाक्य है और ठीक है।"))
        self.assertIsNone(filt.filter_block("तस्मान्मन्तमिदं देवि पराप्रासादसंज्ञकम् ।"))
        self.assertIsNone(filt.filter_block("Iyam khalu mahāmudrā mahāsiddhaih pradarśitā"))

    def test_filter_english_book_removes_mantra(self):
        filt = book.LanguageFilter(book.LanguageOptions(), "en")
        self.assertEqual(
            filt.filter_block("The mantra ॐ नमः शिवाय is chanted."),
            "The mantra is chanted.",
        )
        self.assertIsNone(filt.filter_block("ॐ नमः शिवाय"))

    def test_sanskrit_book_drops_all_devanagari(self):
        filt = book.LanguageFilter(book.LanguageOptions(), "sa")
        # The classifier can mistake noisy OCR Sanskrit for Hindi; a Sanskrit book
        # must not leak Devanagari either way.
        self.assertIsNone(filt.filter_block("परीक्ष को नु जानीते कस्य किं वा भविष्यति।"))

    def test_hindi_book_drops_tiny_ocr_fragments(self):
        filt = book.LanguageFilter(book.LanguageOptions(), "hi")
        self.assertIsNone(filt.filter_block("कच्च"))
        self.assertIsNotNone(filt.filter_block("योग पब्लिकेशन्स ट्रस्ट, मुंगेर"))

    def test_language_allowlist(self):
        english_only = book.LanguageOptions(languages=("en",))
        filt = book.LanguageFilter(english_only, "hi")
        self.assertIsNone(filt.filter_block("यह एक सामान्य हिन्दी वाक्य है।"))

        hindi_only = book.LanguageOptions(languages=("hi",))
        filt = book.LanguageFilter(hindi_only, "en")
        self.assertIsNone(filt.filter_block("This is an English sentence."))


class DetectionTests(unittest.TestCase):
    def test_numbers_are_preserved(self):
        text = "In 1980, 20,000 students and 18,000 teachers joined; pi is 3.14."
        cleaned = book.clean_text_artifacts(text)
        for value in ("1980", "20,000", "18,000", "3.14"):
            self.assertIn(value, cleaned)

    def test_footnote_reference_span(self):
        body_size = 11.0
        superscript = {"text": "12", "size": 7.0, "flags": 1}
        normal = {"text": "12", "size": 11.0, "flags": 0}
        self.assertTrue(book._span_is_footnote_ref(superscript, body_size))
        self.assertFalse(book._span_is_footnote_ref(normal, body_size))

    def test_toc_helpers(self):
        entry = "Publisher's Note ................................ iii"
        self.assertTrue(book.is_toc_entry(entry))
        self.assertTrue(book.is_toc_entry(
            "APPENDIX I: Chapter IV: A Long Title......................... 244"))
        self.assertFalse(book.is_toc_entry(
            "This is ordinary prose, with a normal sentence and no leaders."))
        items = [("CHAPTER I", False), ("CHAPTER II", False), ("CHAPTER III", False)]
        self.assertTrue(book.page_is_table_of_contents(items))
        prose = [("CHAPTER I", False), ("Then the story begins with a long paragraph.", False),
                 ("It continues on the page in the usual way.", False)]
        self.assertFalse(book.page_is_table_of_contents(prose))

    def test_xml_control_characters_are_removed(self):
        dirty = "Bad\x00text\x01 here\x1f."
        cleaned = book.xml_safe_text(dirty)
        self.assertFalse(any(ord(ch) < 32 and ch not in "\t\n\r" for ch in cleaned))
        self.assertIn("Bad text here", cleaned)

    def test_metadata_cleaning(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "My Great Book - Jane Doe.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.set_metadata({"title": "Full page fax print", "author": "bcd"})
            doc.save(path)
            doc.close()
            title, author = book.infer_book_metadata(path, None, None)
            self.assertEqual(title, "My Great Book")
            self.assertEqual(author, "Jane Doe")


class OutputNamingTests(unittest.TestCase):
    def test_output_name_uses_book_title(self):
        self.assertEqual(
            book.output_book_filename(
                "The Great Book : A Story ...", Path("ugly_scan_001.pdf")
            ),
            "The Great Book - A Story",
        )
        self.assertEqual(
            book.output_book_filename(
                "Dhyan Tantra Ke Alok Mein", Path("Dhyan_text.pdf")
            ),
            "Dhyan Tantra Ke Alok Mein",
        )
        self.assertEqual(
            book.output_book_filename(
                "Swami Lakshman Joo Vijnana Bhairava Awarenesspdf",
                Path("x.pdf"),
            ),
            "Swami Lakshman Joo Vijnana Bhairava Awareness",
        )

    def test_default_folders_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "ugly_scan_001.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.set_metadata(
                {"title": "The Great Book: A Story...", "author": "Jane Doe"}
            )
            doc.save(pdf)
            doc.close()

            job = book.make_job(pdf, {}, {}, None, False, False)

            self.assertEqual(job.title, "The Great Book: A Story...")
            self.assertEqual(job.docx_path, Path(tmp) / "doc" / "The Great Book - A Story.docx")
            self.assertEqual(job.epub_path, Path(tmp) / "epub" / "The Great Book - A Story.epub")

    def test_cli_title_renames_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "scan.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.save(pdf)
            doc.close()

            job = book.make_job(pdf, {}, {}, None, False, False)
            job.title = "Corrected: Book Title"
            book.assign_output_paths(job, None, False, False)
            self.assertEqual(job.docx_path.name, "Corrected - Book Title.docx")
            self.assertEqual(job.epub_path.name, "Corrected - Book Title.epub")

    def test_outdir_override_keeps_both_formats_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "scan.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.save(pdf)
            doc.close()

            job = book.make_job(pdf, {}, {}, Path(tmp) / "chosen", False, False)
            self.assertEqual(job.docx_path, Path(tmp) / "chosen" / "Scan.docx")
            self.assertEqual(job.epub_path, Path(tmp) / "chosen" / "Scan.epub")


class ScannedBookTests(unittest.TestCase):
    """Image-only PDFs must be OCRed automatically, not reported as empty."""

    OCR_TEXT = (
        "CHAPTER 1\n"
        "The Story of the Scan\n"
        "\n"
        "This is OCR text from the first page of a scanned book. It has enough\n"
        "ordinary English words to be kept by the language cleaner.\n"
    )

    def _scanned_pdf(self, path: Path) -> None:
        doc = fitz.open()
        for _ in range(2):
            page = doc.new_page(width=595, height=842)
            page.draw_rect(fitz.Rect(25, 25, 570, 815), color=(0, 0, 0), width=2)
            page.draw_line(fitz.Point(60, 120), fitz.Point(520, 120), width=1)
        doc.set_metadata({"title": "Scanned Test Book", "author": "Test Author"})
        doc.save(path)
        doc.close()

    def _run(self, pdf: Path, tmp: Path, tesseract_exe, ocr_text):
        job = book.BookJob(path=pdf)
        job.docx_path = tmp / "scanned.docx"
        job.epub_path = tmp / "scanned.epub"
        with mock.patch.object(book, "ocr_page_image", return_value=ocr_text):
            return job, book.process_book(
                job,
                force=True,
                analyze_only=False,
                cache_dir=None,
                sample_pages=4,
                workers=1,
                tesseract_exe=tesseract_exe,
                requested_ocr_lang=None,
                strip_inline_numbers=False,
                quiet=True,
            )

    def test_image_only_pdf_is_ocred_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "scan.pdf"
            self._scanned_pdf(pdf)

            job, result = self._run(
                pdf, tmp_path, "/fake/tesseract", self.OCR_TEXT
            )

            self.assertEqual(result.status, "converted", result.error)
            self.assertTrue(job.docx_path.is_file())
            self.assertTrue(job.epub_path.is_file())
            text = "\n".join(p.text for p in Document(str(job.docx_path)).paragraphs)
            self.assertIn("The Story of the Scan", text)
            self.assertIn("ordinary English words", text)

    def test_analysis_flags_image_only_pdf_as_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "scan.pdf"
            self._scanned_pdf(pdf)
            analysis = book.analyze_pdf(pdf, sample_pages=2)
            self.assertTrue(analysis.is_scanned)
            self.assertTrue(analysis.needs_ocr)
            self.assertEqual(analysis.text_coverage, 0.0)

    def test_ocr_blank_page_is_skipped_without_tesseract(self):
        doc = fitz.open()
        page = doc.new_page(width=300, height=400)
        self.assertEqual(book.ocr_page_image(page, "/fake/tesseract", 150, "eng"), "")
        doc.close()

    def test_ocr_renders_inked_page(self):
        try:
            import pytesseract
        except ImportError:
            self.skipTest("pytesseract not installed")
        doc = fitz.open()
        page = doc.new_page(width=300, height=400)
        page.draw_rect(fitz.Rect(30, 30, 270, 370), color=(0, 0, 0), width=3)
        page.draw_line(fitz.Point(50, 100), fitz.Point(250, 100), width=2)
        with mock.patch.object(
            pytesseract, "image_to_string", return_value="Rendered OCR text"
        ):
            self.assertEqual(
                book.ocr_page_image(page, "/fake/tesseract", 150, "eng"),
                "Rendered OCR text",
            )
        doc.close()

    def test_image_only_without_tesseract_reports_needs_ocr(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "scan.pdf"
            self._scanned_pdf(pdf)

            _job, result = self._run(pdf, tmp_path, None, "")

            self.assertEqual(result.status, "needs-ocr")
            self.assertIn("scanned image-only PDF", result.error)

    def test_image_only_with_empty_ocr_reports_needs_ocr(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "scan.pdf"
            self._scanned_pdf(pdf)

            _job, result = self._run(pdf, tmp_path, "/fake/tesseract", "")

            self.assertEqual(result.status, "needs-ocr")
            self.assertIn("OCR produced no usable", result.error)


class XmlSafetyTests(unittest.TestCase):
    def test_writers_strip_control_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            chapter = book.BookChapter(
                label="",
                title="Bad\x00Chapter",
                filename="ch00.xhtml",
                elements=[("p", "Text\x01with\x00control")],
            )
            docx_path = tmp_path / "book.docx"
            epub_path = tmp_path / "book.epub"

            book.write_docx(
                [chapter], docx_path, "A\x00Title", "An\x1fAuthor"
            )
            book.write_epub(
                [chapter], epub_path, "A\x00Title", "An\x1fAuthor"
            )
            book.validate_epub(epub_path)

            text = "\n".join(
                p.text for p in Document(str(docx_path)).paragraphs
            )
            self.assertNotIn("\x00", text)
            self.assertNotIn("\x01", text)
            self.assertIn("Bad Chapter", text)
            self.assertIn("Text with control", text)


class PipelineTests(unittest.TestCase):
    def _make_pdf(self, path: Path) -> None:
        doc = fitz.open()
        for chapter in (1, 2):
            page = doc.new_page(width=595, height=842)
            page.insert_text((72, 60), "RUNNING HEADER", fontsize=8, fontname="helv")
            page.insert_text((72, 110), f"CHAPTER {chapter}", fontsize=18, fontname="hebo")
            page.insert_text((72, 140), f"The Story of Part {chapter}", fontsize=14, fontname="helv")
            page.insert_text((72, 180), "This paragraph mentions a footnote reference mark.", fontsize=11)
            page.insert_text((430, 172), "1", fontsize=7)
            page.insert_text((72, 210), "It also mentions 20,000 students and 3.14 as pi.", fontsize=11)
            page.draw_line(fitz.Point(72, 720), fitz.Point(300, 720), width=0.6)
            page.insert_text((72, 738), "1  Footnote text that must not survive.", fontsize=8)
            page.insert_text((290, 810), str(chapter), fontsize=9)
        doc.set_metadata({"title": "Synthetic Cleaning Test", "author": "Test Author"})
        doc.save(path)
        doc.close()

    def test_end_to_end_docx_epub(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pdf = tmp_path / "synthetic.pdf"
            self._make_pdf(pdf)

            job = book.BookJob(path=pdf)
            job.docx_path = tmp_path / "out.docx"
            job.epub_path = tmp_path / "out.epub"
            job.mode = "fast"

            result = book.process_book(
                job,
                force=True,
                analyze_only=False,
                cache_dir=None,
                sample_pages=5,
                workers=1,
                tesseract_exe=None,
                requested_ocr_lang=None,
                strip_inline_numbers=False,
                quiet=True,
            )

            self.assertEqual(result.status, "converted", result.error)
            self.assertTrue(job.docx_path.is_file())
            self.assertTrue(job.epub_path.is_file())
            book.validate_epub(job.epub_path)

            doc = Document(str(job.docx_path))
            text = "\n".join(p.text for p in doc.paragraphs)
            self.assertIn("The Story of Part 1", text)
            self.assertIn("The Story of Part 2", text)
            self.assertIn("20,000", text)
            self.assertIn("3.14", text)
            self.assertNotIn("Footnote text that must not survive", text)
            self.assertNotIn("RUNNING HEADER", text)
            self.assertEqual(result.chapters, 2)


if __name__ == "__main__":
    unittest.main()
