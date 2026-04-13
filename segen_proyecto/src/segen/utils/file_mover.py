"""
Gestión del ciclo de vida de los archivos PDF.
Mueve PDFs de sin_procesar/ a procesados/ tras escritura exitosa.
Incluye verificación de hash para integridad.
"""
import hashlib
import shutil
from pathlib import Path

from loguru import logger

from segen.config.settings import settings


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Hash SHA-256 del archivo para verificar integridad post-movimiento."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def move_to_processed(pdf_path: Path) -> Path:
    """
    Mueve pdf_path a la carpeta de procesados.
    Verifica integridad mediante SHA-256 antes y después del movimiento.
    Si ya existe un archivo con el mismo nombre, lo versiona con timestamp.

    Returns:
        Path de destino final.
    """
    dest_dir = settings.pdf_output_dir
    dest_path = dest_dir / pdf_path.name

    # ── Hash origen ───────────────────────────────────────────────────────────
    original_hash = compute_sha256(pdf_path)
    logger.debug(f"[mover] SHA-256 origen: {original_hash[:16]}… ({pdf_path.name})")

    # ── Evitar colisión de nombres ────────────────────────────────────────────
    if dest_path.exists():
        from datetime import datetime
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = dest_dir / f"{pdf_path.stem}_{ts}{pdf_path.suffix}"
        logger.warning(f"[mover] Nombre existente en procesados. Renombrando a: {dest_path.name}")

    # ── Mover ─────────────────────────────────────────────────────────────────
    shutil.move(str(pdf_path), dest_path)

    # ── Verificar integridad ──────────────────────────────────────────────────
    moved_hash = compute_sha256(dest_path)
    if original_hash != moved_hash:
        raise RuntimeError(
            f"¡Integridad comprometida! Hash cambió al mover {pdf_path.name}\n"
            f"  Origen:  {original_hash}\n"
            f"  Destino: {moved_hash}"
        )

    logger.success(f"[mover] PDF movido correctamente → procesados/{dest_path.name}")
    return dest_path
