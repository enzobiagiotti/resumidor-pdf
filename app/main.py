from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from google.genai import errors as gemini_errors
from pypdf.errors import PdfReadError
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.llm import summarize_text
from app.pdf import extract_text

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_CHARS = 100_000  # limite de texto enviado ao Gemini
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
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Envie um arquivo PDF.")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_BYTES:
        raise HTTPException(
            status_code=413, detail="O PDF passa de 10 MB. Envie um arquivo menor."
        )

    try:
        texto = extract_text(file_bytes)
    except PdfReadError:
        raise HTTPException(
            status_code=400,
            detail="Não consegui abrir esse PDF. Ele pode estar corrompido.",
        )

    if not texto.strip():
        raise HTTPException(
            status_code=422,
            detail="Não encontrei texto nesse PDF. Ele parece ser escaneado (só imagens).",
        )

    try:
        resumo = await summarize_text(texto[:MAX_CHARS])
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
