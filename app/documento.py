"""Transforma o arquivo enviado em algo que o Gemini consegue ler: texto e anexos (PDF ou imagens)."""

import io
import zipfile
from dataclasses import dataclass, field

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

PDF = "application/pdf"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

MAX_PAGINAS = 50  # cada página vira imagem para o Gemini, então limitamos para proteger a cota
MAX_IMAGENS = 20  # mesmo motivo, para as imagens dos slides


class ArquivoInvalido(Exception):
    """O arquivo não abre (corrompido ou não é do tipo que diz ser)."""


class ArquivoGrandeDemais(Exception):
    """O arquivo passa dos limites de páginas."""


@dataclass
class Documento:
    texto: str = ""
    anexos: list[tuple[bytes, str]] = field(default_factory=list)  # (conteúdo, tipo MIME)

    def esta_vazio(self) -> bool:
        return not self.texto.strip() and not self.anexos


def ler_pdf(file_bytes: bytes) -> Documento:
    """O PDF vai inteiro para o Gemini, que lê texto, imagens e páginas escaneadas."""
    try:
        paginas = len(PdfReader(io.BytesIO(file_bytes)).pages)
    except PdfReadError as erro:
        raise ArquivoInvalido from erro

    if paginas > MAX_PAGINAS:
        raise ArquivoGrandeDemais
    return Documento(anexos=[(file_bytes, PDF)])


def ler_pptx(file_bytes: bytes) -> Documento:
    """Extrai o texto, as anotações e as imagens de cada slide."""
    try:
        apresentacao = Presentation(io.BytesIO(file_bytes))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError) as erro:
        raise ArquivoInvalido from erro

    blocos: list[str] = []
    imagens: list[tuple[bytes, str]] = []

    for numero, slide in enumerate(apresentacao.slides, start=1):
        textos = []
        for shape in _todas_as_formas(slide.shapes):
            if shape.has_text_frame and shape.text_frame.text.strip():
                textos.append(shape.text_frame.text.strip())
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE and len(imagens) < MAX_IMAGENS:
                imagens.append((shape.image.blob, shape.image.content_type))

        if slide.has_notes_slide:
            notas = slide.notes_slide.notes_text_frame.text.strip()
            if notas:
                textos.append(f"Anotações do apresentador: {notas}")

        if textos:
            blocos.append(f"Slide {numero}:\n" + "\n".join(textos))

    return Documento(texto="\n\n".join(blocos), anexos=imagens)


def _todas_as_formas(shapes):
    """Percorre as formas do slide, entrando também nos grupos (formas dentro de formas)."""
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _todas_as_formas(shape.shapes)
        else:
            yield shape
