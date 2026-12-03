# Esquema do Banco de Dados — SIG QuIIN

**Modelo físico e lógico do banco de dados**

| Item | Valor |
|---|---|
| Produto | SIG QuIIN |
| Versão | 1.0 |
| Data | 03/12/2026 |
| Banco em produção | PostgreSQL (Render/Neon ou equivalente) |
| Banco em desenvolvimento | SQLite (`db.sqlite3`) |
| ORM | Django 5.2 |
| Fonte de verdade | Modelos Django + migrações |
| Documentos relacionados | `docs/modelo-dados.md`, `docs/PRD.md`, `docs/fluxo-usuario.md`, `docs/SPEC_PREST_SEMESTRAL.md`, `docs/financeiro-refat.md` |

---

## 1. Visão geral

O banco é organizado por domínio, acompanhando os apps Django. Há **81 modelos de domínio concretos** (incluindo 25 tabelas de registros da prestação semestral; duas bases abstratas não geram tabela), além das tabelas nativas do Django (`auth_*`, `django_*`), das tabelas de junção M2M e das tabelas de migração.

### 1.1 Domínios

| Domínio | Apps | Responsabilidade |
|---|---|---|
| Identidade e acesso | `accounts`, `pillars` | Usuário, grupos, vínculo usuário–pilar |
| Indicadores e metas | `indicators`, `periods` | Catálogo de indicadores, metas, competências |
| Ciclo mensal legado | `entries`, `finance` | Lançamentos por indicador, financeiro consolidado |
| Operação de resultados | `entries` | Base operacional, indicadores operacionais, revisões |
| Prestação de contas / REFAT | `accountability` | Centros, acompanhamentos, resumos, projetos, KPIs, despesas, overrides |
| Planejamento e painel | `planning` | Plano plurianual 2024–2027 |
| Relatórios e destaques | `reports`, `highlights` | Apresentação mensal e destaques |
| Auditoria | `audit` | Trilha de ações |
| Prestação semestral | `semestral` | Ciclos, competências, SLA, domínios e 25 tabelas de registros |
| Associação Tecnológica | `gestao_at`, `crm_at` | Associados, planos, benefícios, solicitações, funil |
| Projetos e entregáveis | `projects` | Projetos, materiais, Book, produtos AT, biblioteca |
| Talentos | `talentos` | Colaboradores, competências, alocações |
| Acompanhamento mensal EMBRAPII | `mensal` | Prévia, indicadores manuais, Kanban, slides |
| BI SGC | `sgc` | Chamados e execuções de sincronização |

### 1.2 Convenções de modelagem

- **PK padrão:** `BigAutoField` (`bigint`), exceto modelos com UUID explícito.
- **UUID:** `projects.Projeto`, `projects.ProdutoAT`, `entries.ProjetoFinanceiroFonte`, `entries.LancamentoOperacional`, `semestral.CompetenciaMensalPilar.token_acesso`.
- **Nomes de tabela:** `<app>_<modelo>` em minúsculas, sem separador entre palavras do modelo (ex.: `accountability_resumofinanceiro`).
- **Timestamps:** `criado_em`/`atualizado_em` quando definidos no modelo; `auto_now_add` e `auto_now` do Django.
- **Valores monetários:** `numeric(18,2)`; percentuais e KPIs podem usar `numeric(10,6)` ou `numeric(18,6)`.
- **Dado ausente:** campos monetários e percentuais aceitam `NULL` para representar ausência. **Não há conversão automática para zero.**
- **Soft delete:** modelos de catálogo usam `ativo` (ou `arquivado_painel`/`arquivado_em`) em vez de exclusão física.
- **JSON:** `JSONField` é `jsonb` no PostgreSQL e JSON textual no SQLite.
- **Binários:** `BinaryField` é `bytea` no PostgreSQL e `blob` no SQLite.
- **Imagens:** `ImageField` guarda o caminho no storage; em produção o binário fica no Cloudflare R2, não no banco. Logos de AT e imagens de apresentação usam `BinaryField` e ficam no banco.
- **M2M:** `talentos.Colaborador.competencias` gera `talentos_colaborador_competencias`; grupos/permissões do usuário geram tabelas nativas do Django.

---

## 2. Diagramas de entidades

### 2.1 Identidade, pilares, indicadores, metas e ciclo mensal legado

```mermaid
erDiagram
    USER ||--o{ USUARIO_PILAR : possui
    PILAR ||--o{ USUARIO_PILAR : recebe
    PILAR ||--o{ INDICADOR : contem
    INDICADOR ||--o{ META : possui
    INDICADOR ||--o{ LANCAMENTO : recebe
    PERIODO ||--o{ LANCAMENTO : agrupa
    PERIODO ||--o{ FINANCEIRO_CONSOLIDADO : consolida
    PILAR ||--o{ FINANCEIRO_CONSOLIDADO : agrega
    PERIODO ||--o{ IMPORTACAO_FINANCEIRA : registra
    USER ||--o{ LANCAMENTO : cria_aprova
    USER ||--o{ AUDIT_LOG : gera
```

### 2.2 Operação de resultados e prestação importada

```mermaid
erDiagram
    CENTRO_COMPETENCIA ||--o{ ACOMPANHAMENTO : possui
    ACOMPANHAMENTO ||--o{ IMPORTACAO_ACOMPANHAMENTO : registra
    ACOMPANHAMENTO ||--o{ RESUMO_FINANCEIRO : resume
    ACOMPANHAMENTO ||--o{ PROJETO_FINANCEIRO : detalha
    ACOMPANHAMENTO ||--o{ KPI_ACOMPANHAMENTO : mede
    ACOMPANHAMENTO ||--o{ DESPESA_ACOMPANHAMENTO : comprova
    ACOMPANHAMENTO ||--o{ OVERRIDE_ACOMPANHAMENTO : ajusta
    ACOMPANHAMENTO ||--o| BASE_OPERACIONAL : abre
    ACOMPANHAMENTO ||--o{ INDICADOR_OPERACIONAL : cataloga
    INDICADOR_OPERACIONAL ||--o{ LANCAMENTO_OPERACIONAL : revisa
    PERIODO ||--o{ LANCAMENTO_OPERACIONAL : competencia
    PROJETO ||--o{ PROJETO_FINANCEIRO : identifica
```

### 2.3 Prestação semestral

```mermaid
erDiagram
    CICLO_SEMESTRAL ||--o{ COMPETENCIA_MENSAL_PILAR : possui
    CONFIGURACAO_PILAR_SEMESTRAL ||--o{ COMPETENCIA_MENSAL_PILAR : define
    PILAR ||--o{ CONFIGURACAO_PILAR_SEMESTRAL : vincula
    USER ||--o{ CONFIGURACAO_PILAR_SEMESTRAL : responde
    COMPETENCIA_MENSAL_PILAR ||--o{ LOG_NOTIFICACAO_SLA : notifica
    COMPETENCIA_MENSAL_PILAR ||--o{ INTEGRACAO_SEMESTRAL_OPERACIONAL : integra
    COMPETENCIA_MENSAL_PILAR ||--o{ REG_FIN_OUTRAS_FONTES : coleta
    COMPETENCIA_MENSAL_PILAR ||--o{ REG_FCRH_PROJETO : coleta
    COMPETENCIA_MENSAL_PILAR ||--o{ REG_ACS_PROJETO_PDI : coleta
    COMPETENCIA_MENSAL_PILAR ||--o{ REG_AFCCT_PROJETO_PDI : coleta
    COMPETENCIA_MENSAL_PILAR ||--o{ REG_AT_ATIVIDADE : coleta
    ACOMPANHAMENTO ||--o{ INTEGRACAO_SEMESTRAL_OPERACIONAL : recebe
```

> As 25 tabelas `REG_*` compartilham a mesma base: `id`, `competencia_mensal_id`, `criado_por_id`, `criado_em`, `atualizado_em`.

### 2.4 AT, projetos, talentos e BI SGC

```mermaid
erDiagram
    PLANO ||--o{ ASSOCIADO : contrata
    PLANO ||--o{ PLANO_BENEFICIO : inclui
    BENEFICIO ||--o{ PLANO_BENEFICIO : compoe
    ASSOCIADO ||--o{ CONTATO_ASSOCIADO : contem
    ASSOCIADO ||--o{ USO_BENEFICIO : usa
    BENEFICIO ||--o{ USO_BENEFICIO : mede
    ASSOCIADO ||--o{ SOLICITACAO : solicita
    SOLICITACAO ||--o{ HISTORICO_SOLICITACAO : historico
    EMPRESA ||--o{ OPORTUNIDADE : funil
    CENTRO_COMPETENCIA ||--o{ PROJETO : cataloga
    PILAR ||--o{ PROJETO : classifica
    PROJETO ||--o{ MATERIAL_PROJETO : publica
    CENTRO_COMPETENCIA ||--o{ BOOK_PROGRAMA : publica
    CENTRO_COMPETENCIA ||--o{ PRODUTO_AT : cataloga
    PRODUTO_AT ||--o{ MATERIAL_PRODUTO_AT : publica
    COLABORADOR ||--o{ ALOCACAO : aloca
    COLABORADOR }o--o{ COMPETENCIA : domina
```

### 2.5 Painel, relatórios e auditoria

