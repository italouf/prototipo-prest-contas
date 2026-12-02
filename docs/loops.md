# Loops de implementação

| Loop | Objetivo | Status | Critérios de saída |
|---|---|---|---|
| LOOP 0 | SDD, requisitos, modelo de dados, docs, estrutura | ✅ Concluído | Especificação clara; estrutura de pastas criada |
| LOOP 1 | Projeto Django base, usuário customizado, grupos, login, admin | ✅ Concluído | Login local OK; admin acessível; grupos via seed; auditoria de login |
| LOOP 2 | Pilares, indicadores, metas, períodos + admin + migrations | ✅ Concluído | CRUD via admin; competência única; metas com vigência |
| LOOP 3 | Lançamentos (rascunho/envio/aprovação/devolução) e dashboards | ✅ Concluído | PontoFocal lança seu pilar; Master vê consolidado; percentual correto |
| LOOP 4 | Fechamento/reabertura com justificativa, snapshot, auditoria, relatório mensal HTML | ✅ Concluído | Fechado bloqueia edição; auditoria registra; relatório imprimível |
| LOOP 5 | Financeiro consolidado + importação CSV atômica | ✅ Concluído | CSV válido importa; inválido rejeita sem registros parciais |
| LOOP 6 | seed_demo completo + documentação final + validações | ✅ Concluído | Rodar `migrate`, `seed_demo` (2x), `test`, `runserver` |

## Evidências de validação local

- `python manage.py check` — sem erros.
- `python manage.py test` — suíte completa de testes Django.
- `python manage.py seed_demo` executado 2× sem duplicidade.
- Smoke test com `runserver` + requisições HTTP locais.
- E2E Playwright (Chromium) cobrindo login, permissões, lançamento, aprovação, relatório e financeiro.

## Observações

- Skill `impeccable` localizada em `.opencode/skills/impeccable/` e aplicada:
  `init` → `PRODUCT.md` + entrevista, playbooks carregados, detector `detect.mjs`
  executado, 4 violações do craft-floor corrigidas (0 findings na reexecução).
- MCP `playwright-test` configurado em `opencode.json` (agentes
  planner/generator/healer). Os agentes não estavam expostos nesta sessão;
  os testes E2E foram escritos em `tests/e2e/` e executados via
  `npx playwright test` (8 testes verdes).

## LOOP BI-SGC — Chamados SGC no SIG QuIIN (2026-11-30)

| Loop | Objetivo | Status | Critérios de saída |
|---|---|---|---|
| BI-L0 | SPEC, PLAN, TASKS, STATE e plano de teste | ✅ | Contrato canônico e ACs documentados; G0 humano pendente |
| BI-L1 | Cliente SGC (auth, retry, paginação) | ✅ | `tests_client` 19 verdes; sem rede nos testes |
| BI-L2 | Ingestão, models, migration e comandos | ✅ | `tests_sync` 12 verdes; seed 2× idempotente |
| BI-L3 | Métricas, views, RBAC, CSV e auditoria | ✅ | `tests_metrics` 17 + `tests_views` 25 + `tests_commands` 9 + `tests_admin` 3 |
| BI-L4 | Painel, Chart.js, HTMX, drawer/Modal e sidebar | ✅ | `apps.sgc` 103 verdes; item oculto sem permissão |
| BI-L5 | `auditar_bi_sgc`, regressão e E2E/axe | ✅ | Comando exit 0; Playwright 6/6; axe 0 serious |
| BI-L6 | Env vars, cron e smoke de produção | 🟡 | Preparação ✅ (`render.yaml`, cron, S0 doc); smoke real bloqueado pela GTI |
| BI-L7 | Kanban somente leitura (delta SDD + implementação T1..T4) | ✅ | T0..T4 concluídos; 118 testes; E2E 9/9; axe 0 serious |

**Evidências (2026-11-30):**

- `manage.py test apps.sgc` → 118 testes, OK (90 anteriores + 28 do kanban).
- `manage.py auditar_bi_sgc` → exit 0 (24 chamados fictícios, 0 divergências).
- `manage.py seed_sgc_demo` 2× → 24 criados/0 atualizados; 0 criados/24
  atualizados.
- `npx playwright test --config=playwright.sgc.config.ts` → 9 testes, OK;
  axe sem violações critical/serious nos estados carregado, vazio, modal e quadro.
- `manage.py tailwind build --force` → falhou por `ERR_DLOPEN_FAILED`
  (lightningcss nativo); templates restringidos ao CSS já compilado.
- `apps.core.tests_navegacao` → 3 falhas e 1 erro pré-existentes no HEAD,
  sem relação com o grupo “Painéis”.
- G7.0 do Kanban (2026-12-02): mapa aprovado com 344 chamados reais, 9 valores
  de `Andamento` cobertos, Outros=0 e 0 divergências; T27..T34 implementados.
- `auditar_bi_sgc` → exit 0; warnings de `outros`/divergência não alteram o
  exit code. A regressão de navegação mantém as 4 falhas legadas do baseline.

O S0 permanece bloqueado por ausência das credenciais GTI; nenhuma chamada real
à API foi feita. A L7 (Kanban) foi concluída; a preparação L6-T0 está pronta em
`docs/S0_SGC.md`, com cron opcional e checklist de smoke. O L6-T1 depende da
credencial e da janela da GTI.
