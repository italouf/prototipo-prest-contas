# BRD — SIG QuIIN

**Documento de Requisitos de Negócio (Business Requirements Document)**

| Item | Valor |
|---|---|
| Produto | SIG QuIIN — Sistema de Gestão e Prestação de Contas do Programa QuIIN |
| Versão | 1.0 |
| Data | 03/12/2026 |
| Status | Baseline do estado atual; documento vivo |
| Patrocinador | Coordenação do Programa QuIIN |
| Público-alvo | Patrocinadores, coordenação, gestores de pilar, TI, auditoria e parceiros EMBRAPII |
| Fontes de verdade | Código-fonte, `README.md`, `docs/sdd.md`, `docs/requisitos.md`, `docs/decisoes.md`, `docs/SPEC_PREST_SEMESTRAL.md`, `docs/SPEC_BI_SGC.md` e demais documentos de `docs/` |

---

## 1. Sumário executivo

O Programa QuIIN, executado pelo SENAI CIMATEC em cooperação com a EMBRAPII, opera com múltiplos pilares, fontes de recurso, projetos, associados da Associação Tecnológica (AT), indicadores físicos e metas plurianuais. O ciclo de prestação de contas exige consolidar resultados mensais, demonstrar a execução financeira, produzir relatórios para reuniões de acompanhamento e responder aos formatos oficiais da EMBRAPII, inclusive no ciclo semestral.

Antes do SIG QuIIN, essa consolidação dependia de planilhas dispersas, conferências manuais e versões concorrentes. O sistema foi construído para ser a fonte única de verdade do ciclo: coleta estruturada por pilar, fluxo de aprovação, cálculo de meta × realizado, snapshots financeiros importados, trilha de auditoria, gestão da AT, portfólio de projetos e entregáveis, banco de talentos e um painel de BI dos chamados do SGC.

O produto está implementado como aplicação web Django, com PostgreSQL e armazenamento de mídia em Cloudflare R2 no ambiente de produção, e SQLite no desenvolvimento local. Os módulos de prestação mensal, operação de resultados, painel anual, prestação semestral v3.1, financeiro REFAT, gestão da AT, entregáveis, materiais, talentos e auditoria estão disponíveis. O BI de chamados SGC está implementado, com a validação do contrato ao vivo da API ainda pendente junto à GTI (S0).

Este BRD descreve o problema de negócio, os objetivos, o escopo, os requisitos de negócio, as regras críticas, os riscos e os critérios de sucesso. O detalhamento funcional está no `docs/PRD.md`; os fluxos operacionais, no `docs/fluxo-usuario.md`; o modelo de dados, no `docs/esquema-banco-dados.md`.

---

## 2. Contexto de negócio

### 2.1 O programa e o ciclo de prestação

O QuIIN é um centro de competência EMBRAPII com atuação em PD&I, formação de recursos humanos, atração e criação de startups, associação tecnológica, infraestrutura e captação de outras fontes. A prestação de contas é mensal e semestral:

- A reunião mensal com a EMBRAPII ocorre, em regra, após o dia 15 e apresenta a competência do mês anterior (RN-001).
- O ciclo semestral segue os templates oficiais EMBRAPII v3.1, com abas e regras de preenchimento próprias para FIN, FCRH, ACS, AFCCT e AT.
- O plano plurianual 2024–2027 é acompanhado em bases financeira e física, com metas, projetado, captado, executado e farol de execução.

### 2.2 Problema de negócio

| Problema | Efeito |
|---|---|
| Resultados distribuídos em planilhas e arquivos locais | Retrabalho, versões divergentes e dificuldade de conferência |
| Consolidação manual por pilar e por fonte | Erros de soma, dupla contagem e atraso no fechamento |
| Falta de rastreabilidade de quem lançou, revisou e aprovou | Fragilidade em auditoria e em questionamentos da EMBRAPII |
| Formatos oficiais complexos e protegidos | Risco de corromper fórmulas, validações e proteções no envio semestral |
| Visão fragmentada de AT, projetos, materiais e talentos | Decisões sem contexto e retrabalho na busca de evidências |
| Dados de chamados SGC em sistema externo | Dificuldade de acompanhar backlog, gargalos e produtividade |
| Grande volume de indicadores e metas | Dificuldade de comparar meta, realizado e percentual com critério único |

