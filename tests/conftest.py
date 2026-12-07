import os

# Os testes nunca chamam o Gemini de verdade, então uma chave falsa basta.
# Isso precisa rodar ANTES de importar o app, porque o config.py lê a chave na importação.
os.environ.setdefault("GEMINI_API_KEY", "chave-falsa-para-testes")
