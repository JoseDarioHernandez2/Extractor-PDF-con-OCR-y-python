"""
Extractor de respaldo usando PyMuPDF (fitz).
Más tolerante con PDFs con protecciones parciales o layouts complejos.
También extrae metadatos extendidos y detecta si el PDF es escaneado.
100% local — ningún dato sale del equipo.
"""
from pathlib import Path

import fitz  # PyMuPDF
from loguru import logger

from segen.extractors.base_extractor import BaseExtractor, ExtractionResult


class PyMuPDFExtractor(BaseExtractor):
    """
    Fallback robusto cuando pdfplumber no obtiene texto suficiente.
    PyMuPDF maneja PDFs cifrados, comprimidos y con layouts atípicos.
    """

    MIN_CHARS_THRESHOLD = 50  # mínimo de chars para considerar que hay texto

    @property
    def name(self) -> str:
        return "pymupdf"

    def can_handle(self, pdf_path: Path) -> bool:
        try:
            doc = fitz.open(pdf_path)
            for page in doc:
                if len(page.get_text().strip()) > self.MIN_CHARS_THRESHOLD:
                    doc.close()
                    return True
            doc.close()
            return False
        except Exception:
            return False

    def is_scanned(self, pdf_path: Path) -> bool:
        """
        Heurística: si no hay texto pero hay imágenes, probablemente es escaneado.
        Útil para decidir si activar OCR.
        """
        try:
            doc = fitz.open(pdf_path)
            text_chars = sum(len(p.get_text().strip()) for p in doc)
            image_count = sum(len(p.get_images()) for p in doc)
            doc.close()
            return text_chars < self.MIN_CHARS_THRESHOLD and image_count > 0
        except Exception:
            return False

    def extract(self, pdf_path: Path) -> ExtractionResult:
        result = ExtractionResult(pdf_path=pdf_path, extractor_used=self.name)

        try:
            doc = fitz.open(pdf_path)

            # ── Metadatos extendidos ─────────────────────────────────────────
            result.metadata = doc.metadata or {}

            pages_text: list[str] = []

            for page_num, page in enumerate(doc, start=1):
                # Extracción con preservación de layout (bloques ordenados)
                blocks = page.get_text("blocks", sort=True)
                page_lines = []
                for block in blocks:
                    # block = (x0, y0, x1, y1, text, block_no, block_type)
                    if block[6] == 0:  # type 0 = texto
                        text = block[4].strip()
                        if text:
                            page_lines.append(text)

                if page_lines:
                    pages_text.append(f"[Página {page_num}]\n" + "\n".join(page_lines))

            result.raw_text = "\n\n".join(pages_text)

            doc.close()

            logger.info(
                f"[pymupdf] {pdf_path.name}: "
                f"{len(pages_text)} págs con texto · "
                f"{len(result.raw_text)} chars"
            )

        except Exception as exc:
            result.success = False
            result.errors.append(f"pymupdf error: {exc}")
            logger.error(f"[pymupdf] Error en {pdf_path.name}: {exc}")

        return result
