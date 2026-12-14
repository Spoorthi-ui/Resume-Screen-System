"""
Resume text extraction from PDF and DOCX files.

Beginner explanation:
- PDF: We use PyMuPDF (fitz). It opens the PDF and extracts text page by page.
  If a PDF is scanned (image-only), text extraction returns almost nothing —
  we detect that as a parsing risk.
- DOCX: We use python-docx which reads the Word document structure and
  pulls paragraph text.
"""

import os
import re
from typing import Dict, Any, Optional

try:
    import pymupdf as fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from docx import Document
except ImportError:
    Document = None

from .text_preprocessor import TextPreprocessor


class ResumeParser:
    """Extract plain text and basic structure signals from resume files."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc"}

    def __init__(self):
        self.preprocessor = TextPreprocessor()

    def parse(self, file_path: str) -> Dict[str, Any]:
        """
        Main entry point.
        Returns dict with:
          - text: cleaned full text
          - raw_text: original extracted text
          - page_count
          - formatting_signals: dict of detected layout issues
          - extraction_quality: 'good' | 'poor' | 'failed'
        """
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return self._parse_pdf(file_path)
        elif ext in {".docx", ".doc"}:
            return self._parse_docx(file_path)
        else:
            return {
                "text": "",
                "raw_text": "",
                "page_count": 0,
                "formatting_signals": {"unsupported_format": True},
                "extraction_quality": "failed",
                "error": f"Unsupported file type: {ext}",
            }

    def _parse_pdf(self, file_path: str) -> Dict[str, Any]:
        if fitz is None:
            return self._error_result("PyMuPDF (fitz) is not installed")

        try:
            doc = fitz.open(file_path)
            pages_text = []
            has_images = False
            has_tables_hint = False
            font_sizes = []

            for page in doc:
                text = page.get_text("text")
                pages_text.append(text)
                # Image presence
                if page.get_images():
                    has_images = True
                # Very rough multi-column / table hint via text blocks
                blocks = page.get_text("dict").get("blocks", [])
                for b in blocks:
                    if b.get("type") == 0:  # text
                        for line in b.get("lines", []):
                            for span in line.get("spans", []):
                                if span.get("size"):
                                    font_sizes.append(span["size"])

            raw_text = "\n".join(pages_text)
            cleaned = self.preprocessor.clean(raw_text)
            page_count = len(doc)
            doc.close()

            # Quality heuristic
            char_count = len(cleaned)
            if char_count < 80:
                quality = "poor"  # likely scanned / image PDF
            elif char_count < 300:
                quality = "poor"
            else:
                quality = "good"

            avg_font = sum(font_sizes) / len(font_sizes) if font_sizes else 0

            signals = {
                "has_images": has_images,
                "possible_scanned": quality == "poor" and has_images,
                "page_count": page_count,
                "avg_font_size": round(avg_font, 1),
                "char_count": char_count,
                "multi_column_risk": False,  # simplified; real detection is harder
            }

            return {
                "text": cleaned,
                "raw_text": raw_text,
                "page_count": page_count,
                "formatting_signals": signals,
                "extraction_quality": quality,
            }
        except Exception as e:
            return self._error_result(str(e))

    def _parse_docx(self, file_path: str) -> Dict[str, Any]:
        if Document is None:
            return self._error_result("python-docx is not installed")

        try:
            doc = Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # Tables
            table_texts = []
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells)
                    if row_text.strip():
                        table_texts.append(row_text)

            raw_text = "\n".join(paragraphs)
            if table_texts:
                raw_text += "\n\n[TABLE CONTENT]\n" + "\n".join(table_texts)

            cleaned = self.preprocessor.clean(raw_text)
            char_count = len(cleaned)
            quality = "good" if char_count >= 100 else "poor"

            signals = {
                "has_tables": len(doc.tables) > 0,
                "table_count": len(doc.tables),
                "paragraph_count": len(paragraphs),
                "char_count": char_count,
                "has_images": False,  # simplified
            }

            return {
                "text": cleaned,
                "raw_text": raw_text,
                "page_count": 1,  # approximate
                "formatting_signals": signals,
                "extraction_quality": quality,
            }
        except Exception as e:
            return self._error_result(str(e))

    def _error_result(self, message: str) -> Dict[str, Any]:
        return {
            "text": "",
            "raw_text": "",
            "page_count": 0,
            "formatting_signals": {},
            "extraction_quality": "failed",
            "error": message,
        }