### 2.3 Oportunidade

Centralizar o ciclo em um único sistema, com:

- linguagem e regras de negócio explícitas;
- separação de papéis e de escopo por pilar;
- estados de aprovação e snapshots;
- importação controlada de dados oficiais;
- exportações que refletem exatamente os filtros e a fonte vigente;
- auditoria de ações relevantes;
- indicadores gerenciais para a coordenação e para a auditoria.

---

## 3. Objetivos de negócio

| ID | Objetivo | Resultado esperado |
|---|---|---|
| BO-01 | Ser a fonte única de verdade do ciclo QuIIN | Eliminar planilhas paralelas como referência oficial |
| BO-02 | Reduzir o tempo e o retrabalho do fechamento mensal | Fluxo guiado de coleta, revisão e aprovação |
| BO-03 | Garantir rastreabilidade e prontidão para auditoria | Registro de usuário, data, valor anterior, valor novo e justificativa |
| BO-04 | Padronizar a prestação semestral EMBRAPII | Coleta mensal por aba, consolidação e exportação fiel ao template v3.1 |
| BO-05 | Dar visibilidade gerencial à liderança | Dashboards por ano, base, pilar e fonte, com farol e metodologia |
| BO-06 | Integrar a gestão da AT, do portfólio e dos talentos | Visão única de associados, solicitações, produtos, projetos, materiais e pessoas |
| BO-07 | Acompanhar a operação dos chamados SGC | BI com backlog, envelhecimento, áreas, técnicos e tendência mensal |
| BO-08 | Proteger dados pessoais e informações sensíveis | RBAC, minimização de PII e exportações auditadas |

---

## 4. Indicadores de sucesso

As metas abaixo devem ser calibradas após uma linha de base de pelo menos três ciclos. O BRD registra a definição; o PRD registra como o produto apoia a medição.

| Indicador | Definição | Situação atual | Meta inicial sugerida |
|---|---|---|---|
| Fechamento no prazo | % de competências mensais fechadas até o prazo acordado | A medir | ≥ 95% |
| Tempo de ciclo | Dias entre a competência de corte e a aprovação final do mês | A medir | Redução ano a ano |
| Cobertura de aprovação | % de indicadores com valor aprovado até o fechamento | A medir | ≥ 95% |
| Retrabalho | % de propostas devolvidas sobre o total enviado | A medir | Redução contínua |
| Qualidade de importação | % de arquivos REFAT aceitos sem erro bloqueante | A medir | ≥ 95% |
| Divergência de dashboards | Falhas nas invariantes de `auditar_dashboards` | 0 no baseline de teste | 0 |
| Semestral no prazo | % de competências mensais semestrais submetidas até o prazo | A medir | ≥ 95% |
| Adoção | % de pontos focais ativos por ciclo | A medir | ≥ 90% |
| Auditoria | % de ações críticas com registro completo | 100% por desenho | 100% |
| BI SGC | % de sincronizações concluídas com status OK | A medir após S0 | ≥ 95% |

---

## 5. Escopo

### 5.1 Em escopo

1. **Acesso e organização**
   - Login local, cadastro, recuperação de senha.
   - Grupos Master, Admin, PontoFocal, Liderança e Auditor.
   - Vínculo usuário–pilar e escopo de dados por pilar.

2. **Ciclo mensal e operação de resultados**
   - Competências mensais, base operacional e conciliação.
   - Propostas de atualização de indicadores e projetos financeiros.
   - Fluxo rascunho → enviado → aprovado/devolvido, com revisões.
   - Fechamento, reabertura justificada e snapshot do período.

3. **Dashboards e painel anual**
   - Visão geral anual com filtros de ano e base (financeiro/físico).
   - Cards, gráficos, tabela gerencial, farol 90/50 e modal de metodologia.
   - Painéis por pilar, incluindo visões financeiras de PDI, FCRH, ACS, INFRA e AT/Outras Fontes.
   - Edição auditada, CSV, HTML standalone e impressão A4.

