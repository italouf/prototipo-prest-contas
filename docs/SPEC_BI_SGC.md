# SPEC — BI de Chamados SGC (site QUIIN)

**Versão:** 1.1 (delta Kanban somente leitura — L7)
**Status:** G7.0 aprovado em 2026-12-02; implementação L7-T1..T4 pendente; S0 de contrato ao vivo pendente de credenciais GTI
**Módulo:** `apps.sgc` · rota `/bi/sgc/` · namespace `sgc`
**Documentos irmãos:** `docs/PLAN_BI_SGC.md`, `docs/TASKS_BI_SGC.md`, `docs/STATE_BI_SGC.md`, `specs/bi-sgc.md`

## 1. Escopo

Painel BI operacional dos chamados do SGC Plus para o site **QUIIN**, com ingestão
periódica server-side, snapshot local, KPIs, gráficos, filtros combináveis,
drill-down, tabela detalhada, exportação CSV, detalhe em modal e atualização
manual auditada. A v1.1 acrescenta um **quadro Kanban somente leitura** como
segunda lente do mesmo detalhe, alternável com a Tabela.

**Fora de escopo (v1/v1.1):** abertura/edição/movimentação de chamados, drag-and-drop,
anexos, esforço, SLA, cruzamento com pilares/indicadores EMBRAPII, edição de
dados na origem, notificações e qualquer chamada do navegador à API SGC.

## 2. Contrato canônico da API SGC Plus

Fonte: OpenAPI 3.0.1 público (`apisgcplus.fieb.org.br`) e Swagger do endpoint.
Segurança global: **Bearer JWT**. O schema da resposta de autenticação e os
erros 400/401 não estão documentados; ver S0.

**Autenticação:** `POST /api/usuario/autenticar`
Body: `UsuarioLoginRequest {Login, Senha}` (Login com 3–20 caracteres).

**Dados:** `GET /api/ocorrencia/v1/consultar_ocorrencias_detalhes` → `200: VwDetalhesOcorrencia[]`

| Campo (case exato) | Tipo | Observação |
|---|---|---|
| `OcorId` | int64 | Chave natural de upsert |
| `OcorNumero` | string | Não converter para inteiro |
| `SiteDescricao`, `Titulo`, `AreaDescricao`, `Andamento`, `Classificacao`, `Produto` | string nullable | Domínio de `Andamento` a confirmar no S0 |
| `SolicitanteNome/Email`, `PoNome/Email`, `TecnicoNome/Email` | string nullable | Dados pessoais (LGPD) |
| `TempoAberto` | double nullable | Unidade desconhecida; **não usar em KPI antes do S0** |
| `DataAbertura`, `DataFim`, `DataCancelamento` | date-time nullable | `DataFim` = encerramento |

**Parâmetros:** `OcorId`, `NumeroOcorrencia`, `Area`, `Classificacao`, `Site`
(≥1 obrigatório; usamos sempre `Site=QUIIN`); `DataAbertura` + `DataFechamento`
(`aaaa-MM-dd`; filtram a **data de abertura**, não o encerramento; só valem
juntos); `PaginaNumero` (default 1); `PaginaTamanho` (1–500, default 25).

**Paginação:** `PaginaTamanho=500` até `len(lote) < 500` ou HTTP 400 (sentinela
de fim/base vazia). Teto de segurança: 200 páginas.

## 3. Requisitos funcionais

| ID | Requisito | Critério de aceite |
|---|---|---|
| RF-BI-01 | Sincronizar todos os chamados QUIIN com paginação de 500. | T03/T04/T05 |
| RF-BI-02 | Upsert por `OcorId`; repetir o sync não duplica nem perde registros. | T08 |
| RF-BI-03 | KPIs: total, backlog, encerrados, cancelados (%), tempo médio de resolução e idade média do backlog. | T17 |
| RF-BI-04 | Gráficos: aberturas×encerramentos/mês, aging, área, classificação, produto (top 10), andamento, técnicos. | T17/T18 |
| RF-BI-05 | Filtros combináveis via querystring, HTMX sem reload e URL compartilhável, incluindo solicitante com combobox/autocomplete. | T16/T17/T18/T25 |
| RF-BI-06 | Clique em gráfico aplica filtro cruzado na tabela. | T20 |
| RF-BI-07 | Tabela paginada/ordenável e CSV respeitando os filtros. | T17/T19 |
| RF-BI-08 | Item “Chamados SGC” na sidebar somente para perfis autorizados; rota protegida no backend. | T13/T14/T15 |
| RF-BI-09 | Botão “Atualizar dados” (POST), banner de última sync, stale por TTL e snapshot em caso de API fora do ar. | T21/T22 |
| RF-BI-10 | Comandos `sincronizar_sgc`, `auditar_bi_sgc` e `seed_sgc_demo`. | T23 |
| RF-BI-11 | Detalhe do chamado em modal nativo acessível, com foco preso, `Esc`/backdrop e retorno de foco. | T26 |
| RF-BI-12 | Alternar a área de detalhe entre `Tabela` e `Quadro` via HTMX, com `visao=quadro` na querystring; default `tabela` com URL limpa; sem rota nem item de sidebar novos. | T29 |
| RF-BI-13 | Quadro Kanban somente leitura com colunas canônicas, contagem total por coluna, teto de 12 cards e link “Ver todos (N)” para a Tabela com `coluna=<slug>`. | T27/T28/T31 |
| RF-BI-14 | Filtro `coluna` combinável com os demais filtros, refletido em KPIs, gráficos, Tabela e CSV; chip removível. Em `visao=quadro`, `coluna` é ignorada e removida da URL para preservar o quadro completo. | T30 |