```mermaid
erDiagram
    PILAR ||--o{ PLANO_ANUAL : planeja
    ACOMPANHAMENTO ||--o{ APRESENTACAO_MENSAL : alimenta
    APRESENTACAO_MENSAL ||--o{ CONTEUDO_APRESENTACAO : contem
    PILAR ||--o{ CONTEUDO_APRESENTACAO : segmenta
    PERIODO ||--o{ DESTAQUE_MENSAL : destaca
    PILAR ||--o{ DESTAQUE_MENSAL : segmenta
    USER ||--o{ AUDIT_LOG : registra
```

---

## 3. Dicionário de dados

### 3.1 Identidade e acesso

#### `accounts_user`

Usuário customizado (`AUTH_USER_MODEL`), herda `AbstractUser`.

| Campo | Tipo | Restrições/observações |
|---|---|---|
| `id` | bigint | PK |
| `password` | varchar(128) | Hash do Django |
| `last_login` | timestamptz | Nullable |
| `is_superuser` | boolean | Acesso total ao admin |
| `username` | varchar(150) | Unique, obrigatório |
| `first_name` | varchar(150) | Blank |
| `last_name` | varchar(150) | Blank |
| `email` | varchar(254) | Blank |
| `is_staff` | boolean | Acesso ao admin |
| `is_active` | boolean | Conta ativa |
| `date_joined` | timestamptz | Auto |
| `nome` | varchar(150) | Nome de exibição; blank |

**M2M nativas:** `accounts_user_groups` (usuário–grupo) e `accounts_user_user_permissions` (usuário–permissão).

#### `auth_group`, `auth_permission`, `django_*`

Tabelas nativas do Django para grupos, permissões, sessões, conteúdo, admin, migrações e logs administrativos. Não são gerenciadas pela aplicação, exceto por grupos e permissões.

#### `pillars_pilar`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `codigo` | varchar(30) | Unique |
| `nome` | varchar(120) | Obrigatório |
| `descricao` | text | Blank |
| `ordem` | integer ≥ 0 | Default 0 |
| `ativo` | boolean | Default true |

**Ordenação:** `ordem`, `nome`.

#### `pillars_usuariopilar`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `usuario_id` | bigint | FK → `accounts_user`, `ON DELETE CASCADE` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `ON DELETE CASCADE` |

**Restrição:** `UNIQUE(usuario_id, pilar_id)`.

---

### 3.2 Indicadores, metas e períodos

#### `indicators_indicador`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `pilar_id` | bigint | FK → `pillars_pilar`, `ON DELETE CASCADE` |
| `codigo` | varchar(30) | Obrigatório |
| `nome` | varchar(150) | Obrigatório |
| `descricao` | text | Blank |
| `unidade` | varchar(50) | Blank |
| `tipo` | varchar(3) | `QTD`, `MON`, `PER`, `TXT`; default `QTD` |
| `acumulado` | boolean | Default false |
| `ativo` | boolean | Default true |

**Restrição:** `UNIQUE(pilar_id, codigo)`.

#### `indicators_meta`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `indicador_id` | bigint | FK → `indicators_indicador`, `ON DELETE CASCADE` |
| `competencia_inicio` | date | Obrigatório |
| `competencia_fim` | date | Obrigatório; validação `fim >= início` |
| `periodicidade` | varchar(10) | `MENSAL`, `ANUAL`, `ACUMULADA`; default `MENSAL` |
| `valor` | numeric(18,2) | Obrigatório |
| `versao` | integer ≥ 0 | Default 1 |
| `ativo` | boolean | Default true |
| `observacao` | text | Blank |

**Observação:** não há `UNIQUE(indicador, versao)` no banco; a meta aplicável é escolhida pela maior versão ativa com vigência que cobre a competência.

#### `periods_periodo`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia` | date | **Unique**; primeiro dia do mês |
| `status` | varchar(12) | `PLANEJADO`, `ABERTO`, `FECHADO`, `REABERTO` |
| `aberto_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `fechado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `reaberto_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `justificativa_reabertura` | text | Blank |
| `snapshot_json` | jsonb | Nullable; retrato do fechamento |
| `snapshot_gerado_em` | timestamptz | Nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

---

### 3.3 Ciclo mensal legado

#### `entries_lancamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `periodo_id` | bigint | FK → `periods_periodo`, `ON DELETE CASCADE` |
| `indicador_id` | bigint | FK → `indicators_indicador`, `ON DELETE CASCADE` |
| `valor_numerico` | numeric(18,2) | Nullable |
| `valor_texto` | text | Blank |
| `comentario` | text | Blank |
| `comentario_revisao` | text | Blank |
| `status` | varchar(10) | `RASCUNHO`, `ENVIADO`, `APROVADO`, `DEVOLVIDO` |
| `usuario_criacao_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `usuario_aprovacao_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(periodo_id, indicador_id)`.

> **Atenção:** `entries_lancamento` é o modelo **legado** do ciclo mensal por indicador. A operação corrente dos dashboards anuais/pilares usa `entries_lancamentooperacional` (§3.4) e `entries_baseoperacional`. Não trate as duas tabelas como sinônimos.

#### `finance_financeiroconsolidado`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `periodo_id` | bigint | FK → `periods_periodo`, `CASCADE` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `tipo_recurso` | varchar(15) | `EMBRAPII`, `AT`, `AT_LEI_TICS`, `OUTRAS_FONTES` |
| `valor_captado` | numeric(18,2) | Default 0 |
| `valor_executado` | numeric(18,2) | Default 0 |
| `observacao` | text | Blank |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(periodo_id, pilar_id, tipo_recurso)`.

#### `finance_importacaofinanceira`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `periodo_id` | bigint | FK → `periods_periodo`, `CASCADE` |
| `arquivo_nome` | varchar(255) | Obrigatório |
| `status` | varchar(10) | `SUCESSO`, `ERRO` |
| `log` | text | Blank |
| `usuario_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |

**Ordenação:** `-criado_em`.

---

### 3.4 Operação de resultados

#### `entries_baseoperacional`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | **OneToOne** → `accountability_acompanhamento`, `PROTECT` |
| `competencia_corte` | date | Obrigatório |
| `versao` | integer ≥ 0 | Default 1 |
| `snapshot` | jsonb | Obrigatório; contém `alvos`, `totais`, `anuais` |
| `confirmado_por_id` | bigint | FK → `accounts_user`, `PROTECT` |
| `confirmado_em` | timestamptz | Auto |

**Relacionamento:** `acompanhamento.base_operacional`.

#### `entries_indicadoroperacional`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `PROTECT` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT` |
| `chave` | varchar(160) | Obrigatório; identifica o alvo |
| `nome` | varchar(300) | Obrigatório |
| `base` | varchar(12) | `fisico`, `financeiro` |
| `tipo` | varchar(3) | `QTD`, `MON`, `PER` |
| `unidade` | varchar(50) | Obrigatório |
| `alvo` | varchar(20) | `KPI`, `PROJETO`, `FONTE`, `PILAR` |
| `referencia` | varchar(100) | Obrigatório |
| `campo` | varchar(20) | Default `realizado` |
| `ativo` | boolean | Default true |

**Restrição:** `UNIQUE(acompanhamento_id, chave)`.

#### `entries_lancamentooperacional`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | uuid | PK |
| `indicador_id` | bigint | FK → `entries_indicadoroperacional`, `PROTECT` |
| `periodo_id` | bigint | FK → `periods_periodo`, `PROTECT` |
| `versao` | integer ≥ 0 | Obrigatório |
| `valor` | numeric(18,6) | Obrigatório |
| `valor_base` | numeric(18,6) | Nullable |
| `base_versao` | integer ≥ 0 | Obrigatório |
| `comentario` | text | Blank |
| `comentario_revisao` | text | Blank |
| `status` | varchar(10) | `RASCUNHO`, `ENVIADO`, `APROVADO`, `DEVOLVIDO` |
| `origem` | varchar(30) | Default `Lançamento` |
| `criado_por_id` | bigint | FK → `accounts_user`, `PROTECT` |
| `revisado_por_id` | bigint | FK → `accounts_user`, `PROTECT`, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |
| `enviado_em` | timestamptz | Nullable |
| `aprovado_em` | timestamptz | Nullable |

**Restrições:**

- `UNIQUE(indicador_id, periodo_id, versao)`.
- `UNIQUE(indicador_id, periodo_id)` **parcial** para status `RASCUNHO`, `ENVIADO`, `DEVOLVIDO` (uma proposta ativa por item/competência).
- `CHECK(valor >= 0)`.

#### `entries_projetofinanceirofonte`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | uuid | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `PROTECT` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT` |
| `nome` | varchar(255) | Obrigatório |
| `ativo` | boolean | Default true |
| `criado_por_id` | bigint | FK → `accounts_user`, `PROTECT` |
| `criado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(centro_id, pilar_id, nome)`.

---

### 3.5 Prestação de contas e REFAT

#### `accountability_centrocompetencia`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `codigo` | varchar(200) | Unique; slug do nome |
| `nome` | varchar(200) | Obrigatório |
| `ativo` | boolean | Default true |

**Ordenação:** `nome`.

