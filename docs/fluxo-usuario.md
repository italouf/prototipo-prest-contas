# Fluxo de Usuário — SIG QuIIN

**Mapa operacional das jornadas, decisões e exceções do sistema**

| Item | Valor |
|---|---|
| Produto | SIG QuIIN |
| Versão | 1.0 |
| Data | 03/12/2026 |
| Público-alvo | Pontos focais, Master/Admin, liderança, auditoria, AT, projetos, talentos, QA e suporte |
| Documentos relacionados | `docs/BRD.md`, `docs/PRD.md`, `docs/esquema-banco-dados.md`, `docs/manual-lancamentos.md`, `docs/operacao-resultados.md` |

---

## 1. Convenções

- **Ator**: papel que executa a ação.
- **Pré-condição**: o que precisa existir antes do fluxo.
- **Resultado**: o que muda no sistema ao final.
- **Fluxo principal**: caminho feliz.
- **Fluxos alternativos**: devolução, reabertura, erro de importação, ausência de dado, API fora do ar.
- **Rotas**: caminhos reais da aplicação.
- **Status**: valores persistidos, não rótulos visuais.

> O sistema tem duas trilhas mensais complementares:
>
> 1. **Operação de resultados** — propostas de atualização do acompanhamento importado; alimenta a Visão Geral, os painéis por pilar e o painel anual.
> 2. **Prestação mensal EMBRAPII** — Prévia, Kanban e Slides da reunião mensal; consome a operação, o semestral, o CRM e a AT.
>
> Os fluxos abaixo identificam explicitamente qual trilha está em uso.

---

## 2. Atores e pré-condições

| Ator | Precisa de | Pode iniciar |
|---|---|---|
| Master | Grupo Master; acompanhamento importado; período | Configuração, aprovação, importação, edição, exportação |
| Admin | Grupo Admin | As mesmas operações de gestão |
| PontoFocal | Grupo PontoFocal; vínculo com pilar(es) | Propostas, preenchimento semestral, cadastros do pilar |
| Liderança | Grupo Lideranca | Consulta e exportação de leitura |
| Auditor | Grupo Auditor | Consulta, auditoria e exportação |
| Equipe da AT | Vínculo com o pilar AT | Associados, solicitações, produtos |
| Equipe de projetos | Vínculo com PDI/FCRH/ACS | Projetos, materiais, Book |
| Gestão de pessoas | Vínculo com o pilar do colaborador | Talentos e alocações |

---

## 3. Mapa geral de navegação

```mermaid
flowchart TD
    A[Login] --> B{Perfil e vínculos}
    B -->|Master/Admin| C[Visão Geral / Painel Anual]
    B -->|Master/Admin| D[Operação de Resultados]
    B -->|Master/Admin| E[Prestação Mensal EMBRAPII]
    B -->|Master/Admin| F[Prestação Semestral v3.1]
    B -->|Master/Admin| G[Financeiro / REFAT]
    B -->|Master/Admin| H[Gestão: AT, Projetos, Talentos, SGC]
    B -->|PontoFocal| I[Meus Pilares]
    B -->|PontoFocal| J[Lançamentos / Semestral]
    B -->|PontoFocal| K[AT / Projetos do pilar]
    B -->|Liderança| L[Dashboards, Mensal, Semestral, SGC]
    B -->|Auditor| M[Auditoria, Dashboards, Semestral, SGC]
    C --> N[Filtros Ano + Base]
    D --> O[Proposta → Aprovação → Publicação]
    E --> P[Prévia + Kanban + Slides]
    F --> Q[Competências → SLA → Aprovação → Exportação]
    G --> R[Importação → Conciliação → Dashboards]
```

---

## 4. Fluxo 0 — Acesso e primeiro uso

### 4.1 Login

1. Usuário acessa `/accounts/login/`.
2. Informa usuário e senha.
3. Sistema valida credenciais, cria sessão e registra auditoria.
4. Redireciona para `/` (Visão Geral).
5. Usuário sem vínculo com pilar vê apenas o que seu papel permite; PontoFocal sem vínculo não lança.

**Alternativas:**

- Credenciais inválidas: mensagem genérica, sem revelar qual campo está errado.
- Sessão expirada: redireciona ao login preservando o destino quando seguro.

### 4.2 Cadastro

