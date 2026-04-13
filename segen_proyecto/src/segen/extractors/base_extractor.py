"""
Interfaz base para extractores de PDF.
Todos los extractores concretos deben heredar de BaseExtractor.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ExtractionResult:
    """Resultado estructurado de una extracción de PDF."""
    pdf_path: Path
    raw_text: str = ""
    tables: list[list[list[str]]] = field(default_factory=list)  # [tabla][fila][celda]
    metadata: dict = field(default_factory=dict)
    success: bool = True
    errors: list[str] = field(default_factory=list)
    extractor_used: str = ""

    @property
    def has_text(self) -> bool:
        return bool(self.raw_text.strip())

    @property
    def has_tables(self) -> bool:
        return bool(self.tables)


class BaseExtractor(ABC):
    """
    Contrato que deben cumplir todos los extractores.
    Permite intercambiarlos sin cambiar el pipeline.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Identificador del extractor."""

    @abstractmethod
    def can_handle(self, pdf_path: Path) -> bool:
        """
        Evalúa si este extractor puede procesar el PDF dado.
        Útil para selección automática de estrategia.
        """

    @abstractmethod
    def extract(self, pdf_path: Path) -> ExtractionResult:
        """
        Extrae texto y tablas del PDF.
        Nunca debe lanzar excepciones no controladas;
        encapsula los errores en ExtractionResult.errors.
        """
