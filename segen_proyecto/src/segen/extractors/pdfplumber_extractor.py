"""
Extractor principal basado en pdfplumber.
Ideal para PDFs con texto nativo (no escaneados).
Extrae texto página a página y tablas con alta precisión.
100% local — ningún dato sale del equipo.
"""
from pathlib import Path

import pdfplumber
from loguru import logger

from segen.extractors.base_extractor import BaseExtractor, ExtractionResult


class PdfPlumberExtractor(BaseExtractor):
    """
    Estrategia recomendada para PDFs digitales (texto seleccionable).
    pdfplumber conserva el layout y extrae tablas de forma nativa.
    """

    @property
    def name(self) -> str:
        return "pdfplumber"

    def can_handle(self, pdf_path: Path) -> bool:
        """Retorna True si el PDF tiene texto seleccionable."""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages[:3]:  # muestra en primeras 3 páginas
                    if page.extract_text():
                        return True
            return False
        except Exception:
            return False

    def extract(self, pdf_path: Path) -> ExtractionResult:
        result = ExtractionResult(pdf_path=pdf_path, extractor_used=self.name)

        try:
            with pdfplumber.open(pdf_path) as pdf:
                # ── Metadatos ────────────────────────────────────────────────
                result.metadata = pdf.metadata or {}

                pages_text: list[str] = []
                all_tables: list[list[list[str]]] = []

                for page_num, page in enumerate(pdf.pages, start=1):
                    # ── Texto ────────────────────────────────────────────────
                    text = page.extract_text(
                        x_tolerance=3,
                        y_tolerance=3,
                        layout=True,               # preserva columnas y espaciado
                        x_density=7.25,
                        y_density=13,
                    )
                    if text:
                        pages_text.append(f"[Página {page_num}]\n{text}")

                    # ── Tablas ───────────────────────────────────────────────
                    tables = page.extract_tables(
                        table_settings={
                            "vertical_strategy": "lines",
                            "horizontal_strategy": "lines",
                            "snap_tolerance": 3,
                            "join_tolerance": 3,
                            "edge_min_length": 3,
                            "min_words_vertical": 3,
                            "min_words_horizontal": 1,
                        }
                    )
                    for table in tables:
                        # Normalizar: reemplazar None por cadena vacía
                        clean = [
                            [str(cell).strip() if cell is not None else "" for cell in row]
                            for row in table
                        ]
                        all_tables.append(clean)

                result.raw_text = "\n\n".join(pages_text)
                result.tables = all_tables

                logger.info(
                    f"[pdfplumber] {pdf_path.name}: "
                    f"{len(pdf.pages)} págs · "
                    f"{len(result.raw_text)} chars · "
                    f"{len(all_tables)} tablas"
                )

        except Exception as exc:
            result.success = False
            result.errors.append(f"pdfplumber error: {exc}")
            logger.error(f"[pdfplumber] Error en {pdf_path.name}: {exc}")

        return result