#### `accountability_acompanhamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `CASCADE` |
| `periodo_referencia` | varchar(20) | Ex.: `2T/2024` |
| `termo_cooperacao` | varchar(50) | Blank |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(centro_id, periodo_referencia)`.

#### `accountability_importacaoacompanhamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `SET NULL`, nullable |
| `tipo_fonte` | varchar(20) | `FINANCEIRO_GERAL`, `INDICADORES_PE`, `ACOMPANHAMENTO_V2` |
| `arquivo_nome` | varchar(255) | Obrigatório |
| `status` | varchar(10) | `SUCESSO`, `ERRO` |
| `log` | text | Erros separados por barra vertical |
| `avisos` | text | Avisos separados por barra vertical |
| `resumo` | jsonb | Nullable; contagens |
| `usuario_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |

**Ordenação:** `-criado_em`.

#### `accountability_resumofinanceiro`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `CASCADE` |
| `origem` | varchar(32) | `TAB. 1`, `TAB. 1.1`, `TAB. 3`, `TAB. 5`, `TAB. 8`, `TAB. 9`, `TAB. 11` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `ano` | smallint ≥ 0 | Nullable = consolidado geral |
| `recurso_ou_meta` | numeric(18,2) | Nullable |
| `captado_anos_1_2` | numeric(18,2) | Nullable |
| `captado_ano3_ytd` | numeric(18,2) | Nullable |
| `captado` | numeric(18,2) | Nullable |
| `realizado` | numeric(18,2) | Nullable |
| `projetado` | numeric(18,2) | Nullable |
| `realizado_mais_projetado` | numeric(18,2) | Nullable |
| `diferenca` | numeric(18,2) | Nullable |
| `percentual` | numeric(10,6) | Nullable |
| `percentual_meta` | numeric(10,6) | Nullable |
| `percentual_captado` | numeric(10,6) | Nullable |
| `farol` | varchar(20) | Blank |

**Restrição:** `UNIQUE(acompanhamento_id, origem, pilar_id, ano)`.

#### `accountability_projetofinanceiro`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `projeto_id` | uuid | FK → `projects_projeto`, `PROTECT`, nullable |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `CASCADE` |
| `origem` | varchar(32) | `TAB. 2`, `TAB. 4`, `TAB. 6`, `TAB. 10` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `sequencia` | integer ≥ 0 | Nullable |
| `codigo_projeto_embrapii` | varchar(100) | Nullable |
| `nome` | varchar(255) | Obrigatório |
| `status` | varchar(120) | Blank |
| `inicio` | date | Nullable; assinatura da síntese |
| `fim` | date | Nullable; final previsto na síntese |
| `data_kickoff` | date | Nullable |
| `fim_previsto_real` | date | Nullable |
| `etapa` | varchar(40) | Blank; default `''` |
| `farol` | varchar(20) | Blank; default `''` |
| `orcado` | numeric(18,2) | Nullable |
| `realizado` | numeric(18,2) | Nullable |
| `projetado_2026` | numeric(18,2) | Nullable |
| `projetado_2027` | numeric(18,2) | Nullable |
| `realizado_mais_projetado` | numeric(18,2) | Nullable |
| `diferenca` | numeric(18,2) | Nullable |
| `percentual` | numeric(10,6) | Nullable |
| `categoria` | varchar(80) | Blank; choices de `CATEGORIAS_INFRA` |

**Restrição:** `UNIQUE(acompanhamento_id, origem, nome)`.

#### `accountability_kpiacompanhamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `CASCADE` |
| `codigo` | varchar(40) | Ex.: `PE-01` |
| `sequencia` | integer ≥ 0 | Obrigatório |
| `nome` | varchar(255) | Obrigatório |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `descricao` | text | Blank |
| `unidade` | varchar(50) | Blank |
| `meta_2024` ... `meta_2027` | numeric(18,6) | Nullable |
| `meta_total` | numeric(18,6) | Nullable |
| `executado_2024`, `executado_2025` | numeric(18,6) | Nullable |
| `acumulado` | numeric(18,6) | Nullable |
| `gap` | numeric(18,6) | Nullable |
| `projecao_2026`, `projecao_2027` | numeric(18,6) | Nullable |

**Restrição:** `UNIQUE(acompanhamento_id, codigo)`.

#### `accountability_despesaacompanhamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `CASCADE` |
| `aba` | varchar(80) | Obrigatório |
| `linha` | integer ≥ 0 | Obrigatório |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `tipo_recurso` | varchar(15) | `EMBRAPII`, `AT`, `AT_LEI_TICS`, `OUTRAS_FONTES` |
| `acao_relacionada` | varchar(120) | Blank |
| `codigo_projeto` | varchar(60) | Blank |
| `conta_projeto` | varchar(60) | Blank |
| `marco` | varchar(120) | Blank |
| `tipo_despesa` | varchar(120) | Blank |
| `credor` | varchar(200) | Blank |
| `documento` | varchar(120) | Blank |
| `numero_nota` | varchar(60) | Blank |
| `link_documento` | varchar(500) | Blank |
| `numero_patrimonial` | varchar(60) | Blank |
| `descricao` | text | Blank |
| `descricao_atividade` | text | Blank |
| `observacao` | text | Blank |
| `fonte_recurso` | varchar(200) | Blank |
| `data_nota`, `data_pagamento`, `data_movimento` | date | Nullable |
| `quantidade` | numeric(18,2) | Nullable |
| `valor_unitario` | numeric(18,6) | Nullable |
| `valor` | numeric(18,2) | Nullable |

**Restrição:** `UNIQUE(acompanhamento_id, aba, linha)`.

#### `accountability_overrideacompanhamento`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `CASCADE` |
| `base` | varchar(12) | `financeiro`, `fisico` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE`, nullable |
| `kpi_id` | bigint | FK → `accountability_kpiacompanhamento`, `CASCADE`, nullable |
| `ano` | smallint ≥ 0 | `0` = ciclo completo |
| `campo` | varchar(20) | Campo ajustado |
| `valor` | numeric(18,6) | Obrigatório |
| `chave` | varchar(120) | Ex.: `fin` + `PDI` + `2026` + `executado`, separados por barra vertical |
| `usuario_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(acompanhamento_id, chave)`.

**Validação de aplicação:** `base=financeiro` exige `pilar` e proíbe `kpi`; `base=fisico` exige `kpi` e proíbe `pilar`.

---

### 3.6 Planejamento, relatórios, destaques e auditoria

#### `planning_planoanual`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `ano` | smallint | `2024`, `2025`, `2026`, `2027` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE` |
| `base` | varchar(12) | `financeiro`, `fisico` |
| `previsto` | numeric(12,2) | Default 0; CHECK ≥ 0 |
| `executado` | numeric(12,2) | Default 0; CHECK ≥ 0 |
| `atualizado_em` | timestamptz | Auto |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |

**Restrição:** `UNIQUE(ano, pilar_id, base)`.

**Papel:** fallback do painel anual quando não há `Acompanhamento` importado; também serve como snapshot de plano.

#### `reports_apresentacaomensal`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia` | date | **Unique**; dia 1 |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `PROTECT` |
| `titulo` | varchar(150) | Blank |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

#### `reports_conteudoapresentacao`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `apresentacao_id` | bigint | FK → `reports_apresentacaomensal`, `CASCADE` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT`, nullable |
| `tipo` | varchar(16) | `DESTAQUE`, `PENDENCIA`, `PROXIMA_ACAO` |
| `titulo` | varchar(150) | Obrigatório |
| `texto` | text | Máx. 6000 |
| `ordem` | integer ≥ 0 | Default 0 |
| `imagem` | bytea | Binário; default vazio |
| `imagem_mime` | varchar(32) | Blank |
| `imagem_alt` | varchar(200) | Blank |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

#### `highlights_destaquemensal`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `periodo_id` | bigint | FK → `periods_periodo`, `CASCADE` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `CASCADE`, nullable |
| `titulo` | varchar(150) | Obrigatório |
| `descricao` | text | Obrigatório |
| `tipo` | varchar(20) | `DESTAQUE`, `PENDENCIA_EMBRAPII`, `FOCO_30_DIAS` |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |

#### `audit_auditlog`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `usuario_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `acao` | varchar(50) | Obrigatório |
| `entidade` | varchar(100) | Obrigatório |
| `registro_id` | varchar(40) | Blank |
| `campo` | varchar(100) | Blank |
| `valor_anterior` | text | Blank |
| `valor_novo` | text | Blank |
| `justificativa` | text | Blank |
| `origem` | varchar(80) | Default `Portal` |
| `data_hora` | timestamptz | Auto |

**Ordenação:** `-data_hora`.

---

### 3.7 Prestação semestral

#### `semestral_ciclosemestral`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `ano` | integer ≥ 0 | Obrigatório |
| `semestre` | smallint | `1`, `2` |
| `centro_competencia` | varchar(120) | Default `QuIIN (SENAI CIMATEC)` |
| `abreviacao_cc` | varchar(16) | Default `QIN` |
| `termo_cooperacao` | varchar(60) | Default `001/2023` |
| `periodo_referencia_label` | varchar(60) | Blank; preenchido no save |
| `status` | varchar(20) | `ABERTO`, `CONSOLIDADO`, `ENVIADO` |
| `coordenacao_nome` | varchar(120) | Default `Mabel` |
| `coordenacao_email` | varchar(254) | Default local |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(ano, semestre)`.

#### `semestral_configuracaopilarsemestral`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `codigo` | varchar(20) | Unique; `FCRH`, `ACS`, `AFCCT`, `AT`, `FIN_QUIIN` |
| `nome` | varchar(160) | Obrigatório |
| `arquivo_embrapii` | varchar(16) | `FIN`, `FCRH`, `ACS`, `AFCCT`, `AT` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `SET NULL`, nullable |
| `responsavel_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `responsavel_nome` | varchar(120) | Obrigatório |
| `responsavel_email` | varchar(254) | Obrigatório |
| `dia_limite_mensal` | smallint ≥ 0 | Default 5 |
| `ordem` | smallint ≥ 0 | Default 0 |
| `ativo` | boolean | Default true |

