"""Modelos da Prestação de Contas Mensal EMBRAPII (Prévia Mensal + Kanban Estratégico)."""
from datetime import date

from django.conf import settings
from django.db import models

MESES_PT = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}

MESES_ABREV_PT = {
    1: "jan",
    2: "fev",
    3: "mar",
    4: "abr",
    5: "mai",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "set",
    10: "out",
    11: "nov",
    12: "dez",
}


class AcompanhamentoMensalEmbrapii(models.Model):
    """Competência mensal da Reunião de Acompanhamento EMBRAPII (Prévia + Kanban)."""

    competencia = models.DateField(
        "Competência dos dados (dia 01)",
        unique=True,
        help_text="Mês/ano referente aos dados apresentados (ex.: 2026-10-01).",
    )
    centro_competencia = models.CharField(
        "Centro de Competência",
        max_length=80,
        default="QuIIN",
    )
    mes_reuniao = models.PositiveSmallIntegerField(
        "Mês referente à reunião mensal",
        help_text="Mês (1 a 12) em que a reunião individual com a EMBRAPII acontece.",
    )
    observacao_geral = models.TextField("Observação geral do mês", blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acompanhamentos_mensais_criados",
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acompanhamentos_mensais_atualizados",
    )
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        ordering = ["-competencia"]
        verbose_name = "Acompanhamento Mensal EMBRAPII"
        verbose_name_plural = "Acompanhamentos Mensais EMBRAPII"

    def save(self, *args, **kwargs):
        if self.competencia and self.competencia.day != 1:
            self.competencia = self.competencia.replace(day=1)
        if not self.mes_reuniao and self.competencia:
            self.mes_reuniao = 12 if self.competencia.month == 12 else self.competencia.month + 1
        super().save(*args, **kwargs)

    @property
    def ano(self) -> int:
        return self.competencia.year

    @property
    def mes_dados(self) -> int:
        return self.competencia.month

    @property
    def competencia_mm_aaaa(self) -> str:
        return self.competencia.strftime("%m/%Y")

    @property
    def competencia_iso(self) -> str:
        return self.competencia.isoformat()

    @property
    def mes_dados_nome(self) -> str:
        return MESES_PT.get(self.mes_dados, "")

    @property
    def mes_reuniao_nome(self) -> str:
        return MESES_PT.get(self.mes_reuniao, "")

    @property
    def rotulo_coluna_h(self) -> str:
        abrev = MESES_ABREV_PT.get(self.mes_dados, "")
        return f"{self.ano} (Acumulado até {abrev}/{self.ano})"

    @property
    def titulo_reuniao(self) -> str:
        return f"Reunião mensal individual de {self.mes_reuniao_nome.lower()}/{self.ano}"

    def __str__(self) -> str:
        return f"{self.centro_competencia} · {self.competencia_mm_aaaa}"


class IndicadorMensalEmbrapii(models.Model):
    """Complemento manual, override auditado e observação de um indicador na Prévia Mensal."""

    acompanhamento = models.ForeignKey(
        AcompanhamentoMensalEmbrapii,
        on_delete=models.CASCADE,
        related_name="indicadores",
    )
    codigo = models.CharField("Código do indicador", max_length=24, db_index=True)
    valor_manual = models.DecimalField(
        "Valor acumulado no ano (manual/override)",
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
    )
    usar_valor_manual = models.BooleanField(
        "Sobrescrever valor automático",
        default=False,
    )
    justificativa_override = models.TextField("Justificativa do ajuste", blank=True)
    observacao = models.TextField("Observações (coluna N)", blank=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        unique_together = ("acompanhamento", "codigo")
        ordering = ["codigo"]
        verbose_name = "Indicador da Prévia Mensal"
        verbose_name_plural = "Indicadores da Prévia Mensal"

    def __str__(self) -> str:
        return f"{self.acompanhamento.competencia_mm_aaaa} · {self.codigo}"


class ItemKanbanMensal(models.Model):
    """Ação registrada na aba 'Kanban Estratégico' (Tabela24) para uma competência mensal."""

    EIXO_CHOICES = [
        ("PEO-CC", "PEO-CC"),
        ("Ações Estratégicas", "Ações Estratégicas"),
        ("Projetos de PD&I e Formação", "Projetos de PD&I e Formação"),
        ("Startups", "Startups"),
        ("Associadas", "Associadas"),
        ("Execução Financeira", "Execução Financeira"),
        ("Plano de Ação", "Plano de Ação"),
    ]
    STATUS_CHOICES = [
        ("Backlog", "Backlog"),
        ("Em execução", "Em execução"),
        ("Concluído", "Concluído"),
    ]
    PRIORIDADE_CHOICES = [
        ("Alta", "Alta"),
        ("Média", "Média"),
        ("Baixa", "Baixa"),
    ]
    ORIGEM_CHOICES = [
        ("MANUAL", "Manual (Master/Admin)"),
        ("IMPORTACAO_BASE", "Planilha EMBRAPII base"),
        ("HERANCA", "Herdado do mês anterior"),
        ("CRM_AT", "Funil de Prospecção (CRM AT)"),
        ("ASSOCIADO_AT", "Gestão da AT (Associados)"),
        ("SEMESTRAL", "Prestação Semestral v3.1"),
    ]

    acompanhamento = models.ForeignKey(
        AcompanhamentoMensalEmbrapii,
        on_delete=models.CASCADE,
        related_name="itens_kanban",
    )
    eixo = models.CharField("Eixo/frente", max_length=60, choices=EIXO_CHOICES, db_index=True)
    descricao = models.TextField("Descrição da Atividade")
    status = models.CharField(
        "Status (Kanban)",
        max_length=30,
        choices=STATUS_CHOICES,
        default="Backlog",
        db_index=True,
    )
    prioridade = models.CharField(
        "Prioridade",
        max_length=16,
        choices=PRIORIDADE_CHOICES,
        blank=True,
        default="Média",
    )
    data_backlog = models.DateField("Data Backlog", null=True, blank=True)
    data_execucao = models.DateField("Data Em execução", null=True, blank=True)
    data_concluido = models.DateField("Data Concluído", null=True, blank=True)
    observacoes = models.TextField("Observações adicionais", blank=True)
    origem_tipo = models.CharField(
        "Origem",
        max_length=24,
        choices=ORIGEM_CHOICES,
        default="MANUAL",
    )
    origem_chave = models.CharField(
        "Chave de origem (deduplicação)",
        max_length=120,
        blank=True,
        db_index=True,
    )
    ordem = models.PositiveIntegerField("Ordem", default=0)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        ordering = ["ordem", "id"]
        verbose_name = "Item do Kanban Estratégico"
        verbose_name_plural = "Itens do Kanban Estratégico"

    def registrar_data_status(self, data_ref: date | None = None):
        hoje = data_ref or date.today()
        if self.status == "Backlog" and not self.data_backlog:
            self.data_backlog = hoje
        elif self.status == "Em execução" and not self.data_execucao:
            self.data_execucao = hoje
        elif self.status == "Concluído" and not self.data_concluido:
            self.data_concluido = hoje

    def __str__(self) -> str:
        return f"[{self.eixo}] {self.descricao[:60]} ({self.status})"
