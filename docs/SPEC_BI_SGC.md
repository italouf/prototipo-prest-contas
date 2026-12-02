# SPEC — BI de Chamados SGC (site QUIIN)

**Versão:** 1.0 (implementação inicial)
**Status:** em implementação; S0 de contrato ao vivo pendente de credenciais GTI
**Módulo:** `apps.sgc` · rota `/bi/sgc/` · namespace `sgc`
**Documentos irmãos:** `docs/PLAN_BI_SGC.md`, `docs/TASKS_BI_SGC.md`, `docs/STATE_BI_SGC.md`, `specs/bi-sgc.md`

## 1. Escopo

Painel BI operacional dos chamados do SGC Plus para o site **QUIIN**, com ingestão
periódica server-side, snapshot local, KPIs, gráficos, filtros combináveis,
drill-down, tabela detalhada, exportação CSV e atualização manual auditada.

**Fora de escopo (v1):** abertura/edição de chamados, anexos, esforço, SLA,
cruzamento com pilares/indicadores EMBRAPII, edição de dados na origem,
notificações e qualquer chamada do navegador à API SGC.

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

## 6. User stories e critérios de aceite

| ID | História | AC |
|---|---|---|
| US-BI-01 | Como gestor, quero acompanhar backlog, throughput e gargalos por área/técnico. | AC-BI-01..08 |
| US-BI-02 | Como operador autorizado, quero atualizar a base sob demanda e ver o resultado. | AC-BI-09..12 |
| US-BI-03 | Como auditor, quero exportar e conferir os números sem editar a base. | AC-BI-13..16 |

Os critérios AC-BI-01..16 estão detalhados em `specs/bi-sgc.md` (T01..T24).

## 7. Perguntas abertas do S0 (GTI)

| # | Pergunta | Status |
|---|---|---|
| Q1 | Schema real da resposta de autenticação (nome do token, expiração). | Aberta; parser tolerante implementado |
| Q2 | Unidade de `TempoAberto` (horas/dias). | Aberta; campo não usado em KPI |
| Q3 | Semântica de `400` na página 1 (base vazia × filtro inválido). | Aberta; tratado como base vazia |
| Q4 | Domínio de `Andamento`/`Classificacao`/`Area` do site QUIIN. | Aberta; filtros derivam do banco |
| Q5 | Validade do token, comportamento em 401, rate limit, inclusividade do período e timezone. | Aberta |
| Q6 | A credencial BI acessa endpoints auxiliares (`/api/cadastros/...`). | Aberta; fallback por dados sincronizados |

> Nenhuma credencial real foi usada nesta implementação. O S0 deve ser
> executado com evidências sanitizadas antes do go-live e pode gerar SPEC v1.1.
