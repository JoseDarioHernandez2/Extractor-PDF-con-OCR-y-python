# SEGEN — Extractor de Resoluciones de la Policía Nacional

Sistema de extracción automática de datos desde PDFs escaneados de resoluciones judiciales de la Secretaría General (SEGEN) de la Policía Nacional de Colombia. Utiliza OCR local con Tesseract para convertir las imágenes escaneadas en texto, parsea los campos estructurados y los escribe en un archivo Excel estandarizado.

**Versión:** 3.0  
**Entorno:** Windows 10/11 · Python 3.11+  
**Curso:** MINE009 — Externado University

---

## Qué hace

1. Recibe uno o más archivos PDF de resoluciones (escaneados como imagen, sin texto nativo).
2. Renderiza las páginas clave a imagen de alta resolución (400 DPI).
3. Preprocesa cada imagen: elimina resaltados de color (amarillo/rosa), binariza y limpia ruido.
4. Ejecuta OCR con Tesseract en español+inglés para extraer el texto.
5. Parsea 15 campos estructurados del texto OCR: resolución, demandante, juzgado, fechas, montos financieros, etc.
6. Escribe los datos en `extrac_segen.xlsx` con formato moneda en columnas financieras.

### Campos extraídos

| Columna | Campo | Fuente |
|---------|-------|--------|
| A | SOPORTE | (vacío) |
| B | RESOLUCIÓN NÚMERO | Nombre del archivo |
| C | OBJETO DE COMPROMISO | Nombre demandante + turno |
| D | TURNO | Nombre del archivo |
| E | DERECHO N° | Texto OCR (radicado judicial) |
| F | JUZGADO (número) | Texto OCR |
| G | DEPARTAMENTO | Texto OCR |
| H | NOMBRE DEMANDANTE | Texto OCR (nombre más largo encontrado) |
| I | JUZGADO (completo) | Texto OCR |
| J | FECHA SENTENCIA | Texto OCR |
| K | FECHA EJECUTORIA | Texto OCR |
| L | CAPITAL | Texto OCR · formato moneda |
| M | INTERESES | Texto OCR · formato moneda |
| N | SANIDAD | Texto OCR · formato moneda |
| O | COSTAS | Texto OCR · formato moneda ($0 si no existe) |
| P | TOTAL CAPITAL E INTERESES | Texto OCR · formato moneda |
| Q | TIME_OP | Tiempo de extracción en segundos |

---

## Requisitos previos

### 1. Python 3.11 o superior