1. Acessa `/accounts/cadastro/`.
2. Informa nome, usuário, e-mail, senha e confirmação.
3. Sistema valida duplicidade, formato de e-mail e política de senha.
4. Conta é criada **sem grupos e sem pilares**.
5. Administração define papel e vínculos.

### 4.3 Recuperação de senha

1. Acessa “Esqueci minha senha”.
2. Informa e-mail de conta ativa.
3. Sistema envia link/token (console em desenvolvimento, SMTP em produção).
4. Usuário define nova senha.
5. Token expirado, adulterado ou reutilizado não altera a senha.

---

## 5. Fluxo 1 — Operação de resultados (trilha anual)

**Objetivo:** atualizar os resultados oficiais dos dashboards anuais e por pilar com propostas revisadas e aprovadas.

**Pré-condições:**

- Acompanhamento importado existente.
- Período com status `ABERTO` ou `REABERTO`.
- Base operacional confirmada (primeira vez).

### 5.1 Preparação — Master/Admin

1. Acessa **Operação → Lançamentos** (`/operacao/`).
2. Seleciona o **acompanhamento** correto.
3. Confirma a **competência de corte** dos dados importados.
4. Informa a **competência inicial de lançamento** (igual ou posterior ao corte).
5. Registra justificativa quando pertinente.
6. Clica em **Confirmar base inicial**.
7. Sistema cria `BaseOperacional` versionada com snapshot de abertura, totais e referências anuais.
8. Ação é auditada.

> Sem essa confirmação, os dashboards continuam usando apenas os dados importados e os pontos focais não podem propor resultados.

### 5.2 Proposta — PontoFocal

1. Acessa **Operação → Lançamentos**.
2. Seleciona competência, base (Física/Financeira/Todas), pilar e busca.
3. Confere o **acumulado vigente** e a última proposta.
4. Clica em **Lançar / corrigir**.
5. Informa o **novo acumulado do ciclo** e o comentário/justificativa.
6. Escolhe:
   - **Salvar rascunho**: permanece editável;
   - **Enviar para análise**: bloqueia edição até devolução.

**Validações:**

- Quantidade: inteiro, sem fração.
- Monetário: até duas casas, sem negativo.
- Percentual: valor informado como aparece (ex.: `0,51` = 0,51%).
- Redução do acumulado exige justificativa.
- Item fora do pilar autorizado retorna 403.

### 5.3 Revisão — Master/Admin

1. Acessa **Operação → Aprovação** (`/aprovacao/<periodo_pk>/`).
2. Filtra por competência, pilar, base e busca.
3. Abre **Revisar proposta**.
4. Compara acumulado vigente, proposto, variação e histórico.
5. Decide:
   - **Aprovar e publicar**: publica a revisão e atualiza os dashboards;
   - **Devolver com justificativa**: retorna ao ponto focal sem alterar o resultado oficial.
6. Se o valor vigente ou a versão da base mudou desde o envio, a aprovação é bloqueada; o gestor devolve para revisão.

### 5.4 Publicação e fechamento

1. Aprovação grava a revisão `APROVADO` e invalida o cache de leitura.
2. Dashboards, tabelas de projetos, apresentação e exportações passam a usar a posição nova.
3. Master/Admin fecha a competência em **Gestão de Períodos**.
4. Fechamento grava snapshot lógico, bloqueia escrita e registra auditoria.
5. Reabertura exige justificativa e volta o período para `REABERTO`.

### 5.5 Diagrama de sequência

```mermaid
sequenceDiagram
    actor PF as PontoFocal
    actor G as Master/Admin
    participant S as SIG QuIIN
    G->>S: Confirma acompanhamento, corte e base
    S-->>S: BaseOperacional versionada + auditoria
    S-->>PF: Catálogo e competência liberados
    PF->>S: Preenche acumulado e envia proposta
    S-->>S: Status ENVIADO
    S-->>G: Proposta em análise
    alt Aprovar
        G->>S: Aprovar e publicar
        S-->>S: Revisão APROVADO + dashboards atualizados
    else Devolver
        G->>S: Devolver com justificativa
        S-->>PF: Status DEVOLVIDO
        PF->>S: Corrige e reenvia
    end
    G->>S: Fecha competência
    S-->>S: Snapshot + bloqueio + auditoria
```

### 5.6 Fluxos alternativos

