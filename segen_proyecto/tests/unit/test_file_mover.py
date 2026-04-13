"""
Tests unitarios para file_mover.
Verifica integridad SHA-256 y manejo de nombres duplicados.
"""
from pathlib import Path

import pytest

from segen.utils.file_mover import compute_sha256, move_to_processed


@pytest.fixture
def tmp_pdf(tmp_path: Path) -> Path:
    """Crea un archivo PDF falso para pruebas."""
    pdf = tmp_path / "sin_procesar" / "prueba.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.4 contenido de prueba para hash")
    return pdf


@pytest.fixture
def patch_settings(tmp_path: Path, monkeypatch):
    dest = tmp_path / "procesados"
    dest.mkdir(parents=True)
    from segen.config import settings as sm
    monkeypatch.setattr(sm.settings, "pdf_output_dir", dest)
    return dest


def test_mover_archivo_correctamente(tmp_pdf, patch_settings):
    dest = move_to_processed(tmp_pdf)
    assert dest.exists()
    assert not tmp_pdf.exists()
    assert dest.name == "prueba.pdf"


def test_hash_es_consistente(tmp_pdf):
    h1 = compute_sha256(tmp_pdf)
    h2 = compute_sha256(tmp_pdf)
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 = 64 hex chars


def test_renombra_si_existe_destino(tmp_pdf, patch_settings):
    # Pre-crear archivo con mismo nombre en destino
    (patch_settings / "prueba.pdf").write_bytes(b"otro contenido")
    dest = move_to_processed(tmp_pdf)
    assert dest.exists()
    assert dest.name != "prueba.pdf"  # debe tener timestamp
    assert "prueba" in dest.name
