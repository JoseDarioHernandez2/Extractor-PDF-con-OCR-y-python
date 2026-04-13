"""
Tests unitarios para ExcelWriter.
Usa un Excel temporal para no tocar el dataset real.
"""
from datetime import date
from pathlib import Path

import openpyxl
import pytest

from segen.processors.field_parser import ParsedRecord
from segen.writers.excel_writer import ExcelWriter


@pytest.fixture
def tmp_excel(tmp_path: Path, monkeypatch) -> Path:
    """Crea un Excel temporal con cabeceras y un registro inicial."""
    excel_path = tmp_path / "extrac_segen.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    # Fila de cabecera
    ws.cell(row=1, column=1, value="PDF_Filename")
    ws.cell(row=1, column=2, value="radicado")
    ws.cell(row=1, column=3, value="fecha_documento")
    ws.cell(row=1, column=4, value="nombre")
    # Registro previo (para test de duplicados)
    ws.cell(row=2, column=1, value="ya_procesado.pdf")
    ws.cell(row=2, column=2, value="PREV-2024-001")
    wb.save(excel_path)

    # Redirigir settings al excel temporal
    from segen.config import settings as settings_module
    monkeypatch.setattr(settings_module.settings, "dataset_path", excel_path)
    monkeypatch.setattr(settings_module.settings, "sheet_name", "Hoja1")

    return excel_path


@pytest.fixture
def sample_record() -> ParsedRecord:
    return ParsedRecord(
        pdf_filename="nuevo_doc.pdf",
        fields={
            "radicado": "TEST-2024-999",
            "fecha_documento": date(2024, 6, 1),
            "nombre": "Juan Pérez",
            "documento": "1.234.567",
        },
    )


def test_writer_agrega_nuevo_registro(tmp_excel, sample_record):
    writer = ExcelWriter()
    written = writer.write(sample_record)
    assert written is True

    wb = openpyxl.load_workbook(tmp_excel)
    ws = wb["Hoja1"]
    # Fila 3 debe tener el nuevo registro
    assert ws.cell(row=3, column=1).value == "nuevo_doc.pdf"


def test_writer_rechaza_duplicado(tmp_excel):
    """Un PDF ya procesado no debe escribirse dos veces."""
    record = ParsedRecord(
        pdf_filename="ya_procesado.pdf",
        fields={"radicado": "PREV-2024-001", "fecha_documento": None, "nombre": None, "documento": None},
    )
    writer = ExcelWriter()
    written = writer.write(record)
    assert written is False

    # El Excel debe seguir teniendo solo 2 filas (cabecera + 1 registro)
    wb = openpyxl.load_workbook(tmp_excel)
    ws = wb["Hoja1"]
    assert ws.max_row == 2


def test_writer_crea_backup(tmp_excel, sample_record, tmp_path):
    writer = ExcelWriter()
    writer.write(sample_record)
    backups = list(tmp_path.glob("*_backup_*.xlsx"))
    assert len(backups) == 1


def test_writer_falla_si_excel_no_existe(tmp_path, sample_record, monkeypatch):
    from segen.config import settings as settings_module
    monkeypatch.setattr(settings_module.settings, "dataset_path", tmp_path / "inexistente.xlsx")
    writer = ExcelWriter()
    with pytest.raises(FileNotFoundError):
        writer.write(sample_record)
