# PRD — SIG QuIIN

**Documento de Requisitos de Produto (Product Requirements Document)**

| Item | Valor |
|---|---|
| Produto | SIG QuIIN — Sistema de Gestão e Prestação de Contas do Programa QuIIN |
| Versão | 1.0 |
| Data | 03/12/2026 |
| Status | Baseline do estado atual; documento vivo |
| Público-alvo | Product owner, coordenação, desenvolvimento, QA, UX, auditoria e operação |
| Documentos relacionados | `docs/BRD.md`, `docs/fluxo-usuario.md`, `docs/esquema-banco-dados.md`, `docs/requisitos.md`, `docs/sdd.md`, `docs/decisoes.md` |

---

## 1. Visão do produto

O SIG QuIIN é uma aplicação web interna para operar o ciclo de gestão e prestação de contas do Programa QuIIN. Ele conecta a coleta mensal de resultados por pilar à aprovação da gestão, à consolidação financeira, aos dashboards anuais e aos formatos oficiais da EMBRAPII. Também reúne a operação da Associação Tecnológica, o portfólio de projetos e materiais, o banco de talentos e o BI dos chamados do SGC.

**Proposta de valor:** substituir a consolidação manual em planilhas por um fluxo rastreável, com regras explícitas, escopo por papel e pilar, snapshots, importações validadas e exportações reproduzíveis.

**Princípios de produto:**

1. Clareza antes de sofisticação.
2. Validação no backend, nunca apenas no template.
3. Rastreabilidade total das ações relevantes.
4. Simplicidade operacional e evolução por domínio.
5. Permissões rígidas por papel e por pilar.
6. Dado ausente é “—”, não zero.
7. A fonte de verdade de cada número deve ser explícita na tela e na documentação.

---

## 2. Objetivos e métricas de produto

| Objetivo | Métrica de produto | Como o produto apoia |
|---|---|---|
| Fechar o mês com previsibilidade | % de competências fechadas no prazo | Fluxo de propostas, aprovação e fechamento |
| Reduzir erro de consolidação | Divergências em `auditar_dashboards` | Cálculo centralizado e invariantes testadas |
| Garantir auditoria | % de ações críticas com `AuditLog` | Registro automático nas mutações |
| Entregar o semestral no formato oficial | % de pacotes exportados sem erro de integridade | Exportador OOXML lossless |
| Dar visão à liderança | Adoção semanal de dashboards | Painéis anuais, por pilar e mensais |
| Reduzir tempo de busca de evidências | Tempo médio para localizar material/projeto | Biblioteca unificada e filtros |
| Acompanhar demanda SGC | Cobertura de chamados sincronizados | Snapshot e KPIs operacionais |

As metas numéricas de negócio estão no `docs/BRD.md`; este PRD define o comportamento que permite medi-las.

### 2.1 Arquitetura e decisões estruturantes

| Camada | Decisão atual |
|---|---|
| Runtime | Python 3.11+; Django 5.2 LTS |
| Organização | Apps Django por domínio (`accounts`, `core`, `pillars`, `indicators`, `periods`, `entries`, `finance`, `accountability`, `planning`, `projects`, `reports`, `audit`, `highlights`, `crm_at`, `talentos`, `gestao_at`, `mensal`, `semestral`, `sgc`) |
| Persistência | PostgreSQL em produção; SQLite no desenvolvimento; migrações Django como fonte de verdade |
| Interface | Django Templates, componentes Cotton, Tailwind CSS v4, HTMX, Alpine.js e Chart.js vendorizado; sem CDN |
| Deploy | Render + Gunicorn + WhiteNoise; mídia em Cloudflare R2 (S3 API) |
| Processamento assíncrono | Não há Celery/Redis/fila; a sincronização SGC é síncrona e orçada |
| Segurança | RBAC no backend, CSRF, cookies seguros, segredos em ambiente e auditoria |
| Dados anuais | Snapshot importado (`Acompanhamento`/REFAT) com overrides operacionais; `PlanoAnual` como fallback legado |
| Dados mensais | Operação de resultados + registros semestrais + CRM/AT alimentam a Prévia EMBRAPII |
| Exportações | CSV/HTML/impressão e arquivos `.xlsx`; template semestral preservado byte a byte nas partes protegidas |
| Integrações | REFAT/Excel, API SGC Plus, SMTP e armazenamento S3-compatível |

**Decisões de arquitetura que impactam o produto:**

1. **Duas trilhas de dados convivem.** O ciclo mensal legado (`Periodo`/`Lancamento`) permanece no banco e em testes históricos; a operação corrente usa `Acompanhamento` + `BaseOperacional` + `LancamentoOperacional`. As telas ativas devem deixar explícita a fonte de cada número.
2. **Snapshot em vez de recálculo destrutivo.** Importações, fechamentos e bases operacionais preservam retratos; a leitura combina snapshot + revisões aprovadas.
3. **Sem processamento assíncrono.** O SGC usa lock e orçamento de tempo; isso simplifica a operação, mas exige monitoramento do tempo de resposta.
4. **Template oficial é imutável.** O exportador semestral não usa `openpyxl` para reescrever o arquivo inteiro; ele preserva o pacote OOXML e altera apenas células permitidas.

