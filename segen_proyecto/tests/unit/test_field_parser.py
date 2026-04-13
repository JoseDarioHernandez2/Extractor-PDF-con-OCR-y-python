"""
Tests unitarios para FieldParser.
Verifica que los patrones regex extraigan correctamente los valores del texto.
"""
from pathlib import Path

import pytest

from segen.extractors.base_extractor import ExtractionResult
from segen.processors.field_parser import FieldParser


@pytest.fixture
def parser() -> FieldParser:
    return FieldParser()


@pytest.fixture
def sample_result() -> ExtractionResult:
    """Simula el texto extraído de un PDF real."""
    return ExtractionResult(
        pdf_path=Path("tests/fixtures/muestra.pdf"),
        raw_text="""
        [Página 1]
        Radicado: ABC-2024-00123
        Fecha: 15/03/2024
        Nombre: María Fernanda López Torres
        C.C. 52.123.456
        """,
        success=True,
        extractor_used="pdfplumber",
    )


def test_parser_extrae_radicado(parser, sample_result):
    record = parser.parse(sample_result)
    assert record.fields.get("radicado") == "ABC-2024-00123"


def test_parser_extrae_nombre(parser, sample_result):
    record = parser.parse(sample_result)
    nombre = record.fields.get("nombre")
    assert nombre is not None
    assert "María" in nombre or "Lopez" in nombre.replace("ó", "o")


def test_parser_extrae_fecha(parser, sample_result):
    from datetime import date
    record = parser.parse(sample_result)
    fecha = record.fields.get("fecha_documento")
    assert isinstance(fecha, date)
    assert fecha.year == 2024
    assert fecha.month == 3
    assert fecha.day == 15


def test_parser_campo_faltante_genera_warning(parser):
    """Si un campo requerido no está en el texto, debe generar una advertencia."""
    result = ExtractionResult(
        pdf_path=Path("tests/fixtures/vacio.pdf"),
        raw_text="Texto sin ningún campo relevante.",
        success=True,
        extractor_used="pdfplumber",
    )
    record = parser.parse(result)
    assert len(record.warnings) > 0
    assert any("radicado" in w.lower() for w in record.warnings)


def test_parser_texto_vacio_no_lanza_excepcion(parser):
    """El parser nunca debe lanzar excepción, aunque el texto esté vacío."""
    result = ExtractionResult(
        pdf_path=Path("tests/fixtures/en_blanco.pdf"),
        raw_text="",
        success=False,
    )
    record = parser.parse(result)
    assert record is not None
    assert all(v is None for v in record.fields.values())
