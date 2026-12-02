# Decisões e premissas assumidas

## Premissas

1. Competência = primeiro dia do mês (`2026-06-01`); rotulo `2026-06`.
2. Períodos demo: `2026-05` (fechado), `2026-06` (aberto), `2026-07` (planejado).
   Os períodos `2026-01` a `2026-04` existem apenas para o financeiro YTD.
3. Dashboards consolidam apenas lançamentos **APROVADOS**.
4. Meta MENSAL compara o valor do mês; meta ANUAL/ACUMULADA compara o
   somatório YTD (jan/ano até o período).
5. Indicador TXT não possui percentual de execução.
6. `EMBRAPPI` (erro de digitação do exemplo) é normalizado para `EMBRAPII`.
7. Importação CSV é **atômica**: qualquer linha inválida rejeita o arquivo inteiro.
8. Renovações (indicador `AT-RENOVACOES`) ficam separadas de `AT-CNPJ-NOVOS`
   e não entram no cálculo da meta de CNPJs novos (RN-007).
9. `relatorio.html` é **somente contexto textual/engenharia**. Não é template,
   não é fonte de CSS e não é dependência de execução do Django.
10. Os dados do relatório executivo (valores de R$ 60 mi etc.) foram recriados
    como dados fictícios de demonstração, sem cópia de dados reais.

## Decisões técnicas

1. Django 5.2 LTS (instalado: 5.2.17) com Python 3.14 (ambiente local).
2. Apps por domínio: `accounts, core, pillars, indicators, periods, entries,
   finance, reports, audit, seed` (conforme estrutura sugerida no prompt).
3. Usuário customizado (`AUTH_USER_MODEL = accounts.User`) para evolução futura.
4. Permissões centralizadas em `apps/core/permissions.py`, validadas nas views.
5. Snapshot lógico do fechamento em `Periodo.snapshot_json` (JSONField).
6. Formatação monetária/número via filtros Django (l10n pt-BR), sem libs extras.
7. `LocaleMiddleware` + `pt-br` para mensagens traduzidas do Django.
8. Playwright é ferramenta de QA opcional (CLI); a app roda apenas com Python + Django.

## Pontos adiados (fases futuras)

- Módulo completo de Associação Tecnológica (empresas, contratos, pipeline).
- Kanban estratégico, banco de talentos, playbooks.
- Destaques mensais e foco de próximos 30 dias.
- Notificações e pendências por e-mail.
- API REST (DRF) e integração com BI da Embrapii.
- Exportação Excel avançada e PDF gerado por biblioteca.
- Backup, autenticação SSO, produção e hardening.

## Registros da sessão de implementação

### Skill impeccable
- A skill está no projeto em `.opencode/skills/impeccable/` (e `.github/skills/impeccable/`).
  As buscas iniciais por glob não alcançavam diretórios ocultos, então o Frontend
  Gate foi registrado como contrato e o frontend inicial seguiu o fallback.
- Após localizar a skill, o workflow foi executado: `context.mjs` → entrevista
  `init` (question tool) → `PRODUCT.md` criado (perfis, propósito, princípios,
  sem compromisso de marca) → playbooks `init.md`, `audit.md` e `craft-floor.md`
  carregados → detector mecânico `detect.mjs` executado.
- O detector encontrou 4 violações do craft-floor (side-tab accents: `border-left:
  4px` em alerts e título de pilar; borda de topo 3px em cards; borda inferior 3px
  no topbar), todas corrigidas em um único lote: accents removidos, alerts com
  borda fina + background tonal, cards sem borda colorida de topo, `:focus-visible`
  adicionado e touch targets aumentados (min-height 40px).
- Reexecução do detector: **0 findings**. Testes Django (26) e E2E Playwright (8) verdes.

### MCP Playwright
- `opencode.json` define o MCP `playwright-test` e agentes
  `playwright-test-planner/generator/healer`, que referenciam
  `.opencode/prompts/*.md` (agora presentes no projeto).
