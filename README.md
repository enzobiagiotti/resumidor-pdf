# Resumidor de PDF

API que recebe um PDF e devolve um resumo com os pontos principais, gerado com IA. Feita para estudantes resumirem slides de aula, apostilas e artigos.

**Demo:** _https://resumidor-pdf.onrender.com_

**Demo:** https://resumidor-pdf.onrender.com

> Roda no plano gratuito do Render: o primeiro acesso depois de um tempo parado pode levar até um minuto.

## Como funciona

1. O usuário envia um PDF pela página web (clique ou arrastar e soltar)
2. A API valida o arquivo: tipo, tamanho e se o PDF tem texto
3. O texto é extraído com `pypdf`
4. O texto vai para o Gemini com um prompt que pede uma frase principal e de 3 a 7 tópicos
5. A página mostra o resumo, com a frase principal destacada e os tópicos em lista

## Stack

| Parte             | Tecnologia                     |
| ----------------- | ------------------------------ |
| Backend           | Python 3.13, FastAPI           |
| Extração de texto | pypdf                          |
| IA                | Google Gemini (`google-genai`) |
| Configuração      | pydantic-settings (`.env`)     |
| Front             | HTML, CSS e JavaScript puro    |
| Testes            | pytest                         |
| Dependências      | uv                             |
| Deploy            | Render                         |

## Decisões de projeto

- **Validação antes da IA.** Arquivos que não são PDF (415), maiores que 10 MB (413), corrompidos (400) ou sem texto, como PDFs escaneados (422), são recusados antes de chamar o Gemini. Isso evita gastar cota com requisições que não dariam resultado.
- **Limite de texto.** O texto enviado ao modelo é cortado em 100 mil caracteres, para proteger a cota gratuita de PDFs muito longos.
- **Proteção contra prompt injection.** O conteúdo do PDF vai entre as marcações `<documento>` e o prompt instrui o modelo a tratar esse trecho só como material, ignorando instruções que ele contenha.
- **Proteção contra XSS.** O front insere o resumo com `textContent`, nunca com `innerHTML`, porque o texto vem de um arquivo enviado por qualquer pessoa.
- **Chave fora do código.** A chave da API fica em variável de ambiente e o `.env` está no `.gitignore`.
- **Provedor de IA desacoplado.** Toda a comunicação com o modelo fica em `app/llm.py`. Trocar o Gemini por outro provedor muda só esse arquivo.

## Rodando localmente

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e uma chave da API do Gemini ([Google AI Studio](https://aistudio.google.com)).

```bash
git clone https://github.com/enzobiagiotti/resumidor-pdf.git
cd resumidor-pdf
uv sync
```

Crie um arquivo `.env` na raiz:

```
GEMINI_API_KEY=sua_chave_aqui
```

Suba o servidor:

```bash
uv run uvicorn app.main:app --reload
```

Abra `http://127.0.0.1:8000` para usar a página ou `http://127.0.0.1:8000/docs` para a documentação interativa da API.

## Testes

```bash
uv run pytest -v
```

Os testes trocam a chamada ao Gemini por uma função falsa (mock), então rodam sem internet e sem gastar cota. Eles cobrem o caminho de sucesso, os quatro tipos de arquivo inválido, o corte de textos longos e a página inicial.

## Estrutura

```
app/
  main.py      rotas e validações
  pdf.py       extração de texto
  llm.py       prompt e chamada ao Gemini
  config.py    leitura do .env
static/
  index.html   página web
tests/
  test_main.py testes da API
```

## Próximos passos

- OCR para PDFs escaneados
- Limite de requisições por IP (rate limiting)
- Resumos de PDFs maiores divididos em partes
