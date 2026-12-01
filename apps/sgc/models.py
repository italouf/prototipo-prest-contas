"""Modelos locais do BI de chamados SGC (A2/A4/RN-BI-01)."""
from django.conf import settings
from django.db import models


class Chamado(models.Model):
    """Snapshot local de uma ocorrência do SGC para consulta e agregação."""

    class Status(models.TextChoices):
        ABERTO = "ABERTO", "Aberto"
        ENCERRADO = "ENCERRADO", "Encerrado"
        CANCELADO = "CANCELADO", "Cancelado"

    ocor_id = models.BigIntegerField(unique=True)
    numero = models.CharField("Número", max_length=64, blank=True, default="")
    site = models.CharField("Site", max_length=160, blank=True, default="")
    titulo = models.CharField("Título", max_length=500, blank=True, default="")
    area = models.CharField("Área", max_length=200, blank=True, default="")
    andamento = models.CharField("Andamento", max_length=200, blank=True, default="")
    classificacao = models.CharField("Classificação", max_length=200, blank=True, default="")
    produto = models.CharField("Produto", max_length=200, blank=True, default="")

    solicitante_nome = models.CharField("Solicitante", max_length=200, blank=True, default="")
    solicitante_email = models.EmailField("E-mail do solicitante", max_length=254, blank=True, default="")
    po_nome = models.CharField("PO", max_length=200, blank=True, default="")
    po_email = models.EmailField("E-mail do PO", max_length=254, blank=True, default="")
    tecnico_nome = models.CharField("Técnico", max_length=200, blank=True, default="")
    tecnico_email = models.EmailField("E-mail do técnico", max_length=254, blank=True, default="")

    tempo_aberto = models.FloatField("Tempo aberto (API)", null=True, blank=True)
    data_abertura = models.DateTimeField("Data de abertura", null=True, blank=True)
    data_fim = models.DateTimeField("Data de encerramento", null=True, blank=True)
    data_cancelamento = models.DateTimeField("Data de cancelamento", null=True, blank=True)
    status = models.CharField(
        "Status derivado", max_length=20, choices=Status.choices, default=Status.ABERTO
    )
    payload = models.JSONField("Payload bruto", default=dict, blank=True)
    sincronizado_em = models.DateTimeField("Sincronizado em", auto_now=True)

    class Meta:
        ordering = ["-data_abertura", "-ocor_id"]
        verbose_name = "Chamado SGC"
        verbose_name_plural = "Chamados SGC"
        indexes = [
            models.Index(fields=["data_abertura"], name="sgc_chamado_abertura_idx"),
            models.Index(fields=["status"], name="sgc_chamado_status_idx"),
            models.Index(fields=["area"], name="sgc_chamado_area_idx"),
            models.Index(fields=["classificacao"], name="sgc_chamado_classif_idx"),
        ]

    def __str__(self):
        return f"{self.numero or self.ocor_id} · {self.titulo[:60]}"

    @property
    def idade_dias(self):
        """Idade em dias corridos, usada no aging do backlog."""
        if self.data_abertura is None:
            return None
        from django.utils import timezone

        return (timezone.localdate() - timezone.localtime(self.data_abertura).date()).days

    @property
    def tempo_resolucao_dias(self):
        """Tempo de resolução em dias corridos para chamados encerrados."""
        if self.data_abertura is None or self.data_fim is None:
            return None
        delta = self.data_fim - self.data_abertura
        return max(0.0, delta.total_seconds() / 86400)


class SyncRun(models.Model):
    """Execução de sincronização, com evidência de origem e resultado."""

    class Status(models.TextChoices):
        EXECUTANDO = "EXECUTANDO", "Executando"
        OK = "OK", "OK"
        PARCIAL = "PARCIAL", "Parcial"
        ERRO = "ERRO", "Erro"

    class Origem(models.TextChoices):
        COMANDO = "COMANDO", "Comando"
        BOTAO = "BOTAO", "Botão"
        CRON = "CRON", "Cron"

    iniciado_em = models.DateTimeField("Iniciado em", auto_now_add=True)
    finalizado_em = models.DateTimeField("Finalizado em", null=True, blank=True)
    status = models.CharField(
        "Status", max_length=20, choices=Status.choices, default=Status.EXECUTANDO
    )
    paginas = models.PositiveIntegerField("Páginas", default=0)
    registros_recebidos = models.PositiveIntegerField("Recebidos", default=0)
    registros_upsert = models.PositiveIntegerField("Upserts", default=0)
    mensagem = models.TextField("Mensagem", blank=True, default="")
    origem = models.CharField(
        "Origem", max_length=20, choices=Origem.choices, default=Origem.COMANDO
    )
    disparado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_sgc",
        verbose_name="Disparado por",
    )

    class Meta:
        ordering = ["-iniciado_em"]
        verbose_name = "Execução de sincronização SGC"
        verbose_name_plural = "Execuções de sincronização SGC"

    def __str__(self):
        return f"{self.iniciado_em:%d/%m/%Y %H:%M} · {self.status}"

    @property
    def duracao_segundos(self):
        if self.finalizado_em is None:
            return None
        return max(0, (self.finalizado_em - self.iniciado_em).total_seconds())
