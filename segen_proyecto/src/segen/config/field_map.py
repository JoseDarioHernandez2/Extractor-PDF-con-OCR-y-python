"""
Mapa de campos SEGEN - Estructura definitiva segun extrac_segen.xlsx

COLUMNAS (excel_col = 0-based, openpyxl usa 1-based internamente)
  A  (0)  -> SOPORTE                    <- siempre vacio
  B  (1)  -> RESOLUCION NUMERO          <- del nombre del archivo "RES 0001" -> "0001"
  C  (2)  -> OBJETO DE COMPROMISO       <- RAD PONAL Nro. del encabezado PDF
  D  (3)  -> TURNO                      <- del nombre del archivo "Turno_FDC" o "T_377"
  E  (4)  -> DERECHO N                  <- radicado judicial largo
  F  (5)  -> JUZGADO (numero/ordinal)
  G  (6)  -> DEPARTAMENTO COL
  H  (7)  -> NOMBRE DEMANDANTE
  I  (8)  -> JUZGADO (nombre completo)
  J  (9)  -> FECHA SENTENCIA
  K  (10) -> FECHA EJECUTORIA
  L  (11) -> CAPITAL
  M  (12) -> INTERESES
  N  (13) -> COSTAS                     <- $0 si no existe
  O  (14) -> TOTAL CAPITAL E INTERESES
  P  (15) -> SANIDAD
  Q  (16) -> TIME_OP                    <- segundos de extraccion
"""
from dataclasses import dataclass


@dataclass
class FieldSpec:
    excel_col: int
    patterns: list[str]
    data_type: str = "str"
    required: bool = True
    strip_chars: str = " \t\n\r$.:,()"
    from_filename: bool = False