#### `semestral_competenciamensalpilar`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `ciclo_id` | bigint | FK → `semestral_ciclosemestral`, `CASCADE` |
| `configuracao_pilar_id` | bigint | FK → `semestral_configuracaopilarsemestral`, `CASCADE` |
| `competencia` | date | Dia 1 |
| `prazo_limite` | timestamptz | Obrigatório |
| `token_acesso` | uuid | Unique; default `uuid4` |
| `status` | varchar(30) | `PENDENTE`, `ALERTA_ENVIADO`, `SUBMETIDO_NO_PRAZO`, `ATRASADO_ITS1_EMITIDA`, `REGULARIZADO` |
| `status_aprovacao` | varchar(20) | `NAO_ENVIADO`, `EM_ANALISE`, `APROVADO`, `DEVOLVIDO` |
| `alerta_inicial_em` | timestamptz | Nullable |
| `submetido_em` | timestamptz | Nullable |
| `its1_emitida_em` | timestamptz | Nullable |
| `regularizado_em` | timestamptz | Nullable |
| `submetido_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `observacao_submissao` | text | Blank |
| `revisado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `revisado_em` | timestamptz | Nullable |
| `comentario_revisao` | text | Blank |
| `arquivado_painel` | boolean | Default false |
| `arquivado_em` | timestamptz | Nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(ciclo_id, configuracao_pilar_id, competencia)`.

#### `semestral_listadominioembrapii`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `categoria` | varchar(80) | Indexado |
| `arquivo_origem` | varchar(20) | Obrigatório |
| `aba_origem` | varchar(60) | Default `Listas` |
| `referencia_celula` | varchar(32) | Blank |
| `valor` | varchar(255) | Obrigatório |
| `codigo_auxiliar` | varchar(60) | Blank |
| `ordem` | integer ≥ 0 | Default 0 |
| `ativo` | boolean | Default true |

**Restrição:** `UNIQUE(categoria, valor)`.

#### `semestral_lognotificacaosla`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia_id` | bigint | FK → `semestral_competenciamensalpilar`, `CASCADE` |
| `tipo_evento` | varchar(30) | `ALERTA_MENSAL`, `ADVERTENCIA_ITS1`, `COMUNICADO_COORDENACAO`, `REGULARIZACAO`, `APROVACAO_SEMESTRAL`, `DEVOLUCAO_SEMESTRAL` |
| `codigo_ocorrencia` | varchar(20) | Blank; `ITS1` quando aplicável |
| `destinatario_nome` | varchar(120) | Obrigatório |
| `destinatario_email` | varchar(254) | Obrigatório |
| `cc_emails` | varchar(300) | Blank |
| `link_direto` | varchar(500) | Blank |
| `assunto` | varchar(255) | Obrigatório |
| `mensagem` | text | Obrigatório |
| `canal` | varchar(20) | `EMAIL_E_IN_APP`, `IN_APP`, `EMAIL` |
| `lida_em` | timestamptz | Nullable |
| `enviado_em` | timestamptz | Auto |
| `disparado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `metadados` | jsonb | Default `{}` |

#### `semestral_integracaosemestraloperacional`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia_mensal_id` | bigint | FK → `semestral_competenciamensalpilar`, `CASCADE` |
| `acompanhamento_id` | bigint | FK → `accountability_acompanhamento`, `PROTECT` |
| `indicador_operacional_id` | bigint | FK → `entries_indicadoroperacional`, `PROTECT` |
| `lancamento_operacional_id` | uuid | FK → `entries_lancamentooperacional`, `PROTECT` |
| `tipo_alvo` | varchar(40) | Ex.: `PROJ:<uuid>`, `KPI_PE-01`, `AT_CAPTADO` |
| `incremento_calculado` | numeric(18,6) | Obrigatório |
| `valor_vigente_anterior` | numeric(18,6) | Nullable |
| `valor_proposto` | numeric(18,6) | Obrigatório |
| `modo` | varchar(20) | `PROPOSTA`, `DIRETO` |
| `status_execucao` | varchar(20) | `APLICADA`, `SUPERADA` |
| `justificativa` | text | Blank |
| `executado_por_id` | bigint | FK → `accounts_user`, `PROTECT` |
| `executado_em` | timestamptz | Auto |

**Restrição parcial:** `UNIQUE(competencia_mensal_id, acompanhamento_id, tipo_alvo)` para `status_execucao=APLICADA`.

#### 3.7.1 Tabelas de registros semestrais

Todas herdam de `RegistroSemestralBase`:

| Campo comum | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia_mensal_id` | bigint | FK → `semestral_competenciamensalpilar`, `CASCADE` |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**FIN — aba 10 a 18**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regfinoutrasfontes` | Conta Ação – Outras Fontes | `acao_relacionada` 80; `codigo_projeto_atividade` 120; `tipo_despesa` 140; `mes_ano_competencia` date; `entidade_aporte` 180; `descricao` text; `data_movimentacao` date; `valor` numeric(14,2) |
| `semestral_regfinequipe` | Equipe | `nome_completo` 180; `cpf_passaporte` 40; `titulacao` 60; `formacao_academica` 180; `atividade_funcao` 120; `disponibilidade_horas_mes` int; `link_lattes` URL 400; `data_admissao`; `data_saida`; `observacoes` |
| `semestral_regfinlicenciamentopi` | Licenciamento de PIs | `titulo_pi` 255; `codigo_projeto` 120; `tipo_pi` 80; `numero_pedido_inpi` 80; `empresa_estrangeira` 10; `razao_social` 200; `cnpj` 30; `pais_sede` 100; `participacao_resultados` text; `observacoes` |
| `semestral_regfinassociadas` | Acompanhamento de associadas | `razao_social` 200; `nome_fantasia` 200; `cnpj` 30; `eh_startup` 10; `data_inicio_associacao`; `categoria_at` 80; `associacao_vigente` 10; `data_encerramento`; `contrib_ano1..4` numeric(14,2); `nome_contato` 160; `cargo_contato` 140; `email_contato`; `part_pdi/fcrh/acs/lic_pi` 10; `doacao_infra` 10; `observacoes` |
| `semestral_regfincoopnacional` | Cooperação nacional | `nome_instituicao` 200; `cidade_instituicao` 120; `data_inicio`; `vigente` 10; `data_encerramento`; `codigos_projetos` 255; `instrumento_formalizacao` 180; `nome_contato` 160; `cargo_contato` 140; `email_contato`; `objetivo`; `resultados_atividades`; `observacoes` |
| `semestral_regfincoopinternacional` | Cooperação internacional | Mesma estrutura da nacional, com `pais` 100 e `cidade` 120 (em vez de `cidade_instituicao`) |
| `semestral_regfinmidia` | Mídia | `titulo_publicacao` 255; `veiculo_divulgacao` 180; `porta_voz_fonte` 160; `link_publicacao` URL 500; `data_publicacao`; `observacoes` |
| `semestral_regfineventos` | Eventos | `titulo_evento` 255; `tipo_evento` 120; `formato_evento` 40; `tipo_participacao` 120; `local_realizacao` 180; `data_realizacao`; `participantes_cc` text; `resultado_alcancado` text; `entidades_contatadas` text; `observacoes` |
| `semestral_regfinconselho` | Conselho consultivo | `nome_membro` 180; `cpf` 20; `instituicao_vinculada` 200; `categoria_representante` 140; `nivel_representacao` 60; `duracao_mandato_anos` numeric(5,1); `data_entrada`; `membro_ativo` 10; `data_saida`; `observacoes` |