## 4. Requisitos não funcionais

| ID | Requisito |
|---|---|
| RNF-BI-01 | Credenciais e token só em ambiente/memória; nunca em log, banco, fixture ou prompt. |
| RNF-BI-02 | Painel renderiza em ≤2s com 10k chamados; agregação no ORM/Python local. |
| RNF-BI-03 | Timeouts 10s/60s; 3 tentativas com backoff em 5xx/rede; re-auth única em 401. |
| RNF-BI-04 | Sem CDN; Chart.js vendorizado; axe-core sem violações nos estados vazio/carregado e no modal; o banner de erro de API é coberto por teste de template. |
| RNF-BI-05 | Nenhum teste toca a API real; fixtures sintéticas/sanitizadas. |
| RNF-BI-06 | Sync concorrente bloqueado (advisory lock no Postgres; cache no SQLite de dev). |
| RNF-BI-07 | Sync manual com orçamento de 240s e timeout do Gunicorn de 300s; teto de páginas explícito (não silencioso). |
| RNF-BI-08 | Agrupamento do quadro só executa quando `visao=quadro`; ≤6 queries extras; projeção `values()` sem N+1; ≤72 cards renderizados (5 colunas ×12 + Outros). |
| RNF-BI-09 | Quadro 100% somente leitura: zero `draggable`/handlers de drag-and-drop; axe sem violações nos estados carregado e vazio; headings e listas semânticas; PII nunca nos cards. |

## 5. Regras de negócio

- **RN-BI-01** Status derivado: `DataCancelamento` ≠ null → **Cancelado**; senão
  `DataFim` ≠ null → **Encerrado**; senão **Aberto**. Precedência do cancelamento.
- **RN-BI-02** Aging e tempo de resolução calculados por `DataAbertura`/`DataFim`
  no timezone do projeto. `TempoAberto` da API não entra em KPI até o S0.
- **RN-BI-03** `DataAbertura`/`DataFechamento` da API filtram a data de abertura;
  enviar as duas ou nenhuma.
- **RN-BI-04** `400` na página 1 = base vazia (run OK, 0 registros); `400` em
  página >1 = fim da extração (run OK).
- **RN-BI-05** Falha no meio do sync → `SyncRun=PARCIAL/ERRO`, base anterior intacta.
- **RN-BI-06** E-mails visíveis apenas no drawer/CSV para Master/Admin; seeds e
  fixtures usam dados fictícios.
- **RN-BI-07** Sync manual restrito a Master/Admin; leitura aberta a Master,
  Admin, Liderança e Auditor; PontoFocal não acessa o módulo.
- **RN-BI-08** Normalização de `Andamento`: `strip → casefold → NFKD sem
  combining → colapsar espaços`; mapa fixo da §8; valor desconhecido → `outros`.
- **RN-BI-09** A coluna do card vem do `Andamento` normalizado; KPIs continuam
  no status derivado por datas (RN-BI-01). Divergência entre coluna terminal e
  `ABERTO` (ou coluna ativa e status não `ABERTO`) gera badge ⚠ e warning em
  `auditar_bi_sgc`, sem alterar o exit code.
- **RN-BI-10** Ordenação do quadro: colunas ativas por `data_abertura asc,
  -ocor_id`; terminais por `coalesce(data_fim, data_cancelamento) desc,
  -ocor_id`.
- **RN-BI-11** `coluna` inválido é ignorado (não é erro); `outros` representa os
  valores distintos cujo normalizado não está no mapa; em `visao=quadro`,
  `coluna` é ignorado/removido da URL.

## 6. User stories e critérios de aceite