- Os agentes MCP não estavam expostos nesta sessão; a validação E2E foi
  executada via CLI Playwright em `tests/e2e/` (8 testes verdes em Chromium).

## Retrofit visual (R0 — 2026-09-10)

- Stack: Tailwind CSS v4 via `django-tailwind-cli` 4.8.0 (binário standalone
  pinado em 4.3.3, sem Node em runtime), `django-cotton` 2.7.2 (componentes),
  `django-template-partials` 25.3 (fragmentos HTMX) e `django-htmx` 1.29.0;
  HTMX 2.0.10, Alpine 3.17.2 e Chart.js 4.5.1 vendorizados em
  `static/js/vendor/` (sem CDN).
- `django_cotton` e `template_partials` usam `SimpleAppConfig` com **loaders
  explícitos** em `TEMPLATES` (partials → cached → cotton → filesystem/app_dirs):
  as auto-configurações dos dois pacotes não são composáveis entre si.
- Tailwind com `source(none)`: sem varredura automática do projeto (evitava
  capturar classes em `docs/`), apenas `@source` para `templates/` e `apps/`.
- Source CSS em `assets/styles/` (fora de `static/`) para evitar o check
  `django_tailwind_cli.W001`; `@font-face` em `static/css/fonts.css` servido
  diretamente e resolvido tanto em `static/` quanto em `staticfiles/`.
- Fontes: Panton **trial** aceita explicitamente para protótipo local não
  publicado (risco registrado); Myriad Pro convertida OTF→woff2 por script;
  JetBrains Mono (OFL) versionada. `font/` e `static/fonts/{panton,myriad-pro}`
  ficam fora do git.
- CSS legado isolado em `static/css/legado.css` via `@import ... layer(legado)`
  enquanto as telas antigas não migram (remoção prevista no R6).
- Testes Django passam a exigir `collectstatic` antes (manifest do Whitenoise),
  documentado em `docs/como-rodar.md`.
- Contraste AA corrigido nos badges (tokens `*-texto` escurecidos para tintas
  de 15%); gate automatizado com `@axe-core/playwright` (0 violações sérias).
- Loops do retrofit documentados em `docs/retrofit/loops.md` (R0–R6), sem
  colidir com os LOOP 0–6 do back-end em `docs/loops.md`.

## Retrofit visual (R6 — 2026-09-10)

- CSS legado eliminado por completo: `static/css/local.css` e `legado.css`
  removidos; telas finais migradas (pilar, financeiro consolidado, formulários,
  auditoria) e componentes remanescentes definidos em `assets/styles/input.css`.
- Polish: skeleton global em requisições HTMX, tooltips em botões de ícone,
  animações de entrada com `prefers-reduced-motion`, view transitions do htmx.
- A11y: `axe-core` em 12 páginas (0 critical/serious); Lighthouse no design
  system com Performance 100 / A11y 95 / Best Practices 96.
- Bundles gzip: CSS 7,76 KB; JS base 37,27 KB/página; Chart.js 68,97 KB
  sob demanda.
- Incidente e regra: edições em massa com PowerShell corromperam UTF-8 de 9
  arquivos (cp1252 no round-trip) e causaram flakiness no E2E. Correção aplicada
  e regra adotada: **nunca usar `Get-Content`/`Set-Content` para editar fontes
  com acentos; usar as ferramentas de edição nativas**; varredura automática de
  mojibake (`Ã`/`Â`) passou a fazer parte da verificação final.

## Correções e evoluções (R7 — 2026-09-10)

- **Tipografia**: Panton trial substituída por **Montserrat variável (OFL)**
  self-hosted. Causa dos artefatos: os glifos acentuados da trial
  (`ccedilla`/`atilde`) são glifos-marca d'água com 12 contornos e caixa fora do
  normal, comprovado com `fontTools`; a Montserrat usa compostos legítimos
  (`c`+`uni0327`, `a`+`tildecomb`). Download no `scripts/convert_fonts.py`
  (google/fonts → `font/`), conversão TTF→woff2 e `@font-face` variável
  (`font-weight: 100 900`).