Descarga desde [python.org/downloads](https://www.python.org/downloads/). Durante la instalación en Windows, **marca la casilla "Add Python to PATH"**. Verifica en terminal:

```
python --version
```

Si muestra `Python 3.11.x` o superior, está listo.

### 2. Tesseract OCR

Tesseract es el motor de reconocimiento óptico de caracteres. Es un programa aparte de Python que debe instalarse en el sistema operativo.

**Instalación en Windows:**

1. Descarga el instalador oficial desde: [github.com/UB-Mannheim/tesseract/wiki](https://github.com/UB-Mannheim/tesseract/wiki)
   - Busca el enlace más reciente de `tesseract-ocr-w64-setup-*.exe` (64 bits).
2. Ejecuta el instalador. En la pantalla de componentes, asegúrate de marcar:
   - **Additional language data → Spanish** (es obligatorio para este proyecto).
   - El idioma inglés viene incluido por defecto.
3. Ruta de instalación por defecto: `C:\Program Files\Tesseract-OCR\`.
4. **Agrega Tesseract al PATH del sistema** (si el instalador no lo hace automáticamente):
   - Busca "Variables de entorno" en el menú Inicio.
   - En "Variables del sistema", edita `Path` y agrega: `C:\Program Files\Tesseract-OCR\`
5. Verifica en terminal (cierra y abre una nueva):

```
tesseract --version
```

Debe mostrar algo como `tesseract v5.x.x`. Si da error, revisa el paso 4.

**Verificar que el idioma español esté instalado:**

```
tesseract --list-langs
```

Debe incluir `spa` en la lista. Si no aparece, descarga el archivo de idioma `spa.traineddata` desde [github.com/tesseract-ocr/tessdata](https://github.com/tesseract-ocr/tessdata) y cópialo a la carpeta `tessdata` dentro de la instalación de Tesseract (ejemplo: `C:\Program Files\Tesseract-OCR\tessdata\`).

---

## Instalación del proyecto

### Paso 1: Clonar o copiar el proyecto

Si tienes Git:
```
git clone <url-del-repositorio>
cd segen
```

Si no tienes Git, descarga el ZIP del proyecto y descomprímelo.

### Paso 2: Crear entorno virtual (recomendado)

```
python -m venv venv
```

Activar el entorno:

- **Windows CMD:**
  ```
  venv\Scripts\activate
  ```
- **Windows PowerShell:**
  ```
  venv\Scripts\Activate.ps1
  ```

Verás `(venv)` al inicio de la línea de comandos.

### Paso 3: Instalar dependencias

```
pip install -r requirements.txt
```

Si no existe `requirements.txt`, instala manualmente:

```
pip install PyMuPDF pytesseract Pillow numpy openpyxl loguru rich pydantic python-dateutil
```

### Paso 4: Configurar el dataset

Copia el archivo `extrac_segen.xlsx` a la carpeta de datos del proyecto:

```
copy extrac_segen.xlsx data\datasets\extrac_segen.xlsx
```

La ruta exacta depende de tu archivo `settings.py` o `.env`. Verifica que la variable `SEGEN_DATASET_PATH` apunte al archivo correcto.

---

## Estructura del proyecto

```
segen/
├── config/
│   ├── __init__.py
│   ├── field_map.py           # Mapa de campos: patrones regex → columnas Excel
│   └── settings.py            # Rutas, nombres de hoja, configuración general
├── extractors/
│   ├── __init__.py
│   ├── base_extractor.py      # Clase base abstracta para extractores
│   └── tesseract_extractor.py # OCR con Tesseract (v3.0: remoción resaltado, 400 DPI)
├── processors/
│   ├── __init__.py
│   └── field_parser.py        # Parser de campos (v7: nombre largo, montos robustos)
├── utils/
│   ├── __init__.py
│   └── excel_formatter.py     # Conversión montos colombianos → float + formato moneda
├── writers/
│   ├── __init__.py
│   └── excel_writer.py        # Escritor Excel (v4: formato moneda integrado)
├── main.py                    # Punto de entrada principal
└── data/
    ├── datasets/
    │   └── extrac_segen.xlsx   # Archivo Excel destino
    └── pdfs/                   # Carpeta donde colocar los PDFs a procesar
```

---

## Cómo ejecutar

### Desde VS Code

Abre la carpeta del proyecto, activa el entorno virtual en la terminal integrada y ejecuta:

```
python main.py
```

### Desde terminal pura (sin IDE)

1. Abre **CMD** o **PowerShell** (busca "cmd" en el menú Inicio).
2. Navega a la carpeta del proyecto:
   ```
   cd C:\Users\TuUsuario\ruta\al\proyecto\segen
   ```
3. Activa el entorno virtual:
   ```
   venv\Scripts\activate
   ```
4. Ejecuta:
   ```
   python main.py
   ```

### Procesar un PDF específico (si main.py lo permite)

```
python main.py --pdf "data/pdfs/RES_0001_DEL_16-01-2025_Turno_FDC-075-2024.pdf"
```

### Reformatear un Excel existente (standalone)

Si ya tienes un Excel con datos en formato texto y quieres aplicar formato moneda:

```
python -m segen.utils.excel_formatter data/datasets/extrac_segen.xlsx
```

---

## Flujo de procesamiento

```
PDF escaneado
    │
    ▼
┌─────────────────────────────┐
│  tesseract_extractor.py     │
│  • Renderiza páginas (400 DPI)
│  • Elimina resaltado color  │
│  • OCR Tesseract (spa+eng)  │
│  • PSM adaptativo (3 ó 4)   │
│  • Dual-pass si falla       │
└─────────────┬───────────────┘
              │ texto OCR
              ▼
┌─────────────────────────────┐
│  field_parser.py            │
│  • Extrae fechas (par)      │
│  • Bloque financiero        │
│    (última ocurrencia TOTAL) │
│  • SANIDAD desde paréntesis │
│  • Nombre más largo gana    │
│  • Campos por regex         │
└─────────────┬───────────────┘
              │ ParsedRecord
              ▼
┌─────────────────────────────┐
│  excel_writer.py            │
│  • Control duplicados       │
│  • Escritura atómica (tmp)  │
│  • Formato moneda en L-P    │
│  • Preview Rich en terminal │
└─────────────┬───────────────┘
              │
              ▼
        extrac_segen.xlsx
```

---

## Rendimiento

| Métrica | Valor típico |
|---------|-------------|
| Tiempo por PDF (11 págs) | ~55 segundos |
| Tiempo por PDF (45 págs) | ~80 segundos |
| DPI de renderizado | 400 (ajustable) |
| Páginas procesadas | Primeras 2 + últimas 5 |

El aumento de DPI de 300 a 400 incrementó el tiempo ~50%, pero fue necesario para capturar correctamente los montos financieros en recuadros resaltados. Si el tiempo es crítico, se puede reducir `RENDER_DPI` a 350 en `tesseract_extractor.py` con calidad similar.

---

## Solución de problemas comunes

**"tesseract is not installed or it's not in your PATH"**  
Tesseract no está en el PATH del sistema. Sigue las instrucciones de instalación del paso 2 de requisitos previos. Si lo instalaste pero no funciona, el extractor también busca automáticamente en `C:\Program Files\Tesseract-OCR\tesseract.exe`.

**"Dataset no encontrado"**  
El archivo `extrac_segen.xlsx` no está en la ruta configurada. Verifica `SEGEN_DATASET_PATH` en `.env` o `settings.py`.

**CAPITAL/INTERESES/SANIDAD aparecen vacíos**  
Posible cambio en la estructura del PDF. Verifica que el bloque "VALOR A CANCELAR AL SEÑOR..." aparezca en las últimas páginas. Ajusta `LAST_PAGES` en `tesseract_extractor.py` si es necesario.

**El nombre del demandante sale incompleto**  
El OCR puede perder letras en texto resaltado. El parser v7 busca el nombre en múltiples ubicaciones del documento y elige el más largo. Si persiste, revisa el texto OCR crudo en los logs (nivel DEBUG).

**"ModuleNotFoundError: No module named 'segen.utils.excel_formatter'"**  
Falta el archivo `__init__.py` en la carpeta `segen/utils/`. Créalo vacío:
```
type nul > segen\utils\__init__.py
```

---

## Historial de versiones

### v3.0 (actual)
- Nombre demandante: búsqueda en múltiples ubicaciones, nombre más largo gana.
- Formato moneda ($) en columnas financieras del Excel.
- Nuevo módulo `excel_formatter.py` en `segen/utils/`.
- `excel_writer.py` v4: integración de formato moneda en escritura.
- `field_map.py`: patrones ampliados para nombre desde VALOR A CANCELAR y CONSIDERANDO.

### v2.0
- Preprocesamiento de imagen: remoción de resaltado amarillo/rosa.
- DPI aumentado a 400, PSM adaptativo (3 para texto, 4 para tablas).
- Dual-pass OCR en páginas financieras.
- TOTAL CAPITAL E INTERESES: última ocurrencia (texto plano más confiable).
- SANIDAD: patrones escalonados con prioridad a texto en paréntesis.
- `_clean_amount`: normalización de confusión coma/punto del OCR.

### v1.0
- Extracción básica con Tesseract a 300 DPI.
- Parser v6 con ventana fija alrededor de ancla VALOR A CANCELAR.
- Escritura Excel simple sin formato.
