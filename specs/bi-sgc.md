# Plano de teste — BI de Chamados SGC

Cada AC-BI referencia um caso `Txx`. A suíte Django fica em
`apps/sgc/tests_{client,sync,metrics,views,kanban}.py`; o E2E fica em
`tests/e2e/sgc/`. Os casos **T27..T34** pertencem à onda L7 (Kanban read-only)
e estão pendentes de implementação; T01..T26 permanecem como regressão.

| Caso | Comportamento | Teste automatizado | Status |
|---|---|---|---|
| T01 | Auth envia `Login`/`Senha` e extrai token sem logar segredo. | `tests_client.SgcClientAuthTests.test_autenticar_envia_login_senha_do_contrato_e_extrai_token` | ✅ |
| T02 | Credencial inválida → erro claro, sem sync. | `tests_client...test_autenticar_401_levanta_erro_de_autenticacao` + `tests_sync...test_falha_de_autenticacao...` | ✅ |
| T03 | Para em página curta. | `tests_client...test_iter_para_em_pagina_curta` | ✅ |
| T04 | Para em 400 na página >1. | `tests_client...test_iter_400_em_pagina_maior_encerra_sem_erro` | ✅ |
| T05 | 400 na página 1 → base vazia, run OK. | `tests_client...test_iter_400_na_primeira_pagina_e_base_vazia` + `tests_sync...test_base_vazia...` | ✅ |
| T06 | 401 no meio → re-auth única e retoma a mesma página. | `tests_client...test_iter_401_reautentica_uma_vez...` | ✅ |
| T07 | 5xx/rede → 3 tentativas; run PARCIAL; base intacta. | `tests_client...test_consultar_retenta_5xx...` + `tests_sync...test_falha_no_meio...` | ✅ |
| T08 | Upsert idempotente por `OcorId`. | `tests_sync...test_upsert_e_idempotente_e_atualiza_campos` | ✅ |
| T09 | Encerramento/cancelamento atualiza status. | `tests_sync...test_sincroniza_e_deriva_status...` | ✅ |
| T10 | Precedência do cancelamento na derivação. | `tests_sync...test_derivar_status_usa_datas_e_nao_texto` | ✅ |
| T11 | Payload com nulls não quebra. | `tests_sync...test_payload_com_nulos...` | ✅ |
| T12 | Lock anti-concorrência. | `tests_sync...test_lock_impede_sincronizacao_concorrente` | ✅ |
| T13 | Rota exige login. | `tests_views.AcessoTests.test_rota_exige_login` | ✅ |
| T14 | Perfil sem permissão → 403 + sidebar oculta. | `tests_views...test_perfil_sem_permissao_recebe_403` / `test_item_da_sidebar...` | ✅ |
| T15 | Perfil autorizado vê menu e painel. | `tests_views...test_gestor_auditor_e_lideranca_veem_o_painel` | ✅ |
| T16 | Período só filtra com 2 datas válidas. | `tests_metrics.FiltrosTests.test_periodo_so_filtra...` + `tests_views...` | ✅ |
| T17 | Filtros refletem em KPIs, tabela e CSV. | `tests_metrics.ResumoTests.test_filtros_afetam...` + `tests_views.ExportacaoTests...` | ✅ |
| T18 | Busca por número/título. | `tests_metrics.FiltrosTests.test_busca_por_numero_ou_titulo` | ✅ |
| T19 | Paginação da tabela. | `tests_views.DashboardTests.test_tabela_paginada` | ✅ |
| T20 | Drill-down de gráfico aplica filtro. | `tests/e2e/sgc/bi_sgc.spec.ts` (clique real na barra Chart.js) | ✅ |
| T21 | Botão sync (mock) atualiza banner e auditoria/`SyncRun`. | `tests_views.SincronizacaoManualTests...` (inclui banner de sucesso no HTMX) | ✅ |
| T22 | Banner stale por TTL. | `tests_metrics.ResumoTests.test_estado_stale_por_ttl` + `tests_views...test_banner_stale...` | ✅ |
| T23 | `auditar_bi_sgc` exit 1 com invariante violada e exit 0 após seed. | `tests_commands.AuditarBiSgcTests...` + `SeedSgcDemoTests.test_seed_deixa_auditoria_verde` | ✅ |
| T24 | E2E axe + navegação HTMX. | Playwright/axe (carregado, vazio, modal, drill-down) | ✅ (erro de API sem E2E dedicado) |
| T25 | Filtro por solicitante com combobox/autocomplete, teclado e endpoint sem e-mail. | `tests_views.SolicitantesEndpointTests` + `tests/e2e/sgc/bi_sgc.spec.ts` | ✅ |
| T26 | Detalhe em modal, fechamento por botão/Esc/backdrop e foco devolvido. | `tests/e2e/sgc/bi_sgc.spec.ts` | ✅ |
| T27 | Normalização de `Andamento`: acento/caixa/espaços; desconhecido → `outros`. | `tests_kanban` unit | ✅ |
| T28 | Agrupamento: totais por coluna, ordenação RN-BI-10, teto 12 e `restante` correto. | `tests_kanban` unit | ✅ |
| T29 | Toggle default Tabela; `visao=quadro` renderiza quadro preservando filtros/KPIs/gráficos; push-url sem `page`. | `tests_views.VisaoKanbanTests` + E2E | ✅ |
| T30 | `coluna` filtra Tabela/KPIs/CSV, combina com filtros, slug inválido ignorado; em quadro é removido. | `tests_metrics`/`tests_views` | ✅ |
| T31 | Quadro read-only: sem `draggable`/drag handlers; card abre modal por clique/Enter e devolve foco. | E2E (quadro é somente leitura) | ✅ |
| T32 | Divergência andamento×status: badge ⚠; `auditar_bi_sgc` emite warning sem mudar exit code. | `tests_kanban` + `tests_commands` | ✅ |
| T33 | axe no quadro carregado/vazio; headings/contagens por coluna; `ul role=list`. | E2E/axe | ✅ |
| T34 | Regressão: `apps.sgc` e `apps.core.tests_navegacao` sem falhas novas vs baseline; Tabela default sem mudança funcional. | 118 Django + E2E 9; baseline de navegação mantido (4 falhas legadas) | ✅ |

**Nota de determinismo:** o client aceita `page_size` interno; os testes de
fronteira usam `page_size=2`. Produção usa 500.