- **Robustez da navegação hx-boost**: componentes Alpine passaram a ser
  registrados globalmente em `static/js/components.js` (antes, scripts por página
  não eram reexecutados após boost, quebrando timeline, modal de devolução,
  filtros e preview CSV); Chart.js virou lazy-load em `static/js/charts.js`
  (meta `chart-url` + evento `quiin:chart-pronto`); `x-cloak` foi trocado por
  `style="display:none"` em conteúdo trocado (o Alpine remove `x-cloak` só uma
  vez, no start); `OrganogramaView` só devolve o partial quando o
  `HX-Target` é o filtro (`talentos-lista`), corrigindo o primeiro clique em
  Talentos.
- **Kanban drag-and-drop**: endpoint `POST /aprovacao/lancamento/<pk>/mover/`
  com serviço `mover_lancamento` (Rascunho/Devolvido→Enviado, Enviado→Aprovado,
  Enviado→Devolvido com justificativa via modal; Aprovado é imutável), partial
  `_kanban.html` atualizado via HTMX e toasts client-side (`HX-Trigger` +
  `window.quiinToast`). Botão “Enviar” mantém a alternativa acessível.
- **Financeiro**: rota `finance:modelo_csv` baixa `modelo_financeiro.csv`
  compatível com o importador (competência do período selecionado, uma linha
  por pilar, tipos válidos).
- **CRM**: `OportunidadeForm` usa **empresa como texto com `<datalist>`**
  resolvendo por nome exato (case-insensitive) e erro orientando o cadastro;
  oportunidades perdidas ganharam link “editar / reabrir”.
- **Fontes no deploy (Render)**: Myriad Pro saiu dos `@font-face` e dos tokens
  (`--font-sans`/`--font-display`) — a UI usa só Montserrat + JetBrains Mono,
  ambas versionadas. Causa da falha de build: `fonts.css` referenciava arquivos
  ignorados pelo git, e o `CompressedManifestStaticFilesStorage` do Whitenoise
  abortava o `collectstatic`. Defesa extra: `WHITENOISE_MANIFEST_STRICT = False`
  (asset ausente vira warning, não derruba o deploy).
- Testes: **190 Django / 62 E2E** verdes; E2E de regressão específico em
  `tests/e2e/fixes_r7.spec.ts` (timeline e modal após boost, primeiro clique em
  Talentos, drag nos dois sentidos, devolução por drag, download do CSV,
  empresa texto/datalist, reabrir perdida).

## Decisões — Dashboard anual (L0/L1, 2026-09-17)

1. **Anexo A confirmado sem correções** (L0, 0 divergências DOM × data-store × Anexo A);
   vira a matriz canônica de seed/testes em `docs/retrofit/evidencias/dashboard-anual/loop-0/`.
2. **Execução anual = snapshot de plano** (`planning.PlanoAnual`), não derivada do operacional:
   garante o Anexo A exato sem reescalar fluxos mensais, CSV, relatório e e2e existentes.
3. **`previsto` = projetado (PPI) ou captado (AT/Outras)** por construção; rótulo derivado por pilar.
4. **Gráficos do painel anual em SVG server-side** (paridade, impressão, export standalone,
   asserções DOM); Chart.js fica restrito ao dashboard mensal.
5. **Farol crítico ⇒ `red-500/red-600`** (convenção já usada): não há token laranja no projeto.
6. **Série "Outras fontes" ⇒ `quiin-violet`** (Anexo D), não o `pillar-outrasfontes` verde.
7. **"Restaurar padrão" reseta filtros** (não os dados — o mockup zerava o dataset, destrutivo).
8. **Edição persiste no banco com auditoria** (mockup usava localStorage).
9. **app-header global** substitui o topbar em todas as páginas (decisão do usuário);
   o seletor mensal migra para os fluxos mensais.