---

## 3. Personas e permissões

### 3.1 Personas

| Persona | Objetivo principal | Contexto de uso |
|---|---|---|
| **Master** | Governar o ciclo, aprovar números e responder à EMBRAPII | Visão global, configuração, aprovação, importação, exportação |
| **Admin** | Apoiar a operação e substituir o Master no dia a dia | Mesmas capacidades operacionais de gestão |
| **PontoFocal** | Informar os resultados do seu pilar com segurança | Escopo restrito aos pilares vinculados |
| **Liderança** | Acompanhar desempenho e tomar decisões | Leitura de dashboards, relatórios e BI |
| **Auditor** | Verificar conformidade e reprodutibilidade | Leitura ampla, trilha de auditoria e exportações |
| **Equipe da AT** | Operar associados, benefícios, solicitações e produtos | Escopo AT, conforme vínculo |
| **Equipe de projetos** | Manter portfólio, materiais e Book | Escopo dos pilares autorizados |
| **Gestão de pessoas** | Manter talentos e alocações | Escopo de talentos |

### 3.2 Matriz de capacidades

| Capacidade | Master | Admin | PontoFocal | Liderança | Auditor |
|---|---|---|---|---|---|
| Ver dashboards e painéis | Todos | Todos | Pilares vinculados | Todos | Todos |
| Lançar/propor resultados | Sim | Sim | Pilares vinculados | Não | Não |
| Aprovar/devolver resultados | Sim | Sim | Não | Não | Não |
| Publicar ajuste direto | Sim | Sim | Não | Não | Não |
| Configurar base e períodos | Sim | Sim | Não | Não | Não |
| Importar financeiro/REFAT | Sim | Sim | Não | Não | Não |
| Editar plano anual | Sim | Sim | Pilares vinculados* | Não | Não |
| Editar prestação mensal | Sim | Sim | Não | Não | Não |
| Preencher semestral | Sim | Sim | Frentes vinculadas | Não | Não |
| Aprovar semestral | Sim | Sim | Não | Não | Não |
| Exportar semestral | Sim | Sim | Frentes autorizadas | Sim | Sim |
| Gerenciar AT/projetos/materiais | Sim | Sim | Pilares vinculados | Leitura | Leitura |
| Gerenciar talentos | Sim | Sim | Pilares vinculados | Leitura | Leitura |
| Ver BI SGC | Sim | Sim | Não | Sim | Sim |
| Sincronizar SGC | Sim | Sim | Não | Não | Não |
| Ver PII do SGC | Sim | Sim | Não | Não | Não |
| Consultar auditoria | Sim | Sim | Não | Não | Sim |
| Exportar auditoria | Sim | Sim | Não | Não | Sim |

> **Observação de implementação:** no código, Master e Admin compartilham o mesmo predicado de gestão (`eh_gestor`). A distinção é organizacional e de governança, não uma diferença de permissão no backend.
>
> \* A edição do painel por PontoFocal consta no SDD como requisito de escopo por pilar, mas o gate atual `pode_editar_painel` exige Master/Admin. A divergência deve ser confirmada como bug ou decisão de produto na próxima revisão.

---

## 4. Arquitetura da informação

### 4.1 Navegação principal

| Grupo | Item | Rota | Status |
|---|---|---|---|
| Visão Geral | Painel anual / Visão Geral | `/` | Implementado |
| Pilares | PDI/FCCT, Formação FCRH, Startups ACS, Infraestrutura, AT | `/pilar/<pk>/` | Implementado |
| Prestação de Contas | Mensal EMBRAPII | `/prestacao/mensal/` | Implementado |
| Prestação de Contas | Semestral v3.1 | `/prestacao/semestral/` | Implementado |
| Operação | Lançamentos / base | `/operacao/` | Implementado |
| Operação | Aprovação | `/aprovacao/<periodo_pk>/` | Implementado |
| Financeiro | Consolidado | `/financeiro/` | Implementado |
| Financeiro | Importar CSV | `/financeiro/importar/` | Implementado |
| Financeiro | Importar REFAT | `/financeiro/prestacao/importar/` | Implementado |
| Gestão | Associados da AT | `/gestao-at/associados/` | Implementado |
| Gestão | Solicitações da AT | `/gestao-at/solicitacoes/` | Implementado |
| Gestão | Funil AT / CRM | `/crm-at/funil/` | Implementado |
| Gestão | Talentos / Organograma | `/talentos/organograma/` | Implementado |
| Gestão | Projetos e materiais | `/projetos/pilar/<pilar_pk>/gerenciar/` | Implementado |
| Gestão | Entregáveis da AT | `/entregaveis-at/gerenciar/` | Implementado |
| Gestão | Biblioteca de materiais | `/materiais/` | Implementado |
| Gestão | Auditoria | `/auditoria/` | Implementado |
| Gestão | BI de Chamados SGC | `/bi/sgc/` | Implementado; S0 pendente |
| Administração | Django Admin | `/admin/` | Implementado |
| Saúde | Health check | `/health/` | Implementado |

