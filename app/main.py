from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from google.genai import errors as gemini_errors
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.documento import (
    PDF,
    PPTX,
    ArquivoGrandeDemais,
    ArquivoInvalido,
    ler_pdf,
    ler_pptx,
)
from app.llm import SemConteudo, summarize_document

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_CHARS = 100_000  # limite de texto enviado ao Gemini
LEITORES = {PDF: ler_pdf, PPTX: ler_pptx}
STATIC_DIR = Path(__file__).parent.parent / "static"

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title="Resumidor de PDF")
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def limite_excedido(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Você atingiu o limite de resumos por agora. Tente de novo mais tarde."},
    )


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/summarize")
@limiter.limit("5/minute;20/day")
async def summarize(request: Request, file: UploadFile):
    tipo = _tipo_do_arquivo(file)
    if tipo is None:
        raise HTTPException(status_code=415, detail="Envie um arquivo PDF ou PowerPoint (.pptx).")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_BYTES:
        raise HTTPException(
            status_code=413, detail="O arquivo passa de 10 MB. Envie um arquivo menor."
        )

    try:
        documento = LEITORES[tipo](file_bytes)
    except ArquivoInvalido:
        raise HTTPException(
            status_code=400,
            detail="Não consegui abrir esse arquivo. Ele pode estar corrompido.",
        )
    except ArquivoGrandeDemais:
        raise HTTPException(
            status_code=413, detail="O PDF tem páginas demais. O limite é 50 páginas."
        )

    if documento.esta_vazio():
        raise HTTPException(
            status_code=422, detail="Não encontrei texto nem imagens nesse arquivo."
        )

    documento.texto = documento.texto[:MAX_CHARS]

    try:
        resumo = await summarize_document(documento)
    except SemConteudo:
        raise HTTPException(
            status_code=422,
            detail="Não encontrei conteúdo legível nesse arquivo, nem nas imagens.",
        )
    except gemini_errors.APIError as erro:
        if erro.code == 429:
            raise HTTPException(
                status_code=503,
                detail="Muita gente usando agora. Tente de novo em alguns minutos.",
            )
        raise HTTPException(
            status_code=502,
            detail="O serviço de IA não respondeu. Tente de novo em instantes.",
        )

    return {"summary": resumo}


def _tipo_do_arquivo(file: UploadFile) -> str | None:
    """Descobre o tipo pelo content type e, se o navegador não informar, pela extensão."""
    if file.content_type in LEITORES:
        return file.content_type
    nome = (file.filename or "").lower()
    if nome.endswith(".pdf"):
        return PDF
    if nome.endswith(".pptx"):
        return PPTX
    return None
