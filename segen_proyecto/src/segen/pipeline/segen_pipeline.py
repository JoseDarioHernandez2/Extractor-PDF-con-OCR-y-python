"""
Pipeline principal SEGEN v3.
- Mide tiempo de extraccion por archivo e inyecta time_op en el record.
- Modo dry_run: muestra extraccion sin escribir ni mover nada.
"""
import time
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from segen.config.settings import settings
from segen.extractors.extractor_factory import ExtractorFactory
from segen.processors.field_parser import FieldParser
from segen.utils.file_mover import move_to_processed
from segen.writers.excel_writer import ExcelWriter

console = Console()


@dataclass
class PipelineReport:
    total: int = 0
    processed: int = 0
    skipped_duplicate: int = 0
    failed: int = 0
    dry_run: bool = False

    @property
    def success_rate(self) -> float:
        return (self.processed / self.total * 100) if self.total else 0.0


class SegenPipeline:

    def __init__(self) -> None:
        self._extractor = ExtractorFactory()
        self._parser    = FieldParser()
        self._writer    = ExcelWriter()

    def run_all(self, dry_run: bool = False) -> PipelineReport:
        pdfs = sorted(settings.pdf_input_dir.glob("*.pdf"))

        if not pdfs:
            console.print(f"[yellow]No hay PDFs en {settings.pdf_input_dir}[/yellow]")
            return PipelineReport()

        modo = "[yellow]SIMULACION (dry-run)[/yellow]" if dry_run else "[green]PRODUCCION[/green]"
        console.print(f"\n[bold cyan]SEGEN Pipeline[/bold cyan] · {len(pdfs)} PDF(s) · Modo: {modo}\n")

        report = PipelineReport(total=len(pdfs), dry_run=dry_run)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Procesando...", total=len(pdfs))

            for pdf in pdfs:
                progress.update(task, description=f"[cyan]{pdf.name}[/cyan]")
                result = self.run_single(pdf, dry_run=dry_run)

                if result == "processed":
                    report.processed += 1
                elif result == "duplicate":
                    report.skipped_duplicate += 1
                else:
                    report.failed += 1

                progress.advance(task)

        self._print_report(report)
        return report

    def run_single(self, pdf_path: Path, dry_run: bool = False) -> str:
        logger.info(f"== {'[DRY-RUN] ' if dry_run else ''}Iniciando: {pdf_path.name} ==")
        t_start = time.time()

        try:
            # 1 — Extraccion
            extraction = self._extractor.extract(pdf_path)
            if not extraction.success or not extraction.has_text:
                console.print(f"[red]Sin texto extraible:[/red] {pdf_path.name}")
                logger.error(f"Extraccion fallida: {pdf_path.name} — {extraction.errors}")
                return "error"

            # 2 — Parseo
            record = self._parser.parse(extraction)

            # 3 — Inyectar tiempo de extraccion
            record.time_op = round(time.time() - t_start, 1)

            if dry_run:
                self._writer._preview(record)
                console.print("[yellow]  dry-run: nada fue escrito ni movido[/yellow]\n")
                return "processed"

            # 4 — Escritura en Excel
            written = self._writer.write(record)
            if not written:
                return "duplicate"

            # 5 — Mover PDF (solo si escritura fue exitosa)
            move_to_processed(pdf_path)

            logger.success(f"Completado: {pdf_path.name} ({record.time_op}s)")
            return "processed"

        except Exception as exc:
            logger.exception(f"Error inesperado en {pdf_path.name}: {exc}")
            console.print(f"[red]Error:[/red] {pdf_path.name}\n  {exc}")
            return "error"

    def _print_report(self, report: PipelineReport) -> None:
        console.print()
        console.rule("[bold]Resumen SEGEN")
        if report.dry_run:
            console.print("  [yellow]Modo dry-run — ningun archivo fue modificado[/yellow]")
        console.print(f"  Total PDFs          : [white]{report.total}[/white]")
        console.print(f"  Procesados          : [green]{report.processed}[/green]")
        console.print(f"  Duplicados omitidos : [yellow]{report.skipped_duplicate}[/yellow]")
        console.print(f"  Fallidos            : [red]{report.failed}[/red]")
        console.print(f"  Tasa de exito       : [cyan]{report.success_rate:.1f}%[/cyan]")
        console.rule()
