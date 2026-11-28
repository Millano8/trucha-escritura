"""Manejo de PDFs subidos y generación de portadas."""
import re
import secrets
import unicodedata
from pathlib import Path

from fastapi import UploadFile

from .templating import BASE_DIR

PDF_DIR = BASE_DIR / "static" / "pdfs"
COVER_DIR = BASE_DIR / "static" / "covers"
PDF_DIR.mkdir(parents=True, exist_ok=True)
COVER_DIR.mkdir(parents=True, exist_ok=True)


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


async def save_pdf(upload: UploadFile | None) -> str | None:
    """Guarda un PDF subido y devuelve su nombre de archivo, o None si no se subió nada."""
    if not upload or not upload.filename:
        return None
    if not upload.filename.lower().endswith(".pdf"):
        raise ValueError("El archivo tiene que ser un PDF.")
    data = await upload.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("El archivo no parece ser un PDF válido.")
    name = f"{slugify(Path(upload.filename).stem)}-{secrets.token_hex(3)}.pdf"
    (PDF_DIR / name).write_bytes(data)
    return name


def make_cover(pdf_name: str) -> str:
    """Renderiza la primera página del PDF como JPG. Devuelve '' si no se puede."""
    try:
        import fitz  # PyMuPDF, opcional
    except ImportError:
        return ""
    try:
        cover_name = Path(pdf_name).stem + ".jpg"
        with fitz.open(PDF_DIR / pdf_name) as doc:
            page = doc[0]
            zoom = 600 / max(page.rect.width, 1)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            pix.save(COVER_DIR / cover_name, jpg_quality=82)
        return cover_name
    except Exception:
        return ""