4. **Prestação mensal EMBRAPII**
   - Prévia mensal com indicadores calculados e overrides justificados.
   - Kanban estratégico por eixo, status, prioridade e origem.
   - Apresentação mensal editável (slides) e exportação `.xlsx`.

5. **Prestação semestral EMBRAPII v3.1**
   - Ciclos semestrais, 5 frentes (FIN, FCRH, ACS, AFCCT, AT) e 24 abas no escopo QuIIN.
   - Coleta mensal por competência e pilar, com formulários tipados.
   - SLA, alertas, advertência ITS1 e regularização.
   - Submissão, aprovação, devolução, arquivamento e integração automática com a operação.
   - Exportação dos 5 arquivos oficiais em `.zip`, preservando fórmulas, proteções e validações do template.

6. **Financeiro**
   - Importação CSV do financeiro consolidado.
   - Importação do REFAT v2/v3 em Excel, com tabelas `tbl_*`, reconciliação, avisos e rollback transacional.
   - Dashboards financeiros por pilar e por fonte, incluindo Infraestrutura.
   - Histórico de importações e overrides auditados.

7. **Associação Tecnológica e CRM**
   - Planos, benefícios, cotas, associados, contatos e vigência.
   - Solicitações com atendimento, responsável técnico, prazo e histórico.
   - Funil de oportunidades, renovações e novos CNPJs.

8. **Projetos, entregáveis e materiais**
   - Catálogo de projetos por centro e pilar.
   - Materiais por projeto, Book do programa e biblioteca unificada.
   - Produtos e materiais da AT.
   - Filtros, relatórios, CSV e impressão.

9. **Banco de Talentos**
   - Colaboradores, competências, formação, foto, carga horária e alocações.
   - Validação de sobreposição e de horas disponíveis.

10. **BI de chamados SGC**
    - Snapshot local dos chamados do site QUIIN.
    - KPIs, gráficos, filtros, tabela, quadro somente leitura, modal e CSV.
    - Sincronização manual e por comando, com `SyncRun` e auditoria.

11. **Auditoria e administração**
    - Trilha de auditoria com filtros e exportação CSV.
    - Administração Django para usuários, grupos, vínculos e cadastros.

### 5.2 Fora de escopo

- Abertura, edição ou movimentação de chamados no SGC.
- ERP financeiro, contas a pagar, conciliação bancária e emissão de notas fiscais.
- Folha de pagamento e gestão de contratos de trabalho.
- Portal público ou aplicativo móvel nativo.
- Assinatura eletrônica e workflow jurídico.
- Envio automático de e-mails além dos alertas de SLA já previstos.
- Geração de PDF por biblioteca; a impressão usa o navegador.
- Integrações externas além da API SGC e dos arquivos oficiais EMBRAPII/REFAT.
- Multitenancy e operação por múltiplas organizações.

---

## 6. Partes interessadas

| Parte | Papel no negócio | Responsabilidade sobre o sistema |
|---|---|---|
| Coordenação QuIIN | Patrocinadora e autoridade de aprovação | Prioriza escopo, valida números e aprova entregas |
| Master | Gestor máximo do ciclo | Configura períodos/base, aprova, publica, importa e audita |
| Admin | Apoio operacional | Aprova, devolve, importa, cadastra e configura |
| PontoFocal | Dono do conteúdo do pilar | Preenche indicadores, propostas e abas semestrais do seu escopo |
| Liderança | Consumidora de informação | Consulta dashboards, relatórios e apresentações |
| Auditor | Controle independente | Consulta trilha, histórico, importações e exportações |
| Equipe da AT | Operação da associação | Mantém associados, benefícios, solicitações e produtos |
| Equipe de projetos | Operação do portfólio | Mantém projetos, materiais e Book |
| Gestão de pessoas | Operação de talentos | Mantém colaboradores, competências e alocações |
| GTI | Provedora da credencial e do contrato SGC | Valida S0, credencial, domínios e disponibilidade da API |
| EMBRAPII | Destinatária externa | Recebe relatórios e arquivos oficiais no formato pactuado |

---

## 7. Requisitos de negócio