| Situação | Comportamento |
|---|---|
| Período fechado | Bloqueia salvar, enviar e aprovar; orienta reabertura |
| Base não confirmada | Bloqueia proposta; solicita configuração ao gestor |
| Valor reduzido | Exige justificativa |
| Proposta desatualizada | Aprovação bloqueada; devolver e reenviar |
| Item já aprovado | Cria nova revisão; anterior preservada |
| Competência posterior aprovada | Correção de mês antigo não substitui a posição posterior |
| Projeto com execução histórica desconhecida | Exige confirmação de abertura/conciliação |
| Abertura acima do saldo da fonte | Rejeitada; revisar valores ou conciliar |

---

## 6. Fluxo 2 — Prestação mensal EMBRAPII

**Objetivo:** preparar a reunião mensal com Prévia de indicadores, Kanban estratégico e apresentação.

**Pré-condições:**

- Acesso a `/prestacao/mensal/`.
- Competência mensal configurada ou permissão para abri-la.
- Dados operacionais, semestrais, CRM e AT disponíveis, quando aplicável.

### 6.1 Abrir competência — Master/Admin

1. Acessa **Prestação de Contas → Mensal**.
2. Clica em **Abrir competência**.
3. Informa `AAAA-MM`.
4. Escolhe herdar itens do Kanban do mês anterior (padrão: sim).
5. Sistema cria `AcompanhamentoMensalEmbrapii` e registra auditoria.

### 6.2 Prévia

1. Sistema calcula indicadores a partir de:
   - base operacional aprovada;
   - registros aprovados da prestação semestral;
   - dados de AT, CRM e financeiro.
2. Exibe valor calculado, valor manual/override, observação e origem.
3. Master/Admin pode:
   - sobrescrever um valor com justificativa;
   - restaurar o valor automático;
   - editar a observação do indicador.
4. Salva a prévia; alterações são auditadas.

### 6.3 Kanban estratégico

1. Exibe colunas **Backlog**, **Em execução** e **Concluído**.
2. Itens podem ser:
   - manuais;
   - herdados do mês anterior;
   - importados da planilha base;
   - sugeridos pelo CRM AT;
   - sugeridos por associados da AT;
   - sugeridos pela prestação semestral.
3. Master/Admin cria, edita, move e exclui itens.
4. Cada item tem eixo, prioridade, descrição, observações e datas por status.
5. Sincronização de sugestões não duplica itens (chave de origem).

### 6.4 Slides

1. Aba **Slides** exibe a apresentação editorial do mês.
2. Master/Admin edita título, conteúdos, pilares, imagens e ordem.
3. Conteúdo é salvo no banco; imagens ficam no banco (binário) e são servidas com cache privado.
4. Liderança/Auditor visualizam; não editam.

### 6.5 Exportação

1. Master/Admin ou Auditor clica em **Exportar `.xlsx`**.
2. Sistema gera a planilha mensal com a competência vigente.
3. A exportação é registrada em auditoria.
4. Liderança não exporta `.xlsx` (leitura apenas).

### 6.6 Fluxos alternativos

| Situação | Comportamento |
|---|---|
| Competência inválida | Mensagem e retorno ao painel |
| Competência já configurada | Informa e abre a existente |
| Sem dados operacionais | Prévia usa fallback importado; ausência permanece “—” |
| Indicador sem fonte | Exibe ausência, não zero |
| Sem permissão de edição | Botões ocultos e POST retorna 403 |

---

## 7. Fluxo 3 — Prestação semestral EMBRAPII v3.1

**Objetivo:** coletar, aprovar e exportar os 5 arquivos oficiais do semestre.

**Pré-condições:**

- Ciclo semestral existente ou permissão para configurá-lo.
- Configurações de pilar/frente ativas.
- Prazos definidos.

### 7.1 Configuração — Master/Admin

1. Acessa `/prestacao/semestral/`.
2. Seleciona ano e semestre.
3. Configura:
   - centro de competência e abreviação;
   - termo de cooperação;
   - responsáveis e e-mails por frente;
   - dia limite mensal.
4. Sistema cria 6 competências × 5 frentes (30 registros) com `prazo_limite` e `token_acesso`.
5. Configuração é auditada.

### 7.2 Coleta mensal — PontoFocal

