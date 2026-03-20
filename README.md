# Portal da Transparência — Raspagem Automatizada

Robô de automação web que consulta dados de **Pessoa Física** no [Portal da Transparência](https://portaldatransparencia.gov.br/pessoa/visao-geral) do Governo Federal, coletando informações pessoais, benefícios recebidos, parcelas detalhadas e capturas de tela como evidência.

---

## Sumário

- [Visão Geral](#visão-geral)
- [Arquitetura do Projeto](#arquitetura-do-projeto)
- [Decisões Técnicas](#decisões-técnicas)
- [Pré-requisitos](#pré-requisitos)
- [Instalação](#instalação)
- [Uso via CLI](#uso-via-cli)
- [Uso via API (FastAPI)](#uso-via-api-fastapi)
- [Cenários de Teste](#cenários-de-teste)
- [Integração com Make.com](#integração-com-makecom)
- [Estrutura do Resultado (JSON)](#estrutura-do-resultado-json)
- [Filtros Disponíveis](#filtros-disponíveis)
- [Segurança](#segurança)
- [Variáveis de Ambiente](#variáveis-de-ambiente)
- [Debug no VS Code](#debug-no-vs-code)

---

## Visão Geral

O projeto resolve o seguinte problema: dado um **CPF**, **Nome** ou **NIS**, acessar o Portal da Transparência, localizar a pessoa, extrair seus dados cadastrais, listar todos os benefícios de programas sociais que ela recebe e, para cada benefício, coletar as parcelas detalhadas com valores e datas.

O fluxo completo de execução:

```
Acessar portal → Buscar pessoa → Aplicar filtro (opcional) → Clicar no resultado
→ Coletar Nome/CPF/Localidade → Screenshot da página → Expandir recebimentos
→ Para cada benefício: acessar detalhe → screenshot + coletar parcelas → voltar
→ Salvar tudo em JSON
```

---

## Arquitetura do Projeto

```
Teste Tecnico/
├── main.py                          # Entry point CLI (argparse)
├── api.py                           # Entry point API (FastAPI)
├── requirements.txt                 # Dependências Python
├── README.md                        # Este arquivo
│
├── base/
│   ├── __init__.py
│   └── playwright_base.py           # Classe base de automação (Playwright)
│
├── log/
│   ├── __init__.py
│   ├── base_log.py                  # Logger com saída JSON estruturada
│   └── log_utils.py                 # Utilitários de formatação de log
│
├── robo/
│   ├── __init__.py
│   └── portal_transparencia/
│       ├── __init__.py
│       ├── locators.py              # Seletores CSS centralizados
│       ├── web_bot.py               # Automação do navegador
│       └── orquestrador.py          # Orquestração do fluxo de negócio
│
├── resultados/                      # JSONs gerados pela API (auto-criado)
└── .vscode/
    └── launch.json                  # Configurações de debug
```

### Separação de responsabilidades

| Camada | Arquivo | Responsabilidade |
|--------|---------|-----------------|
| **Entrada** | `main.py` | Recebe argumentos CLI, valida CPF/NIS, dispara o orquestrador |
| **Entrada** | `api.py` | Recebe requisições HTTP, valida payload, dispara o orquestrador em background |
| **Orquestração** | `orquestrador.py` | Coordena o fluxo de negócio (o *que* fazer, sem se preocupar *como*) |
| **Automação** | `web_bot.py` | Interage com o navegador (o *como* fazer cada ação) |
| **Infraestrutura** | `playwright_base.py` | Métodos genéricos de automação reutilizáveis |
| **Configuração** | `locators.py` | Todos os seletores CSS em um só lugar |
| **Observabilidade** | `base_log.py` | Logging estruturado em JSON |

---

## Decisões Técnicas

### Por que Playwright (e não Selenium)?

O Portal da Transparência é uma aplicação moderna com componentes dinâmicos que carregam via JavaScript. O **Playwright** foi escolhido por:

- **API assíncrona nativa** (`async/await`) — se integra naturalmente com FastAPI e permite execuções simultâneas sem threads
- **Auto-wait inteligente** — espera automaticamente elementos ficarem visíveis/clicáveis antes de interagir, reduzindo falhas por timing
- **Seletores avançados** — suporta `:has()`, `:text-is()` e combinadores CSS que o Selenium não suporta nativamente, essenciais pra localizar elementos no portal (ex: `div.col-sm-4:has(strong:text-is("Nome")) span`)
- **Gerenciamento simplificado de browser** — `playwright install chromium` baixa e gerencia o binário automaticamente
- **Performance** — mais rápido que Selenium por usar o protocolo CDP diretamente

### Por que FastAPI (e não Flask)?

- **Suporte nativo a `async/await`** — como o Playwright é assíncrono, FastAPI é a escolha natural. Flask exigiria wrappers e workarounds
- **Validação automática** — Pydantic valida CPF/NIS no request antes do código ser executado
- **Documentação automática** — gera Swagger UI em `/docs` sem configuração adicional
- **Performance** — baseado em Starlette/uvicorn (ASGI), suporta múltiplas conexões simultâneas

### Por que API assíncrona (enfileirar + polling)?

O plano gratuito do Make.com tem **timeout de 40 segundos** por módulo HTTP. Uma raspagem completa leva entre 30 e 90 segundos. A solução adotada:

1. `POST /consulta` → recebe o pedido e retorna **imediatamente** com um `consulta_id`
2. A raspagem roda em **background** via `asyncio.create_task()`
3. `GET /consulta/{id}` → o Make (ou qualquer cliente) faz polling até o status mudar de `processando` para `sucesso` ou `erro`

Isso garante que nenhuma requisição estoura timeout, independente de quanto tempo a raspagem leve.

### Por que argparse (CLI sem modo interativo)?

- **Execuções simultâneas** — pode rodar múltiplas instâncias em paralelo com `--output` diferente
- **Automação** — pode ser chamado por scripts, cron jobs, ou pipelines CI/CD
- **Reprodutibilidade** — o comando inteiro com todos os parâmetros fica registrado no histórico do terminal

### Por que seletores centralizados em `locators.py`?

Portais governamentais mudam o HTML com frequência. Centralizar todos os seletores CSS num único arquivo garante que:

- Qualquer mudança no portal requer edição em **um só lugar**
- O `web_bot.py` fica limpo, sem strings CSS espalhadas pelo código
- Facilita manutenção e code review

### Por que logs em JSON?

Logs estruturados em JSON facilitam:

- Ingestão em ferramentas de observabilidade (Datadog, ELK, CloudWatch)
- Busca e filtragem por campos específicos (`tribunal`, `timestamp`, `ip_address`)
- Integração com pipelines de dados

---

## Pré-requisitos

- **Python 3.10+**
- **Playwright** com Chromium instalado
- **ngrok** (apenas para integração com Make.com)

---

## Instalação

```bash
# 1. Clonar/copiar o projeto
cd Teste Tecnico

# 2. Criar e ativar ambiente virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Instalar o navegador Chromium
playwright install chromium
```

---

## Uso via CLI

### Busca por Nome

```bash
python main.py --nome "Maria Aparecida" --filtro "beneficiario de programa social" --visible 
```

### Busca por CPF

```bash
python main.py --cpf 12345678901 --output resultado_cpf.json
```

### Busca por NIS

```bash
python main.py --nis 12345678901
```

### Parâmetros

| Parâmetro | Obrigatório | Descrição |
|-----------|-------------|-----------|
| `--cpf` | Um dos três | CPF (11 dígitos, com ou sem formatação) |
| `--nome` | Um dos três | Nome completo ou parcial |
| `--nis` | Um dos três | NIS (11 dígitos) |
| `--filtro` | Não | Filtro de busca (nome ou número — veja [Filtros](#filtros-disponíveis)) |
| `--visible` | Não | Abre o navegador visível (padrão: headless) |
| `--output` | Não | Caminho do JSON de saída (padrão: `resultado.json`) |

# Exemplo usando todos os parametros
py main.py --nome "Maria Aparecida" --filtro "beneficiario de programa social" --output resultado_1.json --visible                                                                                                          


> `--cpf`, `--nome` e `--nis` são mutuamente exclusivos — informe apenas um.

---

## Uso via API (FastAPI)

### Iniciar o servidor

```bash
python api.py
# Servidor em http://localhost:8000
```

### Endpoints

#### `GET /health` — Health check

```json
{"status": "ok"}
```

#### `GET /filtros` — Listar filtros disponíveis

```json
{
  "filtros": [
    {"id": 1, "nome": "Servidores E Pensionistas"},
    {"id": 2, "nome": "Beneficiario De Programa Social"},
    ...
  ]
}
```

#### `POST /consulta` — Iniciar uma consulta (retorna imediatamente)

**Request:**
```json
{
  "nome": "Maria Aparecida",
  "filtro": "beneficiario de programa social"
}
```

**Response (instantânea):**
```json
{
  "consulta_id": "a1b2c3d4",
  "status": "processando",
  "mensagem": "Consulta iniciada. Use GET /consulta/{consulta_id} para acompanhar."
}
```

#### `GET /consulta/{consulta_id}` — Verificar status (polling)

**Enquanto processa:**
```json
{
  "consulta_id": "a1b2c3d4",
  "status": "processando",
  "resultado": null
}
```

**Quando termina:**
```json
{
  "consulta_id": "a1b2c3d4",
  "status": "sucesso",
  "mensagem": "3 benefício(s) processado(s)",
  "resultado": { ... },
  "arquivo_json": "a1b2c3d4_20260319_190645.json"
}
```

#### Documentação interativa

Com o servidor rodando, acesse `http://localhost:8000/docs` para o Swagger UI gerado automaticamente pelo FastAPI.

---

## Integração com Make.com

A integração com o Make.com permite disparar consultas via webhook e salvar os resultados automaticamente no Google Sheets e Google Drive.

### Pré-requisitos

1. Conta no [Make.com](https://make.com)
2. [ngrok](https://ngrok.com) instalado e autenticado

### Subir a infraestrutura local

```bash
# Terminal 1 — API
python api.py

# Terminal 2 — Tunnel
ngrok http 8000
# Anote a URL gerada (ex: https://abc123.ngrok-free.app)
```

### Cenário no Make

O fluxo configurado é:

```
[Webhook] → [HTTP POST /consulta] → [Sleep 80s] → [HTTP GET /consulta/{id}] → [Google Sheets] → [Google Drive]
```

| Módulo | Configuração |
|--------|-------------|
| **Webhook** | Custom Webhook — recebe `{nome, filtro}` ou `{cpf, filtro}` |
| **HTTP POST** | POST para `https://SUA-URL-NGROK/consulta` com body JSON mapeado do webhook |
| **Sleep** | 80 segundos (tempo para a raspagem completar) |
| **HTTP GET** | GET para `https://SUA-URL-NGROK/consulta/{consulta_id}` (ID vindo do POST) |
| **Google Sheets** | Add a Row com campos: consulta_id, status, mensagem, nome_pessoa, cpf, etc. |
| **Google Drive** | Upload a File com o JSON completo do resultado |

### Por que Sleep em vez de polling real?

O plano gratuito do Make não suporta loops/repeaters avançados. O Sleep de 80 segundos é uma solução pragmática — na maioria dos casos a raspagem termina dentro desse intervalo. Em produção, pode-se usar um plano pago com módulo Repeater para polling real.

---

## Cenários de Teste

| #  | Cenário               | Input                                                        | Resultado Esperado                                                         |
|----|----------------------|--------------------------------------------------------------|----------------------------------------------------------------------------|
| 1  | Sucesso por CPF      | `cpf: "XXX.XXX.XXX-XX"` (válido e existente)                 | JSON com dados pessoais, benefícios e evidência da tela                    |
| 2  | Erro por CPF         | `cpf: "000.000.000-00"` (inexistente no portal)              | `"Não foi possível retornar os dados no tempo de resposta solicitado"`     |
| 3  | Sucesso por Nome     | `nome: "Maria Aparecida"`                                    | JSON com dados pessoais, benefícios e evidência da tela                    |
| 4  | Erro por Nome        | `nome: "xyzabc123"`                                          | `"Foram encontrados 0 resultados para o termo xyzabc123"`                 |
| 5  | Sucesso com Filtro   | `nome: "Maria"`, `filtro: "beneficiario de programa social"` | JSON filtrado por tipo de benefício, com dados e evidência                 |

### Detalhes dos cenários

**Cenário 1 e 3 (Sucesso):** O JSON retornado contém:
- `status: "sucesso"`
- `pessoa` com nome, CPF (mascarado) e localidade
- `evidencia_base64` com screenshot da página da pessoa
- `beneficios[]` com tipo, NIS, valor, parcelas e screenshot do detalhe

**Cenário 2 (Erro CPF):** Quando o CPF é válido mas não existe no portal, a busca não retorna resultados. A mensagem diferenciada indica que o sistema tentou mas não encontrou dados.

**Cenário 4 (Erro Nome):** A mensagem inclui o termo buscado para que o usuário saiba exatamente o que foi pesquisado.

**Cenário 5 (Filtro):** O filtro é aplicado antes da busca, restringindo os resultados ao tipo selecionado (ex: apenas beneficiários de programa social).

---

## Estrutura do Resultado (JSON)

```json
{
  "status": "sucesso",
  "mensagem": "3 benefício(s) processado(s)",
  "data_execucao": "19/03/2026 18:47:29",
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
| `pessoa` | Nome, CPF (mascarado pelo portal) e localidade |
| `beneficios[]` | Lista de benefícios com NIS, nome, valor e parcelas detalhadas |
| `evidencia_base64` | Screenshot da página da pessoa em Base64 (PNG) |
| `detalhe_base64` | Screenshot da seção de detalhe de cada benefício |

---

## Segurança

| Prática                        | Implementação                                                             |
|-------------------------------|---------------------------------------------------------------------------|
| **Validação de entrada**       | CPF e NIS validados por dígitos verificadores via Pydantic                |
| **CORS configurável**          | Origens restritas via variável de ambiente `CORS_ORIGINS`                 |
| **Controle de concorrência**   | Semáforo (`asyncio.Semaphore`) limita raspagens simultâneas               |
| **Limpeza de memória**         | Consultas antigas removidas automaticamente após tempo configurável       |
| **Anti-detecção**              | Scripts que mascaram propriedades do navegador automatizado               |
| **Exception handler global**   | Erros internos retornam mensagem genérica, sem expor stack traces         |
| **Sem credenciais no código**  | Configurações sensíveis via variáveis de ambiente                         |
| **`.gitignore`**               | Protege `.env`, `resultados/` e `__pycache__/` de commits acidentais     |

---

## Variáveis de Ambiente

Copie `.env.example` para `.env` e ajuste conforme necessário:

| Variável                     | Padrão | Descrição                                      |
|-----------------------------|--------|-------------------------------------------------|
| `MAX_CONSULTAS_SIMULTANEAS` | `3`    | Limite de raspagens rodando ao mesmo tempo      |
| `TEMPO_EXPIRACAO_CONSULTA`  | `3600` | Segundos até limpar consultas antigas da memória |
| `CORS_ORIGINS`              | `*`    | Origens permitidas (separadas por vírgula)      |
| `HEADLESS`                  | `true` | Executar navegador sem interface visual         |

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

**Exemplo de uso:**
```bash
python main.py --nome "João" --filtro "beneficiario de programa social"
python main.py --nome "João" --filtro 2    # equivalente
```

---

## Debug no VS Code

O projeto inclui configurações de debug em `.vscode/launch.json`:

| Configuração | Descrição |
|-------------|-----------|
| **Raspagem - Nome** | Busca por "Maria Aparecida" com filtro, modo visível |
| **Raspagem - CPF** | Busca por CPF (edite o valor no launch.json) |
| **API - FastAPI** | Inicia o servidor da API em modo debug |

Para usar: `Ctrl+Shift+D` → selecione a configuração → `F5`.

---

## Tecnologias

| Tecnologia | Versão  | Papel |
|-----------|---------|-------|
| Python    | 3.13    | Linguagem |
| Playwright | 1.53   | Automação web (async, anti-detecção) |
| FastAPI   | 0.128   | API REST assíncrona |
| uvicorn   | latest  | Servidor ASGI |
| Pydantic  | latest  | Validação de dados |
| ngrok     | 3.x     | Tunnel para expor localhost |
| Make.com  | —       | Orquestração de workflow |
