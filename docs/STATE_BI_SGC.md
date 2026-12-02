# STATE — BI SGC

SPEC: v1.0 | Gate atual: G0 (SPEC criada; aprovação humana pendente) | Onda: L5
Atualizado em: 2026-12-02

| Tarefa | Loop | Tentativas | Status | Evidência (comando → resultado) | Commit |
|---|---|---|---|---|---|
| L0-T1 docs SDD | 1 | 1/3 | ✅ | `docs/SPEC_BI_SGC.md`, `PLAN`, `TASKS`, `STATE`, `specs/bi-sgc.md` | 4ba6b58 |
| L1-T1 client | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_client` → 19 passed | 4ba6b58 |
| L2-T1 models/sync | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_sync` → 12 passed | 4ba6b58 |
| L3-T1 metrics/views | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_metrics apps.sgc.tests_views` → 17 + 25 passed | 4ba6b58 |
| L3-T2 comandos | 1 | 1/3 | ✅ | `manage.py test apps.sgc.tests_commands` → 9 passed; `tests_admin` → 3 passed | 4ba6b58 |
| L4-T1 UI/sidebar | 1 | 1/3 | ✅ | `manage.py test apps.sgc` → 85 passed; item da sidebar testado | 4ba6b58 |
| L4-T2 Solicitante autocomplete | 1 | 1/3 | ✅ | endpoint JSON, combobox Alpine, filtro parcial; `tests_views.SolicitantesEndpointTests` | pendente |
| L4-T3 Detalhe em modal | 1 | 1/3 | ✅ | `<dialog>` nativo, foco/Esc/backdrop, conteúdo reutilizado | pendente |
| L5-T1 E2E/axe | 1 | 1/3 | ✅ | `npx playwright test --config=playwright.sgc.config.ts` → 6 passed; axe carregado/vazio/modal 0 critical/serious | pendente |
| L5-T2 auditoria | 1 | 1/3 | ✅ | `manage.py auditar_bi_sgc` → exit 0 (24 chamados, 0 divergências) | 4ba6b58 |
| L6-T1 deploy | — | 0/3 | ⏳ | env vars no README/.env.example/render.yaml; smoke real pendente | — |

**Verificações executadas**

- `manage.py check` → no issues.
- `manage.py makemigrations --check --dry-run` → no changes.
- `manage.py migrate` → `sgc.0001_initial` aplicada.
- `manage.py seed_sgc_demo` 2× → `24 criados, 0 atualizados` e depois
  `0 criados, 24 atualizados` (idempotente).
- `manage.py auditar_bi_sgc` → exit 0.
- `manage.py test apps.sgc` → 90 testes, OK (inclui seed→auditoria, orçamento
  de tempo, banners PARCIAL/ERRO, admin sem PII, CSV injection, solicitante e
  modal).
- `npx playwright test --config=playwright.sgc.config.ts` → 6 testes, OK
  (clique real em barra do Chart.js, combobox de solicitante e modal com foco).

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
  adicionado; a sidebar original não continha esses elementos.
- **E2E**: cobre carregado, vazio e drill-down; o estado de erro de API
  (banner com snapshot) não tem teste E2E dedicado.

## Próximo passo

1. Aprovar a SPEC no G0 e executar o S0 com a GTI (payloads sanitizados).
2. Rodar `tailwind build --force` em ambiente com o módulo nativo disponível.
3. Configurar `SGC_API_LOGIN`/`SGC_API_SENHA` no Render e fazer o smoke real.
4. Se o schema de auth divergir, abrir SPEC v1.1 antes de ajustar o client.
