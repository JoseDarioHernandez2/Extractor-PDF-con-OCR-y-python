"""
CLI principal de SEGEN.
Comandos:
  segen run             -> procesa todos los PDFs (escribe + mueve)
  segen run --dry-run   -> muestra extraccion sin tocar nada
  segen run-one <path>  -> procesa un PDF especifico
  segen status          -> muestra estado de carpetas y dataset
"""
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from segen.config.settings import settings
from segen.utils.logger import setup_logging

app = typer.Typer(
    name="segen",
    help="SEGEN — Extraccion de sentencias judiciales a Excel",
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()


@app.callback()
def main_callback() -> None:
    setup_logging()


@app.command()
def run(
    dry_run: bool = typer.Option(
        False, "--dry-run",
        help="Solo muestra la extraccion sin escribir ni mover archivos",
    )
) -> None:
    """Procesa todos los PDFs en sin_procesar/."""
    from segen.pipeline.segen_pipeline import SegenPipeline
    pipeline = SegenPipeline()
    report = pipeline.run_all(dry_run=dry_run)
    raise typer.Exit(code=0 if report.failed == 0 else 1)


@app.command("run-one")
def run_one(
    pdf_path: Path = typer.Argument(..., help="Ruta al PDF a procesar"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Solo muestra, no escribe"),
) -> None:
    """Procesa un PDF especifico."""
    if not pdf_path.exists():
        console.print(f"[red]Archivo no encontrado:[/red] {pdf_path}")
        raise typer.Exit(code=1)

    from segen.pipeline.segen_pipeline import SegenPipeline
    pipeline = SegenPipeline()
    result = pipeline.run_single(pdf_path, dry_run=dry_run)
    raise typer.Exit(code=0 if result in ("processed", "duplicate") else 1)


@app.command()
def status() -> None:
    """Muestra el estado actual del sistema."""
    sin_procesar = list(settings.pdf_input_dir.glob("*.pdf"))
    procesados   = list(settings.pdf_output_dir.glob("*.pdf"))
    dataset_ok   = settings.dataset_path.exists()

    t = Table(title="Estado SEGEN", header_style="bold cyan")
    t.add_column("Elemento", style="dim")
    t.add_column("Estado")

    t.add_row("PDFs sin procesar", f"[yellow]{len(sin_procesar)} archivo(s)[/yellow]")
    t.add_row("PDFs procesados",   f"[green]{len(procesados)} archivo(s)[/green]")
    t.add_row(
        "Dataset Excel",
        f"[green]{settings.dataset_path}[/green]" if dataset_ok
        else "[red]NO ENCONTRADO — copia extrac_segen.xlsx a data/datasets/[/red]",
    )
    console.print(t)

    if sin_procesar:
        console.print("\n[yellow]PDFs pendientes:[/yellow]")
        for p in sin_procesar:
            console.print(f"  · {p.name}")

    if not dataset_ok:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
