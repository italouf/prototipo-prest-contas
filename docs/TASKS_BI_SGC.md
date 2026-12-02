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

## Status desta entrega

- L0: documentos criados; G0 registrado como pendente de aprovação humana.
- L1/L2/L3/L4: **concluídos**; `manage.py test apps.sgc` → 90 testes verdes.
- Ajuste UX: solicitante com autocomplete e detalhe em modal nativo; E2E 6/6.
- S0: **bloqueado** — não há credenciais GTI no ambiente; nenhuma chamada real foi feita.
- L5: **concluído no que o ambiente permitiu** — `auditar_bi_sgc` exit 0;
  Playwright/axe 4 testes verdes (carregado, vazio, drill-down e RBAC). O estado
  de erro de API não tem E2E dedicado.
- Tailwind: build falhou por `ERR_DLOPEN_FAILED` (lightningcss nativo ausente);
  templates do SGC usam classes já compiladas no CSS versionado.
- L6: não executado; credenciais e smoke de produção dependem da GTI.

## Definition of Done

Todos os AC-BI com Txx verde; `auditar_bi_sgc` exit 0; sync 2× idempotente;
falha preserva base; RBAC nos dois perfis; `tailwind build` + `collectstatic`;
env vars configuradas; smoke prod; `docs/decisoes.md`, `docs/loops.md` e STATE
atualizados; zero segredos no histórico.
