"""Convierte un archivo en una lista de páginas con texto.

Cada página de un PDF se decide por separado: si trae texto digital se lee
aquí mismo; si parece escaneada, se convierte en imagen y la lee Gemini.
"""

import io
from collections.abc import Iterator
from dataclasses import dataclass

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdfium2.raw import FPDF_PAGEOBJ_IMAGE

from app.transcripcion import transcribir

MIN_LETRAS = 30  # con menos, quizá el texto sea solo un sello o un número
MAX_AREA_IMAGEN = 0.5  # una imagen que cubre más de media página: es un escaneo
MAX_LADO = 2500  # píxeles; suficiente para leer letra a mano


@dataclass
class Pagina:
    numero: int
    texto: str
    metodo: str  # "digital" o "gemini"


def detectar_tipo(contenido: bytes) -> str | None:
    """Reconoce el formato por sus primeros bytes; la extensión puede mentir."""
    if contenido.startswith(b"%PDF-"):
        return "application/pdf"
    if contenido.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def extraer(contenido: bytes, tipo_mime: str, ya_hechas: set[int]) -> Iterator[Pagina]:
    """Entrega las páginas una a una (`yield`), saltando las ya extraídas."""
    if tipo_mime == "application/pdf":
        yield from _extraer_pdf(contenido, ya_hechas)
    elif 1 not in ya_hechas:
        yield Pagina(1, _transcribir_imagen(Image.open(io.BytesIO(contenido))), "gemini")


def _extraer_pdf(contenido: bytes, ya_hechas: set[int]) -> Iterator[Pagina]:
    with pdfium.PdfDocument(contenido) as pdf:
        for indice in range(len(pdf)):
            if indice + 1 in ya_hechas:
                continue
            pagina = pdf[indice]
            texto = pagina.get_textpage().get_text_bounded().strip()
            if len(texto) >= MIN_LETRAS and not _parece_escaneo(pagina):
                yield Pagina(indice + 1, texto, "digital")
            else:
                # El PDF mide en puntos (72 por pulgada): escala 200/72 = 200 ppp.
                escala = min(200 / 72, MAX_LADO / max(pagina.get_size()))
                imagen = pagina.render(scale=escala).to_pil()
                yield Pagina(indice + 1, _transcribir_imagen(imagen), "gemini")


def _parece_escaneo(pagina: pdfium.PdfPage) -> bool:
    ancho, alto = pagina.get_size()
    for objeto in pagina.get_objects(filter=[FPDF_PAGEOBJ_IMAGE]):
        izquierda, abajo, derecha, arriba = objeto.get_bounds()
        if (derecha - izquierda) * (arriba - abajo) > MAX_AREA_IMAGEN * ancho * alto:
            return True
    return False


def _transcribir_imagen(imagen: Image.Image) -> str:
    # Los celulares guardan la foto acostada más una nota "gírame" (EXIF).
    imagen = ImageOps.exif_transpose(imagen).convert("RGB")
    imagen.thumbnail((MAX_LADO, MAX_LADO))  # reduce si es enorme; nunca agranda
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=90)
    return transcribir(salida.getvalue(), "image/jpeg")
