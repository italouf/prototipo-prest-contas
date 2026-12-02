# PLAN — BI de Chamados SGC

Complementa `docs/SPEC_BI_SGC.md`. A SPEC é a autoridade; este plano explica as
decisões de implementação.

## 1. ADRs

| # | Decisão | Justificativa |
|---|---|---|
| A1 | Novo app `apps.sgc`, namespace `sgc`, URL `/bi/sgc/`. | Isola o domínio e segue a convenção do projeto. |
| A2 | Ingestão server-side com staging local (`Chamado`, `SyncRun`). | A credencial BI não pode ir ao browser; o painel funciona com a API fora do ar. |
| A3 | Sync = management command + botão POST/HTMX + cron opcional. | Sem Celery/Redis/filas no projeto; volume pequeno. |
| A4 | Full-refresh por janela (`Site=QUIIN`, abertura desde `SGC_SYNC_START`) com upsert por `OcorId`. | Idempotente e simples; falha nunca apaga a base. |
| A5 | `requests` como cliente HTTP principal, com fallback `urllib` (stdlib) e seam `_request()` para mocks. | Produção usa `requests`; o fallback mantém o projeto testável em ambientes sem instalação de terceiros. |
| A6 | Chart.js vendorizado + HTMX + tokens do design system. | Sem CDN; shell existente. |
| A7 | Status derivado no servidor (RN-BI-01), não confiado a `Andamento`. | Texto livre de domínio desconhecido. |
| A8 | Permissões `pode_ver_bi_sgc`, `pode_sincronizar_bi_sgc`, `pode_ver_pii_bi_sgc`. | Backend valida; sidebar apenas esconde. |
| A9 | `SyncRun` + `auditar_bi_sgc` + auditoria de export/sync. | Rastreabilidade no padrão do projeto. |
| A10 | Kanban como alternância no detalhe (`visao=tabela|quadro`), sem rota/sidebar. | Mesmo dataset/filtros; default Tabela; URL compartilhável; menor risco. |
| A11 | `apps/sgc/kanban.py` puro para normalização/agrupamento. | Testável sem ORM pesado, sem migration ou dependência. |
| A12 | `coluna` como filtro de primeira classe na Tabela/CSV; ignorado/removido no Quadro. | Evita quadro de uma coluna; “Ver todos” vira drill-down para a Tabela. |

## 2. Modelo de dados

`Chamado`: `ocor_id` (unique), `numero`, `site`, `titulo`, `area`, `andamento`,
`classificacao`, `produto`, `solicitante_nome/email`, `po_nome/email`,
`tecnico_nome/email`, `tempo_aberto`, `data_abertura`, `data_fim`,
`data_cancelamento`, `status` (ABERTO/ENCERRADO/CANCELADO), `payload` (JSON bruto),
`sincronizado_em`; índices em abertura, status, área e classificação.

`SyncRun`: `iniciado_em`, `finalizado_em`, `status` (EXECUTANDO/OK/PARCIAL/ERRO),
`paginas`, `registros_recebidos`, `registros_upsert`, `mensagem`, `origem`
(COMANDO/BOTAO/CRON), `disparado_por` (FK opcional).

## 3. Algoritmo de sincronização

```
lock = pg_try_advisory_lock(HASH) no Postgres, senão cache.add("sgc_sync_lock", ttl)
se não adquiriu → SyncEmAndamento (sem criar SyncRun)
run = SyncRun(EXECUTANDO)
token = autenticar()  # POST /api/usuario/autenticar
pagina, recebidos, upserts = 1, 0, 0
enquanto pagina <= SGC_MAX_PAGINAS:
    GET consultar_ocorrencias_detalhes(Site=QUIIN,
        DataAbertura=SGC_SYNC_START, DataFechamento=hoje,
        PaginaNumero=pagina, PaginaTamanho=500)
    401 e não reautenticou → autenticar(); repetir a mesma página
    400 → fim (RN-BI-04)
    5xx/rede → 3 tentativas com backoff; se persistir → run=PARCIAL/ERRO
    200 → upsert transacional do lote por OcorId; recebidos += len(lote)
    orçamento de tempo (SGC_SYNC_BUDGET_SECONDS, default 240s) esgotado
        → run=PARCIAL (base preservada)
    len(lote) < 500 → fim
    atingiu SGC_MAX_PAGINAS sem página curta → erro explícito (não OK)
run.finalizar(status, páginas, recebidos, upserts)
```

