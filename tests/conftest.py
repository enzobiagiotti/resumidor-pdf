import os

import pytest

# Os testes nunca chamam o Gemini de verdade, então uma chave falsa basta.
# Isso precisa rodar ANTES de importar o app, porque o config.py lê a chave na importação.
os.environ.setdefault("GEMINI_API_KEY", "chave-falsa-para-testes")

from app.main import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def sem_limite_de_requisicoes():
    """Desliga o rate limit nos testes, que fazem várias requisições seguidas do mesmo IP."""
    limiter.enabled = False
    yield
    limiter.enabled = True