### 4.2 Rotas de apoio e exportação

| Rota | Função |
|---|---|
| `/plano-anual/aplicar/` | Aplicar edição auditada do painel |
| `/plano-anual/dados.csv` | CSV da visão corrente |
| `/plano-anual/dashboard.html` | HTML standalone da visão corrente |
| `/prestacao/semestral/exportar/<arquivo>/` | Exportar um dos 5 arquivos EMBRAPII |
| `/prestacao/semestral/exportar-pacote/` | Exportar os 5 arquivos em `.zip` |
| `/prestacao/semestral/acesso/<uuid>/` | Link direto de competência semestral |
| `/aprovacao/lancamento/<uuid>/drawer/` | Detalhe de proposta em drawer |
| `/aprovacao/lancamento/<int:pk>/mover/` | Movimentação explícita no quadro de aprovação |
| `/auditoria/exportar.csv` | Exportação CSV da trilha |
| `/bi/sgc/exportar.csv` | Exportação CSV do BI |
| `/bi/sgc/sincronizar/` | Sincronização manual (Master/Admin) |
| `/bi/sgc/solicitantes/?q=` | Autocomplete de solicitantes, sem e-mail |

> Rotas legadas de telas desativadas podem exibir aviso de construção. A rota ativa de cada função é a indicada nesta seção.

---

## 5. Requisitos funcionais

Prioridades: **M** = obrigatório; **S** = importante; **C** = desejável.

### 5.1 Acesso, identidade e escopo

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-001 | Login local com usuário e senha | M | Credenciais válidas criam sessão; inválidas exibem erro |
| PRD-FR-002 | Cadastro público de conta sem grupos ou pilares | M | Conta criada sem acesso operacional até configuração |
| PRD-FR-003 | Recuperação de senha por e-mail/token | M | Token válido altera a senha; expirado/adulterado não |
| PRD-FR-004 | Grupos Master, Admin, PontoFocal, Lideranca, Auditor | M | Grupo determina as capacidades do backend |
| PRD-FR-005 | Vínculo usuário–pilar | M | PontoFocal só vê e edita os pilares vinculados |
| PRD-FR-006 | Bloqueio de rota e de POST sem permissão | M | Resposta 403 e nenhuma mutação |
| PRD-FR-007 | Auditoria de login, cadastro e redefinição | M | Evento registrado sem senha/token |
| PRD-FR-008 | Sessão expira e redireciona ao login | M | Acesso a rota interna sem sessão redireciona |

### 5.2 Painel anual / Visão Geral

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-010 | Filtro por ano: Todos, 2024, 2025, 2026, 2027 | M | Painel inteiro reage ao filtro |
| PRD-FR-011 | Filtro por base: Financeiro ou Físico | M | Cards, gráficos, tabela e exportações mudam |
| PRD-FR-012 | Cards de PPI, AT, Outras Fontes e Consolidado | M | Valores, percentual e farol coerentes com a fonte |
| PRD-FR-013 | Gráficos por fonte e consolidado em SVG server-side | M | Renderizam sem JS e imprimem |
| PRD-FR-014 | Tabela gerencial por pilar com saldo e farol | M | Faixas 90/50 e “—” sem denominador |
| PRD-FR-015 | Modal de metodologia do farol | S | Abre, recebe foco, fecha por Esc e devolve foco |
| PRD-FR-016 | Deep-link `?ano=&base=` | M | URL inválida redireciona ao padrão sem erro |
| PRD-FR-017 | Edição auditada do plano | M | Master/Admin; PontoFocal somente se o gate de edição estiver habilitado; demais 403 |
| PRD-FR-018 | CSV, HTML standalone e impressão | M | Refletem exatamente os filtros correntes |
| PRD-FR-019 | Seleção de acompanhamento importado | M | Painel lê o snapshot selecionado |
| PRD-FR-020 | Fallback para o plano legado sem importação | S | Sem acompanhamento, o painel usa `PlanoAnual` |

### 5.3 Painéis por pilar

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-021 | Painel anual do pilar com cards, gráfico e tabela por ano | M | Reage a ano/base e respeita o escopo |
| PRD-FR-022 | Visões financeiras específicas de PDI, FCRH, ACS e INFRA | M | Resumos, projetos e reconciliação corretos |
| PRD-FR-023 | Dashboard combinado AT + Outras Fontes | M | Fontes autorizadas separadas; totais recalculados |
| PRD-FR-024 | Quadro de entregáveis no Físico de PDI/FCRH/ACS | S | Projetos e materiais ativos, com Book vigente |
| PRD-FR-025 | Quadro de produtos da AT no Físico | S | Produtos, materiais e ações |
| PRD-FR-026 | Seção mensal preservada abaixo do painel do pilar | S | Período selecionado e itens aprovados |
| PRD-FR-027 | Exportações do pilar | M | CSV/HTML/impressão com o mesmo escopo |

