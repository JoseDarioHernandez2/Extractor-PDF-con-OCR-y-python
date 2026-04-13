"""
Escritor Excel SEGEN v4.
- Sin backups permanentes: escribe a archivo temporal y renombra atomicamente.
- Append-only: nunca toca filas existentes.
- Col A (SOPORTE): almacena el nombre del PDF como identificador unico
  para control de duplicados y posicionamiento de filas.
- Escribe TIME_OP en columna Q (indice 16).
- Formato moneda ($) en columnas financieras: CAPITAL, INTERESES,
  SANIDAD, COSTAS, TOTAL CAPITAL E INTERESES.
"""
import os
import shutil
from datetime import datetime
from pathlib import Path

import openpyxl
from loguru import logger
from rich.console import Console
from rich.table import Table

from segen.config.field_map import FIELD_MAP
from segen.config.settings import settings
from segen.processors.field_parser import ParsedRecord
from segen.utils.excel_formatter import parse_colombian_amount, CURRENCY_FORMAT

console = Console()

# Columnas especiales (1-based para openpyxl)
COL_SOPORTE    = 1   # A — nombre del PDF (control duplicados + posición fila)
COL_FILENAME   = 0   # no va al Excel — es control interno
COL_TIME_OP    = 17  # Q (1-based=17) — segundos de extraccion
HEADER_ROW     = 1   # fila reservada para cabeceras

# Campos que se escriben como número con formato moneda
FINANCIAL_FIELDS = {
    "capital", "intereses", "sanidad", "costas", "total_capital_intereses",
}


class ExcelWriter:

    def write(self, record: ParsedRecord) -> bool:
        """
        Escribe un registro.
        Retorna True si se escribio, False si era duplicado.
        """
        dataset = settings.dataset_path

        if not dataset.exists():
            raise FileNotFoundError(
                f"Dataset no encontrado: {dataset}\n"
                "Copia extrac_segen.xlsx a data/datasets/ antes de continuar."
            )

        self._preview(record)

        # Archivo temporal para escritura segura
        tmp_path = dataset.with_suffix(".tmp.xlsx")

        try:
            wb = openpyxl.load_workbook(dataset)

            if settings.sheet_name not in wb.sheetnames:
                available = ", ".join(wb.sheetnames)
                raise ValueError(
                    f"Hoja '{settings.sheet_name}' no existe. "
                    f"Disponibles: {available} — ajusta SEGEN_SHEET_NAME en .env"
                )

            ws = wb[settings.sheet_name]

            # Control de duplicados por nombre de archivo en columna A
            if self._is_duplicate(ws, record.pdf_filename):
                logger.warning(f"[writer] Duplicado omitido: {record.pdf_filename}")
                return False

            next_row = self._next_data_row(ws)
            logger.info(f"[writer] Escribiendo en fila {next_row}")

            # Col A: SOPORTE — almacena el nombre del archivo PDF como
            # identificador único. Es ESENCIAL para:
            #   1. _is_duplicate(): detectar si el PDF ya fue procesado
            #   2. _next_data_row(): encontrar la siguiente fila vacía
            ws.cell(row=next_row, column=COL_SOPORTE, value=record.pdf_filename)

            # Campos del field_map
            for field_name, spec in FIELD_MAP.items():
                value = record.fields.get(field_name)
                col_idx = spec.excel_col + 1  # 0-based -> 1-based
                cell = ws.cell(row=next_row, column=col_idx)

                if field_name in FINANCIAL_FIELDS and value is not None:
                    # Convertir monto colombiano ("11.799.041,48") a float
                    # y aplicar formato moneda
                    numeric = parse_colombian_amount(value)
                    cell.value = numeric if numeric is not None else value
                    cell.number_format = CURRENCY_FORMAT
                else:
                    cell.value = value

            # Col Q: TIME_OP en segundos (redondeado a 1 decimal)
            ws.cell(
                row=next_row,
                column=COL_TIME_OP,
                value=round(record.time_op, 1),
            )

            # Guardar a temporal primero
            wb.save(tmp_path)

            # Reemplazar el archivo final de forma atomica
            os.replace(tmp_path, dataset)

            logger.success(
                f"[writer] Fila {next_row} guardada: {record.pdf_filename} "
                f"({record.time_op:.1f}s)"
            )
            return True

        except Exception as exc:
            # Limpiar temporal si fallo
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            logger.error(f"[writer] Error al escribir: {exc}")
            raise

    # ─────────────────────────────────────────────────────────────────────────

    def _preview(self, record: ParsedRecord) -> None:
        t = Table(
            title=f"Extraccion: {record.pdf_filename}  ({record.time_op:.1f}s)",
            show_lines=True,
        )
        t.add_column("Campo", style="cyan", no_wrap=True)
        t.add_column("Valor extraido", style="white")
        t.add_column("Col.", style="dim", justify="center")

        for field_name, spec in FIELD_MAP.items():
            valor = record.fields.get(field_name)
            col_letra = chr(ord('A') + spec.excel_col)
            estado = str(valor) if valor is not None else "[red]NO ENCONTRADO[/red]"
            t.add_row(field_name, estado, col_letra)

        t.add_row("time_op", f"{record.time_op:.1f}s", "Q")
        console.print(t)

        if record.warnings:
            console.print(f"[yellow]⚠ {len(record.warnings)} advertencia(s):[/yellow]")
            for w in record.warnings:
                console.print(f"  · [yellow]{w}[/yellow]")

    def _is_duplicate(self, ws, filename: str) -> bool:
        """Busca el nombre del archivo en columna A (soporte = control interno)."""
        for row in ws.iter_rows(
            min_row=HEADER_ROW + 1,
            min_col=COL_SOPORTE,
            max_col=COL_SOPORTE,
            values_only=True,
        ):
            if row[0] == filename:
                return True
        return False

    def _next_data_row(self, ws) -> int:
        for row_idx in range(HEADER_ROW + 1, ws.max_row + 2):
            if ws.cell(row=row_idx, column=COL_SOPORTE).value is None:
                return row_idx
        return ws.max_row + 1
