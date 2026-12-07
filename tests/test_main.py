import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app import main
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
client = TestClient(app)


def pdf_em_branco() -> bytes:
    """Cria na memória um PDF de uma página sem nenhum texto (igual a um escaneado)."""
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@pytest.fixture
def gemini_falso(monkeypatch):
    """Troca o summarize_text por uma versão falsa: sem rede, sem custo, sempre igual."""
    chamadas = []

    async def resumo_falso(texto: str) -> str:
        chamadas.append(texto)
        return "Resumo de teste.\n- tópico um"

    monkeypatch.setattr(main, "summarize_text", resumo_falso)
    return chamadas


def enviar(conteudo: bytes, tipo: str = "application/pdf", nome: str = "arquivo.pdf"):
    return client.post("/summarize", files={"file": (nome, conteudo, tipo)})


def test_resume_pdf_valido(gemini_falso):
    pdf = (FIXTURES / "apostila-apis-rest.pdf").read_bytes()

    resposta = enviar(pdf)

    assert resposta.status_code == 200
    assert resposta.json() == {"summary": "Resumo de teste.\n- tópico um"}
    assert "APIs REST" in gemini_falso[0]


def test_rejeita_arquivo_que_nao_e_pdf(gemini_falso):
    resposta = enviar(b"ola", tipo="text/plain", nome="notas.txt")

    assert resposta.status_code == 415
    assert gemini_falso == []


def test_rejeita_pdf_maior_que_o_limite(gemini_falso):
    grande = b"0" * (main.MAX_BYTES + 1)

    resposta = enviar(grande)

    assert resposta.status_code == 413
    assert gemini_falso == []


def test_rejeita_pdf_corrompido(gemini_falso):
    resposta = enviar(b"isso nao e um pdf de verdade")

    assert resposta.status_code == 400
    assert gemini_falso == []


def test_rejeita_pdf_sem_texto(gemini_falso):
    resposta = enviar(pdf_em_branco())

    assert resposta.status_code == 422
    assert gemini_falso == []


def test_corta_texto_muito_longo(gemini_falso, monkeypatch):
    monkeypatch.setattr(main, "extract_text", lambda _: "a" * (main.MAX_CHARS + 500))

    enviar(b"%PDF-falso")

    assert len(gemini_falso[0]) == main.MAX_CHARS


def test_pagina_inicial_carrega():
    resposta = client.get("/")

    assert resposta.status_code == 200
    assert "Resumidor de PDF" in resposta.text


def test_avisa_quando_a_cota_do_gemini_acaba(monkeypatch):
    from google.genai import errors

    async def gemini_sem_cota(texto: str) -> str:
        raise errors.ClientError(429, {"error": {"message": "quota"}})

    monkeypatch.setattr(main, "summarize_text", gemini_sem_cota)
    pdf = (FIXTURES / "apostila-apis-rest.pdf").read_bytes()

    resposta = enviar(pdf)

    assert resposta.status_code == 503
    assert "Muita gente" in resposta.json()["detail"]


def test_bloqueia_depois_do_limite_por_minuto(gemini_falso):
    main.limiter.enabled = True
    main.limiter.reset()
    pdf = (FIXTURES / "apostila-apis-rest.pdf").read_bytes()

    respostas = [enviar(pdf).status_code for _ in range(6)]

    assert respostas == [200, 200, 200, 200, 200, 429]
    assert len(gemini_falso) == 5