### 5.4 Operação de resultados

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-030 | Confirmar acompanhamento e competência de corte | M | Base inicial versionada e auditada |
| PRD-FR-031 | Informar competência inicial de lançamento | M | Igual ou posterior ao corte |
| PRD-FR-032 | Catálogo de indicadores e projetos elegíveis | M | Somente itens dos dashboards e escopo autorizado |
| PRD-FR-033 | Proposta com valor acumulado e comentário | M | Valor validado por tipo e unidade |
| PRD-FR-034 | Salvar rascunho ou enviar para análise | M | Envio bloqueia edição até devolução |
| PRD-FR-035 | Aprovar e publicar proposta | M | Resultado passa a alimentar dashboards |
| PRD-FR-036 | Devolver com justificativa obrigatória | M | PontoFocal consegue corrigir e reenviar |
| PRD-FR-037 | Revisões imutáveis de resultados aprovados | M | Nova revisão preserva a anterior |
| PRD-FR-038 | Ajuste direto justificado por Master/Admin | M | Publicação imediata e auditada |
| PRD-FR-039 | Bloqueio por competência fechada | M | Nenhuma escrita/aprovação |
| PRD-FR-040 | Conciliação de base com nova versão | M | Versão anterior e nova registradas |
| PRD-FR-041 | Carteira financeira própria de AT/Outras Fontes | M | Cadastro com abertura; total da fonte não aumenta |
| PRD-FR-042 | Painel de aprovação em colunas, paginado e responsivo | S | Em análise, devolvidos, rascunhos, aprovados |
| PRD-FR-043 | Movimentação explícita por botão, sem arraste obrigatório | S | Alternativa acessível por teclado |
| PRD-FR-044 | Reabertura de período com justificativa | M | Exige perfil de gestão e gera auditoria |

### 5.5 Prestação mensal EMBRAPII

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-050 | Abrir competência mensal | M | Cria acompanhamento e herda itens do mês anterior |
| PRD-FR-051 | Prévia mensal com indicadores calculados | M | Fonte operacional/semestral/CRM/AT explícita |
| PRD-FR-052 | Override manual com justificativa | M | Somente Master/Admin; auditado |
| PRD-FR-053 | Observação por indicador | S | Persistida e exibida na prévia |
| PRD-FR-054 | Kanban por eixo, status e prioridade | M | Itens manuais, herdados, CRM, AT e semestral |
| PRD-FR-055 | Sincronizar sugestões do Kanban | S | Não duplica itens por chave de origem |
| PRD-FR-056 | Aba de apresentação mensal (slides) | S | Conteúdo editorial por mês e pilar |
| PRD-FR-057 | Exportar planilha mensal `.xlsx` | M | Respeita a competência e os dados vigentes |
| PRD-FR-058 | Leitura para Liderança/Auditor; edição só gestão | M | Backend valida |

### 5.6 Prestação semestral v3.1

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-060 | Configurar ciclo por ano/semestre | M | Um ciclo por par ano/semestre |
| PRD-FR-061 | Criar 6 competências × 5 frentes | M | 30 competências por ciclo, com prazos |
| PRD-FR-062 | Formulários tipados das 24 abas do escopo QuIIN | M | Campos, listas e validações conforme template |
| PRD-FR-063 | Listas de domínio EMBRAPII | M | Selects usam `ListaDominioEmbrapii` |
| PRD-FR-064 | Link direto por token | M | Abre a competência/frente correta e exige login |
| PRD-FR-065 | Alerta mensal de prazo | M | Status e log de notificação |
| PRD-FR-066 | Advertência ITS1 por atraso | M | Status `ATRASADO_ITS1_EMITIDA`, log e auditoria |
| PRD-FR-067 | Submissão no prazo ou regularização | M | Status e data registrados |
| PRD-FR-068 | Aprovação/devolução pela Coordenação | M | Comentário e auditoria |
| PRD-FR-069 | Arquivamento de entregas aprovadas | S | Individual ou em lote, reversível |
| PRD-FR-070 | Integração automática ao aprovar | M | Projetos, indicadores e período reaberto conforme regra |
| PRD-FR-071 | Exportar 5 arquivos oficiais individualmente ou em `.zip` | M | Integridade OOXML validada |
| PRD-FR-072 | CSV de governança do semestre | S | Uma linha por mês/pilar/indicador |
| PRD-FR-073 | Bloqueio de edição após aprovação/ciclo consolidado | M | PontoFocal não altera entrega aprovada |