| ID | Requisito | Justificativa | Critério de aceite de negócio |
|---|---|---|---|
| BR-01 | Registrar resultados por competência mensal, usando o mês anterior ao da reunião | Alinhamento com RN-001 | Toda competência tem mês de referência único |
| BR-02 | Restringir lançamento e leitura por papel e por pilar | Segregação de responsabilidades | Usuário só vê e edita o escopo autorizado |
| BR-03 | Exigir aprovação antes de publicar resultados oficiais | Controle de qualidade | Dashboards só mudam após aprovação ou ajuste direto justificado |
| BR-04 | Preservar o histórico de revisões e o snapshot do período fechado | Auditabilidade | Revisões anteriores permanecem consultáveis |
| BR-05 | Registrar toda ação relevante com usuário, data e valores | Rastreabilidade | Ação crítica gera `AuditLog` |
| BR-06 | Separar captação de execução financeira | Evitar leitura incorreta do resultado | Captado e executado são campos e indicadores distintos |
| BR-07 | Importar o REFAT oficial de forma atômica e reconciliada | Reduzir erro manual | Arquivo inválido não deixa dados parciais |
| BR-08 | Comparar meta, realizado e percentual com farol único | Padronizar leitura gerencial | Faixas 90/50 e “—” para denominador zero |
| BR-09 | Produzir os arquivos semestrais sem corromper o template EMBRAPII | Requisito formal da EMBRAPII | Fórmulas, proteções e validações preservadas |
| BR-10 | Controlar prazos do semestral com alerta e ITS1 | Governança e pontualidade | Atraso gera advertência e regularização rastreável |
| BR-11 | Manter a gestão da AT em base única | Eficiência operacional | Associado, plano, benefício, solicitação e histórico consistentes |
| BR-12 | Manter portfólio de projetos, entregáveis e materiais | Evidência de execução | Projetos e materiais consultáveis por pilar e centro |
| BR-13 | Manter banco de talentos e alocações sem sobrecarga | Gestão de capacidade | Sistema bloqueia alocação acima das horas disponíveis |
| BR-14 | Oferecer BI operacional dos chamados SGC | Gestão de demanda e gargalos | Painel com KPIs, filtros e exportação |
| BR-15 | Proteger PII e dados sensíveis | LGPD e política interna | E-mails e dados pessoais restritos a perfis autorizados |

---

## 8. Regras de negócio críticas

1. **Competência**: armazenada como o primeiro dia do mês (`AAAA-MM-01`). A prestação mensal apresenta a competência anterior ao mês da reunião (RN-001).
2. **Publicação**: apenas resultados aprovados alimentam os dashboards oficiais. Rascunho e proposta enviada não alteram a posição oficial.
3. **Acumulado**: os lançamentos operacionais informam o total acumulado desde o início do ciclo 2024–2027 até a competência. O sistema não soma acumulados mês a mês.
4. **Revisões**: cada correção de um resultado já aprovado cria uma nova revisão; a anterior é preservada.
5. **Fechamento**: período fechado bloqueia escrita e aprovação. Reabertura exige justificativa e gera auditoria.
6. **Captação × execução**: captação é a entrada de recursos; execução é o gasto efetivamente comprovado. Os dois nunca são somados como se fossem a mesma grandeza.
7. **Renovações**: renovações de associadas não contam para a meta de CNPJs novos (RN-007).
8. **Dado ausente ≠ zero**: ausência de lançamento, meta ou denominador resulta em “—”, nunca em zero implícito.
9. **Farol**: ≥ 90% “Meta atingida”; ≥ 50% e < 90% “Execução parcial”; < 50% “Execução crítica”. Sem denominador: “—”.
10. **Importação atômica**: qualquer linha inválida rejeita o arquivo inteiro; o histórico registra o erro.
11. **Semestral**: o arquivo oficial é imutável como referência. A exportação preserva o pacote OOXML, inclusive fórmulas, proteções SHA-512, validações e comentários.
12. **Integração semestral**: a aprovação de uma competência pode publicar indicadores e cadastrar projetos no portfólio, com registro em `IntegracaoSemestralOperacional`.
13. **AT**: a primeira resposta de uma solicitação fixa a data de resposta; o prazo de atenção é de 10 dias corridos; não há regressão de status.
14. **Talentos**: a soma das alocações não pode exceder as horas semanais disponíveis; remover colaborador arquiva o cadastro.
15. **BI SGC**: o status deriva das datas (cancelamento > fim > aberto), não do texto “Andamento”; `TempoAberto` não é KPI até validação da GTI.
16. **PII**: e-mails de solicitante, PO e técnico do SGC são visíveis apenas para Master/Admin; CSV e telas respeitam o mesmo escopo.