10. **Grupos da sidebar em `localStorage`** (mesmo mecanismo do recolher), não sessionStorage.
11. **Tooltips via `<title>` nativo no SVG** (acessível), não `#tip` mouse-only.
12. **Evidências em `docs/retrofit/evidencias/dashboard-anual/`** (padrão vigente do repo).
13. **`makemigrations planning` sempre** (`talentos.0002` fantasma no `db.sqlite3` local).
14. **Modal do farol acessível** (`role="dialog"`, focus trap, ESC, retorno de foco) —
    o mockup não implementa.

## Decisões — Dashboard anual (L2–L8, 2026-09-17)

15. **Swap htmx com OOB**: trocar o filtro devolve `#dashboard-panel` + controles
    (`#dashboard-controls`) via `hx-swap-oob`, mantendo header, painel e URL coerentes.
16. **Segmento ativo usa `aria-current`** (links não suportam `aria-pressed` — axe exigiu).
17. **`numero_curto`**: até 2 decimais sem zeros à direita (75,5 · 7,75 · 40), paridade com o `fmt` do mockup.
18. **`tailwind build --force` sempre**: o cache do CLI ignora mudanças só de template.
19. **`collectstatic` após novo asset estático** (manifest estrito quebra render/tests).
20. **Grupos da sidebar abertos por padrão** (mockup renderiza fechados; abertura favorece
    descoberta; grupo do item ativo sempre abre).
21. **Trocar de filtro descarta edição não salva** (o swap re-renderiza o painel).
22. **Standalone**: CSS + sprite inline, fontes degradam, editor fora, farol expandido.
23. **Render do painel em 9 queries** (teto de teste: 20; RNF-013).
24. **E2E que muta o banco (T16) restaura o valor** ao final (banco local compartilhado).
25. **`data-categoria` sem dois-pontos** nos dois tipos de gráfico (seletor único no e2e).
26. **L9 — AT e Talentos em Gestão restrita** (decisão do usuário): saem do grupo
    Pilares (só os 4 pilares PPI) e do link solto; Gestão segue
    `pode_ver_auditoria` ou Master/Admin; os itens mantêm
    `pode_lancar or pode_aprovar` — PontoFocal perde o link (URL preservada).
27. **L9 — Números sem localização em SVG/inputs**: `{% localize off %}` na
    geometria e `|unlocalize` nos `value`; rótulos visíveis seguem pt-BR.
28. **L9 — Tabela com `min-w-[880px]` + `print:min-w-0`** (cabe em ≥1280px,
    rola abaixo, imprime sem corte); removido parágrafo duplicado de `anual.html`.
29. **L10 — Shell full-width**: topbar acima de tudo (sidebar abaixo, sem
    `lg:h-screen` nem scroll exclusivo — `lg:overflow-visible`, acompanha a
    página); marca mantida na sidebar (decisão do usuário); toolbar em linha
    própria alinhada à direita; rodapé full width; skeleton `top-0`.
30. **L11 — Escala do mockup no header**: toolbar com `size="toolbar"`
    (`rounded-lg px-4 py-2 text-xs` ≈ `.btn` do mockup); botões-ícone do header
    em 32px com ícones 16px (só no `app_header`, sem tocar o design system);
    ícones da sidebar mantidos em 18px (par com labels `text-sm`).
31. **L12.0 - Painel por pilar**: mesmos componentes do geral (sem duplicar);
    AT volta para Pilares (é pilar) e Funil AT vai para Gestão; Outras Fontes
    fora;     CSV do pilar com shape próprio por ano; banner `contexto-anual` sai
    (chips assumem); sem mudança de schema (reuso de `PlanoAnual`).
32. **L17 — Header coerente na navegação com boost**: o boost da sidebar
    trocava só `#main` e deixava `#dashboard-controls` obsoleto (toggle de base
    apontava para o pilar anterior); `hx-select-oob="#app-header"` no `<nav>` +
    `id="app-header"` atualizam o header inteiro via OOB a cada navegação,
    sem mexer no `#main`, no scroll nem nos listeners da sidebar (htmx 2.0.10
    processa OOB antes do `hx-select`; default `outerHTML`).
