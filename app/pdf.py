import io

from pypdf import PdfReader


def extract_text(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))

    paginas = []
    for page in reader.pages:
        texto = page.extract_text()
        paginas.append(texto or "")

    return "\n".join(paginas)
