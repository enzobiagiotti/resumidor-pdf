import asyncio

import pytest

from app import llm
from app.documento import Documento


class RespostaFalsa:
    def __init__(self, text):
        self.text = text


@pytest.fixture
def gemini_responde(monkeypatch):
    """Faz o cliente do Gemini devolver um texto fixo e guarda o que foi enviado."""
    enviados = {}

    def configurar(texto):
        async def generate_content(model, contents):
            enviados["contents"] = contents
            return RespostaFalsa(texto)

        monkeypatch.setattr(llm.client.aio.models, "generate_content", generate_content)
        return enviados

    return configurar


def test_devolve_o_resumo_sem_espacos_nas_pontas(gemini_responde):
    gemini_responde("  Resumo.\n- tópico  ")

    resumo = asyncio.run(llm.summarize_document(Documento(texto="algo")))

    assert resumo == "Resumo.\n- tópico"


def test_sem_conteudo_vira_excecao(gemini_responde):
    gemini_responde("SEM_CONTEUDO")

    with pytest.raises(llm.SemConteudo):
        asyncio.run(llm.summarize_document(Documento(texto="algo")))


def test_texto_vai_entre_as_marcacoes_e_anexos_vao_depois(gemini_responde):
    enviados = gemini_responde("ok")

    asyncio.run(llm.summarize_document(Documento(texto="Slide 1", anexos=[(b"img", "image/png")])))

    prompt, texto, anexo = enviados["contents"]
    assert prompt == llm.PROMPT
    assert texto == "<documento>\nSlide 1\n</documento>"
    assert anexo.inline_data.mime_type == "image/png"