O `SyncRun` é finalizado mesmo em falha. Exceções inesperadas também são
registradas e relançadas para não esconder bug de programação.

## 4. Módulos e arquivos

```
apps/sgc/
  apps.py, models.py, admin.py
  client.py          # auth, retry, paginação, seam _request
  sync.py            # lock, upsert, SyncRun
  metrics.py         # filtros, KPIs, séries, distribuições, stale
  kanban.py          # normalização, mapa de colunas e agrupamento (L7)
  views.py, urls.py
  management/commands/{sincronizar_sgc,auditar_bi_sgc,seed_sgc_demo}.py
  tests_{client,sync,metrics,views,kanban}.py
templates/sgc/{dashboard,_painel,_tabela,_drawer,_alternar_visao,_quadro}.html
static/js/{sgc_charts,sgc_filters,sgc_modal}.js
static/css/sgc.css
```

Rotas: `GET /bi/sgc/` (HTML ou parcial HTMX), `GET /bi/sgc/tabela/`,
`GET /bi/sgc/solicitantes/` (JSON), `GET /bi/sgc/chamado/<ocor_id>/` (conteúdo
do modal), `GET /bi/sgc/exportar.csv`, `POST /bi/sgc/sincronizar/`. O Kanban não
adiciona rota.

## 5. Filtros e estados

Filtros GET: `de`, `ate`, `area`, `classificacao`, `produto`, `andamento`,
`tecnico`, `solicitante`, `status`, `q`, `page`, `ordenar`, `coluna` e `visao`.
O período só é aplicado quando `de` e `ate` são datas válidas e `de <= ate`;
caso contrário o painel exibe aviso e não filtra. A busca cobre número e título.
A tabela ordena por abertura, número, status, área ou técnico.

`visao` aceita `tabela` (default, sem parâmetro na URL) e `quadro`; valores
inválidos caem em Tabela. `coluna` é o filtro de drill-down do quadro para a
Tabela: ele participa dos KPIs/gráficos/CSV enquanto `visao=tabela`; em
`visao=quadro` é ignorado e removido da URL (`query_sem_coluna`), para o quadro
mostrar todas as colunas. O toggle remove `page` e preserva os demais filtros.

Estados de UI: vazio (CTA de sincronização para gestor), stale (TTL
`SGC_STALE_MINUTES`), parcial/erro de API (snapshot + aviso explícito) e 403
(template existente). O estado `stale` considera o último run bem-sucedido:
`PARCIAL` e `ERRO` sempre exibem aviso, mesmo que o relógio seja recente.

## 6. Segurança e LGPD

- `SGC_API_LOGIN`/`SGC_API_SENHA` apenas em `.env`/Render; token só em memória.
- Nenhum log de headers, body de login ou token.
- E-mails apenas no drawer e no CSV de Master/Admin; Auditor recebe CSV sem PII.
- O admin do `Chamado` é somente leitura, restrito a Master/Admin e exclui o
  `payload` bruto para não expor PII fora do RBAC.
- CSV neutraliza fórmulas mesmo após TAB/CR/espaços iniciais (CSV injection).
- Exportação registra `AuditLog` (`EXPORTAR_BI_SGC`); sync manual fica em `SyncRun`.
- `seed_sgc_demo` recusa rodar com `DEBUG=False` sem `--force`; o `SyncRun`
  sintético é finalizado depois de `iniciado_em` para a auditoria passar.