### 5.7 Financeiro, REFAT e conciliação

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-080 | Importar CSV financeiro consolidado | M | Cabeçalho fixo, atômico, log de sucesso/erro |
| PRD-FR-081 | Baixar modelo CSV | S | Compatível com o importador |
| PRD-FR-082 | Importar REFAT v2/v3 em Excel | M | Tabelas `tbl_*` obrigatórias e opcionais |
| PRD-FR-083 | Validar cabeçalhos, tipos, fórmulas e totais | M | Erro bloqueante rejeita o arquivo inteiro |
| PRD-FR-084 | Persistir resumos, projetos, KPIs e despesas | M | Snapshot por acompanhamento |
| PRD-FR-085 | Reimportar substituindo o snapshot | M | Sem duplicar fatos; rollback em falha |
| PRD-FR-086 | Exibir avisos não bloqueantes | S | Aba, tabela, campo e célula quando aplicável |
| PRD-FR-087 | Dashboard financeiro por pilar/fonte | M | Cards, tabelas, gráfico e reconciliação |
| PRD-FR-088 | Infraestrutura com total oficial e “Não detalhado” | M | `TAB. 11` prevalece; residual explícito |
| PRD-FR-089 | Edição de overrides auditada | M | Valores efetivos recalculam painel |
| PRD-FR-090 | Histórico de importações | S | Últimos 30 uploads com status e mensagem |

### 5.8 Associação Tecnológica e CRM

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-100 | Planos, benefícios e cotas | M | Plano define benefícios incluídos e limites |
| PRD-FR-101 | Cadastro de associados com vigência e logo | M | Validação de datas e unicidade |
| PRD-FR-102 | Contatos e uso de benefícios | M | Uso limitado à cota do plano |
| PRD-FR-103 | Solicitações com status e histórico | M | Recebida → Encaminhada → Em andamento → Respondida → Concluída |
| PRD-FR-104 | Primeira resposta fixa a data e o prazo | M | Não regride; destaque acima de 10 dias |
| PRD-FR-105 | Funil de oportunidades | M | Fases, valores, renovações e perdidos |
| PRD-FR-106 | Separação entre renovação e novo CNPJ | M | Renovação não conta para meta de CNPJs novos |
| PRD-FR-107 | Produtos e materiais da AT | S | Catálogo, tipos, links e arquivamento |
| PRD-FR-108 | Permissões por vínculo com AT | M | Acesso a Outras Fontes não concede AT |

### 5.9 Projetos, entregáveis e biblioteca

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-110 | Catálogo de projetos por centro e pilar | M | Identidade UUID e nome normalizado único |
| PRD-FR-111 | Materiais por projeto | M | Título, tipo, URL HTTP/HTTPS e data |
| PRD-FR-112 | Book vigente por centro | M | Uma versão ativa; histórico preservado |
| PRD-FR-113 | Referências de importação | S | Resolve nomes do Excel sem duplicar cadastro |
| PRD-FR-114 | Biblioteca unificada com filtros e paginação | M | `q`, pilar, origem, tipo, ano, situação, ordem, tamanho |
| PRD-FR-115 | Relatórios e CSV completos | S | Ignoram paginação e respeitam filtros |
| PRD-FR-116 | Arquivar/reativar sem apagar histórico | M | Auditoria e reversão |
| PRD-FR-117 | Retorno contextual assinado | S | Token de 24h, usuário e centro corretos |

### 5.10 Banco de Talentos

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-120 | Cadastro de colaboradores | M | Nome, cargo, horas, formação, pilar, foto, Lattes |
| PRD-FR-121 | Competências por colaborador | S | Muitos-para-muitos |
| PRD-FR-122 | Alocações por projeto/área e período | M | Início, fim e horas semanais |
| PRD-FR-123 | Bloqueio de sobrecarga | M | Soma simultânea ≤ horas disponíveis |
| PRD-FR-124 | Arquivar colaborador preservando histórico | M | Alocações e trilha mantidas |
| PRD-FR-125 | Foto em R2 em produção | S | URL assinada e privada |

### 5.11 BI de Chamados SGC

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-130 | Sincronizar chamados do site QUIIN | M | Full-refresh por janela com upsert por `OcorId` |
| PRD-FR-131 | Exibir KPIs de volume, backlog, encerrados, cancelados e tempos | M | Cálculo por datas, não por texto |
| PRD-FR-132 | Gráficos e filtros combináveis | M | Área, classificação, produto, andamento, técnico, solicitante, status, período e busca |
| PRD-FR-133 | Tabela paginada e ordenável | M | Colunas e paginação |
| PRD-FR-134 | Detalhe em modal acessível | M | Foco preso, Esc, backdrop e retorno de foco |
| PRD-FR-135 | Quadro somente leitura | S | Colunas canônicas, 12 cards, “Ver todos” |
| PRD-FR-136 | CSV respeitando filtros | M | PII apenas para Master/Admin |
| PRD-FR-137 | Sincronização manual e comando | M | `SyncRun` e lock anti-concorrência |
| PRD-FR-138 | Estados vazio, stale e erro de API | M | Snapshot anterior preservado e aviso explícito |
| PRD-FR-139 | RBAC do BI | M | Leitura: gestão, liderança, auditor; sync/PII: gestão |

### 5.12 Auditoria e administração

