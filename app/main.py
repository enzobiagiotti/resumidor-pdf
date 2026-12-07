from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pypdf.errors import PdfReadError

from app.llm import summarize_text
from app.pdf import extract_text

MAX_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_CHARS = 100_000  # limite de texto enviado ao Gemini
STATIC_DIR = Path(__file__).parent.parent / "static"

app = FastAPI(title="Resumidor de PDF")


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/summarize")
async def summarize(file: UploadFile):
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

    resumo = await summarize_text(texto[:MAX_CHARS])
    return {"summary": resumo}