**FCRH — abas 2 a 4**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regfcrhprojeto` | Info projetos FCRH | `projeto_oficial_id` FK → `projects_projeto` (SET NULL); `titulo` 255; `objetivo`; `descricao_publica`; `ementa_detalhada`; `carga_horaria_total` numeric(8,1); `publico_alvo` 255; `status_atual` 60; `valor_total_planejado` numeric(14,2); `data_inicio`; `data_termino`; `qtd_iniciaram`; `qtd_concluiram`; `tipo_formacao` 100; `onde_realizada` 160; `vinculo_linhas_tematicas` 255; `qtd_empresas_at`; `observacoes` |
| `semestral_regfcrhprofissional` | Profissionais capacitados | `nome_completo` 180; `cpf` 20; `email`; `codigo_projeto` 120; `vinculo_profissional` 120; `data_conclusao`; `certificado_emitido` 80; `link_certificados` URL 500; `observacao` |

**ACS — abas 2 a 6**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regacsprojetopdi` | Info projetos PD&I ACS | `projeto_oficial_id` FK; `titulo` 255; `ambiente_inovacao_aberta` 10; `forma_cooperada` 10; `objetivo`; `descricao_publica`; `trl_inicial` 20; `trl_final` 20; `status_atual` 60; `valor_total_planejado` numeric(14,2); `qtd_pis_geradas`; `qtd_publicacoes_geradas`; `data_inicio`; `data_termino`; `qtd_empresas_base_tec`; `observacoes` |
| `semestral_regacspedidopi` | Pedidos de PI | `titulo_pi` 255; `codigo_projeto` 120; `tipo_pi` 80; `data_pedido`; `numero_pedido_inpi` 80; `link` URL 500; `observacoes` |
| `semestral_regacspublicacao` | Publicações | `titulo_publicacao` 255; `codigo_projeto` 120; `data_publicacao_aceite`; `titulo_periodico` 255; `classificacao_periodico` 80; `autores` text; `outras_informacoes` 255; `link` URL 500; `observacoes` |
| `semestral_regacsprojetoformacao` | Info projetos Formação | `titulo` 255; `objetivo`; `descricao_publica`; `ementa_detalhada`; `carga_horaria_total` numeric(8,1); `publico_alvo` 255; `status_atual` 60; `valor_total_planejado` numeric(14,2); `data_inicio`; `data_termino`; `qtd_iniciaram`; `qtd_concluiram`; `tipo_formacao` 100; `onde_realizada` 160; `vinculo_linhas_tematicas` 255; `observacoes` |
| `semestral_regacsprofissional` | Profissionais capacitados | Mesmos campos de `RegFcrhProfissional` |
| `semestral_regacsempresa` | Empresas envolvidas | `razao_social` 200; `nome_fantasia` 200; `codigo_projeto` 120; `cnpj` 30; `eh_ebt_ou_startup` 10; `startup_atraida_criada` 40; `nome_contato` 160; `cargo` 140; `telefone` 40; `email`; `houve_alavancagem` 10; `valor_alavancagem` numeric(14,2); `quem_realizou_alavancagem` 180; `modelo_alavancagem` 180; `observacao` |

**AFCCT — abas 2 a 5**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regafcctprojetopdi` | Info projetos PD&I AFCCT | `projeto_oficial_id` FK; `titulo` 255; `resumo_projeto`; `descricao_publica`; `envolvimento_empresas_at` 10; `nomes_profissionais_at` text; `empresas_at_vinculadas` text; `trl_inicial` 20; `trl_final` 20; `status_atual` 60; `resultados_executados` text; `valor_total_planejado` numeric(14,2); `qtd_pis_geradas`; `qtd_publicacoes_geradas`; `data_inicio`; `data_prevista_termino`; `data_real_termino`; `cooperacao_nacional_internacional` 60; `observacoes` |
| `semestral_regafcctpedidopi` | Pedidos de PI | Mesmos campos de `RegAcsPedidoPi` |
| `semestral_regafcctpublicacao` | Publicações | Mesmos campos de `RegAcsPublicacao` |
| `semestral_regafcctprojetoformacao` | Info projetos Formação | `titulo` 255; `objetivo`; `descricao_publica`; `status_atual` 60; `valor_total_planejado` numeric(14,2); `data_inicio`; `data_termino`; `qtd_iniciaram`; `qtd_concluiram`; `tipo_formacao` 100; `onde_realizada` 160; `vinculo_linhas_tematicas` 255; `observacoes` |
| `semestral_regafcctprofissional` | Profissionais capacitados | Mesmos campos de `RegFcrhProfissional` |

**AT — abas 2 a 3**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regatatividade` | Info atividades AT | `titulo` 255; `associadas_participantes` text; `objetivo` text; `descricao_publica` text; `status_atual` 60; `valor_executado` numeric(14,2) default 0; `origem_valor` 60; `data_inicio`; `data_termino`; `observacoes` |
| `semestral_regatprospeccao` | Prospecção | `iniciativa` 80; `tipo_interacao` 120; `razao_social` 200; `nome_fantasia` 200; `cnpj` 30; `data_prospeccao`; `nomes_contatos` 200; `cargo` 140; `descricao_resultado` text; `proposta_emitida` 10; `resultado_proposta` 80; `observacoes` |

**Compartilhado — outros comentários**

| Tabela | Conteúdo | Campos principais |
|---|---|---|
| `semestral_regoutroscomentarios` | Abas de comentários de FCRH/ACS/AFCCT/AT | `arquivo` 16; `aba` 60; `comentario` text |

> O mapeamento célula a célula das 24 abas está em `docs/SPEC_PREST_SEMESTRAL.md`; o schema acima é a visão de banco.

---

### 3.8 Associação Tecnológica e CRM

#### `gestao_at_plano`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `nome` | varchar(40) | Unique |
| `valor_anual` | numeric(14,2) | CHECK ≥ 0 |
| `ordem` | smallint ≥ 0 | Default 0 |

#### `gestao_at_beneficio`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `codigo` | varchar slug | Unique |
| `nome` | varchar(150) | Obrigatório |
| `categoria` | varchar(60) | Obrigatório |
| `unidade` | varchar(40) | Blank |
| `quantitativo` | boolean | Default false |
| `ordem` | smallint ≥ 0 | Default 0 |

#### `gestao_at_planobeneficio`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `plano_id` | bigint | FK → `gestao_at_plano`, `CASCADE` |
| `beneficio_id` | bigint | FK → `gestao_at_beneficio`, `PROTECT` |
| `incluido` | boolean | Default true |
| `cota` | integer ≥ 0 | Default 0 |
| `condicao` | varchar(60) | Blank |

**Restrição:** `UNIQUE(plano_id, beneficio_id)`.

#### `gestao_at_associado`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `nome` | varchar(150) | Unique |
| `tipo` | varchar(10) | `Empresa`, `Startup`, `ICT` |
| `plano_id` | bigint | FK → `gestao_at_plano`, `PROTECT` |
| `email` | varchar(254) | Blank |
| `logo` | bytea | Nullable |
| `logo_tipo` | varchar(20) | Blank |
| `inicio_vigencia` | date | Obrigatório |
| `fim_vigencia` | date | Obrigatório; valida `fim >= início` |
| `primeira_reuniao` | date | Nullable |
| `demonstracao` | boolean | Default false |
| `criado_em` | timestamptz | Auto |

#### `gestao_at_contatoassociado`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `associado_id` | bigint | FK → `gestao_at_associado`, `CASCADE` |
| `nome` | varchar(150) | Blank |
| `email` | varchar(254) | Obrigatório |

**Restrição:** `UNIQUE(associado_id, email)`.

#### `gestao_at_usobeneficio`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `associado_id` | bigint | FK → `gestao_at_associado`, `CASCADE` |
| `beneficio_id` | bigint | FK → `gestao_at_beneficio`, `PROTECT` |
| `quantidade` | integer ≥ 0 | Default 0 |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(associado_id, beneficio_id)`.

#### `gestao_at_solicitacao`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `associado_id` | bigint | FK → `gestao_at_associado`, `PROTECT` |
| `data` | date | Default hoje |
| `categoria` | varchar(40) | `PDI`, `Formação`, `Infraestrutura`, `Plataformas e PI`, `Mentoria`, `Estudos`, `Startups` |
| `beneficio` | varchar(150) | Obrigatório |
| `assunto` | varchar(500) | Obrigatório |
| `responsavel_tecnico` | varchar(150) | Obrigatório |
| `responsavel_pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT`, nullable |
| `status` | varchar(20) | `Recebida`, `Encaminhada`, `Em andamento`, `Respondida`, `Concluída` |
| `respondida_em` | date | Nullable |
| `recebida_por` | varchar(150) | Default `Cintia Pereira` |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `origem_prototipo` | varchar(40) | Unique, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

**Check:** status `Respondida`/`Concluída` exige `respondida_em` não nulo.

#### `gestao_at_historicosolicitacao`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `solicitacao_id` | bigint | FK → `gestao_at_solicitacao`, `CASCADE` |
| `usuario_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `data` | timestamptz | Default agora |
| `descricao` | text | Obrigatório |
| `status` | varchar(20) | Blank |

#### `crm_at_empresa`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `nome` | varchar(150) | Unique |
| `cnpj` | varchar(18) | Unique; valida 14 dígitos |
| `status` | varchar(12) | `ASSOCIADA`, `EX_ASSOCIADA`, `PROSPECT` |
| `criada_em` | timestamptz | Auto |

#### `crm_at_oportunidade`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `empresa_id` | bigint | FK → `crm_at_empresa`, `CASCADE` |
| `valor_previsto` | numeric(14,2) | CHECK ≥ 0 |
| `fase` | varchar(16) | `PROSPECCAO`, `QUALIFICACAO`, `REUNIAO_TECNICA`, `NEGOCIACAO`, `FECHAMENTO`, `RENOVACAO`, `PERDIDO` |
| `tipo` | varchar(10) | `NOVO_CNPJ`, `RENOVACAO` |
| `observacao` | text | Blank |
| `atualizada_em` | timestamptz | Auto |

---

### 3.9 Projetos, entregáveis e materiais

#### `projects_projeto`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | uuid | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `PROTECT` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT` |
| `nome` | varchar(255) | Obrigatório |
| `nome_normalizado` | varchar(255) | Calculado no save |
| `codigo_embrapii` | varchar(100) | Blank |
| `ativo` | boolean | Default true |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |

**Restrição:** `UNIQUE(centro_id, pilar_id, nome_normalizado)`; pilar restrito a PDI, FCRH e ACS (`PILARES`).

#### `projects_referenciaimportacaoprojeto`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `PROTECT` |
| `pilar_id` | bigint | FK → `pillars_pilar`, `PROTECT` |
| `projeto_id` | uuid | FK → `projects_projeto`, `PROTECT` |
| `origem` | varchar(32) | Obrigatório |
| `nome_origem` | varchar(255) | Obrigatório |
| `nome_normalizado` | varchar(255) | Obrigatório |

**Restrição:** `UNIQUE(centro_id, pilar_id, origem, nome_normalizado)`.

#### `projects_materialprojeto`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `projeto_id` | uuid | FK → `projects_projeto`, `PROTECT` |
| `titulo` | varchar(255) | Obrigatório |
| `tipo` | varchar(20) | `ARTIGO`, `RELATORIO`, `FORMACAO`, `CERTIFICADO`, `PROTOTIPO`, `SOFTWARE`, `OUTRO` |
| `url` | varchar(2000) | HTTP/HTTPS |
| `data_publicacao` | date | Nullable |
| `ativo` | boolean | Default true |
| `criado_em` / `atualizado_em` | timestamptz | Auto |
| `criado_por_id` / `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |

#### `projects_bookprograma`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `PROTECT` |
| `titulo` | varchar(255) | Obrigatório |
| `url` | varchar(2000) | HTTP/HTTPS |
| `data_publicacao` | date | Nullable |
| `ativo` | boolean | Default true |
| `criado_em` / `atualizado_em` | timestamptz | Auto |
| `criado_por_id` / `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |

**Restrição parcial:** `UNIQUE(centro_id)` para `ativo=true` (um Book vigente por centro).

#### `projects_produtoat`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | uuid | PK |
| `centro_id` | bigint | FK → `accountability_centrocompetencia`, `PROTECT` |
| `codigo_padrao` | varchar(40) | Nullable; não editável |
| `nome` | varchar(255) | Obrigatório |
| `nome_normalizado` | varchar(255) | Calculado no save |
| `ordem` | smallint ≥ 0 | Default 0 |
| `ativo` | boolean | Default true |
| `criado_em` / `atualizado_em` | timestamptz | Auto |
| `criado_por_id` / `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |

**Restrições:** `UNIQUE(centro_id, nome_normalizado)` e `UNIQUE(centro_id, codigo_padrao)`.

#### `projects_materialprodutoat`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `produto_id` | uuid | FK → `projects_produtoat`, `PROTECT` |
| `titulo` | varchar(255) | Obrigatório |
| `tipo` | varchar(20) | `APRESENTACAO`, `RELATORIO`, `BOLETIM`, `DOCUMENTO`, `CERTIFICADO`, `ARTIGO`, `OUTROS` |
| `url` | varchar(2000) | HTTP/HTTPS |
| `data_publicacao` | date | Nullable |
| `ativo` | boolean | Default true |
| `criado_em` / `atualizado_em` | timestamptz | Auto |
| `criado_por_id` / `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |

---

### 3.10 Banco de Talentos

#### `talentos_competencia`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `nome` | varchar(100) | Unique |

#### `talentos_colaborador`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `nome` | varchar(150) | Obrigatório |
| `cargo` | varchar(120) | Obrigatório |
| `horas_semanais` | integer ≥ 1 | Default 40 |
| `formacoes` | jsonb | Lista de pares `[nível, área]` |
| `ativo` | boolean | Default true |
| `pilar_principal_id` | bigint | FK → `pillars_pilar`, `SET NULL`, nullable |
| `foto` | varchar | Upload `talentos/fotos/`; blank |
| `lattes_url` | varchar(200) | Blank |
| `competencias` | M2M | → `talentos_competencia` |

**Validação de aplicação:** a soma das alocações sobrepostas não pode exceder `horas_semanais`.

#### `talentos_alocacao`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `colaborador_id` | bigint | FK → `talentos_colaborador`, `CASCADE` |
| `projeto_ou_area` | varchar(150) | Obrigatório |
| `horas_semanais` | integer ≥ 0 | Obrigatório |
| `data_inicio` | date | Obrigatório |
| `data_fim` | date | Nullable; valida `fim >= início` |

**Tabela M2M:** `talentos_colaborador_competencias` (`colaborador_id`, `competencia_id`).

---

### 3.11 Acompanhamento mensal EMBRAPII

#### `mensal_acompanhamentomensalembrapii`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `competencia` | date | **Unique**; dia 1 |
| `centro_competencia` | varchar(80) | Default `QuIIN` |
| `mes_reuniao` | smallint | 1–12; preenchido no save se vazio |
| `observacao_geral` | text | Blank |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `criado_em` | timestamptz | Auto |
| `atualizado_em` | timestamptz | Auto |

#### `mensal_indicadormensalembrapii`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `mensal_acompanhamentomensalembrapii`, `CASCADE` |
| `codigo` | varchar(24) | Indexado |
| `valor_manual` | numeric(18,4) | Nullable |
| `usar_valor_manual` | boolean | Default false |
| `justificativa_override` | text | Blank |
| `observacao` | text | Blank |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |
| `atualizado_em` | timestamptz | Auto |

**Restrição:** `UNIQUE(acompanhamento_id, codigo)`.