| ID | Requisito | Prioridade | Critério de aceite |
|---|---|---|---|
| PRD-FR-140 | Registrar ações relevantes | M | Usuário, ação, entidade, registro, campo, valores, justificativa, origem e data |
| PRD-FR-141 | Filtrar e consultar trilha | M | Por usuário, ação, entidade e período |
| PRD-FR-142 | Exportar CSV da auditoria | M | Respeita filtros e permissão |
| PRD-FR-143 | Administração Django | S | Usuários, grupos, vínculos e cadastros |
| PRD-FR-144 | Comandos de auditoria | S | `auditar_dashboards` e `auditar_bi_sgc` somente leitura, exit 1 em falha |

---

## 6. Regras de cálculo e estados

### 6.1 Indicadores e metas

| Regra | Comportamento |
|---|---|
| Meta aplicável | Maior versão ativa cuja vigência cobre a competência |
| Indicador `TXT` | Sem percentual; exibe texto |
| Meta `MENSAL` | Compara o valor do mês |
| Meta `ANUAL`/`ACUMULADA` ou indicador acumulado | Compara o somatório YTD de janeiro até a competência |
| Percentual | `realizado / meta × 100`, com proteção contra denominador zero |
| Execução física | Percentual limitado visualmente entre 0% e 100% quando aplicável |
| Farol | ≥ 90% atingida; ≥ 50% parcial; < 50% crítica; sem denominador “—” |
| Dado ausente | `None`/“—”, nunca zero implícito |

### 6.2 Estados operacionais

**Proposta operacional (`LancamentoOperacional`):**

```text
RASCUNHO → ENVIADO → APROVADO
        ↘ DEVOLVIDO → reenvio → ENVIADO
```

- Uma proposta ativa por indicador/período.
- Cada revisão tem número de versão.
- Aprovação/publicação é explícita; arrastar não é obrigatório.
- Competência fechada bloqueia escrita e aprovação.

**Período (`Periodo`):**

```text
PLANEJADO → ABERTO → FECHADO
FECHADO → REABERTO → FECHADO
```

**Ciclo semestral (`CicloSemestral`):** `ABERTO → CONSOLIDADO → ENVIADO`.

**Competência semestral (`CompetenciaMensalPilar`):**

```text
PENDENTE → ALERTA_ENVIADO → SUBMETIDO_NO_PRAZO
PENDENTE/ALERTA_ENVIADO → ATRASADO_ITS1_EMITIDA → REGULARIZADO
```

**Aprovação semestral:** `NAO_ENVIADO → EM_ANALISE → APROVADO` ou `DEVOLVIDO`.

**Chamado SGC:** `ABERTO`, `ENCERRADO`, `CANCELADO`, derivado de `DataCancelamento` > `DataFim` > ausência de ambos.

---

## 7. Histórias de usuário e critérios de aceite

### US-01 — Fechamento mensal

**Como** Master, **quero** aprovar as propostas dos pontos focais **para** publicar os resultados do mês.

**Dado** um acompanhamento com base confirmada e uma proposta `ENVIADO`,
**quando** o Master aprova,
**então** o resultado passa a alimentar os dashboards, a proposta fica `APROVADO`, a revisão é preservada e a ação é auditada.

### US-02 — Bloqueio de período fechado

**Dado** um período `FECHADO`,
**quando** qualquer usuário tenta salvar, enviar ou aprovar,
**então** o sistema bloqueia a escrita e orienta a reabertura justificada.

### US-03 — Proposta devolvida

**Dado** uma proposta `ENVIADO`,
**quando** o gestor devolve com justificativa,
**então** o ponto focal vê o motivo, corrige e reenvia; o resultado oficial não muda até nova aprovação.

### US-04 — Painel anual reproduzível

**Dado** o painel em `?ano=2026&base=fin`,
**quando** o usuário baixa CSV ou imprime,
**então** o arquivo reflete exatamente ano, base, pilar e acompanhamento correntes.

### US-05 — Semestral no prazo

**Dado** uma competência semestral `PENDENTE`,
**quando** o prazo vence sem submissão,
**então** o sistema registra `ATRASADO_ITS1_EMITIDA`, emite a advertência e notifica a coordenação.

### US-06 — Exportação semestral íntegra

**Dado** um ciclo consolidado,
**quando** o usuário exporta um arquivo EMBRAPII,
**então** fórmulas, proteções, validações e comentários do template permanecem íntegros.

### US-07 — Importação REFAT atômica

**Dado** um arquivo com uma linha inválida,
**quando** o Master importa,
**então** o arquivo é rejeitado por inteiro, o snapshot anterior permanece e o erro é registrado.

### US-08 — Biblioteca de materiais

**Dado** um centro com mais de 100 materiais,
**quando** o usuário filtra por pilar, tipo e ano,
**então** a consulta pagina no banco, mantém os filtros e permite CSV/relatório completos.

### US-09 — Alocação de talento

**Dado** um colaborador com 40h semanais e 32h alocadas em dado período,
**quando** o gestor tenta adicionar 12h sobrepostas,
**então** o sistema bloqueia e explica o excesso.

### US-10 — BI SGC com API indisponível

