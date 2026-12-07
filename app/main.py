from fastapi import FastAPI, UploadFile

from app.llm import summarize_text
from app.pdf import extract_text

app = FastAPI(title="Resumidor de PDF")


@app.post("/summarize")
async def summarize(file: UploadFile):
    file_bytes = await file.read()
    texto = extract_text(file_bytes)
    resumo = await summarize_text(texto)
    return {"summary": resumo}