#### `mensal_itemkanbanmensal`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `acompanhamento_id` | bigint | FK → `mensal_acompanhamentomensalembrapii`, `CASCADE` |
| `eixo` | varchar(60) | `PEO-CC`, `Ações Estratégicas`, `Projetos de PD&I e Formação`, `Startups`, `Associadas`, `Execução Financeira`, `Plano de Ação` |
| `descricao` | text | Obrigatório |
| `status` | varchar(30) | `Backlog`, `Em execução`, `Concluído` |
| `prioridade` | varchar(16) | `Alta`, `Média`, `Baixa` |
| `data_backlog` | date | Nullable |
| `data_execucao` | date | Nullable |
| `data_concluido` | date | Nullable |
| `observacoes` | text | Blank |
| `origem_tipo` | varchar(24) | `MANUAL`, `IMPORTACAO_BASE`, `HERANCA`, `CRM_AT`, `ASSOCIADO_AT`, `SEMESTRAL` |
| `origem_chave` | varchar(120) | Blank; deduplicação |
| `ordem` | integer ≥ 0 | Default 0 |
| `criado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |
| `atualizado_por_id` | bigint | FK → `accounts_user`, `SET NULL` |
| `criado_em` / `atualizado_em` | timestamptz | Auto |

---

### 3.12 BI SGC

#### `sgc_chamado`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `ocor_id` | bigint | **Unique**; chave natural |
| `numero` | varchar(64) | Blank |
| `site` | varchar(160) | Blank |
| `titulo` | varchar(500) | Blank |
| `area` | varchar(200) | Blank; indexado |
| `andamento` | varchar(200) | Blank |
| `classificacao` | varchar(200) | Blank; indexado |
| `produto` | varchar(200) | Blank |
| `solicitante_nome` | varchar(200) | Blank |
| `solicitante_email` | varchar(254) | Blank |
| `po_nome` | varchar(200) | Blank |
| `po_email` | varchar(254) | Blank |
| `tecnico_nome` | varchar(200) | Blank |
| `tecnico_email` | varchar(254) | Blank |
| `tempo_aberto` | double | Nullable; unidade não validada |
| `data_abertura` | timestamptz | Nullable; indexado |
| `data_fim` | timestamptz | Nullable |
| `data_cancelamento` | timestamptz | Nullable |
| `status` | varchar(20) | `ABERTO`, `ENCERRADO`, `CANCELADO`; indexado |
| `payload` | jsonb | Default `{}` |
| `sincronizado_em` | timestamptz | Auto |

**Índices:** `data_abertura`, `status`, `area`, `classificacao`.

#### `sgc_syncrun`

| Campo | Tipo | Restrições |
|---|---|---|
| `id` | bigint | PK |
| `iniciado_em` | timestamptz | Auto |
| `finalizado_em` | timestamptz | Nullable |
| `status` | varchar(20) | `EXECUTANDO`, `OK`, `PARCIAL`, `ERRO` |
| `paginas` | integer ≥ 0 | Default 0 |
| `registros_recebidos` | integer ≥ 0 | Default 0 |
| `registros_upsert` | integer ≥ 0 | Default 0 |
| `mensagem` | text | Blank |
| `origem` | varchar(20) | `COMANDO`, `BOTAO`, `CRON` |
| `disparado_por_id` | bigint | FK → `accounts_user`, `SET NULL`, nullable |

**Ordenação:** `-iniciado_em`.

---

## 4. Enums e domínios

| Domínio | Campo | Valores |
|---|---|---|
| Papel | grupo | `Master`, `Admin`, `PontoFocal`, `Lideranca`, `Auditor` |
| Tipo de indicador | `indicators_indicador.tipo` | `QTD`, `MON`, `PER`, `TXT` |
| Periodicidade | `indicators_meta.periodicidade` | `MENSAL`, `ANUAL`, `ACUMULADA` |
| Status de período | `periods_periodo.status` | `PLANEJADO`, `ABERTO`, `FECHADO`, `REABERTO` |
| Status de lançamento | `entries_lancamento.status`, `entries_lancamentooperacional.status` | `RASCUNHO`, `ENVIADO`, `APROVADO`, `DEVOLVIDO` |
| Base | `entries_indicadoroperacional.base`, `planning_planoanual.base`, `accountability_overrideacompanhamento.base` | `financeiro`, `fisico` |
| Tipo de recurso | `finance_financeiroconsolidado.tipo_recurso`, `accountability_despesaacompanhamento.tipo_recurso` | `EMBRAPII`, `AT`, `AT_LEI_TICS`, `OUTRAS_FONTES` |
| Origem REFAT | `accountability_resumofinanceiro.origem` | `TAB. 1`, `TAB. 1.1`, `TAB. 3`, `TAB. 5`, `TAB. 8`, `TAB. 9`, `TAB. 11` |
| Tipo de fonte | `accountability_importacaoacompanhamento.tipo_fonte` | `FINANCEIRO_GERAL`, `INDICADORES_PE`, `ACOMPANHAMENTO_V2` |
| Status de importação | `accountability_importacaoacompanhamento.status`, `finance_importacaofinanceira.status` | `SUCESSO`, `ERRO` |
| Status de ciclo | `semestral_ciclosemestral.status` | `ABERTO`, `CONSOLIDADO`, `ENVIADO` |
| Status SLA | `semestral_competenciamensalpilar.status` | `PENDENTE`, `ALERTA_ENVIADO`, `SUBMETIDO_NO_PRAZO`, `ATRASADO_ITS1_EMITIDA`, `REGULARIZADO` |
| Status de aprovação | `semestral_competenciamensalpilar.status_aprovacao` | `NAO_ENVIADO`, `EM_ANALISE`, `APROVADO`, `DEVOLVIDO` |
| Tipo de evento SLA | `semestral_lognotificacaosla.tipo_evento` | `ALERTA_MENSAL`, `ADVERTENCIA_ITS1`, `COMUNICADO_COORDENACAO`, `REGULARIZACAO`, `APROVACAO_SEMESTRAL`, `DEVOLUCAO_SEMESTRAL` |
| Modo de integração | `semestral_integracaosemestraloperacional.modo` | `PROPOSTA`, `DIRETO` |
| Status da integração | `semestral_integracaosemestraloperacional.status_execucao` | `APLICADA`, `SUPERADA` |
| Status de solicitação | `gestao_at_solicitacao.status` | `Recebida`, `Encaminhada`, `Em andamento`, `Respondida`, `Concluída` |
| Tipo de associado | `gestao_at_associado.tipo` | `Empresa`, `Startup`, `ICT` |
| Fase do funil | `crm_at_oportunidade.fase` | `PROSPECCAO`, `QUALIFICACAO`, `REUNIAO_TECNICA`, `NEGOCIACAO`, `FECHAMENTO`, `RENOVACAO`, `PERDIDO` |
| Tipo de oportunidade | `crm_at_oportunidade.tipo` | `NOVO_CNPJ`, `RENOVACAO` |
| Tipo de material de projeto | `projects_materialprojeto.tipo` | `ARTIGO`, `RELATORIO`, `FORMACAO`, `CERTIFICADO`, `PROTOTIPO`, `SOFTWARE`, `OUTRO` |
| Tipo de material AT | `projects_materialprodutoat.tipo` | `APRESENTACAO`, `RELATORIO`, `BOLETIM`, `DOCUMENTO`, `CERTIFICADO`, `ARTIGO`, `OUTROS` |
| Eixo do Kanban | `mensal_itemkanbanmensal.eixo` | `PEO-CC`, `Ações Estratégicas`, `Projetos de PD&I e Formação`, `Startups`, `Associadas`, `Execução Financeira`, `Plano de Ação` |
| Status do Kanban | `mensal_itemkanbanmensal.status` | `Backlog`, `Em execução`, `Concluído` |
| Origem do Kanban | `mensal_itemkanbanmensal.origem_tipo` | `MANUAL`, `IMPORTACAO_BASE`, `HERANCA`, `CRM_AT`, `ASSOCIADO_AT`, `SEMESTRAL` |
| Status do chamado | `sgc_chamado.status` | `ABERTO`, `ENCERRADO`, `CANCELADO` |
| Status do sync | `sgc_syncrun.status` | `EXECUTANDO`, `OK`, `PARCIAL`, `ERRO` |

---

## 5. Relacionamentos e cardinalidades

| Relacionamento | Cardinalidade | Regra |
|---|---|---|
| Usuário–Pilar | N:N via `pillars_usuariopilar` | PontoFocal restrito aos vínculos |
| Pilar–Indicador | 1:N | Indicador pertence a um pilar |
| Indicador–Meta | 1:N | Meta aplicável por vigência/versão |
| Período–Lançamento | 1:N | Um lançamento por indicador/período |
| Centro–Acompanhamento | 1:N | Um acompanhamento por centro/período de referência |
| Acompanhamento–BaseOperacional | 1:1 | Base de abertura única |
| Acompanhamento–IndicadorOperacional | 1:N | Catálogo de alvos operacionais |
| IndicadorOperacional–LançamentoOperacional | 1:N | Revisões versionadas |
| Acompanhamento–ResumoFinanceiro | 1:N | Por origem/pilar/ano |
| Acompanhamento–ProjetoFinanceiro | 1:N | Por origem/projeto |
| Acompanhamento–KPI | 1:N | Por código PE |
| Acompanhamento–Despesa | 1:N | Por aba/linha |
| Acompanhamento–Override | 1:N | Por chave |
| Projeto–ProjetoFinanceiro | 1:N | Um cadastro permanente para vários snapshots |
| Ciclo–Competência | 1:N | 6 meses × 5 frentes = 30 |
| Configuração–Competência | 1:N | Por frente |
| Competência–Registros | 1:N | 25 tabelas de abas |
| Competência–LogSLA | 1:N | Alertas, ITS1, regularização |
| Competência–Integração | 1:N | Publicações no operacional |
| Associado–Solicitação | 1:N | Histórico de pedidos |
| Associado–UsoBeneficio | 1:N | Uma linha por benefício |
| Plano–Benefício | N:N via `planobeneficio` | Cota e condição |
| Empresa–Oportunidade | 1:N | Funil |
| Colaborador–Alocação | 1:N | Carga semanal |
| Colaborador–Competência | N:N | Competências |
| ProdutoAT–Material | 1:N | Materiais do produto |
| Projeto–Material | 1:N | Materiais do projeto |
| SGC Chamado–SyncRun | Sem FK | Registros independentes da operação SGC; o run registra a execução, não o chamado |

---

## 6. Índices, restrições e invariantes

### 6.1 Unicidades principais

- `periods_periodo.competencia`
- `pillars_pilar.codigo`
- `indicators_indicador(pilar_id, codigo)`
- `entries_lancamento(periodo_id, indicador_id)`
- `finance_financeiroconsolidado(periodo_id, pilar_id, tipo_recurso)`
- `pillars_usuariopilar(usuario_id, pilar_id)`
- `planning_planoanual(ano, pilar_id, base)`
- `accountability_acompanhamento(centro_id, periodo_referencia)`
- `accountability_resumofinanceiro(acompanhamento_id, origem, pilar_id, ano)`
- `accountability_projetofinanceiro(acompanhamento_id, origem, nome)`
- `accountability_kpiacompanhamento(acompanhamento_id, codigo)`
- `accountability_despesaacompanhamento(acompanhamento_id, aba, linha)`
- `accountability_overrideacompanhamento(acompanhamento_id, chave)`
- `entries_indicadoroperacional(acompanhamento_id, chave)`
- `entries_lancamentooperacional(indicador_id, periodo_id, versao)`
- `entries_lancamentooperacional(indicador_id, periodo_id)` parcial para propostas ativas
- `projects_projeto(centro_id, pilar_id, nome_normalizado)`
- `projects_referenciaimportacaoprojeto(centro_id, pilar_id, origem, nome_normalizado)`
- `projects_produtoat(centro_id, nome_normalizado)` e `(centro_id, codigo_padrao)`
- `projects_bookprograma(centro_id)` parcial para ativo
- `gestao_at_planobeneficio(plano_id, beneficio_id)`
- `gestao_at_contatoassociado(associado_id, email)`
- `gestao_at_usobeneficio(associado_id, beneficio_id)`
- `semestral_ciclosemestral(ano, semestre)`
- `semestral_configuracaopilarsemestral.codigo`
- `semestral_competenciamensalpilar(ciclo_id, configuracao_pilar_id, competencia)`
- `semestral_listadominioembrapii(categoria, valor)`
- `semestral_integracaosemestraloperacional(competencia_mensal_id, acompanhamento_id, tipo_alvo)` parcial para `APLICADA`
- `mensal_acompanhamentomensalembrapii.competencia`
- `mensal_indicadormensalembrapii(acompanhamento_id, codigo)`
- `sgc_chamado.ocor_id`

### 6.2 Checks e invariantes

- `entries_lancamentooperacional.valor >= 0`.
- `planning_planoanual.previsto >= 0` e `executado >= 0`.
- `gestao_at_solicitacao`: status `Respondida`/`Concluída` exige `respondida_em`.
- `projects_projeto.pilar` restrito a PDI, FCRH e ACS.
- `accountability_overrideacompanhamento`: financeiro exige pilar, físico exige KPI.
- `talentos_alocacao`: soma sobreposta ≤ `talentos_colaborador.horas_semanais`.
- `semestral_competenciamensalpilar`: token único e prazo obrigatório.
- `sgc_chamado.status`: derivado de datas, não do texto.

### 6.3 Índices

- `sgc_chamado.data_abertura`
- `sgc_chamado.status`
- `sgc_chamado.area`
- `sgc_chamado.classificacao`
- `semestral_competenciamensalpilar.status`
- `semestral_competenciamensalpilar.status_aprovacao`
- `semestral_competenciamensalpilar.arquivado_painel`
- `semestral_lognotificacaosla.tipo_evento`
- `mensal_itemkanbanmensal.eixo`
- `mensal_itemkanbanmensal.status`
- `mensal_itemkanbanmensal.origem_chave`
- `gestao_at_solicitacao` por data/status (ordenação)
- `audit_auditlog.data_hora` (ordenação)

---

## 7. Fluxos de dados e leitura

### 7.1 Ciclo mensal legado

```text
Periodo + Indicador + Meta
        ↓