33. **L18 — Header anual em 3 faixas (paridade com o mockup)**: Ano + Base de
    análise em faixa própria acima dos chips (antes dividiam a linha);
    toolbar com só "Editar dados" primário — Baixar dashboard/CSV e Imprimir
    viram `ghost` (brancos, como "Restaurar padrão"); vale para o painel geral
    e para o do pilar; sem variante nova no design system.
34. **L19 — Barra do painel pode ser ocultada pelo topbar**: botão-ícone 32px
    (chevron-up, padrão L11) antes do tema, só nas páginas com painel; estado
    em `localStorage['quiin-barra']` com `data-barra-oculta` no `<html>`
    (sobrevive a swaps OOB, boost e back/forward; sem flash via script no
    `<head>`); `aria-expanded`/`aria-label` reaplicados em `htmx:afterSettle`.
    De quebra, o teste achou que os fragmentos OOB substituíam
    `#dashboard-controls` por um div sem classe/testid (regressão visual
    silenciosa desde L3/L13) — `_fragmento*.html` agora espelham os atributos
    do app_header, com guarda nos testes de fragmento.
35. **L20 — Prestação mensal no padrão Geral/Pilares**: `apps/core/prestacao.py`
    (`contexto_mensal`, `resolver_periodo/destaque`, séries em R$ mi) com a
    view `core:mensal` como casca fina; `?periodo=` inválido ⇒ 302 canônico;
    controles no header (`_controles_mensal`, 3 faixas) + fragmento OOB +
    `#painel-mensal`; SVG via `chart-fonte` com `apps/core/charts.py`
    genérico (`planning/charts.py::geometria_fonte` delega, saída idêntica);
    farol unificado no anual (≥90/≥50/<50) — sai o ≥100 do mensal; Chart.js
    aposentado do dashboard (fica no relatório); filtro de destaques vira
    swap de painel com push-url; `|unlocalize` nos widths das barras
    (CSS/SVG não aceitam vírgula — inclusive nas barras de status legadas).
36. **L21 — Visão geral semestral no padrão Geral/Pilares**: `?ano=&semestre=`
    canônico (inválido ⇒ 302; legado `?ano=` idem; default = semestre do
    período padrão); `calculos.itens_por_periodo` (batch de 3 queries) e
    `prestacao.painel_semestral` (média dos meses, `meses` = meses com
    lançamento aprovado, tabela do último mês p/ YTD); controles no header +
    fragmento OOB + `#painel-semestral`; CSV próprio
    (`Mês;Pilar;Indicador;Meta;Realizado;% Executado`); drill-down meses ↔
    semestre (botão "Ver semestre" no mensal); orçamento ≤ 40 queries;
    `SemestralViewTestes` reescrito para o novo contrato.
37. **L22 — Harness de paridade + fix da janela YTD em lote**: `tests_paridade.py`
    (I1 lote==único, I2 Σ pilar==geral, I3 financeiro mensal==semestre);
    `calculos._ytd` somava só os meses da lista — agora jan..mês-alvo do ano
    (Semestral S2 mostrava 0% onde o Mensal mostra 200%).
38. **L23 — Semântica "sem dado ≠ zero" + critério único**: YTD sem lançamento
    no ano ⇒ `realizado/percentual = None` (neutro; conta como pendente);
    KPI semestral usa YTD do mês mais recente com lançamento e média dos
    MENSAL com lançamento; pendências = meta no último mês sem lançamento;
    heatmap `resumo` = "N/M com execução ≥ 90%" com M = indicadores com meta
    (critério "atingida" segue ≥100).
39. **L24 — Robustez de exibição e contratos**: `captacao_at` soma AT +
    AT_LEI_TICS (I5: todo tipo cai em um balde); `_formatar_percentual` com
    1 casa sem arredondar para cima (exibição nunca contradiz o farol);
    relatório mensal filtra pilares visíveis no financeiro e nos totais.