**Dado** um snapshot anterior,
**quando** a API SGC falha,
**então** o painel continua exibindo o snapshot com aviso de dados desatualizados e registra `SyncRun` `PARCIAL`/`ERRO`.

### US-11 — PII do SGC

**Dado** um usuário Auditor,
**quando** abre o detalhe de um chamado,
**então** os e-mails de solicitante, PO e técnico não são exibidos; o CSV também os omite.

### US-12 — Auditoria

**Dado** uma alteração de valor no painel,
**quando** o Auditor consulta a trilha,
**então** vê usuário, data, campo, valor anterior, valor novo e justificativa.

---

## 8. Requisitos não funcionais

### 8.1 Segurança

- CSRF habilitado em todos os formulários e POSTs.
- Sessões e cookies seguros quando `DEBUG=False`.
- Senhas com hash do Django e política mínima configurada.
- Autorização validada no backend, não apenas no template.
- Segredos somente em ambiente (`.env`/Render); nunca no repositório.
- Token JWT da SGC apenas em memória.
- Bucket R2 privado com URLs assinadas.
- Proteção contra CSV injection nas exportações.
- 403 explícito para acesso fora do escopo.

### 8.2 LGPD e privacidade

- Minimização: PII do SGC restrita a Master/Admin.
- E-mails não aparecem em cards, gráficos ou listas públicas.
- Fotos e logos armazenados em bucket privado ou no banco, conforme o caso.
- Auditoria de exportações com PII.
- Dados de demonstração fictícios; `seed_demo` proibido em produção.
- Retenção e descarte documentados pela organização.

### 8.3 Performance

- Painel anual renderiza em ≤ 20 queries (alvo real menor).
- Painel por pilar em ≤ 25 queries.
- Paginação de 25 itens nas listas operacionais.
- Agregações do SGC no ORM/Python local, com meta de ≤ 2s para 10 mil chamados.
- Sincronização SGC orçada em 240s, abaixo do timeout de 300s do Gunicorn.
- Cache de leitura operacional apenas durante a requisição.

### 8.4 Acessibilidade

- WCAG 2.1 AA como referência.
- `axe-core` sem violações critical/serious nos estados de referência.
- Foco visível, labels explícitas, contraste adequado.
- Modais com foco preso, Esc e retorno de foco.
- Tabelas com cabeçalhos e associações semânticas.
- Respeito a `prefers-reduced-motion`.

### 8.5 Compatibilidade e responsividade

- Navegadores modernos (Chromium, Firefox, Safari).
- Desktop e viewport móvel a partir de 320px.
- Impressão A4 do painel e do relatório.
- Sem dependência de CDN; HTMX, Alpine e Chart.js vendorizados.
- Layout funcional sem JavaScript para conteúdo crítico de leitura.

### 8.6 Observabilidade e operação

- Rota `/health/` para liveness.
- Logs de aplicação no Render.
- `ImportacaoAcompanhamento`, `ImportacaoFinanceira` e `SyncRun` como histórico operacional.
- `auditar_dashboards` e `auditar_bi_sgc` como verificações somente leitura.
- Migrações aplicadas no build; backup antes de mudanças de risco.
- Rollback por deploy anterior e `git revert`.

### 8.7 Manutenibilidade

- Apps por domínio.
- Serviços de cálculo centralizados (`core.calculos`, `planning.services`, `accountability.panel`, `entries.effective`).
- Templates com componentes Cotton e partials HTMX.
- Testes Django por app e Playwright para fluxos críticos.
- Documentação em `docs/` como parte da definição de pronto.

---

## 9. Dados e integrações

| Fonte | Formato | Direção | Uso |
|---|---|---|---|
| REFAT financeiro | `.xlsx` com tabelas `tbl_*` | Entrada | Resumos, projetos, KPIs e despesas |
| Financeiro consolidado | `.csv` com cabeçalho fixo | Entrada | Visão financeira mensal legada |
| Templates EMBRAPII v3.1 | `.xlsx` protegidos | Entrada/saída | Prestação semestral |
| SGC Plus | API REST JSON | Entrada | Snapshot de chamados |
| Cloudflare R2 | S3 API | Entrada/saída | Fotos e mídia |
| E-mail | SMTP/console | Saída | Alertas de SLA e recuperação de senha |
| CSV/HTML | Arquivos | Saída | Exportações e evidências |

---

## 10. Critérios de release e QA