Lancamento (status APROVADO)
        ↓
core.calculos.itens_do_periodo
        ↓
telas mensais legadas / relatório mensal
```

> O relatório mensal legado está desativado na UI atual; a rota retorna aviso de construção. O fluxo permanece no banco e nos testes históricos.

### 7.2 Operação de resultados e painel anual

```text
Acompanhamento importado (REFAT)
  + ResumoFinanceiro
  + ProjetoFinanceiro
  + KpiAcompanhamento
  + DespesaAcompanhamento
  + OverrideAcompanhamento
        ↓
accountability.panel + overrides
        ↓
DTO do painel (cards, gráficos, tabela, farol)
        ↓
Visão Geral / Painel por pilar / CSV / HTML / impressão

BaseOperacional + IndicadorOperacional + LancamentoOperacional (APROVADO)
        ↓
entries.effective (posição vigente)
        ↓
sobrescreve os valores importados no recorte aplicável
```

### 7.3 Prestação mensal

```text
CompetenciaMensalPilar + Reg* (APROVADO)
  + BaseOperacional/LancamentoOperacional
  + CRM/AT
        ↓
mensal.reconciler.calcular_previa_mensal
        ↓
Prévia + Kanban + Slides + XLSX
```

### 7.4 Prestação semestral

```text
CicloSemestral + ConfiguracaoPilarSemestral
        ↓
CompetenciaMensalPilar (30)
        ↓
Reg* (25 tabelas tipadas)
        ↓
SLA / ITS1 / aprovação
        ↓
IntegracaoSemestralOperacional
        ↓
Base operacional / dashboards
        ↓
Exportação OOXML dos 5 arquivos
```

### 7.5 SGC

```text
API SGC Plus
        ↓
sincronizar_sgc (upsert por OcorId)
        ↓
sgc_chamado (snapshot local)
        ↓
sgc.metrics + sgc.kanban
        ↓
KPIs, gráficos, tabela, quadro, modal, CSV
```

---

## 8. Ciclo de vida, retenção e LGPD

| Dado | Onde fica | Retenção/tratamento |
|---|---|---|
| Usuário e e-mail | `accounts_user` | Enquanto a conta existir; inativação por `is_active` |
| Auditoria | `audit_auditlog` | Histórico permanente; não é apagado pela aplicação |
| Snapshot de período | `periods_periodo.snapshot_json` | Preservado após fechamento |
| Base operacional | `entries_baseoperacional.snapshot` | Preservada; conciliação cria nova versão |
| Importações | `accountability_importacaoacompanhamento`, `finance_importacaofinanceira` | Histórico; erros mantidos para conferência |
| Sincronização SGC | `sgc_syncrun` | Histórico de execuções |
| PII do SGC | `sgc_chamado` (e-mails) | Acesso restrito; exportação auditada |
| Fotos de talentos | R2 (produção) / `media/` (dev) | Bucket privado; URL assinada |
| Logos de AT | `gestao_at_associado.logo` (bytea) | No banco; acesso pela aplicação |
| Imagens de apresentação | `reports_conteudoapresentacao.imagem` (bytea) | No banco; cache privado |
| Materiais | URLs externas | O sistema não baixa nem copia o arquivo |
| Dados de demonstração | `seed_demo`/`seed_sgc_demo` | Apenas desenvolvimento; proibidos em produção |

**Práticas:**

- Não há exclusão física de histórico de negócio; arquivamento por flags.
- A aplicação não apaga `AuditLog`, `Importacao*`, `SyncRun` ou snapshots.
- Exportações com PII são restritas e auditadas.
- Backups do PostgreSQL e do bucket R2 devem seguir a política da organização.
- Dados reais exigem base legal e política de retenção definidas fora do código.

---

## 9. Migrações e operação

### 9.1 Fonte de verdade

O schema é gerado pelas migrações Django. Não edite tabelas manualmente em produção.

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py migrate
```

### 9.2 Inspeção do DDL

```bash
# DDL de uma migração específica
python manage.py sqlmigrate accountability 0007

# DDL de todas as migrações de um app
python manage.py sqlmigrate planning 0001
```

O comando `inspectdb` pode ser usado para conferência, mas não substitui os modelos.

### 9.3 Diferenças SQLite × PostgreSQL

| Recurso | SQLite (dev) | PostgreSQL (prod) |
|---|---|---|
| JSON | Texto JSON | `jsonb` |
| Binário | `blob` | `bytea` |
| Índice único parcial | Suportado | Suportado |
| `pg_try_advisory_lock` | Não | Sim (lock do sync SGC) |
| Cache de lock do SGC | `cache.add` local | Advisory lock |
| Timezone | `USE_TZ=True` | `timestamptz` |
| `db_default` | Suportado no Django 5 | Suportado |

### 9.4 Backup e rollback

1. Faça backup do banco antes de migrações de risco.
2. Migrações são aditivas por convenção; confirme a migração específica antes de reverter.
3. Rollback de código via Render/git revert.
4. Após rollback, valide `/health/`, login, dashboards e importações.
5. Não reverta migração em produção sem backup e plano de restauração.

---

## 10. Apêndice — inventário de tabelas

### 10.1 Tabelas de domínio

```text
accounts_user

pillars_pilar
pillars_usuariopilar

indicators_indicador
indicators_meta

periods_periodo

entries_lancamento
entries_baseoperacional
entries_projetofinanceirofonte
entries_indicadoroperacional
entries_lancamentooperacional

finance_financeiroconsolidado
finance_importacaofinanceira

accountability_centrocompetencia
accountability_acompanhamento
accountability_importacaoacompanhamento
accountability_resumofinanceiro
accountability_projetofinanceiro
accountability_kpiacompanhamento
accountability_despesaacompanhamento
accountability_overrideacompanhamento

planning_planoanual

reports_apresentacaomensal
reports_conteudoapresentacao

audit_auditlog
highlights_destaquemensal

semestral_ciclosemestral
semestral_configuracaopilarsemestral
semestral_competenciamensalpilar
semestral_listadominioembrapii
semestral_lognotificacaosla
semestral_integracaosemestraloperacional
semestral_regfinoutrasfontes
semestral_regfinequipe
semestral_regfinlicenciamentopi
semestral_regfinassociadas
semestral_regfincoopnacional
semestral_regfincoopinternacional
semestral_regfinmidia
semestral_regfineventos
semestral_regfinconselho
semestral_regfcrhprojeto
semestral_regfcrhprofissional
semestral_regacsprojetopdi
semestral_regacspedidopi
semestral_regacspublicacao
semestral_regacsprojetoformacao
semestral_regacsprofissional
semestral_regacsempresa
semestral_regafcctprojetopdi
semestral_regafcctpedidopi
semestral_regafcctpublicacao
semestral_regafcctprojetoformacao
semestral_regafcctprofissional
semestral_regatatividade
semestral_regatprospeccao
semestral_regoutroscomentarios

gestao_at_plano
gestao_at_beneficio
gestao_at_planobeneficio
gestao_at_associado
gestao_at_contatoassociado
gestao_at_usobeneficio
gestao_at_solicitacao
gestao_at_historicosolicitacao

crm_at_empresa
crm_at_oportunidade

projects_projeto
projects_referenciaimportacaoprojeto
projects_materialprojeto
projects_bookprograma
projects_produtoat
projects_materialprodutoat

talentos_competencia
talentos_colaborador
talentos_alocacao

mensal_acompanhamentomensalembrapii
mensal_indicadormensalembrapii
mensal_itemkanbanmensal

sgc_chamado
sgc_syncrun
```

### 10.2 Tabelas nativas e de junção

```text
auth_group
auth_permission
auth_group_permissions
accounts_user_groups
accounts_user_user_permissions
django_admin_log
django_content_type
django_migrations
django_session
talentos_colaborador_competencias
```

### 10.3 Observações finais

- O schema acima reflete o código em 03/12/2026.
- Consulte sempre as migrações antes de alterar um modelo.
- O `docs/modelo-dados.md` mantém a visão resumida original; este documento é a referência detalhada.
- O `docs/SPEC_PREST_SEMESTRAL.md` contém o mapeamento funcional célula a célula das abas EMBRAPII; o banco armazena os campos tipados descritos na seção 3.7.
