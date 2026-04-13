"""
Formateador de moneda para el archivo extrac_segen.xlsx.

Convierte los valores financieros de texto ("11.799.041,48") a números
y aplica formato de moneda colombiana ($ #,##0.00) en las columnas:
  L (12) = CAPITAL
  M (13) = INTERESES
  N (14) = SANIDAD
  O (15) = COSTAS
  P (16) = TOTAL CAPITAL E INTERESES

USO STANDALONE (post-procesamiento):
    python excel_formatter.py extrac_segen.xlsx

USO DESDE PIPELINE (integrar en excel_writer.py):
    from segen.utils.excel_formatter import format_currency_columns, parse_colombian_amount
    # Antes de escribir el valor en la celda:
    cell.value = parse_colombian_amount("11.799.041,48")
    cell.number_format = CURRENCY_FORMAT
    # O después de escribir todo:
    format_currency_columns(workbook, sheet_name="VARIABLES B1")
"""
import re
from pathlib import Path
from loguru import logger

# ── Formato de moneda ────────────────────────────────────────────────────
# Formato personalizado para pesos colombianos.
# Excel interpretará según el locale del usuario:
#   - En locale CO: $ 11.799.041,48
#   - En locale US: $ 11,799,041.48
CURRENCY_FORMAT = '"$" #,##0.00'

# Columnas financieras (openpyxl 1-based)
FINANCIAL_COLUMNS = {
    12: "CAPITAL",
    13: "INTERESES",
    14: "SANIDAD",
    15: "COSTAS",
    16: "TOTAL CAPITAL E INTERESES",
}


def parse_colombian_amount(raw: str | None) -> float | None:
    """
    Convierte un monto en formato colombiano a float.

    Ejemplos:
        "11.799.041,48"  → 11799041.48
        "15.981.936,53"  → 15981936.53
        "423.078,22"     → 423078.22
        "$0"             → 0.0
        None             → None
        ""               → None
    """
    if raw is None or str(raw).strip() == "":
        return None

    raw = str(raw).strip()

    # Caso especial: "$0" o "0"
    if re.match(r'^[\$\s]*0[\$\s]*$', raw):
        return 0.0

    # Quitar símbolo de peso y espacios
    raw = re.sub(r'[\$\s]', '', raw)

    # Formato colombiano: puntos = miles, coma = decimal
    # "11.799.041,48" → quitar puntos, reemplazar coma por punto
    if ',' in raw:
        # Quitar puntos de miles
        raw = raw.replace('.', '')
        # Coma decimal → punto decimal
        raw = raw.replace(',', '.')
    else:
        # Si no tiene coma, puede ser entero o formato anglosajón
        # Quitar puntos que podrían ser separadores de miles
        if raw.count('.') > 1:
            raw = raw.replace('.', '')

    try:
        return float(raw)
    except ValueError:
        logger.warning(f"[formatter] No se pudo convertir a número: {raw!r}")
        return None


def format_currency_columns(wb, sheet_name: str | None = None) -> int:
    """
    Aplica formato de moneda a las columnas financieras del workbook.

    Args:
        wb: openpyxl Workbook (ya abierto)
        sheet_name: nombre de la hoja (None = hoja activa)

    Returns:
        Cantidad de celdas formateadas
    """
    ws = wb[sheet_name] if sheet_name else wb.active
    formatted = 0

    for row in range(2, ws.max_row + 1):  # Saltar encabezado (fila 1)
        for col, col_name in FINANCIAL_COLUMNS.items():
            cell = ws.cell(row=row, column=col)

            if cell.value is None:
                continue

            # Convertir string a número si es necesario
            if isinstance(cell.value, str):
                numeric = parse_colombian_amount(cell.value)
                if numeric is not None:
                    cell.value = numeric
                else:
                    logger.warning(
                        f"[formatter] Fila {row}, col {col_name}: "
                        f"no se pudo convertir {cell.value!r}"
                    )
                    continue

            # Aplicar formato moneda
            cell.number_format = CURRENCY_FORMAT
            formatted += 1

    logger.info(f"[formatter] {formatted} celdas formateadas como moneda")
    return formatted


# ── Ejecución standalone ─────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    import openpyxl

    if len(sys.argv) < 2:
        print("Uso: python excel_formatter.py <archivo.xlsx>")
        sys.exit(1)

    xlsx_path = Path(sys.argv[1])
    if not xlsx_path.exists():
        print(f"Error: no se encontró {xlsx_path}")
        sys.exit(1)

    wb = openpyxl.load_workbook(xlsx_path)
    count = format_currency_columns(wb)
    
    # Guardar en el mismo archivo o con sufijo
    output = xlsx_path.with_stem(xlsx_path.stem + "_formatted")
    wb.save(output)
    wb.close()

    print(f"✓ {count} celdas formateadas → {output}")
