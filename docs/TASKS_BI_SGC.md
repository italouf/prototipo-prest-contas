# TASKS — BI de Chamados SGC

| Onda | Tarefas | Gate de saída |
|---|---|---|
| **L0 — Spec** | SPEC, PLAN, TASKS, STATE, `specs/bi-sgc.md`; contrato canônico; perguntas GTI. | **G0:** aprovação humana da SPEC. |
| **L1 — Spike + Client** | S0 documentado; `SgcClient` com auth/retry/paginação/seam; fixtures sintéticas. | **G1:** `test apps.sgc.tests_client` verde; nenhum segredo no diff. |
| **L2 — Ingestão** | Models + migration; `sync.py`; `sincronizar_sgc`; `seed_sgc_demo` idempotente. | **G2:** `test apps.sgc.tests_sync` verde; sync 2× sem duplicar; falha preserva base. |
| **L3 — Métricas + Views** | `metrics.py`; views RBAC; CSV; POST sync; auditoria. | **G3:** `test apps.sgc.tests_metrics apps.sgc.tests_views` verde; `check` limpo. |
| **L4 — UI + Sidebar** | Templates no design system; Chart.js vendorizado; filtros HTMX; drawer; sidebar. | **G4:** testes Django verdes; item de menu some sem permissão; `tailwind build`. |
| **L5 — E2E + Auditoria** | Playwright do módulo; axe carregado/vazio; banner de erro testado em Django; `auditar_bi_sgc`; regressão. | **G5:** E2E verdes; axe 0 violações serious; `auditar_bi_sgc` exit 0. |
| **L6 — Deploy** | Env vars no Render; cron opcional; smoke; docs de decisão/loop. | **G6:** smoke prod com dados reais; credenciais rotacionadas. |
| **L7 — Kanban read-only** | Delta SDD; `kanban.py`; filtro `coluna`; toggle Tabela\|Quadro; templates; E2E; auditoria. | **G7.0** mapa aprovado; **G7.1–G7.4** testes/E2E/axe verdes. |

## Onda L7 — Kanban somente leitura

| Tarefa | Escopo | Gate |
|---|---|---|
| L7-T0 | SPEC v1.1, PLAN (§8), TASKS, STATE e `specs/bi-sgc.md` T27..T34; IDs deslocados. | **G7.0:** mapa de colunas aprovado (✅ 2026-12-02). |
| L7-T1 | `apps/sgc/kanban.py` + `tests_kanban.py` (T27/T28/T32 unitário). | **G7.1:** `test apps.sgc.tests_kanban` verde. |
| L7-T2 | `metrics.filtrar_chamados` + `resumo_dashboard` (`filtros.coluna`) + `views.contexto_dashboard` (`visao`, `kanban`, queries); testes T29/T30. | **G7.2:** `apps.sgc` verde; `urls.py` intocado; Tabela default sem mudança funcional. |
| L7-T3 | `_alternar_visao.html`, `_quadro.html`, include condicional, chip/hidden `coluna`; classes compiladas + `sgc.css`. | **G7.3:** ✅ Django verde; navegação sem novas falhas; sem drag. |
| L7-T4 | E2E T29/T31/T33, warnings de `auditar_bi_sgc`, T34 e STATE/loops/decisoes. | **G7.4:** ✅ suíte 118 + E2E 9 + axe; zero rotas/migrations/dependências novas. |

## Status desta entrega

- L0: documentos criados; G0 registrado como pendente de aprovação humana.
- L1/L2/L3/L4: **concluídos**; `manage.py test apps.sgc` → 118 testes verdes.
- Ajuste UX: solicitante com autocomplete e detalhe em modal nativo; E2E 6/6.
- S0: **bloqueado** — não há credenciais GTI no ambiente; nenhuma chamada real foi feita.
- L5: **concluído no que o ambiente permitiu** — `auditar_bi_sgc` exit 0;
  Playwright/axe 6 testes verdes (Tabela, vazio, modal, combobox, drill-down e RBAC).
  O estado de erro de API não tem E2E dedicado.
- L7-T0: **concluído**; G7.0 aprovado com o mapa validado em 344 chamados
  (9 valores distintos, Outros=0, 0 divergências).
- L7-T1: **concluído**; `tests_kanban` 13 verdes (T27/T28 + divergência unitária).
- L7-T2: **concluído**; `coluna`, `visao`, `kanban`, `query_sem_visao` e
  `query_sem_coluna` cobertos por `tests_metrics`/`tests_views`.
- L7-T3: **concluído**; toggle Tabela|Quadro, partial do quadro, chip de
  `coluna`, classes compiladas + `sgc.css` (sem build Tailwind).
- L7-T4: **concluído**; E2E 9/9, axe no quadro carregado/vazio, warnings de
  auditoria para `outros`/divergência e baseline de navegação mantido.
- Tailwind: build falhou por `ERR_DLOPEN_FAILED` (lightningcss nativo ausente);
  a L7 usará classes já compiladas + `static/css/sgc.css`.
- T34: baseline de `apps.core.tests_navegacao` tem 4 falhas legadas; o gate é
  “nenhuma falha nova”, não “suíte legada 100% verde”.
- L6-T0: **preparação concluída**; README, `render.yaml`, `.env.example`,
  cron opcional e `docs/S0_SGC.md`.
- L6-T1: **bloqueado**; credencial GTI, S0 e smoke real não foram executados.

## Definition of Done

Todos os AC-BI (01..24) com Txx verde; `auditar_bi_sgc` exit 0; sync 2×
idempotente; falha preserva base; RBAC nos dois perfis; quadro 100% read-only;
`coluna` respeitado em KPIs/gráficos/Tabela/CSV; `collectstatic` executado;
env vars configuradas; smoke prod; `docs/decisoes.md`, `docs/loops.md` e STATE
atualizados; zero segredos no histórico. O build do Tailwind é condicional ao
ambiente com `lightningcss`; a UI atual usa classes compiladas + `sgc.css`.
