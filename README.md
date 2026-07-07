# Portal da Transparência — Raspagem Automatizada

Robô de automação web que consulta dados de **Pessoa Física** no [Portal da Transparência](https://portaldatransparencia.gov.br/pessoa/visao-geral) do Governo Federal, coletando dados cadastrais, benefícios recebidos, parcelas detalhadas e capturas de tela como evidência.

---

## Sumário

- [Visão Geral](#visão-geral)
- [Arquitetura do Projeto](#arquitetura-do-projeto)
- [Decisões Técnicas](#decisões-técnicas)
- [Instalação](#instalação)
- [Uso via CLI](#uso-via-cli)
- [Uso via API (FastAPI)](#uso-via-api-fastapi)
- [Cenários de Teste](#cenários-de-teste)
- [Estrutura do Resultado (JSON)](#estrutura-do-resultado-json)
- [Filtros Disponíveis](#filtros-disponíveis)
- [Segurança](#segurança)
- [Variáveis de Ambiente](#variáveis-de-ambiente)
- [Parte 2 — Hiperautomação com n8n](#parte-2--hiperautomação-com-n8n)

---

## Visão Geral

Dado um **CPF**, **Nome** ou **NIS**, o robô acessa o Portal da Transparência, localiza a pessoa, extrai seus dados cadastrais, lista os benefícios de programas sociais recebidos e, para cada benefício, coleta as parcelas detalhadas com valores e datas.

```
Acessar portal → Buscar pessoa → Aplicar filtro (opcional) → Abrir primeiro resultado
→ Coletar Nome/CPF/Localidade → Screenshot da página → Expandir recebimentos
→ Para cada benefício: abrir detalhe → screenshot + coletar parcelas
→ Salvar tudo em JSON
```

---

## Arquitetura do Projeto

```
├── main.py                          # Entry point CLI (argparse)
├── api.py                           # Entry point API (FastAPI)
├── requirements.txt
├── .env.example                     # Modelo de variáveis de ambiente
│
├── base/
│   └── playwright_base.py           # Ações genéricas de navegador (Playwright)
│
├── log/
│   └── __init__.py                  # Logger padrão do projeto
│
├── robo/
│   └── portal_transparencia/
│       ├── locators.py              # Seletores CSS centralizados
│       ├── validacao.py             # Validação de CPF/NIS e resolução de filtros
│       ├── web_bot.py               # Interação com o portal (o "como")
│       └── orquestrador.py          # Fluxo de negócio (o "quê")
│
├── n8n/
│   ├── workflow-consulta-portal.json  # Workflow da Parte 2 (importar no n8n)
│   └── docker-compose.yml             # Alternativa para subir o n8n via Docker
│
└── resultados/                      # JSONs gerados pela API (auto-criado)
```

| Camada | Arquivo | Responsabilidade |
|--------|---------|-----------------|
| Entrada | `main.py` | Argumentos CLI, validação de entrada, dispara o orquestrador |
| Entrada | `api.py` | Requisições HTTP, validação de payload, raspagem em background |
| Orquestração | `orquestrador.py` | Coordena o fluxo e monta o JSON final |
| Automação | `web_bot.py` | Executa cada ação no navegador |
| Infraestrutura | `playwright_base.py` | Métodos genéricos reutilizáveis de automação |
| Configuração | `locators.py` | Todos os seletores CSS em um só lugar |
| Validação | `validacao.py` | Regras de entrada compartilhadas entre CLI e API |

---

## Decisões Técnicas

### Por que Playwright (e não Selenium)?

- **API assíncrona nativa** (`async/await`) — integra naturalmente com FastAPI e permite execuções simultâneas sem threads
- **Auto-wait** — espera elementos ficarem visíveis/clicáveis antes de interagir, reduzindo falhas por timing
- **Seletores avançados** — `:has()` e `:text-is()` são essenciais para localizar campos no portal (ex: `div.col-sm-4:has(strong:text-is("Nome")) span`)
- **Gerenciamento de browser simplificado** — `playwright install chromium` resolve o binário
- **Performance** — comunicação direta via CDP, mais rápido que WebDriver

### Por que FastAPI (e não Flask)?

- **`async/await` nativo** — combina com o Playwright assíncrono sem workarounds
- **Validação automática** — Pydantic valida o payload antes de qualquer processamento
- **Swagger automático** — documentação interativa em `/docs` sem configuração extra
- **ASGI** — múltiplas conexões simultâneas com um único worker

### Por que API assíncrona (enfileirar + polling)?

Uma raspagem completa leva de 30 a 90 segundos, e plataformas de workflow (Make, n8n) têm timeout curto em requisições HTTP. Por isso:

1. `POST /consulta` responde **imediatamente** com um `consulta_id`
2. A raspagem roda em background via `asyncio.create_task()`, limitada por um semáforo
3. `GET /consulta/{id}` permite acompanhar até o status mudar de `processando` para `sucesso`, `sem_resultados` ou `erro`

### Por que validar apenas o formato do CPF/NIS (11 dígitos)?

O portal é a fonte da verdade sobre a existência do documento. Validar dígito verificador localmente impediria a consulta de retornar o JSON de erro esperado quando o CPF é sintaticamente inválido — e o cenário de teste "CPF inexistente" exige exatamente esse JSON.

### Por que seletores centralizados em `locators.py`?

Portais governamentais mudam o HTML com frequência. Qualquer mudança exige edição em um só arquivo, e o `web_bot.py` fica limpo, sem strings CSS espalhadas.

### Por que n8n na Parte 2 (e não Make/Zapier)?

- **Polling real** — o n8n permite loop de verificação (`Wait → GET → IF → volta ao Wait`) até a raspagem terminar. No plano gratuito do Make a alternativa seria um Sleep fixo, que falha quando a raspagem demora mais que o previsto
- **Sem limite de operações** — rodando local (via `npx n8n` ou Docker), não há teto de execuções para testar e demonstrar
- **OAuth 2.0 explícito** — a credencial do Google é criada manualmente no Google Cloud Console (consent screen, scopes, client ID/secret), demonstrando o fluxo completo de autorização
- **Sem túnel para o robô** — o n8n local acessa a API em `localhost:8000` diretamente, sem depender de ngrok

---

## Instalação

Pré-requisitos: **Python 3.10+**

```bash
# 1. Criar e ativar ambiente virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Instalar o navegador
playwright install chromium
```

> Se o Google Chrome estiver instalado na máquina, o robô o utiliza automaticamente; caso contrário, usa o Chromium do Playwright.

---

## Uso via CLI

```bash
# Busca por nome com filtro, navegador visível
python main.py --nome "Maria Aparecida" --filtro "beneficiario de programa social" --visible

# Busca por CPF
python main.py --cpf 12345678901 --output resultado_cpf.json

# Busca por NIS
python main.py --nis 12345678901
```

| Parâmetro | Obrigatório | Descrição |
|-----------|-------------|-----------|
| `--cpf` | Um dos três | CPF (11 dígitos, com ou sem formatação) |
| `--nome` | Um dos três | Nome completo ou parcial |
| `--nis` | Um dos três | NIS (11 dígitos) |
| `--filtro` | Não | Filtro de busca — nome ou número (veja [Filtros](#filtros-disponíveis)) |
| `--visible` | Não | Abre o navegador visível (padrão: headless) |
| `--output` | Não | Caminho do JSON de saída (padrão: `resultado.json`) |

> `--cpf`, `--nome` e `--nis` são mutuamente exclusivos — informe apenas um.

Execuções simultâneas via CLI: basta rodar múltiplas instâncias com `--output` diferente.

---

## Uso via API (FastAPI)

```bash
python api.py
# Servidor em http://localhost:8000 — Swagger em http://localhost:8000/docs
```

> **Windows:** suba a API com `python api.py` (ou `uvicorn api:app` sem `--reload`). O modo `--reload` troca o event loop por um que não suporta subprocessos, e o Playwright não consegue abrir o navegador.

### Endpoints

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/health` | Health check |
| GET | `/filtros` | Lista os filtros de busca disponíveis |
| POST | `/consulta` | Inicia uma consulta e retorna `consulta_id` imediatamente |
| GET | `/consulta/{id}` | Consulta o status/resultado (polling) |

**`POST /consulta` — request:**
```json
{
  "nome": "Maria Aparecida",
  "filtro": "beneficiario de programa social"
}
```

**Response (imediata):**
```json
{
  "consulta_id": "a1b2c3d4",
  "status": "processando",
  "mensagem": "Consulta iniciada. Use GET /consulta/{consulta_id} para acompanhar."
}
```

**`GET /consulta/a1b2c3d4` — quando termina:**
```json
{
  "consulta_id": "a1b2c3d4",
  "status": "sucesso",
  "mensagem": "3 benefício(s) processado(s)",
  "resultado": { "..." : "..." },
  "arquivo_json": "a1b2c3d4_20260707_143000.json"
}
```

Cada resultado também é salvo em `resultados/{consulta_id}_{data_hora}.json` — o mesmo padrão de nome usado na integração com o Google Drive (Parte 2).

---

## Cenários de Teste

| # | Cenário | Entrada | Saída |
|---|---------|---------|-------|
| 1 | Sucesso por CPF | CPF/NIS válido e existente | JSON com dados coletados + evidência em Base64 |
| 2 | Erro por CPF | CPF/NIS inexistente | `"Não foi possível retornar os dados no tempo de resposta solicitado"` |
| 3 | Sucesso por Nome | Nome completo | JSON com o primeiro registro encontrado + evidência |
| 4 | Erro por Nome | Nome inexistente | `"Foram encontrados 0 resultados para o termo ..."` |
| 5 | Filtrado | Sobrenome + filtro social | JSON com o primeiro registro do filtro + evidência |

---

## Estrutura do Resultado (JSON)

```json
{
  "status": "sucesso",
  "mensagem": "3 benefício(s) processado(s)",
  "data_execucao": "07/07/2026 14:30:00",
  "termo_busca": "Maria Aparecida",
  "filtro": "beneficiario de programa social",
  "pessoa": {
    "nome": "MARIA APARECIDA DA SILVA",
    "cpf": "***.123.456-**",
    "localidade": "SÃO PAULO - SP"
  },
  "beneficios": [
    {
      "tipo_recurso": "Auxílio Emergencial",
      "nis": "12345678901",
      "nome_beneficiario": "MARIA APARECIDA DA SILVA",
      "valor_recebido": "R$ 1.800,00",
      "parcelas": [
        {
          "Mês Competência": "04/2020",
          "Parcela": "1",
          "Valor Parcela": "R$ 600,00"
        }
      ],
      "detalhe_base64": "iVBORw0KGgo..."
    }
  ],
  "evidencia_base64": "iVBORw0KGgo..."
}
```

| Campo | Descrição |
|-------|-----------|
| `status` | `sucesso`, `sem_resultados` ou `erro` |
| `pessoa` | Nome, CPF (mascarado pelo próprio portal) e localidade |
| `beneficios[]` | Benefícios com NIS, nome, valor total e parcelas detalhadas |
| `evidencia_base64` | Screenshot (PNG) da página da pessoa |
| `detalhe_base64` | Screenshot da seção de detalhe de cada benefício |

---

## Filtros Disponíveis

Podem ser passados pelo nome (com ou sem acento) ou pelo número:

| # | Filtro |
|---|--------|
| 1 | Servidores e pensionistas |
| 2 | Beneficiário de programa social |
| 3 | Portador de cartão de pagamento do governo federal |
| 4 | Portador de cartão da defesa civil |
| 5 | Possui sanção vigente |
| 6 | Ocupante de imóvel funcional |
| 7 | Possui contrato com o governo federal |
| 8 | Favorecido de recurso público |
| 9 | Emitente NFe |

```bash
python main.py --nome "João" --filtro "beneficiario de programa social"
python main.py --nome "João" --filtro 2    # equivalente
```

---

## Segurança

| Prática | Implementação |
|---------|---------------|
| Validação de entrada | CPF/NIS/nome validados via Pydantic (API) e antes da execução (CLI) |
| Autenticação opcional | Com `API_KEY` definida no `.env`, os endpoints `/consulta` exigem o header `X-API-Key` |
| CORS configurável | Origens restritas via variável `CORS_ORIGINS` |
| Controle de concorrência | `asyncio.Semaphore` limita raspagens simultâneas e a fila é limitada (HTTP 429 ao exceder) |
| Limpeza de memória | Consultas finalizadas expiram e são removidas automaticamente |
| Sem credenciais no código | Configurações via variáveis de ambiente (`.env`) |
| `.gitignore` | Protege `.env`, `resultados/` e `venv/` de commits acidentais |

---

## Variáveis de Ambiente

Copie `.env.example` para `.env` e ajuste conforme necessário (carregado automaticamente via `python-dotenv`):

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `MAX_CONSULTAS_SIMULTANEAS` | `3` | Limite de raspagens rodando ao mesmo tempo |
| `MAX_FILA_CONSULTAS` | `10` | Máximo de consultas em andamento antes de responder 429 |
| `TEMPO_EXPIRACAO_CONSULTA` | `3600` | Segundos até remover consultas finalizadas da memória |
| `CORS_ORIGINS` | `*` | Origens permitidas (separadas por vírgula) |
| `HEADLESS` | `true` | Executar navegador sem interface visual |
| `API_KEY` | vazio | Se definida, exige o header `X-API-Key` nos endpoints `/consulta` |

---

## Parte 2 — Hiperautomação com n8n

A Parte 2 dispara o robô via API e armazena os resultados no Google Drive e Google Sheets, com polling real até a raspagem terminar:

```
[Webhook] → [POST /consulta] → [Wait 15s] → [GET /consulta/{id}]
→ [ainda processando? → volta ao Wait]
→ [Google Drive: upload do JSON] → [Google Sheets: id, nome, cpf, data/hora, status, link]
```

O arquivo no Drive segue o padrão exigido: `[IDENTIFICADOR_UNICO]_[DATA_HORA].json`.

### 1. Subir o n8n

```bash
# Opção A — Node.js (recomendada, sem Docker)
npx n8n
# Abre em http://localhost:5678 — crie a conta de owner local no primeiro acesso

# Opção B — Docker
cd n8n && docker compose up -d
```

> Na Opção B o n8n roda em container: edite os dois nós HTTP do workflow trocando `127.0.0.1:8000` por `host.docker.internal:8000`.

### 2. Criar a credencial OAuth 2.0 no Google Cloud

1. Acesse [console.cloud.google.com](https://console.cloud.google.com) e crie um projeto (ex: `desafio-most`)
2. Em **APIs & Services → Library**, habilite **Google Drive API** e **Google Sheets API**
3. Em **APIs & Services → OAuth consent screen**: tipo **External**, preencha nome do app e e-mail, e adicione seu e-mail em **Test users**
4. Em **APIs & Services → Credentials → Create Credentials → OAuth client ID**: tipo **Web application**, e em **Authorized redirect URIs** adicione:
   `http://localhost:5678/rest/oauth2-credential/callback`
5. Guarde o **Client ID** e o **Client Secret**

### 3. Conectar o Google no n8n

1. No n8n: **Credentials → Add credential → Google Drive OAuth2 API** → cole Client ID/Secret → **Sign in with Google**
2. Repita para **Google Sheets OAuth2 API** (mesmo Client ID/Secret)

### 4. Preparar a planilha

Crie uma planilha no Google Sheets com uma aba `Consultas` e a primeira linha com os cabeçalhos:

```
consulta_id | nome | cpf | data_hora | status | link_json
```

### 5. Importar e ajustar o workflow

1. No n8n: **Workflows → Import from file** → selecione `n8n/workflow-consulta-portal.json`
2. No nó **Enviar ao Google Drive**: selecione a credencial e a pasta de destino
3. No nó **Registrar no Google Sheets**: selecione a credencial, a planilha e a aba `Consultas`
4. Se a API usa `API_KEY`, edite o header `X-API-Key` nos dois nós HTTP
5. **Ative o workflow** (toggle no topo) e copie a **Production URL** do nó Webhook

### 6. Testar

```powershell
# Com a API rodando (python api.py) e o workflow ativo:
Invoke-RestMethod -Method Post -Uri "http://localhost:5678/webhook/consulta-portal" `
  -ContentType "application/json" `
  -Body '{"nome": "Maria Aparecida", "filtro": "beneficiario de programa social"}'
```

Ao final, o JSON aparece no Drive e a linha na planilha com o link direto do arquivo.

---

## Tecnologias

| Tecnologia | Papel |
|-----------|-------|
| Python 3.10+ | Linguagem |
| Playwright | Automação web assíncrona |
| FastAPI + uvicorn | API REST assíncrona com Swagger automático |
| Pydantic | Validação de dados de entrada |
| python-dotenv | Carregamento do `.env` |
| n8n | Orquestração do workflow (Parte 2) |
| Google Drive/Sheets API | Armazenamento dos resultados via OAuth 2.0 |
