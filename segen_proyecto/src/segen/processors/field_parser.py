"""
Parser de campos SEGEN v7.
MEJORAS sobre v6:
  - _clean_amount: maneja confusión coma/punto del OCR (14,358.521,49 → 14.358.521,49)
  - _extract_financial_block: tolerante a artefactos |, ¡, comillas, guiones
  - Patrones de montos mas robustos para OCR sucio
  - Ventana de búsqueda ampliada para PDFs largos (46+ paginas)
"""
import re
from datetime import date
from pathlib import Path

from dateutil import parser as date_parser
from loguru import logger
from pydantic import BaseModel, field_validator

from segen.config.field_map import FIELD_MAP, FieldSpec
from segen.extractors.base_extractor import ExtractionResult


class ParsedRecord(BaseModel):
    pdf_filename: str
    fields: dict[str, object]
    warnings: list[str] = []
    time_op: float = 0.0

    @field_validator("fields", mode="before")
    @classmethod
    def coerce_none(cls, v: dict) -> dict:
        return {k: val for k, val in v.items()}


class FieldParser:

    MESES = {
        "enero":"january","febrero":"february","marzo":"march",
        "abril":"april","mayo":"may","junio":"june",
        "julio":"july","agosto":"august","septiembre":"september",
        "octubre":"october","noviembre":"november","diciembre":"december",
    }

    def parse(self, result: ExtractionResult) -> ParsedRecord:
        warnings:  list[str]         = []
        extracted: dict[str, object] = {}

        corpus = self._build_corpus(result)

        # ── 1. Fechas como par ────────────────────────────────────────────────
        fecha_s, fecha_e = self._extract_dates_pair(corpus, warnings)
        extracted["fecha_sentencia"]  = fecha_s
        extracted["fecha_ejecutoria"] = fecha_e
        if fecha_s is None:
            warnings.append("Campo requerido no encontrado: 'fecha_sentencia'")

        # ── 2. Bloque financiero ──────────────────────────────────────────────
        financials = self._extract_financial_block(corpus)
        extracted.update(financials)
        if extracted.get("capital") is None:
            warnings.append("Campo requerido no encontrado: 'capital'")
        if extracted.get("total_capital_intereses") is None:
            warnings.append("Campo requerido no encontrado: 'total_capital_intereses'")

        # ── 3. Resto de campos ────────────────────────────────────────────────
        SKIP = {"fecha_sentencia","fecha_ejecutoria","capital","intereses",
                "total_capital_intereses","sanidad","objeto_compromiso"}

        for field_name, spec in FIELD_MAP.items():
            if field_name in SKIP:
                continue

            # nombre_demandante: buscar en TODOS los patrones y quedarse
            # con el más largo (el encabezado resaltado suele perder letras)
            if field_name == "nombre_demandante":
                value = self._find_longest_name(corpus, spec)
            elif spec.from_filename:
                value = self._find_in_filename(result.pdf_path.name, spec)
            else:
                value = self._find_value(corpus, spec)
            if value is None:
                if spec.required:
                    warnings.append(f"Campo requerido no encontrado: {field_name!r}")
                extracted[field_name] = None
            else:
                extracted[field_name] = self._convert(
                    value, spec.data_type, field_name, warnings
                )

        # ── 4. COSTAS: "$0" por defecto ───────────────────────────────────────
        if extracted.get("costas") is None:
            extracted["costas"] = "$0"

        # ── 5. OBJETO DE COMPROMISO = NOMBRE DEMANDANTE + " " + TURNO ────────
        nombre = extracted.get("nombre_demandante") or ""
        turno  = extracted.get("turno") or ""
        extracted["objeto_compromiso"] = f"{nombre} {turno}".strip() or None

        record = ParsedRecord(
            pdf_filename=result.pdf_path.name,
            fields=extracted,
            warnings=warnings,
        )
        if warnings:
            logger.warning(
                f"[parser] {result.pdf_path.name}: {len(warnings)} advertencia(s)\n"
                + "\n".join(f"  · {w}" for w in warnings)
            )
        return record

    # ─────────────────────────────────────────────────────────────────────────

    def _build_corpus(self, result: ExtractionResult) -> str:
        parts = [result.raw_text]
        for table in result.tables:
            for row in table:
                parts.append("  ".join(row))
        raw = "\n".join(parts)
        # Normalizar saltos de linea entre letras/digitos
        normalized = re.sub(
            r'(?<=[a-zA-Z\d\u00C0-\u00FF])\n(?=[a-zA-Z\d\u00C0-\u00FF])', ' ', raw
        )
        # Limpiar artefactos de bordes de tabla del OCR
        normalized = re.sub(r'[¡!]\s*(?=[A-Z])', '', normalized)
        return normalized

    @staticmethod
    def _clean_amount(raw: str) -> str | None:
        """
        Limpia un monto OCR sucio.
        Problemas reales detectados:
          '29.751.189,94,'   → '29.751.189,94'  (coma extra al final)
          '— 29.751.189,94'  → '29.751.189,94'  (guion OCR)
          '14,358.521,49'    → '14.358.521,49'  (confusion coma/punto OCR)
          '14,3583,521,49'   → '14.358.521,49'  (digito extra OCR)
          '15.981.936,53\n'  → '15.981.936,53'
          '29.754 .189,94'   → '29.754.189,94'  (espacio OCR)
          '451.094,11'       → '451.094,11'     (digito OCR incorrecto, se acepta)
        """
        # Quitar caracteres no numericos del inicio
        raw = re.sub(r'^[\s\-\—\|\"\'\`\¡\!]+', '', raw.strip())
        # Quitar caracteres no numericos del final
        raw = re.sub(r'[\s,\.\|\"\'\`\_\¡\!]+$', '', raw)
        # Quitar espacios internos (OCR a veces separa con espacio: "29.754 .189")
        raw = raw.replace(' ', '')

        # ── Normalizar separadores de miles ──────────────────────────────
        # El OCR a veces confunde coma con punto en separadores de miles.
        # Estrategia: la ultima coma seguida de exactamente 2 digitos es el
        # separador decimal. Todo lo anterior son miles (deben ser puntos).
        m = re.match(r'^(\d[\d,\.]*),(\d{2})$', raw)
        if m:
            parte_entera = m.group(1)
            parte_decimal = m.group(2)
            # En la parte entera, reemplazar TODAS las comas por puntos
            parte_entera = parte_entera.replace(',', '.')
            raw = f"{parte_entera},{parte_decimal}"

        # Validar formato final: digitos con puntos de miles y coma decimal
        if re.match(r'^\d[\d\.]*,\d{2}$', raw):
            return raw
        return None

    def _extract_financial_block(self, corpus: str) -> dict:
        """
        Busca el bloque financiero usando el ancla VALOR A CANCELAR.
        MEJORADO v7:
          - Prefiere ÚLTIMA ocurrencia de TOTAL CAPITAL E INTERESES
            (la primera suele estar en recuadro resaltado con errores OCR,
             la segunda en texto plano con mejor calidad).
          - SANIDAD: busca primero en texto plano (paréntesis con monto)
            antes de buscar en recuadro resaltado (propenso a errores).
          - Ventana de búsqueda ampliada para PDFs largos.
        """
        result = {
            "capital": None,
            "intereses": None,
            "total_capital_intereses": None,
            "sanidad": None,
        }

        # Buscar ancla — tolerante a artefactos OCR (|, espacios extra)
        anchor = re.search(
            r"VALOR\s+A\s+CANCELAR\s+AL?\s*\|?\s*SE[NÑ]OR",
            corpus, re.IGNORECASE
        )

        if anchor:
            # Ventana amplia: 800 antes + 2500 despues del ancla
            start = max(0, anchor.start() - 800)
            end   = min(len(corpus), anchor.start() + 2500)
            window = corpus[start:end]
        else:
            logger.warning("[parser] 'VALOR A CANCELAR' no encontrado — buscando en ultimas paginas")
            window = corpus[-5000:] if len(corpus) > 5000 else corpus

        # Patron robusto para montos OCR
        MONTO = r'[\s\-\—\|\"\'\`\¡\!]*(\d[\d\.,\s]+\d)'

        # ── CAPITAL ──────────────────────────────────────────────────────
        m = re.search(
            r'(?<!TOTAL\s)(?<!TOTAL\s\s)CAPITAL[:\s\|]+' + MONTO,
            window, re.IGNORECASE
        )
        if m:
            result["capital"] = self._clean_amount(m.group(1))

        # ── INTERESES ────────────────────────────────────────────────────
        m = re.search(
            r'(?<!CAPITAL E\s)(?<!CAPITAL E )INTERESES[:\s\|]+' + MONTO,
            window, re.IGNORECASE
        )
        if m:
            result["intereses"] = self._clean_amount(m.group(1))

        # ── TOTAL CAPITAL E INTERESES ────────────────────────────────────
        # Buscar TODAS las ocurrencias y preferir la ÚLTIMA válida.
        # Razón: la primera suele estar dentro del recuadro resaltado
        # (OCR menos confiable), la segunda aparece en texto plano
        # (OCR más limpio).
        all_totals = list(re.finditer(
            r'TOTAL\s+CAPITAL\s+E\s+INTERESES[:\s\-\—\|]+' + MONTO,
            window, re.IGNORECASE
        ))
        for match in reversed(all_totals):
            cleaned = self._clean_amount(match.group(1))
            if cleaned:
                result["total_capital_intereses"] = cleaned
                break

        # ── SANIDAD ──────────────────────────────────────────────────────
        # Estrategia escalonada: buscar en texto plano (paréntesis con $)
        # antes que en recuadros resaltados (propensos a errores OCR).
        #
        # Estructura real en los PDFs:
        #   PDF1: "($423.078,22)...será girada a la DIRECCIÓN DE SANIDAD"
        #         → el monto aparece ANTES de "DIRECCIÓN DE SANIDAD"
        #   PDF2: "($451.091,11)...será girada a la DIRECCIÓN DE SANIDAD"
        #         → misma estructura
        #   Alternativo: "DIRECCIÓN DE SANIDAD...($monto)"
        #         → monto DESPUÉS (menos común)

        sanidad_patterns = [
            # 1. Monto ($X) ANTES de "DIRECCIÓN DE SANIDAD" (caso más común)
            r'\(\$\s*(\d[\d\.]+,\d{2})\)[^.]{0,120}DIRECCI[OÓ]N\s+DE\s+SANIDAD',
            # 2. "DIRECCIÓN DE SANIDAD" seguido de monto ($X)
            r'DIRECCI[OÓ]N\s+DE\s+SANIDAD[^\n(]{0,150}\(\$\s*(\d[\d\.]+,\d{2})\)',
            # 3. "será girada a la DIRECCIÓN DE SANIDAD" con monto antes
            r'girada\s+a\s+la\s+DIRECCI[OÓ]N\s+DE\s+SANIDAD[^\n(]{0,80}\(\$\s*(\d[\d\.]+,\d{2})\)',
        ]
        for pattern in sanidad_patterns:
            m = re.search(pattern, corpus, re.IGNORECASE)
            if m:
                result["sanidad"] = self._clean_amount(m.group(1))
                break
        else:
            # 4. Último recurso: "SANIDAD:" con monto en la ventana financiera
            m = re.search(r'SANIDAD[:\s\|]+' + MONTO, window, re.IGNORECASE)
            if m:
                result["sanidad"] = self._clean_amount(m.group(1))

        return result

    def _extract_dates_pair(self, corpus, warnings):
        """
        Captura las dos fechas desde la misma frase.
        Tolerante a saltos de linea entre componentes de la fecha.
        """
        DATE = r'(\d{1,2}[\s\n]+de[\s\n]+\w+[\s\n]+de[\s\n]+\d{4})'

        pair_patterns = [
            rf"sentencia\s+n[uú]mero\s+\d+\s+del\s+{DATE}[^,\n]{{0,30}},\s*ejecutoriada\s+el\s+{DATE}",
            rf"sentencia\s+del\s+{DATE}[^,\n]{{0,30}},\s*ejecutoriada\s+el\s+{DATE}",
        ]
        for pattern in pair_patterns:
            m = re.search(pattern, corpus, re.IGNORECASE)
            if m:
                s = self._parse_date_es(m.group(1), "fecha_sentencia", warnings)
                e = self._parse_date_es(m.group(2), "fecha_ejecutoria", warnings)
                return s, e

        # Fallback individual
        s = self._find_single_date(corpus, [
            rf"sentencia\s+del\s+{DATE}",
            rf"sentencia\s+n[uú]mero\s+\d+\s+del\s+{DATE}",
            r"sentencia\s+del\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})",
        ], "fecha_sentencia", warnings)
        e = self._find_single_date(corpus, [
            r"ejecutoriada\s+el\s+(\d{1,2}[\s\n]+de[\s\n]+\w+[\s\n]+de[\s\n]+\d{4})",
            r"ejecutoriado\s+el\s+(\d{1,2}[\s\n]+de[\s\n]+\w+[\s\n]+de[\s\n]+\d{4})",
        ], "fecha_ejecutoria", warnings)
        return s, e

    def _find_single_date(self, corpus, patterns, field_name, warnings):
        for pattern in patterns:
            m = re.search(pattern, corpus, re.IGNORECASE)
            if m:
                return self._parse_date_es(m.group(1), field_name, warnings)
        return None

    def _parse_date_es(self, raw, field_name, warnings):
        try:
            raw = re.sub(r'\s+', ' ', raw).strip()
            raw_lower = raw.lower()
            for es, en in self.MESES.items():
                raw_lower = raw_lower.replace(es, en)
            raw_lower = re.sub(r'\bde\b', '', raw_lower)
            raw_lower = re.sub(r'\s+', ' ', raw_lower).strip()
            return date_parser.parse(raw_lower, dayfirst=True).date()
        except Exception as exc:
            warnings.append(f"No se pudo parsear {field_name!r}={raw!r}: {exc}")
            return None

    def _find_value(self, corpus, spec):
        for pattern in spec.patterns:
            m = re.search(pattern, corpus, re.IGNORECASE | re.MULTILINE)
            if m:
                return re.sub(r'\s+', ' ', m.group(1)).strip(spec.strip_chars)
        return None

    def _find_longest_name(self, corpus, spec):
        """
        Prueba TODOS los patrones y devuelve el nombre más largo encontrado.

        Necesario porque el encabezado tiene resaltado amarillo que corrompe
        el OCR (ej: "IVAN" → "VAN"), mientras que el cuerpo del texto
        (CONSIDERANDO, VALOR A CANCELAR) suele tener el nombre completo.

        Estrategia:
          1. Recopilar candidatos de TODOS los patrones
          2. Normalizar cada candidato (trim, espacios simples)
          3. Devolver el más largo (= más completo)
        """
        candidates = []
        for pattern in spec.patterns:
            for m in re.finditer(pattern, corpus, re.IGNORECASE | re.MULTILINE):
                name = re.sub(r'\s+', ' ', m.group(1)).strip(spec.strip_chars)
                if name and len(name) > 3:
                    candidates.append(name)

        if not candidates:
            return None

        # Normalizar a mayúsculas para comparar consistentemente
        best = max(candidates, key=len)
        logger.debug(
            f"[parser] nombre_demandante: {len(candidates)} candidatos, "
            f"elegido '{best}' ({len(best)} chars)"
        )
        return best

    def _find_in_filename(self, filename, spec):
        stem = Path(filename).stem
        for pattern in spec.patterns:
            m = re.search(pattern, stem, re.IGNORECASE)
            if m:
                return m.group(1).strip(spec.strip_chars)
        return None

    def _convert(self, raw, data_type, field_name, warnings):
        raw = re.sub(r'\s+', ' ', str(raw)).strip()
        try:
            if data_type == "str":   return raw
            if data_type == "int":   return int(re.sub(r"[^\d\-]", "", raw))
            if data_type == "float":
                n = raw.replace(",", ".").replace(" ", "")
                return float(re.sub(r"[^\d\.\-]", "", n))
            if data_type == "date":
                raw_lower = raw.lower()
                for es, en in self.MESES.items():
                    raw_lower = raw_lower.replace(es, en)
                raw_lower = re.sub(r'\bde\b', '', raw_lower)
                raw_lower = re.sub(r'\s+', ' ', raw_lower).strip()
                return date_parser.parse(raw_lower, dayfirst=True).date()
        except Exception as exc:
            warnings.append(f"No se pudo convertir {field_name!r}={raw!r} a {data_type}: {exc}")
        return raw
