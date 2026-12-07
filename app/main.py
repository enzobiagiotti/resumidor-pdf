from pathlib import Path

from fastapi import FastAPI, UploadFile
from fastapi.responses import FileResponse

from app.llm import summarize_text
from app.pdf import extract_text

app = FastAPI(title="Resumidor de PDF")
STATIC_DIR = Path(__file__).parent.parent / "static"


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/summarize")
async def summarize(file: UploadFile):
    file_bytes = await file.read()
    texto = extract_text(file_bytes)
    resumo = await summarize_text(texto)
    return {"summary": resumo}