---

## 9. Processos de negócio

### 9.1 Ciclo mensal operacional

**Entradas**: acompanhamento importado, competência de corte, propostas dos pontos focais, aprovação da gestão.  
**Saídas**: resultados aprovados, dashboards atualizados, período fechado com snapshot, trilha de auditoria.  
**Donos**: Master/Admin (configuração e aprovação), PontoFocal (proposta).

### 9.2 Reunião mensal EMBRAPII

**Entradas**: base operacional e financeira, registros aprovados do semestral, dados da AT e CRM.  
**Saídas**: prévia mensal, kanban estratégico, apresentação e planilha `.xlsx`.  
**Donos**: Master/Admin (edição), Liderança (leitura), Auditor (leitura e exportação).

### 9.3 Prestação semestral v3.1

**Entradas**: configuração do ciclo, prazos, formulários mensais das 5 frentes, evidências e aprovações.  
**Saídas**: pacote com os 5 arquivos oficiais, CSV de governança, integração com a base operacional.  
**Donos**: Master/Admin (configuração, aprovação e exportação), PontoFocal (preenchimento), Coordenação (aprovação).

### 9.4 Plano anual e painel plurianual

**Entradas**: snapshots financeiros, KPIs físicos, plano 2024–2027, overrides.  
**Saídas**: cards, gráficos, tabela por pilar, farol, CSV, HTML e impressão.  
**Donos**: Master/Admin (edição); PontoFocal conforme escopo autorizado e gate vigente; Liderança/Auditor (leitura).

### 9.5 Importação financeira REFAT

**Entradas**: arquivo Excel oficial com tabelas `tbl_*`.  
**Saídas**: snapshot financeiro por centro e período, resumos, projetos, KPIs financeiros, overrides e histórico.  
**Donos**: Master/Admin.

### 9.6 Gestão da AT, portfólio, materiais, talentos e SGC

Processos de apoio que fornecem contexto e evidências para a prestação de contas. Cada um tem dono operacional próprio e permissões específicas, descritas no PRD.

---

## 10. Premissas

1. O ambiente de produção usa PostgreSQL, Render e Cloudflare R2; o desenvolvimento local usa SQLite e disco local.
2. A aplicação é web, responsiva e em português do Brasil.
3. Os arquivos oficiais da EMBRAPII e do REFAT são externos e seguem os layouts publicados; o sistema não os altera na origem.
4. A API SGC Plus é externa e depende de credencial da GTI; o painel funciona com o último snapshot quando ela está indisponível.
5. O envio de e-mail usa SMTP ou backend de console; o plano gratuito do Render pode bloquear SMTP.
6. Não há Celery, Redis, filas ou processamento assíncrono; a sincronização SGC é síncrona e orçada.
7. Os dados de demonstração são fictícios; dados reais exigem tratamento conforme a política de privacidade da organização.
8. A responsabilidade final sobre números, aprovações e envios é humana; o sistema apoia e registra, não substitui a decisão.

---

## 11. Restrições

- Equipe e infraestrutura enxutas; preferência por simplicidade operacional.
- Dependência de templates Excel oficiais e de suas proteções.
- Dependência de credenciais e contrato da API SGC.
- Limitações do plano gratuito do Render (hibernação, ausência de shell, SMTP bloqueado).
- Necessidade de preservar compatibilidade com dados e fluxos legados durante a evolução.
- Requisitos de LGPD e de segregação de acesso por pilar.
- Necessidade de manter o sistema utilizável em desktop e em viewport móvel.

---

