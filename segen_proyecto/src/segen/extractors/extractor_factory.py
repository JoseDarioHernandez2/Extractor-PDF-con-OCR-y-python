"""
Fábrica de extractores.
Selecciona y encadena extractores según la estrategia configurada.
Patrón: Strategy + Chain of Responsibility.
"""
from pathlib import Path

from loguru import logger

from segen.config.settings import settings
from segen.extractors.base_extractor import BaseExtractor, ExtractionResult
from segen.extractors.pdfplumber_extractor import PdfPlumberExtractor
from segen.extractors.pymupdf_extractor import PyMuPDFExtractor


class ExtractorFactory:
    """
    Devuelve el extractor adecuado según la estrategia configurada.

    Estrategia "auto" (recomendada):
        1. Intenta pdfplumber (mejor para tablas y layout).
        2. Si el resultado tiene poco texto, prueba pymupdf.
        3. Si ambos fallan y OCR está habilitado, delega a TesseractExtractor.
    """

    MIN_TEXT_LENGTH = 100  # chars mínimos para aceptar la extracción

    def __init__(self) -> None:
        self._plumber = PdfPlumberExtractor()
        self._mupdf = PyMuPDFExtractor()

    def extract(self, pdf_path: Path) -> ExtractionResult:
        strategy = settings.extractor_strategy.lower()

        if strategy == "pdfplumber":
            return self._plumber.extract(pdf_path)
        if strategy == "pymupdf":
            return self._mupdf.extract(pdf_path)
        if strategy == "auto":
            return self._auto_extract(pdf_path)

        raise ValueError(f"Estrategia desconocida: {strategy!r}")

    def _auto_extract(self, pdf_path: Path) -> ExtractionResult:
        """Cadena de responsabilidad: prueba extractores en orden de calidad."""
        chain: list[BaseExtractor] = [self._plumber, self._mupdf]

        last_result: ExtractionResult | None = None

        for extractor in chain:
            logger.debug(f"[auto] Probando {extractor.name} en {pdf_path.name}")
            result = extractor.extract(pdf_path)

            if result.success and len(result.raw_text) >= self.MIN_TEXT_LENGTH:
                logger.info(f"[auto] Seleccionado: {extractor.name} para {pdf_path.name}")
                return result

            last_result = result
            logger.warning(
                f"[auto] {extractor.name} insuficiente "
                f"({len(result.raw_text)} chars). Probando siguiente..."
            )

        # Si todos fallaron y OCR está habilitado
        if settings.enable_ocr_fallback:
            return self._ocr_fallback(pdf_path)

        # Devolver el último resultado aunque sea escaso
        logger.error(f"[auto] Ningún extractor logró texto suficiente en {pdf_path.name}")
        return last_result or ExtractionResult(pdf_path=pdf_path, success=False)

    def _ocr_fallback(self, pdf_path: Path) -> ExtractionResult:
        """Importación lazy del extractor OCR (requiere grupo [ocr] de Poetry)."""
        try:
            from segen.extractors.tesseract_extractor import TesseractExtractor  # noqa: PLC0415
            return TesseractExtractor().extract(pdf_path)
        except ImportError:
            logger.error(
                "OCR fallback activado pero pytesseract no está instalado. "
                "Ejecuta: poetry install --with ocr"
            )
            return ExtractionResult(pdf_path=pdf_path, success=False)
