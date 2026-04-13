"""
Configuración centralizada del proyecto SEGEN.
Todas las rutas y parámetros se leen desde variables de entorno o .env
"""
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SegenSettings(BaseSettings):
    """
    Configuración inmutable cargada desde .env o variables de entorno.
    Pydantic valida tipos automáticamente.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEGEN_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Rutas ────────────────────────────────────────────────────────────────────
    pdf_input_dir: Path = Path("data/pdfs/sin_procesar")
    pdf_output_dir: Path = Path("data/pdfs/procesados")
    dataset_path: Path = Path("data/datasets/extrac_segen.xlsx")

    # ── Excel ─────────────────────────────────────────────────────────────────────
    sheet_name: str = "Hoja1"
    start_column_index: int = 1  # 0-based; columna B = 1

    # ── Extracción ────────────────────────────────────────────────────────────────
    extractor_strategy: str = "auto"  # "pdfplumber" | "camelot" | "pymupdf" | "auto"
    enable_ocr_fallback: bool = False

    # ── Logging ───────────────────────────────────────────────────────────────────
    log_level: str = "INFO"
    log_dir: Path = Path("logs")
    log_retention_days: int = 30

    @field_validator("pdf_input_dir", "pdf_output_dir", "log_dir", mode="after")
    @classmethod
    def ensure_dirs_exist(cls, v: Path) -> Path:
        v.mkdir(parents=True, exist_ok=True)
        return v

    @field_validator("dataset_path", mode="after")
    @classmethod
    def ensure_dataset_parent(cls, v: Path) -> Path:
        v.parent.mkdir(parents=True, exist_ok=True)
        return v


# Instancia singleton — importar desde aquí en toda la app
settings = SegenSettings()