### 10.1 Gate técnico

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py collectstatic --no-input --clear
python manage.py test
python manage.py auditar_dashboards
python manage.py auditar_bi_sgc
```

> **Falhas legadas conhecidas:** alguns testes de telas desativadas ainda podem falhar por fixtures duplicadas. Registre o resultado no deploy e use os testes por app + `auditar_dashboards`/`auditar_bi_sgc` como verificação complementar. Não trate uma falha legada como regressão nova sem comparar com o baseline.

### 10.2 Gate de front-end

- `python manage.py tailwind build --force`.
- Playwright nos fluxos críticos.
- `axe-core` sem critical/serious.
- Verificação de responsividade em 320, 390 e 1280px.
- Impressão A4 sem corte.

### 10.3 Gate funcional

- Seed de demonstração reproduz o Anexo A.
- Login e permissões por papel/pilar.
- Fluxo proposta → aprovação → dashboard.
- Fechamento e reabertura.
- Importação REFAT com sucesso e com erro.
- Exportação semestral com round-trip íntegro.
- BI SGC com snapshot, stale e CSV.
- Auditoria das ações críticas.

### 10.4 Definição de pronto

Uma entrega só é considerada pronta quando:

1. O requisito tem critério de aceite verificável.
2. O backend valida permissões e regras.
3. Há teste automatizado ou evidência manual registrada.
4. A documentação aplicável foi atualizada.
5. Não há regressão conhecida nos fluxos críticos.
6. A ação relevante gera auditoria.
7. A interface mantém acessibilidade e responsividade.

---

## 11. Fora de escopo e roadmap

### 11.1 Fora de escopo desta versão

- Edição de chamados no SGC.
- ERP financeiro e contas a pagar.
- Assinatura eletrônica.
- Aplicativo móvel nativo.
- Multitenancy.
- Integrações com sistemas de RH.
- Geração de PDF por biblioteca.
- Envio de e-mail em massa.

### 11.2 Próximas evoluções candidatas

1. Concluir o S0 da API SGC com a GTI e ajustar o contrato se necessário.
2. Plano de backup e recuperação de desastre documentado e testado.
3. Revisão de retenção e anonimização de PII.
4. Treinamento guiado no produto e trilhas por persona.
5. Métricas de adoção e de tempo de ciclo.
6. Automação de testes de integridade do template semestral em CI.
7. Eventual API pública interna para consulta de indicadores.

---

## 12. Riscos e dependências

| Risco/dependência | Impacto no produto | Ação |
|---|---|---|
| Contrato SGC não validado | KPIs podem exigir ajuste | S0 e parser tolerante |
| Templates EMBRAPII mudarem | Exportação pode falhar | Versionamento de template e testes de round-trip |
| Dados de origem inconsistentes | Números errados | Validação, conciliação e auditoria |
| Dupla fonte (plano × importado) | Confusão de leitura | Rótulos, metodologia e documentação |
| Plano free do Render | Hibernação e SMTP bloqueado | Plano pago ou alternativa |
| Dependência de poucas pessoas | Risco operacional | Documentação e revisão |
| Volume de materiais crescer | Lentidão | Paginação e consultas agregadas |
| PII em exportações | Risco LGPD | RBAC e CSV sanitizado |

---

## 13. Questões abertas

| # | Questão | Responsável | Status |
|---|---|---|---|
| Q1 | Schema real da resposta de autenticação da API SGC | GTI | Aberta |
| Q2 | Unidade de `TempoAberto` | GTI | Aberta; não usada em KPI |
| Q3 | Semântica de HTTP 400 na primeira página | GTI | Tratada como base vazia |
| Q4 | Domínio oficial de `Andamento`/`Classificacao`/`Area` | GTI | Parcialmente respondida |
| Q5 | Validade do token, rate limit e timezone | GTI | Aberta |
| Q6 | Acesso da credencial BI a endpoints auxiliares | GTI | Aberta |
| Q7 | Metas numéricas de adoção e tempo de ciclo | Coordenação | A definir |
| Q8 | Política de retenção de PII e mídia | Jurídico/LGPD | A definir |

---

## 14. Anexos

### 14.1 Enums principais

| Domínio | Valores |
|---|---|
| Papel | Master, Admin, PontoFocal, Lideranca, Auditor |
| Tipo de indicador | QTD, MON, PER, TXT |
| Periodicidade de meta | MENSAL, ANUAL, ACUMULADA |
| Status de período | PLANEJADO, ABERTO, FECHADO, REABERTO |
| Status de lançamento | RASCUNHO, ENVIADO, APROVADO, DEVOLVIDO |
| Base de análise | financeiro, fisico |
| Tipo de recurso financeiro | EMBRAPII, AT, AT_LEI_TICS, OUTRAS_FONTES |
| Status de importação | SUCESSO, ERRO |
| Status de ciclo semestral | ABERTO, CONSOLIDADO, ENVIADO |
| Status de competência semestral | PENDENTE, ALERTA_ENVIADO, SUBMETIDO_NO_PRAZO, ATRASADO_ITS1_EMITIDA, REGULARIZADO |
| Status de aprovação semestral | NAO_ENVIADO, EM_ANALISE, APROVADO, DEVOLVIDO |
| Status de chamado SGC | ABERTO, ENCERRADO, CANCELADO |
| Status de sincronização SGC | EXECUTANDO, OK, PARCIAL, ERRO |

### 14.2 Glossário resumido

Consulte o glossário completo no `docs/BRD.md`. Termos específicos de produto: “acompanhamento”, “base operacional”, “competência”, “farol”, “ITS1”, “REFAT”, “snapshot” e “YTD”.