1. Recebe link direto `/prestacao/semestral/acesso/<uuid>/`.
2. Faz login, se necessário.
3. É levado à competência/frente correta.
4. Preenche as abas do escopo QuIIN:
   - FIN: abas 10 a 18;
   - FCRH: abas 2 a 4;
   - ACS: abas 2 a 6;
   - AFCCT: abas 2 a 5;
   - AT: abas 2 a 4.
5. Pode editar enquanto não aprovado/ciclo bloqueado.
6. Clica em **Concluir e submeter competência mensal**.
7. Sistema registra submissão e muda o status.

### 7.3 SLA e ITS1

```mermaid
stateDiagram-v2
    [*] --> PENDENTE
    PENDENTE --> ALERTA_ENVIADO: alerta mensal
    PENDENTE --> SUBMETIDO_NO_PRAZO: submissão antecipada
    ALERTA_ENVIADO --> SUBMETIDO_NO_PRAZO: submissão até o prazo
    PENDENTE --> ATRASADO_ITS1_EMITIDA: vencimento sem submissão
    ALERTA_ENVIADO --> ATRASADO_ITS1_EMITIDA: vencimento sem submissão
    ATRASADO_ITS1_EMITIDA --> REGULARIZADO: submissão após ITS1
    SUBMETIDO_NO_PRAZO --> [*]
    REGULARIZADO --> [*]
```

- **Alerta mensal**: e-mail + notificação in-app com link direto e prazo.
- **ITS1**: advertência formal, comunicado à coordenação e auditoria.
- **Regularização**: submissão após ITS1, com registro de data.

### 7.4 Aprovação e devolução — Master/Admin

1. Acessa o painel de aprovação do semestral.
2. Filtra por frente, competência e status.
3. Revisa registros e histórico.
4. Decide:
   - **Aprovar**: status `APROVADO`; integração automática com a base operacional;
   - **Devolver**: status `DEVOLVIDO`, justificativa obrigatória, ponto focal corrige e reenvia.
5. Entregas aprovadas podem ser arquivadas/desarquivadas.

### 7.5 Integração automática

Ao aprovar, o sistema pode:

- cadastrar/atualizar projetos no portfólio oficial;
- publicar indicadores operacionais nos dashboards;
- reabrir período necessário para a publicação;
- registrar `IntegracaoSemestralOperacional` com modo, valores e justificativa.

Falhas de integração não apagam a aprovação; geram aviso e registro para conferência.

### 7.6 Exportação

1. Master/Admin, Liderança ou Auditor solicita:
   - um arquivo específico (`FIN`, `FCRH`, `ACS`, `AFCCT`, `AT`); ou
   - o pacote `.zip` com os 5.
2. Sistema consolida as 6 competências em ordem cronológica.
3. Exportador preenche apenas células desbloqueadas e sem fórmula.
4. Validação de round-trip garante proteções, fórmulas, `<extLst>` e comentários.
5. Exportação é auditada.

### 7.7 Fluxos alternativos

| Situação | Comportamento |
|---|---|
| Submissão após o prazo | Status `ATRASADO_ITS1_EMITIDA`; exige regularização |
| Competência aprovada | Bloqueia edição do ponto focal |
| Ciclo `CONSOLIDADO`/`ENVIADO` | Bloqueia edição de todos os focais |
| Devolução | Exige justificativa; não apaga registros |
| Template inválido/ausente | Exportação falha com mensagem; não gera arquivo parcial |
| Integração falha | Aprovação permanece; aviso e log para tratamento |

---

## 8. Fluxo 4 — Painel anual e plano plurianual

**Objetivo:** consultar, editar e exportar a execução do plano 2024–2027.

### 8.1 Consulta

1. Usuário acessa `/`.
2. Seleciona **Ano** (Todos/2024–2027) e **Base** (Financeiro/Físico).
3. Sistema resolve:
   - acompanhamento importado mais recente; ou
   - plano legado `PlanoAnual`, se não houver importação.
4. Exibe:
   - 4 cards (PPI, AT, Outras Fontes, Consolidado);
   - gráficos por fonte e consolidado;
   - tabela gerencial por pilar com saldo e farol;
   - chips de contexto e metodologia.
5. URL é compartilhável (`?ano=2026&base=fin`).
6. Filtro inválido redireciona ao padrão sem erro.

### 8.2 Edição