| ID | História | AC |
|---|---|---|
| US-BI-01 | Como gestor, quero acompanhar backlog, throughput e gargalos por área/técnico. | AC-BI-01..08 |
| US-BI-02 | Como operador autorizado, quero atualizar a base sob demanda e ver o resultado. | AC-BI-09..12 |
| US-BI-03 | Como auditor, quero exportar e conferir os números sem editar a base. | AC-BI-13..16 |
| US-BI-04 | Como gestor, quero ver em que etapa cada demanda está, sem poder alterá-la, e saltar para a lista filtrada de uma coluna. | AC-BI-17..24 |

Os critérios AC-BI-01..24 estão detalhados em `specs/bi-sgc.md` (T01..T34).

## 7. Perguntas abertas do S0 (GTI)

| # | Pergunta | Status |
|---|---|---|
| Q1 | Schema real da resposta de autenticação (nome do token, expiração). | Aberta; parser tolerante implementado |
| Q2 | Unidade de `TempoAberto` (horas/dias). | Aberta; campo não usado em KPI |
| Q3 | Semântica de `400` na página 1 (base vazia × filtro inválido). | Aberta; tratado como base vazia |
| Q4 | Domínio de `Andamento`/`Classificacao`/`Area` do site QUIIN. | Parcialmente respondida: 9 valores de `Andamento` observados na base local e cobertos pelo mapa v1.1; a GTI ainda deve confirmar o domínio oficial |
| Q5 | Validade do token, comportamento em 401, rate limit, inclusividade do período e timezone. | Aberta |
| Q6 | A credencial BI acessa endpoints auxiliares (`/api/cadastros/...`). | Aberta; fallback por dados sincronizados |

> Nenhuma credencial real foi usada nesta implementação. O S0 deve ser
> executado com evidências sanitizadas antes do go-live e pode gerar SPEC v1.2.

## 8. Quadro Kanban somente leitura (v1.1)

O quadro é uma lente do mesmo dataset/filtros; não cria rota, item de sidebar,
modelo, migration ou dependência. A alternância fica no cabeçalho do detalhe e
o default é `Tabela`.

### 8.1 Mapa canônico de colunas

Normalização: `strip → casefold → NFKD sem combining → colapsar espaços`.

| Ordem | Slug | Rótulo | Valores normalizados aceitos |
|---|---|---|---|
| 1 | `fila` | Fila | `backlog` |
| 2 | `andamento` | Em andamento | `em atendimento`, `em analise` |
| 3 | `aguardando` | Aguardando | `aguardando solicitante`, `parado por questionamento` |
| 4 | `concluido` | Concluído | `concluido`, `encerrado` |
| 5 | `cancelado` | Cancelado | `cancelado` |
| 6 | `outros` | Outros | qualquer normalizado fora do mapa (condicional) |

Evidência do G7.0 (base local, 2026-12-02): 344 chamados; `Concluído` 263,
`Concluido` 36, `Em atendimento` 11, `Backlog` 8, `Encerrado` 7,
`Aguardando solicitante` 7, `Em análise` 6, `Cancelado` 4,
`Parado por questionamento` 2; **Outros = 0** e **0 divergências** de status.

### 8.2 Regras de UX

- Colunas na ordem fixa acima; `Outros` só aparece se `total > 0`.
- Cards são botões que abrem o modal existente (`hx-get` para
  `sgc:chamado`, foco/Esc/backdrop e PII iguais ao modal da Tabela).
- Sem `draggable`, sem cursor de grab, sem drop-zones; legenda
  “Espelho do SGC — somente leitura” com 🔒.
- Ativas ordenadas por abertura ascendente; terminais por data de
  fim/cancelamento descendente (RN-BI-10).
- Teto de 12 cards/coluna; “Ver todos (N) →” abre a Tabela com
  `coluna=<slug>` preservando os demais filtros.
- Card: número, título com 2 linhas, chips área/classificação, técnico truncado,
  aging nas ativas e data terminal nas concluídas/canceladas; ⚠ se divergente;
  nenhum e-mail.
- Mobile: `overflow-x-auto` + `scroll-snap`, colunas `w-72 shrink-0`; não
  empilhar verticalmente.
- A11y: `<section aria-labelledby>` por coluna, heading + contagem,
  `<ul role="list">`; axe carregado/vazio.

### 8.3 Semântica de `coluna` e `visao`

- `visao ∈ {tabela, quadro}`; inválido → `tabela`; default sem `visao` na URL.
- `coluna` é filtro da Tabela/CSV e dos KPIs/gráficos enquanto a Tabela está
  ativa.
- Em `visao=quadro`, `coluna` é ignorada e removida da URL para o quadro
  mostrar todas as colunas; “Ver todos” leva à Tabela com `coluna`.
- Trocar de vista remove `page`; o toggle preserva todos os demais filtros.
