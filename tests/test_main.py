import base64
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter

from app import main
from app.documento import PDF, PPTX, ler_pptx
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
client = TestClient(app)

# Um PNG de 1x1 pixel, só para ter uma imagem de verdade dentro do slide
PNG_PEQUENO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="
)


def pdf_em_branco(paginas: int = 1) -> bytes:
    """Cria na memória um PDF sem texto (igual a um escaneado)."""
    writer = PdfWriter()
    for _ in range(paginas):
        writer.add_blank_page(width=595, height=842)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def criar_pptx(texto: str | None = "APIs REST", com_imagem: bool = True, notas: str = "") -> bytes:
    """Cria na memória uma apresentação com um slide."""
    apresentacao = Presentation()
    slide = apresentacao.slides.add_slide(apresentacao.slide_layouts[6])  # layout em branco
    if texto:
        caixa = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
        caixa.text_frame.text = texto
    if com_imagem:
        slide.shapes.add_picture(io.BytesIO(PNG_PEQUENO), Inches(1), Inches(3))
    if notas:
        slide.notes_slide.notes_text_frame.text = notas
    buffer = io.BytesIO()
    apresentacao.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def gemini_falso(monkeypatch):
    """Troca o Gemini por uma versão falsa: sem rede, sem custo, sempre igual."""
    chamadas = []

    async def resumo_falso(documento) -> str:
        chamadas.append(documento)
        return "Resumo de teste.\n- tópico um"

    monkeypatch.setattr(main, "summarize_document", resumo_falso)
    return chamadas


def enviar(conteudo: bytes, tipo: str = PDF, nome: str = "arquivo.pdf"):
    return client.post("/summarize", files={"file": (nome, conteudo, tipo)})


# ---------- PDF ----------


def test_resume_pdf_valido(gemini_falso):
    pdf = (FIXTURES / "apostila-apis-rest.pdf").read_bytes()

    resposta = enviar(pdf)

    assert resposta.status_code == 200
    assert resposta.json() == {"summary": "Resumo de teste.\n- tópico um"}
    assert gemini_falso[0].anexos == [(pdf, PDF)]


def test_pdf_escaneado_vai_para_o_gemini_ler_as_imagens(gemini_falso):
    resposta = enviar(pdf_em_branco())

    assert resposta.status_code == 200
    assert len(gemini_falso) == 1


def test_avisa_quando_o_gemini_nao_encontra_conteudo(monkeypatch):
    from app.llm import SemConteudo

    async def gemini_sem_conteudo(documento) -> str:
        raise SemConteudo

    monkeypatch.setattr(main, "summarize_document", gemini_sem_conteudo)

    resposta = enviar(pdf_em_branco())

    assert resposta.status_code == 422
    assert "conteúdo legível" in resposta.json()["detail"]


def test_rejeita_pdf_com_paginas_demais(gemini_falso):
    resposta = enviar(pdf_em_branco(paginas=51))

    assert resposta.status_code == 413
    assert gemini_falso == []


def test_rejeita_pdf_corrompido(gemini_falso):
    resposta = enviar(b"isso nao e um pdf de verdade")

    assert resposta.status_code == 400
    assert gemini_falso == []


# ---------- PowerPoint ----------


def test_resume_pptx_com_texto_e_imagem(gemini_falso):
    resposta = enviar(criar_pptx(), tipo=PPTX, nome="aula.pptx")

    assert resposta.status_code == 200
    documento = gemini_falso[0]
    assert "APIs REST" in documento.texto
    assert documento.anexos[0][1] == "image/png"


def test_aceita_pptx_pela_extensao_quando_o_navegador_nao_informa_o_tipo(gemini_falso):
    resposta = enviar(criar_pptx(), tipo="application/octet-stream", nome="aula.pptx")

    assert resposta.status_code == 200


def test_le_anotacoes_do_apresentador():
    documento = ler_pptx(criar_pptx(notas="Explicar o exemplo do garçom"))

    assert "Anotações do apresentador: Explicar o exemplo do garçom" in documento.texto


def test_pptx_so_com_imagem_vai_para_o_gemini(gemini_falso):
    resposta = enviar(criar_pptx(texto=None), tipo=PPTX, nome="aula.pptx")

    assert resposta.status_code == 200
    assert gemini_falso[0].texto == ""
    assert len(gemini_falso[0].anexos) == 1


def test_rejeita_pptx_vazio(gemini_falso):
    resposta = enviar(criar_pptx(texto=None, com_imagem=False), tipo=PPTX, nome="aula.pptx")

    assert resposta.status_code == 422
    assert gemini_falso == []


def test_rejeita_pptx_corrompido(gemini_falso):
    resposta = enviar(b"nao e um pptx", tipo=PPTX, nome="aula.pptx")

    assert resposta.status_code == 400
    assert gemini_falso == []


# ---------- Regras gerais ----------


def test_rejeita_tipo_nao_suportado(gemini_falso):
    resposta = enviar(b"ola", tipo="text/plain", nome="notas.txt")

    assert resposta.status_code == 415
    assert gemini_falso == []


def test_rejeita_arquivo_maior_que_o_limite(gemini_falso):
    grande = b"0" * (main.MAX_BYTES + 1)

    resposta = enviar(grande)

    assert resposta.status_code == 413
    assert gemini_falso == []


def test_corta_texto_muito_longo(gemini_falso, monkeypatch):
    from app.documento import Documento

    monkeypatch.setitem(main.LEITORES, PPTX, lambda _: Documento(texto="a" * (main.MAX_CHARS + 500)))

    enviar(b"qualquer", tipo=PPTX, nome="aula.pptx")

    assert len(gemini_falso[0].texto) == main.MAX_CHARS


def test_avisa_quando_a_cota_do_gemini_acaba(monkeypatch):
    from google.genai import errors

    async def gemini_sem_cota(documento) -> str:
        raise errors.ClientError(429, {"error": {"message": "quota"}})

    monkeypatch.setattr(main, "summarize_document", gemini_sem_cota)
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


def test_pagina_inicial_carrega():
    resposta = client.get("/")

    assert resposta.status_code == 200
    assert "Resumidor de PDF" in resposta.text
