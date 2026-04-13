import fitz
import pytesseract
from PIL import Image
import io

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

doc = fitz.open('data/pdfs/sin_procesar/RES 0001 DEL 16-01-2025 Turno FDC-075-2024.pdf')
page = doc[0]
mat = fitz.Matrix(2, 2)
pix = page.get_pixmap(matrix=mat)
img = Image.open(io.BytesIO(pix.tobytes('png')))
texto = pytesseract.image_to_string(img, lang='spa')
print(texto[:3000])
doc.close()