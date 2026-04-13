"""
Extractor OCR local con Tesseract + PyMuPDF.
VERSION MEJORADA v2 — Resuelve problemas de extracción en PDFs con:
  - Recuadros resaltados (amarillo/rosa) que ocultaban CAPITAL/INTERESES/SANIDAD
  - DPI insuficiente (300→400)
  - Modo PSM incorrecto para bloques financieros
  - Artefactos OCR de bordes de tabla (|, ¡, !)

Estrategia de paginas:
  - Primeras FIRST_PAGES (paginas 1-2): encabezado, considerando, fechas, juzgado
  - Ultimas LAST_PAGES (antepenultima + ultimas): bloque VALOR A CANCELAR +
    CAPITAL/INTERESES/SANIDAD
100% local.
"""
from pathlib import Path
from loguru import logger
from segen.extractors.base_extractor import BaseExtractor, ExtractionResult


class TesseractExtractor(BaseExtractor):

    LANGUAGES   = "spa+eng"
    RENDER_DPI  = 350          # ← subido de 300 a 400 -> pasa a 350
    FIRST_PAGES = 2            # paginas iniciales (encabezado y considerando)
    LAST_PAGES  = 5            # paginas finales — incluye la pagina con CAPITAL/INTERESES

    @property
    def name(self) -> str:
        return "tesseract"

    def can_handle(self, pdf_path: Path) -> bool:
        try:
            import pytesseract, fitz  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_page_indices(self, total: int) -> list[int]:
        first = list(range(min(self.FIRST_PAGES, total)))
        last  = list(range(max(0, total - self.LAST_PAGES), total))
        return sorted(set(first + last))

    def _is_financial_page(self, page_idx: int, total: int) -> bool:
        """Las ultimas paginas suelen contener el bloque financiero con tablas."""
        return page_idx >= total - self.LAST_PAGES

    def _preprocess_image(self, img):
        """
        Pipeline de preprocesamiento para mejorar OCR:
        1. Eliminar fondos coloreados (resaltado amarillo/rosa/rojo)
        2. Convertir a escala de grises
        3. Binarizar con threshold adecuado
        """
        import numpy as np
        from PIL import ImageOps, ImageFilter

        arr = np.array(img)

        # ── Paso 1: Eliminar fondos coloreados ──────────────────────────
        # Los recuadros resaltados (amarillo, rosa, rojo) impiden que
        # Tesseract lea los montos. Se identifican pixels "coloreados"
        # (donde los canales RGB difieren significativamente) y se
        # reemplazan por blanco.
        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)

        # Deteccion generica de color: si los canales difieren mucho, es color
        color_diff = np.abs(r - g) + np.abs(g - b)
        is_colored = color_diff > 25

        # Tambien capturar amarillos claros que el criterio anterior puede perder
        is_yellow = (r > 180) & (g > 180) & (b < 160)
        # Rosa/rojo suave
        is_pink = (r > 190) & (g < 170) & (b < 190) & ((r - g) > 30)

        highlight_mask = is_colored | is_yellow | is_pink
        arr[highlight_mask] = [255, 255, 255]

        # ── Paso 2: Grayscale + filtro de ruido ─────────────────────────
        from PIL import Image
        processed = Image.fromarray(arr.astype(np.uint8))
        gray = ImageOps.grayscale(processed)

        # Filtro mediana ligero para reducir ruido de escaneo
        gray = gray.filter(ImageFilter.MedianFilter(3))

        # ── Paso 3: Binarización ────────────────────────────────────────
        bw = gray.point(lambda x: 0 if x < 140 else 255, '1')
        return bw

    def _clean_ocr_artifacts(self, text: str) -> str:
        """
        Limpia artefactos comunes de OCR causados por bordes de tabla
        y caracteres mal reconocidos.
        """
        import re
        # Reemplazar artefactos de bordes de tabla
        text = text.replace('¡', '|')
        text = text.replace('!', '|')
        # Eliminar pipes sueltos (bordes de tabla)
        text = re.sub(r'\|\s*\|', '', text)
        text = re.sub(r'^\s*\|\s*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'\|\s*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*\|', '', text, flags=re.MULTILINE)
        # Limpiar lineas vacias multiples
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text

    def extract(self, pdf_path: Path) -> ExtractionResult:
        result = ExtractionResult(pdf_path=pdf_path, extractor_used=self.name)
        try:
            import fitz
            import pytesseract
            from PIL import Image
            import io

            self._configure_tesseract(pytesseract)
            doc = fitz.open(pdf_path)
            total = len(doc)
            result.metadata = doc.metadata or {}

            indices = self._get_page_indices(total)
            logger.info(
                f"[tesseract] {pdf_path.name}: {total} pags totales. "
                f"Procesando {len(indices)} pags: {[i+1 for i in indices]}"
            )

            pages_text: list[str] = []
            for page_idx in indices:
                page = doc[page_idx]
                mat  = fitz.Matrix(self.RENDER_DPI / 72, self.RENDER_DPI / 72)
                pix  = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
                img  = Image.open(io.BytesIO(pix.tobytes("png")))

                is_financial = self._is_financial_page(page_idx, total)

                # ── Preprocesar imagen ──────────────────────────────
                img_processed = self._preprocess_image(img)

                # ── Seleccion de PSM ────────────────────────────────
                # PSM 4 (single column variable text) funciona mejor
                # para paginas financieras con tablas y recuadros.
                # PSM 3 (auto) funciona bien para texto narrativo.
                psm = 4 if is_financial else 3

                text = pytesseract.image_to_string(
                    img_processed,
                    lang=self.LANGUAGES,
                    config=f"--oem 3 --psm {psm}"
                )

                # ── Dual-pass: si la pagina financiera no capturo
                #    valores, reintentar con PSM 6 ──────────────────
                if is_financial and "CAPITAL" in text.upper():
                    import re
                    # Verificar si capturo algun monto despues de CAPITAL:
                    has_amount = bool(re.search(
                        r'CAPITAL[:\s]+\d[\d\.]+,\d{2}', text, re.IGNORECASE
                    ))
                    if not has_amount:
                        logger.debug(
                            f"[tesseract] Pag {page_idx+1}: reintentando con PSM 6"
                        )
                        text_alt = pytesseract.image_to_string(
                            img_processed,
                            lang=self.LANGUAGES,
                            config="--oem 3 --psm 6"
                        )
                        # Usar el texto alternativo si tiene mas contenido util
                        if re.search(r'CAPITAL[:\s]+\d', text_alt, re.IGNORECASE):
                            text = text_alt

                # ── Limpiar artefactos ──────────────────────────────
                text = self._clean_ocr_artifacts(text)

                if text.strip():
                    pages_text.append(f"[Pagina {page_idx + 1}]\n{text}")
                    logger.debug(f"[tesseract] Pag {page_idx+1}: {len(text)} chars")
                else:
                    logger.warning(f"[tesseract] Pag {page_idx+1}: sin texto")

            doc.close()
            result.raw_text = "\n\n".join(pages_text)
            logger.info(
                f"[tesseract] OK {pdf_path.name}: "
                f"{len(pages_text)}/{len(indices)} pags · {len(result.raw_text)} chars"
            )
        except Exception as exc:
            result.success = False
            result.errors.append(f"tesseract error: {exc}")
            logger.error(f"[tesseract] Error en {pdf_path.name}: {exc}")
        return result

    def _configure_tesseract(self, pytesseract) -> None:
        import shutil, os
        if shutil.which("tesseract"):
            return
        for path in [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expanduser(r"~\AppData\Local\Tesseract-OCR\tesseract.exe"),
        ]:
            if Path(path).exists():
                pytesseract.pytesseract.tesseract_cmd = path
                return
