# Relatório Técnico — Desafio Full Stack Developer (Python RPA e Hiperautomação)

## Decisões técnicas

- **Playwright (async) em vez de Selenium** — auto-wait nativo reduz falhas por timing, seletores avançados (`:has()`, `:text-is()`) foram essenciais para localizar os campos do portal, e a API assíncrona se integra naturalmente com o FastAPI, permitindo execuções simultâneas sem threads.
- **FastAPI com modelo assíncrono (enfileirar + polling)** — uma raspagem completa leva de 30 a 90 segundos e plataformas de workflow têm timeout curto em chamadas HTTP. O `POST /consulta` responde na hora com um `consulta_id`, a raspagem roda em background limitada por um semáforo, e o `GET /consulta/{id}` acompanha até a conclusão. O Swagger é gerado automaticamente em `/docs`.
- **Validação de CPF/NIS apenas por formato (11 dígitos)** — o portal é a fonte da verdade sobre a existência do documento. Assim, um CPF inexistente sempre percorre o fluxo e retorna o JSON com a mensagem de erro esperada nos cenários de teste.
- **Seletores centralizados e validação compartilhada** — todos os seletores CSS ficam em `locators.py` e as regras de entrada em `validacao.py`, usadas tanto pela CLI quanto pela API. Mudanças no portal exigem edição em um só lugar.
- **Segurança** — configurações via variáveis de ambiente, autenticação opcional por `X-API-Key`, CORS configurável, limite de fila (HTTP 429) e OAuth 2.0 nas integrações Google.

## Desafios enfrentados

Este robô é uma **segunda versão, reescrita e melhorada**: a primeira implementação já cumpria o fluxo básico, mas tinha problemas que foram mapeados e corrigidos um a um nesta versão — validação de dígito verificador que impedia a geração do JSON de erro para CPF inexistente, dependência do Google Chrome instalado na máquina (agora há fallback automático para o Chromium do Playwright), coleta de parcelas limitada à primeira página da tabela e seletores frágeis que quebravam com múltiplos resultados de busca.

Além disso, o próprio portal impôs desafios que só apareceram testando com dados reais:

- **Ids duplicados no HTML** — a página de detalhe do Bolsa Família tem dois elementos com `id="accordion1"`, o que quebrava os seletores em modo estrito do Playwright. Resolvido usando `.first` nos pontos de captura.
- **Ids de tabela variáveis por benefício** — a tabela de parcelas muda de id conforme o benefício (`tabelaDetalhe`, `tabelaDetalheDisponibilizado`, `tabelaDetalheValoresRecebidos`...). A coleta passou a descobrir as tabelas visíveis pelo prefixo do id e processar cada uma isoladamente.
- **Paginação do DataTables** — o botão "Paginação completa" do portal não expande as linhas, só muda o estilo do paginador. A solução foi selecionar 30 linhas por página e navegar pelos botões de próxima página até o fim, com guarda contra página repetida.
- **Detecção rápida de busca vazia** — em vez de esperar timeout de seletor, o robô lê o contador `#countResultados` do próprio portal e responde imediatamente nos cenários de erro.
- **Conexão n8n → API no Windows** — o Node.js resolve `localhost` como IPv6 (`::1`) enquanto o uvicorn escuta apenas IPv4, gerando `ECONNREFUSED`. Corrigido apontando o workflow para `127.0.0.1`.

## Plataforma escolhida para a Parte 2: n8n

O workflow foi construído no **n8n** rodando localmente (via `npx n8n` ou Docker), com o fluxo: webhook → `POST /consulta` → loop de polling (Wait 15s + IF) → upload do JSON no Google Drive (padrão `[IDENTIFICADOR_UNICO]_[DATA_HORA].json`) → linha no Google Sheets com identificador, nome, CPF, data/hora, status e link direto do arquivo.

Motivos da escolha:

1. **Polling de verdade** — o n8n suporta loop até o status mudar de `processando`. No plano gratuito do Make a alternativa seria um Sleep fixo, que falha quando a raspagem demora mais que o previsto — inaceitável num fluxo de duração variável.
2. **Sem limite de operações** — o free tier do Make (1.000 ops/mês) seria consumido rapidamente nos testes; o n8n local é ilimitado.
3. **OAuth 2.0 explícito** — a credencial do Google é criada manualmente no Google Cloud Console (consent screen, APIs, client ID/secret), demonstrando o fluxo completo de autorização em vez de um botão pronto.
4. **Simplicidade de rede** — o n8n local conversa com a API diretamente, sem túnel; o ngrok fica reservado apenas para expor a API a testes externos.

O workflow exportado está versionado em `n8n/workflow-consulta-portal.json`, pronto para importar, e o passo a passo completo de configuração está na seção "Parte 2" do README.