- Timeouts, retry limitado, teto de páginas explícito, orçamento de tempo
  (`SGC_SYNC_BUDGET_SECONDS`) e lock anti-concorrência.
- Gunicorn no Render usa `--timeout 300`, acima do orçamento de 240s.

## 7. S0 — status desta entrega

O contrato de campos/parâmetros veio do Swagger público. Não houve acesso à API
real nem às credenciais GTI nesta sessão. Portanto:

- a resposta de autenticação é lida de forma tolerante (token/access_token/jwt,
  plano ou aninhado); o transporte tenta `requests` e recorre a `urllib`
  quando a dependência não está instalada;
- `TempoAberto` é armazenado, mas não usado em KPI nem exibido como métrica;
- `400` é tratado como sentinela de fim/base vazia;
- filtros usam os domínios já sincronizados, sem depender de endpoints auxiliares.

Antes do go-live, executar o S0 com payloads reais sanitizados (sem PII/segredos)
e, se o contrato divergir, abrir SPEC v1.2.

## 8. Kanban somente leitura (L7)

### 8.1 Contrato de `apps/sgc/kanban.py`

```python
COLUNAS = (("fila", "Fila"), ("andamento", "Em andamento"),
           ("aguardando", "Aguardando"), ("concluido", "Concluído"),
           ("cancelado", "Cancelado"), ("outros", "Outros"))
MAPA = {
    "backlog": "fila",
    "em atendimento": "andamento", "em analise": "andamento",
    "aguardando solicitante": "aguardando",
    "parado por questionamento": "aguardando",
    "concluido": "concluido", "encerrado": "concluido",
    "cancelado": "cancelado",
}

def normalizar(texto: str) -> str: ...
def coluna_de(andamento: str) -> str: ...          # desconhecido -> "outros"
def valores_da_coluna(slug: str) -> list[str]: ... # distintos p/ filtro ORM
def divergente(coluna: str, status: str) -> bool: ...
def agrupar_kanban(qs, hoje=None, limite=12) -> list[dict]: ...
```

`agrupar_kanban` retorna `[{slug, rotulo, total, restante, terminal, cards}]`;
cada card tem `ocor_id, numero, titulo, area, classificacao, tecnico_nome, dias,
data_fim, data_cancelamento, status, divergente`. `outros` só entra se
`total > 0`. A função não chama a API e usa `values()` para evitar N+1.
Ativas: `data_abertura asc, -ocor_id`; terminais:
`coalesce(data_fim, data_cancelamento) desc, -ocor_id`.

### 8.2 Contexto novo

`views.contexto_dashboard` adiciona:

- `visao` (`"tabela"` ou `"quadro"`);
- `kanban` somente quando `visao == "quadro"`;
- `query_sem_visao`, `query_sem_coluna`;
- `filtros.coluna`, `coluna_rotulo`.

`filtrar_chamados` resolve `coluna` via `kanban.valores_da_coluna(slug)`; slug
inválido é ignorado. O CSV e os KPIs respeitam `coluna` na Tabela.

### 8.3 IDs e gates

Como `RF-BI-11` (modal), `RN-BI-07` (RBAC) e `RNF-BI-07` (orçamento de sync) já
existem, o delta usa **RF-BI-12/13/14**, **RN-BI-08/09/10/11** e
**RNF-BI-08/09**. `US-BI-04`, `AC-BI-17..24` e `T27..T34` estão livres.

- **G7.0 aprovado em 2026-12-02** com o mapa §8.1, validado em 344 chamados
  (9 valores distintos; Outros=0; 0 divergências).
- **T34**: regressão significa “sem novas falhas” contra o baseline; as 4
  falhas legadas de `apps.core.tests_navegacao` permanecem documentadas.
- **Tailwind**: o build está bloqueado neste ambiente; a UI L7 usará classes já
  compiladas + `static/css/sgc.css`, sem novas classes que exijam rebuild.