40. **L25 — Seed reconciliador + auditoria contínua**: `seed_demo` garante
    os 22 indicadores canônicos e desativa extras (`seed_operacionais`
    segue opcional, fora do padrão); números dourados operacionais em
    `SeedReconciliaTestes`; `manage.py auditar_dashboards` (read-only,
    sai 1 em divergência); matriz em `docs/auditoria-numeros.md`.

## Decisão — Dashboard financeiro de Infraestrutura (2026-11-04)

1. **INFRA ganha dashboard financeiro próprio**, com o mesmo layout acumulado
   de PDI/FCRH/ACS: cards, tabela de reconciliação, tabela de projetos e
   gráfico por categoria.
2. **Detalhamento por projeto + categoria**: `tbl_ProjetosINFRA` (`TAB. 10`) e
   `tbl_VisaoINFRA` (`TAB. 11`), opcionais e enviados juntos. O v2 continua
   válido; o v3 é gerado por `python manage.py gerar_refat_infra`.
3. **Residual “Não detalhado”**: o total oficial permanece em `TAB. 11` (ou
   `TAB. 1` no fallback); a soma dos projetos pode ser menor e a diferença
   aparece explicitamente. Somas acima do total geram aviso, não bloqueio.
4. **Categoria é lista canônica** compartilhada entre parser, modelo, dashboard
   e gerador do Excel; valores fora da lista rejeitam a importação.
5. **Projetos de INFRA não entram no catálogo `projects.Projeto`**: ficam
   apenas em `ProjetoFinanceiro`, com `projeto=None`, para não misturar
   infraestrutura com entregáveis de PDI/FCRH/ACS.
6. **Base física em construção**: a página mantém o seletor Financeiro/Físico,
   mas o físico exibe a mensagem de seção em construção; o indicador
   `INFRA-EXECUCAO` continua no Geral e nos fluxos operacionais.

## Decisões — BI de Chamados SGC (2026-11-30)

1. **A1 — app e rota**: módulo isolado em `apps.sgc`, namespace `sgc`, URL
   `/bi/sgc/`. Segue a convenção de apps por domínio.
2. **A2 — staging server-side**: `Chamado` + `SyncRun` no banco do SIG. O
   navegador nunca recebe credencial da API; o painel serve o último snapshot
   quando a API está fora do ar.
3. **A3 — sync síncrono**: management command `sincronizar_sgc`, botão POST
   (HTMX) e cron opcional no Render. O projeto não tem Celery/Redis/fila; o
   volume do site QUIIN é compatível com uma execução síncrona.
4. **A4 — full-refresh por janela com upsert**: `Site=QUIIN`, abertura desde
   `SGC_SYNC_START` (default `2024-01-01`) até hoje, `PaginaTamanho=500`.
   Falha nunca apaga a base; registros ausentes na origem permanecem no
   snapshot até decisão futura de reconciliação/expurgo.
5. **A5 — transporte HTTP**: `requests` é a dependência declarada para produção,
   mas o cliente usa fallback `urllib` (stdlib) quando ela não está instalada;
   `_request` é o único seam de rede, com retry 3× e backoff em 5xx/rede,
   re-auth única em 401 e timeouts 10s/60s. O fallback foi adotado porque a
   instalação local via pip ficou bloqueada pela rede; o contrato não muda.
6. **A6 — UI**: Chart.js vendorizado (sem CDN), HTMX para filtros/drill-down,
   Alpine para o drawer e tokens do design system.
7. **A7 — status derivado**: `DataCancelamento` > `DataFim` > aberto. O texto
   `Andamento` não define status.
8. **A8 — RBAC**: leitura para Master, Admin, Liderança e Auditor; sync manual
   e PII para Master/Admin; PontoFocal não acessa. `sem_permissao` no backend e
   item de sidebar condicionado.