FIELD_MAP: dict[str, FieldSpec] = {

    # A - SOPORTE (siempre vacio — no tiene FieldSpec, se maneja en writer)

    # B - RESOLUCION NUMERO (del nombre del archivo)
    # "RES 0001 DEL ..."  -> 0001
    # "RES 02929 14 ..."  -> 02929
    "resolucion_numero": FieldSpec(
        excel_col=1,
        patterns=[
            r"^RES[_\s]+(\d+)",
        ],
        data_type="str",
        required=True,
        from_filename=True,
    ),

    # C - OBJETO DE COMPROMISO (RAD PONAL Nro. del encabezado PDF)
    # "RAD PONAL Nro. FDC-075-2024"   -> FDC-075-2024
    # "RADICADO PONAL Nro. 377-S-18"  -> 377-S-18
    "objeto_compromiso": FieldSpec(
        excel_col=2,
        patterns=[
            r"RAD(?:ICADO)?\s+PONAL\s+Nro\.?\s+([A-Z0-9][A-Z0-9\-]+)",
        ],
        data_type="str",
        required=False,
    ),

    # D - TURNO (del nombre del archivo)
    # "Turno_FDC-075-2024"          -> FDC-075-2024
    # "T_377-S-2018" o "T 377-S-18" -> 377-S-2018
    "turno": FieldSpec(
        excel_col=3,
        patterns=[
            r"[Tt]urno[_\-\s]+([A-Z0-9][A-Z0-9\-]+)",
            r"[_\s][Tt][_\-\s]([A-Z0-9][A-Z0-9\-]+?)$",
            r"\s[Tt]\s([A-Z0-9][A-Z0-9\-]+)$",
        ],
        data_type="str",
        required=False,
        from_filename=True,
    ),

    # E - DERECHO N (radicado judicial largo)
    # "11001-33-35-016-2022-00006-01"
    # "13001333300520140034301"
    "derecho_n": FieldSpec(
        excel_col=4,
        patterns=[
            r"Derecho\s+N[°\u00B0\u00BA\.]+\s*\d*\s*([\d]{5}-[\d]{2}-[\d]{2}-[\d]{3}-[\d]{4}-[\d]{5}-[\d]{2})",
            r"[Ee]xpediente\s+N(?:ro\.?|[o\u00BA°]\.?)\s*\.?\s*([\d]{5}-[\d]{2}-[\d]{2}-[\d]{3}-[\d]{4}-[\d]{5}-[\d]{2})",
            r"\b([\d]{5}-[\d]{2}-[\d]{2}-[\d]{3}-[\d]{4}-[\d]{5}-[\d]{2})\b",
            r"\b(\d{23})\b",
        ],
        data_type="str",
        required=False,
    ),

    # F - JUZGADO numero/ordinal
    "n_juzgado": FieldSpec(
        excel_col=5,
        patterns=[
            r"[Jj]uzgado\s+([\w\u00C0-\u00FF]+)\s+(?:Administrativo|Civil|Laboral|Promiscuo|Oral)",
            r"JUZGADO\s+([\w\u00C0-\u00FF]+)\s+(?:ADMINISTRATIVO|CIVIL|LABORAL|ORAL)",
        ],
        data_type="str",
        required=True,
    ),

    # G - DEPARTAMENTO COL
    "departamento": FieldSpec(
        excel_col=6,
        patterns=[
            r"[Tt]ribunal\s+Administrativo\s+de\s+([A-Z\u00C0-\u00FF][a-zA-Z\u00C0-\u00FF\s]{3,25}?)(?:\s*[-\u2013]|\s*\n|,|\s+Sala)",
            r"\b(CUNDINAMARCA|BOL[I\u00CD]VAR|BOLIVAR|ANTIOQUIA|VALLE DEL CAUCA|SANTANDER|"
            r"ATL[A\u00C1]NTICO|NAR[I\u00CD]\u00D1O|C[O\u00D3]RDOBA|TOLIMA|CAUCA|"
            r"BOYAC[A\u00C1]|MAGDALENA|HUILA|META|CALDAS|RISARALDA|QUIND[I\u00CD]O|"
            r"SUCRE|CESAR|CHOC[O\u00D3]|ARAUCA|CASANARE|GUAJIRA|CAQUET[A\u00C1])\b",
            r"\b(Cundinamarca|Bol[i\u00ED]var|Antioquia|Valle del Cauca|Santander|"
            r"Boyac[a\u00E1]|Tolima|Cauca|Nari[n\u00F1]o|Huila|Meta|Caldas|Risaralda)\b",
        ],
        data_type="str",
        required=False,
    ),

    # H - NOMBRE DEMANDANTE
    # El nombre aparece en múltiples ubicaciones. El encabezado suele tener
    # resaltado amarillo que corrompe el OCR (ej: "IVAN" → "VAN").
    # Se busca en orden: VALOR A CANCELAR > CONSIDERANDO > encabezado.
    # El parser usa _find_longest_name() para elegir el resultado más completo.
    "nombre_demandante": FieldSpec(
        excel_col=7,
        patterns=[
            # 1. VALOR A CANCELAR AL SEÑOR NOMBRE: (sin resaltado, más confiable)
            r"VALOR\s+A\s+CANCELAR\s+AL\s+SE[NÑ\u00D1]OR\s+([A-Z\u00C0-\u00FF][A-Z\u00C0-\u00FF\s]{4,60}?)(?::|\.|\n)",
            # 2. "al señor NOMBRE" en CONSIDERANDO (texto plano, sin resaltado)
            r"(?:reconocida\s+)?a\s+favor\s+del\s+se[nñ\u00F1]or\s+([A-Z\u00C0-\u00FF][A-Z\u00C0-\u00FF\s]{4,60}?)(?:,\s*(?:a\s+partir|R(?:AD|ADICADO))|\.\s|\n)",
            # 3. "al señor NOMBRE." o "al señor NOMBRE," (fin de párrafo CONSIDERANDO)
            r"al\s+se[nñ\u00F1]or\s+([A-Z\u00C0-\u00FF][A-Z\u00C0-\u00FF\s]{4,60}?)(?:\.\s*$|,\s*$|\.\s|\n)",
            # 4. Encabezado "FAVOR DEL SEÑOR" (fallback — puede estar corrupto)
            r"FAVOR\s+DEL\s+SE[NÑ\u00D1]OR\s+([A-Z\u00C0-\u00FF][A-Z\u00C0-\u00FF\s]{4,60}?)(?:,|\.|RAD|\n)",
        ],
        data_type="str",
        required=True,
    ),

    # I - JUZGADO nombre completo
    "juzgado_nombre": FieldSpec(
        excel_col=8,
        patterns=[
            r"([Jj]uzgado\s+[\w\u00C0-\u00FF]+\s+Administrativo\s+(?:de\s+Oralidad\s+|Oral\s+)del\s+Circuito\s+de\s+[\w\u00C0-\u00FF]+)",
            r"([Jj]uzgado\s+[\w\u00C0-\u00FF]+\s+(?:Administrativo|Civil|Laboral)[^\n.]{0,60}(?:[Cc]ircuito|[Mm]unicipal)[^\n.]{0,30})",
        ],
        data_type="str",
        required=True,
    ),

    # J - FECHA SENTENCIA  (siempre va antes de ejecutoria en el texto)
    # "sentencia del 03 de agosto de 2023, ejecutoriada el 15..."
    # "sentencia numero 121 del 05 de junio de 2017, ejecutoriada..."
    "fecha_sentencia": FieldSpec(
        excel_col=9,
        patterns=[
            r"sentencia(?:\s+n[u\u00FA]mero\s+\d+)?\s+del\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})",
            r"sentencia\s+del\s+(\d{1,2}[\s\n]+de[\s\n]+\w+[\s\n]+de[\s\n]+\d{4})",
            r"mediante\s+sentencia(?:\s+n[u\u00FA]mero\s+\d+)?\s+del\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})",
        ],
        data_type="date",
        required=True,
    ),

    # K - FECHA EJECUTORIA (siempre inmediatamente despues de la fecha sentencia)
    "fecha_ejecutoria": FieldSpec(
        excel_col=10,
        patterns=[
            r"ejecutoriada\s+el\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})",
            r"ejecutoriado\s+el\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})",
            r"FECHA\s+EJECUTORIA[:\s]+(\d{1,2}\s+DE\s+\w+\s+DE\s+\d{4})",
        ],
        data_type="date",
        required=False,
    ),

    # L - CAPITAL
    "capital": FieldSpec(
        excel_col=11,
        patterns=[
            r"CAPITAL[:\s]+(\d[\d\.]+,\d{2})",
        ],
        data_type="str",
        required=True,
    ),

    # M - INTERESES
    "intereses": FieldSpec(
        excel_col=12,
        patterns=[
            r"INTERESES[:\s]+(\d[\d\.]+,\d{2})",
        ],
        data_type="str",
        required=False,
    ),

    # N - SANIDAD (indice 13)
    "sanidad": FieldSpec(
        excel_col=13,
        patterns=[
            r"SANIDAD[:\s]+\$?\s*([\d\.]+,\d{2})",
            r"DIRECCI[O\u00D3]N\s+DE\s+SANIDAD[^\n(]{0,80}\(\$\s*([\d\.]+,\d{2})\)",
        ],
        data_type="str",
        required=False,
    ),

    # O - COSTAS ($0 si no aparece, indice 14)
    "costas": FieldSpec(
        excel_col=14,
        patterns=[
            r"COSTAS[:\s]+\$?\s*([\d\.]+,\d{2})",
            r"[Cc]ostas[:\s]+\$?\s*([\d\.]+,\d{2})",
            r"AGENCIAS\s+EN\s+DERECHO[^$\n]{0,60}\$\s*([\d\.]+,\d{2})",
        ],
        data_type="str",
        required=False,
    ),

    # P - TOTAL CAPITAL E INTERESES (indice 15)
    "total_capital_intereses": FieldSpec(
        excel_col=15,
        patterns=[
            r"TOTAL\s+CAPITAL\s+E\s+INTERESES[:\s]+(\d[\d\.]+,\d{2})",
        ],
        data_type="str",
        required=True,
    ),

    # Q - TIME_OP (indice 16) — se inyecta desde pipeline, sin patron regex
    # Se escribe directamente en excel_writer.py
}
