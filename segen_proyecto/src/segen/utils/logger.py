"""
Configuración centralizada de logging con Loguru.
Genera: consola enriquecida + archivo rotado + audit trail JSON.
"""
import sys
from pathlib import Path

from loguru import logger

from segen.config.settings import settings


def setup_logging() -> None:
    """
    Configura todos los sinks de Loguru.
    Llamar una sola vez al inicio de la aplicación.
    """
    logger.remove()  # Eliminar sink por defecto

    log_dir: Path = settings.log_dir
    retention = f"{settings.log_retention_days} days"

    # ── Consola (rich, solo INFO+) ────────────────────────────────────────────
    logger.add(
        sys.stderr,
        level=settings.log_level,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> — "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # ── Archivo rotado (todos los niveles) ────────────────────────────────────
    logger.add(
        log_dir / "segen_{time:YYYY-MM-DD}.log",
        level="DEBUG",
        rotation="00:00",          # nuevo archivo cada día
        retention=retention,
        compression="zip",
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} — {message}",
    )

    # ── Audit trail JSON (solo SUCCESS e INFO críticos) ───────────────────────
    logger.add(
        log_dir / "audit_trail.jsonl",
        level="INFO",
        serialize=True,            # JSON estructurado
        rotation="50 MB",
        retention=retention,
        filter=lambda record: record["level"].name in {"INFO", "SUCCESS", "WARNING", "ERROR"},
        encoding="utf-8",
    )

    logger.info("Logging SEGEN inicializado.")