## 12. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| Divergência entre planilha de origem e sistema | Média | Alto | Importação validada, conciliação explícita, `auditar_dashboards` |
| Corrupção do template semestral na exportação | Média | Alto | Exportador OOXML lossless, teste de round-trip, template imutável |
| Contrato da API SGC divergir do documentado | Alta | Médio | S0 com a GTI, parser tolerante, snapshot local e `SyncRun` |
| Vazamento de PII do SGC | Baixa | Alto | RBAC, PII só em modal/CSV autorizado, CSV sanitizado |
| Erro humano em lançamento acumulado | Média | Médio | Validação de redução com justificativa, revisão e auditoria |
| Dupla contagem de valores anuais | Média | Alto | Fonte única `effective`, abertura de projetos, conciliação |
| Baixa adoção pelos pontos focais | Média | Alto | Manual, treinamento, fluxo guiado e prazos claros |
| Dependência de uma única pessoa | Média | Alto | Documentação, testes e revisão de código |
| Hibernação do Render free | Alta | Baixo | Plano pago ou comunicação de SLA |
| Perda de mídia em disco efêmero | Média | Médio | R2 em produção e backup do bucket |

---

## 13. Benefícios esperados

- **Eficiência**: menos consolidação manual e menos retrabalho de conferência.
- **Qualidade**: regras únicas de cálculo e validação, com menos erro de soma e de versão.
- **Governança**: histórico de quem lançou, revisou, aprovou e exportou.
- **Transparência**: dashboards e relatórios com filtros reproduzíveis e metodologia explícita.
- **Conformidade**: arquivos semestrais fiéis ao template e trilha de auditoria.
- **Gestão**: visão integrada de AT, portfólio, talentos e chamados SGC.
- **Escalabilidade organizacional**: base para novos ciclos, pilares e fontes sem refazer o processo.

---

## 14. Roadmap de evolução

| Fase | Escopo | Situação |
|---|---|---|
| Fase 1 — Núcleo mensal | Login, pilares, indicadores, metas, períodos, lançamentos, dashboards, financeiro, relatório mensal legado, auditoria | Implementado; relatório legado preservado no código, rota atual exibe aviso de construção |
| Fase 2 — Painel anual e operação | Plano 2024–2027, filtros ano/base, edição auditada, importação REFAT, operação de resultados | Implementado |
| Fase 3 — Prestação semestral | Ciclos, 24 abas, SLA/ITS1, aprovação, integração e exportação v3.1 | Implementado |
| Fase 4 — Gestão e evidências | AT, CRM, projetos, entregáveis, materiais, talentos | Implementado |
| Fase 5 — BI SGC | Snapshot, KPIs, filtros, tabela, quadro e CSV | Implementado; S0 pendente |
| Fase 6 — Endurecimento | S0 da API, backup/DR, LGPD, treinamento, metas de adoção | Em andamento |

---

## 15. Aprovação e histórico

| Versão | Data | Autor | Alteração |
|---|---|---|---|
| 1.0 | 03/12/2026 | Equipe do projeto | Baseline inicial do BRD a partir do código e da documentação vigente |

**Aprovações pendentes**: Coordenação QuIIN, responsável de TI e Auditoria.

---

## 16. Glossário

| Termo | Definição |
|---|---|
| Acompanhamento | Par centro de competência + período de referência que agrupa uma prestação importada |
| AFCCT | Frente de ampliação e fortalecimento de competências, associada ao eixo PDI/FCCT |
| AT | Associação Tecnológica do programa |
| Base operacional | Snapshot de abertura confirmado para iniciar a operação de resultados |
| Competência | Mês de referência, representado pelo primeiro dia do mês |
| Farol | Indicador visual de execução nas faixas 90/50 |
| ITS1 | Advertência formal por atraso na submissão semestral |
| KPIs | Indicadores físicos do Termo de Retificação do PE (PE-01 a PE-10) |
| PontoFocal | Usuário responsável pelo conteúdo de um ou mais pilares |
| REFAT | Relatório financeiro oficial em Excel com tabelas `tbl_*` |
| Snapshot | Retrato lógico de um período ou de uma importação |
| SGC | Sistema de Gestão de Chamados usado pelo site QUIIN |
| YTD | Acumulado do início do ano até a competência |
