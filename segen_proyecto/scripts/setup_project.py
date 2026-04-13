#!/usr/bin/env python3
"""
scripts/setup_project.py
Ejecutar UNA SOLA VEZ después de clonar el repositorio.
Verifica el entorno, crea .env desde .env.example y valida dependencias.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def check_python():
    major, minor = sys.version_info[:2]
    if (major, minor) < (3, 11):
        print(f"✗ Python 3.11+ requerido. Versión actual: {major}.{minor}")
        sys.exit(1)
    print(f"✔ Python {major}.{minor}")


def check_poetry():
    if not shutil.which("poetry"):
        print("✗ Poetry no encontrado.")
        print("  Instala desde: https://python-poetry.org/docs/")
        sys.exit(1)
    result = subprocess.run(["poetry", "--version"], capture_output=True, text=True)
    print(f"✔ {result.stdout.strip()}")


def create_env():
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"
    if env_file.exists():
        print("✔ .env ya existe — no se sobreescribe")
    else:
        shutil.copy(example, env_file)
        print("✔ .env creado desde .env.example — edítalo con tus rutas")


def create_gitkeeps():
    """Asegura que las carpetas de datos existan en el repo."""
    dirs = [
        ROOT / "data" / "pdfs" / "sin_procesar",
        ROOT / "data" / "pdfs" / "procesados",
        ROOT / "data" / "datasets",
        ROOT / "logs",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        gitkeep = d / ".gitkeep"
        gitkeep.touch()
    print("✔ Carpetas de datos creadas")


def install_deps():
    print("\nInstalando dependencias con Poetry...")
    subprocess.run(["poetry", "install"], check=True, cwd=ROOT)
    print("✔ Dependencias instaladas")


def setup_precommit():
    precommit = shutil.which("pre-commit")
    if precommit:
        subprocess.run(["poetry", "run", "pre-commit", "install"], check=True, cwd=ROOT)
        print("✔ pre-commit instalado")
    else:
        print("· pre-commit omitido (no instalado globalmente)")


def main():
    print("══ Setup SEGEN ══\n")
    check_python()
    check_poetry()
    create_env()
    create_gitkeeps()
    install_deps()
    setup_precommit()
    print("\n✔ Setup completo.")
    print("\nPróximos pasos:")
    print("  1. Edita .env con tus rutas reales")
    print("  2. Edita src/segen/config/field_map.py con tus campos B1, B2...")
    print("  3. Copia extrac_segen.xlsx → data/datasets/")
    print("  4. Coloca PDFs en data/pdfs/sin_procesar/")
    print("  5. Ejecuta: poetry run segen run")


if __name__ == "__main__":
    main()