1. Master/Admin (ou PontoFocal do pilar, quando a edição escopada estiver habilitada) clica em **Editar dados**.
2. Altera valores previsto/executado no grid.
3. Sistema valida:
   - ano, base, pilar e campo;
   - valores não negativos e abaixo do limite;
   - escopo do usuário.
4. Grava em transação e audita por linha.
5. Recálculo é imediato.

### 8.3 Exportação e impressão

1. **Baixar dados (CSV)**: visão corrente.
2. **Baixar dashboard (HTML)**: standalone, CSS/sprite inline, fontes degradam.
3. **Imprimir**: A4, com cabeçalho e filtros.
4. Todos refletem exatamente ano, base, pilar e acompanhamento.

### 8.4 Painel por pilar

1. Usuário clica no pilar.
2. Vê painel anual + seção mensal (quando aplicável).
3. PDI/FCRH/ACS/INFRA têm visão financeira própria.
4. AT + Outras Fontes têm visão combinada, com escopo por fonte.
5. Físico de PDI/FCRH/ACS exibe quadro de entregáveis.
6. Físico da AT exibe quadro de produtos.

---

## 9. Fluxo 5 — Importação financeira REFAT

**Objetivo:** substituir o snapshot financeiro de um centro/período por um arquivo oficial validado.

**Pré-condições:** Master/Admin; arquivo `.xlsx`; centro e período selecionados.

### 9.1 Upload

1. Acessa `/financeiro/prestacao/importar/`.
2. Seleciona centro, período de referência e arquivo.
3. Sistema salva o arquivo em temporário e pré-detecta o tipo.
4. Exibe mensagem amigável se o arquivo não for legível.

### 9.2 Validação e persistência

1. Parser identifica tabelas `tbl_*` obrigatórias:
   - `tbl_ConsolidadoPrograma`, `tbl_VisaoGeral`;
   - `tbl_ProjetosPDI`, `tbl_VisaoPDI`;
   - `tbl_ProjetosFCRH`, `tbl_VisaoFCRH`;
   - `tbl_ProjetosACS`, `tbl_VisaoACS`;
   - `tbl_CaptaoATeOutros`.
2. `tbl_ProjetosINFRA` e `tbl_VisaoINFRA` são opcionais e devem vir juntas.
3. Valida cabeçalhos, aliases, tipos, fórmulas e linhas de total.
4. Em transação:
   - grava `Acompanhamento`;
   - grava resumos, projetos, KPIs e despesas;
   - registra `ImportacaoAcompanhamento` com sucesso/erro e avisos.
5. Qualquer erro bloqueante rejeita o arquivo inteiro; snapshot anterior permanece.

### 9.3 Conciliação e leitura

1. Dashboards passam a ler o novo snapshot.
2. Se a base operacional existir, o gestor concilia a nova referência.
3. Overrides manuais vencem o importado no ano correspondente.
4. Reimportação substitui o snapshot sem duplicar fatos.
5. Histórico permite consultar as últimas importações.

### 9.4 Situações de erro

| Erro | Resultado |
|---|---|
| Tabela obrigatória ausente | Rejeição total |
| Cabeçalho ambíguo/duplicado | Rejeição total |
| Tipo incompatível | Rejeição total |
| Fórmula sem resultado salvo | Valor nulo + aviso |
| Nome de projeto duplicado na origem | Rejeição total |
| Pilar desconhecido | Rejeição total |
| Soma de projetos INFRA > total oficial | Aviso, não bloqueio |
| `TAB. 11` divergente de `TAB. 1`/`1.1` | Aviso, não bloqueio |

---

## 10. Fluxo 6 — Gestão da AT e CRM

### 10.1 Associados e benefícios

1. Usuário autorizado acessa `/gestao-at/associados/`.
2. Consulta carteira, planos, vigência e utilização.
3. Abre um associado para ver cotas, contatos e usos.
4. Master/Admin ou PontoFocal da AT pode:
   - cadastrar/editar associado;
   - enviar logo;
   - registrar uso de benefício dentro da cota;
   - atualizar contatos.
5. Sistema valida vigência, unicidade e limite de cota.

### 10.2 Solicitações

1. Acessa `/gestao-at/solicitacoes/`.
2. Filtra por status, prazo, responsável e pilar.
3. Cria solicitação com associado, categoria, benefício, assunto, responsável e pilar.
4. Status:
   `Recebida → Encaminhada → Em andamento → Respondida → Concluída`.
