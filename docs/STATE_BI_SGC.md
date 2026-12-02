# STATE — BI SGC

SPEC: v1.1 (delta Kanban) | Gate atual: G7.2 concluído | Onda: L7-T2 concluída
Atualizado em: 2026-12-02

| Tarefa | Loop | Tentativas | Status | Evidência (comando → resultado) | Commit |
|---|---|---|---|---|---|
| L0-T1 docs SDD | 1 | 1/3 | ✅ | `docs/SPEC_BI_SGC.md`, `PLAN`, `TASKS`, `STATE`, `specs/bi-sgc.md` | 4ba6b58 |
| L1-T1 client | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_client` → 19 passed | 4ba6b58 |
| L2-T1 models/sync | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_sync` → 12 passed | 4ba6b58 |
| L3-T1 metrics/views | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_metrics apps.sgc.tests_views` → 17 + 25 passed | 4ba6b58 |
| L3-T2 comandos | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_commands` → 9 passed; `tests_admin` → 3 passed | 4ba6b58 |
| L4-T1 UI/sidebar | 1 | 1/3 | ✅ | `manage.py test apps.sgc` → 85 passed; item da sidebar testado | 4ba6b58 |
| L4-T2 Solicitante autocomplete | 1 | 1/3 | ✅ | endpoint JSON, combobox Alpine, filtro parcial; `tests_views.SolicitantesEndpointTests` | 4066707 |
| L4-T3 Detalhe em modal | 1 | 1/3 | ✅ | `<dialog>` nativo, foco/Esc/backdrop, conteúdo reutilizado | 4066707 |
| L5-T1 E2E/axe | 1 | 1/3 | ✅ | `npx playwright test --config=playwright.sgc.config.ts` → 6 passed; axe carregado/vazio/modal 0 critical/serious | 4066707 |
| L5-T2 auditoria | 1 | 1/3 | ✅ | `manage.py auditar_bi_sgc` → exit 0 (24 chamados, 0 divergências) | 4ba6b58 |
| L7-T0 delta Kanban | — | 1/3 | ✅ | SPEC v1.1/PLAN §8/TASKS L7/specs T27..T34; G7.0 aprovado | 2ec5ee5 |
| L7-T1 kanban.py | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_kanban` → 13 passed | 5b8a84c |
| L7-T2 filtros/contexto | 1 | 1/3 | ✅ | `coluna` + `visao` + `kanban` + queries; `tests_metrics`/`tests_views` verdes | pendente |
| L7-T3 UI quadro/toggle | — | 0/3 | ⏳ | `_alternar_visao.html`, `_quadro.html`; T31/T33 | — |
| L7-T4 E2E/auditoria | — | 0/3 | ⏳ | T29/T31/T32/T33/T34; warnings | — |
| L6-T1 deploy | — | 0/3 | ⏳ | env vars no README/.env.example/render.yaml; smoke real pendente | — |

**Verificações executadas**

- `manage.py check` → no issues.
- `manage.py makemigrations --check --dry-run` → no changes.
- `manage.py migrate` → `sgc.0001_initial` aplicada.
- `manage.py seed_sgc_demo` 2× → `24 criados, 0 atualizados` e depois
  `0 criados, 24 atualizados` (idempotente).
- `manage.py auditar_bi_sgc` → exit 0.
- `manage.py test apps.sgc` → 112 testes, OK (inclui seed→auditoria, orçamento
  de tempo, banners PARCIAL/ERRO, admin sem PII, CSV injection, solicitante,
  modal e o Kanban L7-T1/T2).
- `npx playwright test --config=playwright.sgc.config.ts` → 6 testes, OK
  (clique real em barra do Chart.js, combobox de solicitante e modal com foco).
- G7.0: base local com 344 chamados, 9 valores de `Andamento`, todos cobertos
  pelo mapa v1.1; `Outros=0`; 0 divergências entre andamento terminal e status.

**Bloqueios/avisos**

- **S0 sem credenciais GTI**: nenhuma chamada real à API; parser de auth
  tolerante; `TempoAberto` fora dos KPIs até confirmação da unidade.
- **Tailwind build**: `manage.py tailwind build --force` falhou no ambiente
  (`ERR_DLOPEN_FAILED`, lightningcss nativo ausente). Os templates do SGC foram
  restringidos a classes já presentes no `tailwind.css` versionado; quando o
  CLI estiver funcional, rode o build e valide visualmente.
- **Regressão de navegação legada**: `apps.core.tests_navegacao` tem 3 falhas
  e 1 erro pré-existentes no HEAD (`PDI` × `PD&I`, ausência de “Relatórios” e
  do link de importação no sidebar). Nenhum é causado pelo grupo “Painéis”
  adicionado; a sidebar original não continha esses elementos. Para L7/T34, o
  gate é “nenhuma falha nova” contra esse baseline.
- **E2E**: cobre carregado, vazio e drill-down; o estado de erro de API
  (banner com snapshot) não tem teste E2E dedicado.
- **L7 Tailwind**: o build continua bloqueado por `lightningcss`; a UI do quadro
  deve usar classes já compiladas + `static/css/sgc.css`, sem exigir rebuild.

## Próximo passo

1. Implementar **L7-T1** (`kanban.py` + `tests_kanban.py`) após o G7.0 aprovado.
2. Seguir L7-T2, L7-T3 e L7-T4 com TDD/regressão e E2E.
3. Executar o S0 com a GTI (payloads sanitizados) e configurar as credenciais no
   Render para o smoke real.
4. Se o schema de auth divergir, abrir SPEC v1.2 antes de ajustar o client.
