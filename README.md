# Resumidor de PDF

API que recebe um PDF ou uma apresentação do PowerPoint e devolve um resumo com os pontos principais, gerado com IA. Lê também o texto que está dentro de imagens, como slides com prints, gráficos e PDFs escaneados. Feita para estudantes resumirem slides de aula, apostilas e artigos.

**Demo:** https://resumidor-pdf.onrender.com

![Demonstração](docs/demo.gif)

> Roda no plano gratuito do Render: o primeiro acesso depois de um tempo parado pode levar até um minuto.

## Como funciona

1. O usuário envia um PDF ou `.pptx` pela página web (clique ou arrastar e soltar)
2. A API valida o arquivo: tipo, tamanho, se abre e, no PDF, o número de páginas
3. O arquivo vira um `Documento`, com texto e anexos:
   - **PDF:** vai inteiro para o Gemini, que lê texto, imagens e páginas escaneadas com visão
   - **PowerPoint:** o texto, as anotações do apresentador e as imagens de cada slide são extraídos com `python-pptx`
4. O Gemini recebe o texto e os anexos com um prompt que pede uma frase principal e de 3 a 7 tópicos
5. A página mostra o resumo, com a frase principal destacada e os tópicos em lista

## Stack

| Parte                 | Tecnologia                                                         |
| --------------------- | ------------------------------------------------------------------ |
| Backend               | Python 3.13, FastAPI                                               |
| Leitura de arquivos   | pypdf, python-pptx                                                 |
| IA                    | Google Gemini (`google-genai`), com entrada de texto, PDF e imagem |
| Limite de requisições | slowapi                                                            |
| Configuração          | pydantic-settings (`.env`)                                         |
| Front                 | HTML, CSS e JavaScript puro                                        |
| Testes                | pytest                                                             |
| Dependências          | uv                                                                 |
| Deploy                | Render                                                             |

## Decisões de projeto

- **Visão em vez de OCR.** Em vez de instalar uma ferramenta de OCR, o PDF e as imagens dos slides vão direto para o Gemini, que é multimodal. Isso resolve PDFs escaneados e slides feitos de prints com o mesmo código.
- **Validação antes da IA.** Arquivos que não são PDF nem `.pptx` (415), maiores que 10 MB ou com mais de 50 páginas (413), corrompidos (400) ou sem texto e sem imagens (422) são recusados antes de chamar o Gemini, para não gastar cota com requisições que não dariam resultado.
- **Limites de custo.** Imagens custam bem mais cota que texto, então o PDF é limitado a 50 páginas, cada apresentação a 20 imagens e o texto a 100 mil caracteres.
- **Limite de requisições por usuário.** Cada IP pode pedir 5 resumos por minuto e 20 por dia. No Render, o servidor fica atrás de um proxy, então o uvicorn roda com `--proxy-headers` para enxergar o IP real em vez do IP do proxy. Esse cabeçalho pode ser falsificado; em produção, o certo seria exigir login ou limitar no próprio proxy.
- **Erros da IA tratados.** Se a cota do Gemini acabar, o usuário recebe 503 com uma mensagem para tentar mais tarde; outras falhas viram 502. Nenhum erro chega como 500 genérico.
- **Privacidade.** A página avisa que o conteúdo é enviado ao Google Gemini e pode ser usado para melhorar os modelos, e pede para não enviar documentos pessoais.
- **Proteção contra prompt injection.** O texto do arquivo vai entre as marcações `<documento>` e o prompt instrui o modelo a tratar todo o material, inclusive os anexos, só como conteúdo, ignorando instruções que ele contenha.
- **Proteção contra XSS.** O front insere o resumo com `textContent`, nunca com `innerHTML`, porque o texto vem de um arquivo enviado por qualquer pessoa.
- **Chave fora do código.** A chave da API fica em variável de ambiente e o `.env` está no `.gitignore`.
- **Provedor de IA desacoplado.** A leitura dos arquivos (`documento.py`) não sabe nada do Gemini, e toda a comunicação com o modelo fica em `llm.py`. Trocar de provedor muda só esse arquivo.
- **Resposta combinada para "sem conteúdo".** Quando o arquivo não tem nada legível, o prompt pede que o Gemini responda só `SEM_CONTEUDO`. O código compara com essa palavra exata e devolve o erro 422, em vez de mostrar um resumo dizendo que não há nada para resumir.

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

Os testes trocam a chamada ao Gemini por uma função falsa (mock), então rodam sem internet e sem gastar cota. São 20 testes: PDF válido e escaneado, PowerPoint com texto, imagens e anotações, os tipos de arquivo inválido, os limites de tamanho e de requisições, o tratamento da cota esgotada e a página inicial.

## Estrutura

```
app/
  main.py       rotas, validações e limites
  documento.py  leitura de PDF e PowerPoint
  llm.py        prompt e chamada ao Gemini
  config.py     leitura do .env
static/
  index.html    página web
tests/
  test_main.py  testes da API
```

## Próximos passos

- Suporte a `.docx`
- Resumos de documentos maiores divididos em partes
- Login para um limite de uso por pessoa mais confiável