5. A primeira resposta:
   - exige texto;
   - fixa `respondida_em`;
   - não pode ser anterior à data do pedido.
6. Pedidos sem resposta há mais de 10 dias são destacados.
7. Histórico registra cada andamento.

### 10.3 Funil de oportunidades

1. Acessa `/crm-at/funil/`.
2. Vê fases, valores, renovações e perdidos.
3. Cria empresa e oportunidade.
4. Atualiza fase e valor.
5. Renovação fica separada de novo CNPJ e não entra na meta de CNPJs novos.

---

## 11. Fluxo 7 — Projetos, entregáveis e biblioteca

### 11.1 Cadastro de projeto

1. Acessa **Gestão → Projetos** do pilar.
2. Cria projeto com nome, centro, pilar e código EMBRAPII opcional.
3. Sistema normaliza o nome e impede duplicidade no centro/pilar.
4. Pode cadastrar materiais (título, tipo, URL, data).
5. Pode publicar o Book do centro (Master/Admin).

### 11.2 Biblioteca

1. Acessa `/materiais/`.
2. Filtra por:
   - busca;
   - pilar;
   - origem;
   - tipo;
   - ano ou “sem data”;
   - situação;
   - ordenação;
   - tamanho da página.
3. Sistema aplica escopo e filtros antes da união das fontes.
4. Paginação e contagem ficam no banco.
5. Abre detalhe com retorno contextual assinado (24h).
6. Exporta CSV ou relatório completo ignorando a paginação.

### 11.3 Arquivamento

1. Responsável arquiva projeto, material, produto ou Book.
2. Registro sai das listas ativas, mas permanece consultável por autorizados.
3. Reativação restaura a exibição.
4. Auditoria registra usuário, valores e vínculos.

---

## 12. Fluxo 8 — Banco de Talentos

1. Acessa `/talentos/organograma/`.
2. Consulta colaboradores por pilar e competência.
3. Master/Admin ou PontoFocal do pilar pode:
   - criar/editar colaborador;
   - enviar foto;
   - informar formação, Lattes e competências;
   - criar/editar alocação.
4. Sistema valida:
   - datas de início/fim;
   - soma de horas sobrepostas ≤ horas semanais;
   - formação em pares nível/área.
5. Arquivar colaborador preserva alocações e trilha.
6. Foto usa R2 em produção e URL assinada.

---

## 13. Fluxo 9 — BI de Chamados SGC

**Pré-condições:** perfil Master, Admin, Liderança ou Auditor.

### 13.1 Acesso e sincronização

1. Acessa `/bi/sgc/`.
2. Se a base estiver vazia:
   - Master/Admin vê CTA de sincronização;
   - demais veem estado vazio.
3. Master/Admin clica em **Atualizar dados**.
4. Sistema:
   - adquire lock;
   - autentica na API;
   - pagina 500 por vez;
   - faz upsert por `OcorId`;
   - registra `SyncRun`;
   - preserva a base anterior em falha.
5. Se a API estiver fora do ar ou o TTL expirar, exibe banner de dados desatualizados.

### 13.2 Análise

1. Filtra por período, área, classificação, produto, andamento, técnico, solicitante, status e busca.
2. KPIs e gráficos reagem aos filtros.
3. Clica em um gráfico para aplicar filtro cruzado.
4. Abre a tabela paginada/ordenável.
5. Abre o detalhe em modal:
   - foco preso;
   - Esc/backdrop;
   - retorno de foco;
   - PII apenas para Master/Admin.

### 13.3 Quadro somente leitura

1. Alterna `Tabela | Quadro`.
2. Quadro exibe colunas canônicas:
   `Fila`, `Em andamento`, `Aguardando`, `Concluído`, `Cancelado`, `Outros` (se houver).
3. Até 12 cards por coluna; “Ver todos” abre a tabela filtrada.
4. Não há drag-and-drop.
5. Em `visao=quadro`, o filtro `coluna` é ignorado/removido da URL.

### 13.4 Exportação

1. Clica em **Exportar CSV**.
2. CSV respeita filtros e coluna.
3. Master/Admin recebem PII; Auditor não.
4. Exportação é auditada.

---

## 14. Fluxo 10 — Auditoria