9. **A9 — auditoria**: `SyncRun` para cada execução, `auditar_bi_sgc` somente
   leitura com exit 1 em invariante violada e `AuditLog` para exportação.
10. **S0 sem credenciais**: nenhuma chamada real foi feita nesta sessão. O
    cliente lê a resposta de auth de forma tolerante (token/access_token/jwt,
    plano ou aninhado) e `TempoAberto` não é usado em KPI até a GTI confirmar
    a unidade. `400` é tratado como sentinela de fim/base vazia.
11. **Lock**: `pg_try_advisory_lock` no Postgres; `cache.add("sgc_sync_lock")`
    no SQLite de desenvolvimento. O fallback não é compartilhado entre workers;
    por isso o deploy de produção usa Postgres e o cron deve ser único.
12. **Histórico**: o repo não tinha `requests`; a dependência foi adicionada.
    Nenhuma outra dependência de runtime foi introduzida.

## Ajustes de UX — BI SGC (2026-12-02)

1. **Solicitante**: filtro por nome com `icontains` (parcial, case-insensitive)
   e combobox Alpine.js acessível. O endpoint `GET /bi/sgc/solicitantes/`
   retorna no máximo 12 nomes e contagens e **não retorna e-mails**.
2. **Modal**: o detalhe do chamado usa `<dialog>` nativo, com foco preso,
   `Esc`, clique no backdrop, retorno de foco à linha e conteúdo reutilizado de
   `_drawer.html`. O modal fica fora de `#sgc-painel` para sobreviver aos swaps
   de filtro.
3. **Sem dependência nova**: combobox e modal usam Alpine/HTMX já existentes;
   `sgc_filters.js` e `sgc_modal.js` são carregados no shell base.

## Kanban SGC — onda L7 (2026-12-02)

1. **Opção D aprovada**: alternância `Tabela | Quadro` no detalhe, via
   `visao=quadro`; default Tabela com URL limpa; sem rota, sidebar, migration
   ou dependência novas.
2. **G7.0 aprovado**: mapa canônico `fila / andamento / aguardando /
   concluido / cancelado` (+ `outros` condicional). Evidência local: 344
   chamados, 9 valores distintos de `Andamento`, todos cobertos; Outros=0;
   0 divergências de status.
3. **IDs deslocados**: `RF-BI-12..14`, `RN-BI-08..11`, `RNF-BI-08..09`;
   `US-BI-04`, `AC-BI-17..24` e `T27..T34` permanecem livres.
4. **`coluna`**: filtro da Tabela/KPIs/CSV; em `visao=quadro` é ignorado e
   removido da URL para não reduzir o quadro a uma coluna. “Ver todos” do card
   leva à Tabela com `coluna=<slug>`.
5. **Read-only**: nenhum `draggable`, drop-zone ou handler de movimentação;
   cards são botões para o modal existente; PII nunca no card.
6. **T34**: regressão significa “sem falhas novas” contra o baseline; as 4
   falhas legadas de `apps.core.tests_navegacao` continuam documentadas.
7. **Tailwind**: o build segue bloqueado por `lightningcss`; a L7 usa classes
   já compiladas + `static/css/sgc.css`.

## Deploy e S0 — BI SGC (2026-12-02)

1. **Cron opcional, não acoplado ao blueprint**: o serviço web permanece único;
   um cron `python manage.py sincronizar_sgc` só deve ser criado em plano com
   disponibilidade adequada. O botão manual cobre o uso gerencial.
2. **S0 sanitizado**: o roteiro Q1–Q6 está em `docs/S0_SGC.md`; nenhuma
   credencial, token, e-mail ou payload completo entra em evidência.
3. **Smoke real bloqueado**: nenhuma chamada à API foi feita nesta sessão; o
   L6-T1 depende da GTI. As variáveis estão no `.env.example` e no
   `render.yaml` com segredos `sync: false`.
4. **Timeout**: Gunicorn usa `--timeout 300`, acima do orçamento de sync de
   240s; o cron deve ter o mesmo ambiente do web service.
