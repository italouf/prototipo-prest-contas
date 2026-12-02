# S0 — Validação do contrato SGC Plus

**Status:** bloqueado até a GTI fornecer a credencial BI e liberar a rede.
**Responsável:** operação/deploy + GTI.
**Regra de ouro:** nunca colar token, senha, e-mail ou payload completo em ticket,
log, commit, chat ou evidência. Apenas nomes de campos, tipos, contagens e
agregados.

## 1. Pré-condições

- `SGC_API_BASE_URL`, `SGC_API_LOGIN` e `SGC_API_SENHA` definidos apenas no
  ambiente (Render **Environment** ou `.env` local).
- `python manage.py migrate` e `collectstatic` executados.
- Acesso HTTPS de saída ao `apisgcplus.fieb.org.br`.
- Janela acordada com a GTI; sem execução em horário de pico.

## 2. Smoke de deploy

```bash
python manage.py check
python manage.py migrate --check
python manage.py sincronizar_sgc
python manage.py auditar_bi_sgc
```

Critérios:

- `sincronizar_sgc` termina com `status=OK` ou `PARCIAL` justificado;
- `auditar_bi_sgc` retorna exit 0;
- `/bi/sgc/` abre com snapshot, KPIs e filtros;
- CSV respeita filtros e RBAC;
- `seed_sgc_demo` **não** é executado em produção.

## 3. Perguntas e evidências

| # | Pergunta | Como validar | Evidência permitida |
|---|---|---|---|
| Q1 | Nome/expiração do campo do token na resposta de auth | Executar auth em sessão controlada e registrar apenas as **chaves** do JSON de resposta | Lista de chaves e tempo de expiração, sem valores |
| Q2 | Unidade de `TempoAberto` | Comparar `TempoAberto` com `DataFim - DataAbertura` em chamados encerrados | Estatística agregada (ex.: mediana da razão), sem IDs/PII |
| Q3 | `400` na página 1 = base vazia ou filtro inválido | Consultar uma combinação válida e uma inválida em ambiente controlado | Status HTTP e mensagem genérica, sem payload |
| Q4 | Domínio de `Andamento`/`Classificacao`/`Area` do QUIIN | `Chamado.objects...values("andamento").annotate(total=Count("pk"))` | Lista de valores (sem PII) e contagens |
| Q5 | Expiração do token, 401, rate limit, timezone/inclusividade do período | Repetir chamadas após expiração/limite e conferir o comportamento do client | Status HTTP, tempos e decisão; sem token |
| Q6 | Credencial BI acessa endpoints auxiliares | Tentar um endpoint de cadastro com a mesma credencial | Status HTTP e nome do endpoint; sem payload sensível |

### Comandos úteis (sem PII)

```bash
python manage.py shell -c "from django.db.models import Count; from apps.sgc.models import Chamado; print(list(Chamado.objects.exclude(andamento='').values('andamento').annotate(total=Count('pk')).order_by('andamento')))"
```

```bash
python manage.py shell -c "from apps.sgc.models import Chamado; qs=Chamado.objects.filter(tempo_aberto__isnull=False, data_abertura__isnull=False, data_fim__isnull=False); print('amostra', qs.count()); print([(round((c.data_fim-c.data_abertura).total_seconds()/3600,2), c.tempo_aberto) for c in qs[:10]])"
```

> A amostra acima imprime apenas tempos; não inclui título, e-mail ou ID.

## 4. Evidência final

Preencher no ticket/PR, nunca com segredos:

| Item | Resultado |
|---|---|
| Data/hora e ambiente | |
| Q1 chaves do auth | |
| Q2 razão `TempoAberto` × horas/dias | |
| Q3 comportamento do 400 | |
| Q4 valores de `Andamento` e contagens | |
| Q5 validade/401/rate limit/timezone | |
| Q6 endpoints auxiliares | |
| `SyncRun` final (status/páginas/upserts) | |
| `auditar_bi_sgc` exit code | |
| Smoke `/bi/sgc/`, CSV e RBAC | |

## 5. Se o contrato divergir

1. Não alterar o client “no escuro”.
2. Abrir SPEC v1.2 com a evidência sanitizada.
3. Ajustar `SgcClient` e adicionar teste de contrato.
4. Reexecutar S0 e a suíte `apps.sgc`.
5. Pedir rotação da senha à GTI após o go-live.