1. Master/Admin ou Auditor acessa `/auditoria/`.
2. Filtra por usuário, ação, entidade e período.
3. Consulta valores anterior/novo, justificativa, origem e data.
4. Exporta CSV com os filtros correntes.
5. Exportação é auditada.

**O que é auditado (exemplos):**

- login, cadastro e redefinição de senha;
- abertura/fechamento/reabertura de período;
- criação/edição de base operacional;
- propostas, aprovações, devoluções e ajustes diretos;
- importações financeiras;
- edição do painel anual;
- configuração e submissão semestral, ITS1, aprovação e exportação;
- cadastros e arquivamentos de AT, projetos, materiais e talentos;
- sincronização e exportação do SGC.

---

## 15. Fluxos de exceção transversais

| Situação | Comportamento esperado | Rota/tela |
|---|---|---|
| Sem autenticação | Redireciona ao login | `/accounts/login/` |
| Sem permissão | Renderiza 403, sem mutação | `403.html` |
| CSRF inválido | Rejeita POST e mantém estado | Formulários |
| Sessão expirada | Redireciona ao login | Global |
| URL inválida | Redireciona ao padrão ou 404 | Views |
| Registro inexistente | 404 | Detalhes |
| Período fechado | Bloqueia escrita | Lançamentos/aprovação |
| Base não confirmada | Bloqueia proposta | Operação |
| Denominador zero | Exibe “—” | Dashboards |
| Dado ausente | Exibe “—” | Dashboards/exportações |
| Importação inválida | Rejeita tudo e loga | Financeiro/REFAT |
| API SGC indisponível | Snapshot + banner | BI SGC |
| Template semestral inválido | Falha explícita, sem arquivo parcial | Semestral |
| Alocação excedente | Bloqueia e explica | Talentos |
| Solicitação atrasada | Destaque após 10 dias | AT |
| Material/produto arquivado | Some das listas ativas; consulta autorizada | Biblioteca |

---

## 16. Matriz papel × fluxo

| Fluxo | Master | Admin | PontoFocal | Liderança | Auditor |
|---|---|---|---|---|---|
| Login/cadastro | Sim | Sim | Sim | Sim | Sim |
| Operação de resultados | Configura/aprova | Configura/aprova | Propõe | Consulta | Consulta |
| Aprovação de propostas | Sim | Sim | Não | Não | Não |
| Painel anual | Edita | Edita | Edita seu pilar | Consulta | Consulta/exporta |
| Prestação mensal | Edita/exporta | Edita/exporta | Consulta | Consulta | Consulta/exporta |
| Prestação semestral | Configura/aprova/exporta | Configura/aprova/exporta | Preenche sua frente | Consulta/exporta | Consulta/exporta |
| REFAT | Importa/concilia | Importa/concilia | Não | Consulta | Consulta |
| AT | Gerencia | Gerencia | Gerencia se vinculado | Consulta | Consulta |
| Projetos/materiais | Gerencia | Gerencia | Gerencia se vinculado | Consulta | Consulta |
| Talentos | Gerencia | Gerencia | Gerencia se vinculado | Consulta | Consulta |
| SGC | Lê/sincroniza/PII | Lê/sincroniza/PII | Não acessa | Lê | Lê/sem PII |
| Auditoria | Consulta/exporta | Consulta/exporta | Não | Não | Consulta/exporta |

---

## 17. Checklist de validação dos fluxos

- [ ] Login, logout, cadastro e recuperação de senha.
- [ ] PontoFocal vê apenas seus pilares.
- [ ] Master/Admin configura base e competência.
- [ ] Proposta salva, envia, é devolvida, corrigida e aprovada.
- [ ] Dashboards só mudam após aprovação.
- [ ] Período fechado bloqueia escrita; reabertura exige justificativa.
- [ ] Painel anual reage a ano/base e exporta a visão corrente.
- [ ] Semestral cria 30 competências e respeita prazos.
- [ ] ITS1 é emitida em atraso e regularizada na submissão.
- [ ] Exportação semestral preserva o template.
- [ ] REFAT inválido não deixa dados parciais.
- [ ] Biblioteca filtra, pagina, exporta e retorna ao contexto.
- [ ] Alocação acima das horas é bloqueada.
- [ ] SGC sincroniza, filtra, abre modal, alterna quadro e exporta.
- [ ] PII do SGC não aparece para Auditor.
- [ ] Ações críticas aparecem na auditoria.
