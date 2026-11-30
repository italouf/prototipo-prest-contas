/* Componentes Alpine globais do Portal QuIIN (carregados antes do Alpine).
   Ficam globais para continuarem disponíveis após navegação com hx-boost. */

/* Guarda global contra mutação acidental de <input type="number"> pela roda do mouse:
   evita que rolar a página sobre um campo focado (step="0.01") altere "100000" para "99999.99". */
document.addEventListener('wheel', function (event) {
  var ativo = document.activeElement;
  if (ativo && ativo.tagName === 'INPUT' && ativo.type === 'number') {
    ativo.blur();
  }
}, { passive: true });

/* Validação estrita de string decimal (pt-BR ou ISO) sem depender de parseFloat permissivo. */
function quiinNormalizarDecimalStr(bruto) {
  var texto = String(bruto == null ? '' : bruto)
    .replace(/\u00a0/g, '')
    .replace(/R\$/gi, '')
    .replace(/\s+/g, '')
    .trim();
  if (!texto) return '';
  if (!/^[+-]?\d[\d.,]*$/.test(texto)) return null;
  var temVirgula = texto.indexOf(',') !== -1;
  var temPonto = texto.indexOf('.') !== -1;
  if (temVirgula && temPonto) {
    if (texto.lastIndexOf(',') > texto.lastIndexOf('.')) {
      var partesBr = texto.split(',');
      if (partesBr.length !== 2) return null;
      if (partesBr[0].indexOf('.') !== -1 && !/^[+-]?\d{1,3}(?:\.\d{3})+$/.test(partesBr[0])) return null;
      return partesBr[0].replace(/\./g, '') + '.' + partesBr[1];
    }
    var partesUs = texto.split('.');
    if (partesUs.length !== 2) return null;
    if (partesUs[0].indexOf(',') !== -1 && !/^[+-]?\d{1,3}(?:,\d{3})+$/.test(partesUs[0])) return null;
    return partesUs[0].replace(/,/g, '') + '.' + partesUs[1];
  }
  if (temVirgula) {
    if ((texto.match(/,/g) || []).length === 1) return texto.replace(',', '.');
    if (/^[+-]?\d{1,3}(?:,\d{3})+$/.test(texto)) return texto.replace(/,/g, '');
    return null;
  }
  if (temPonto && (texto.match(/\./g) || []).length > 1) {
    if (/^[+-]?\d{1,3}(?:\.\d{3})+$/.test(texto)) return texto.replace(/\./g, '');
    return null;
  }
  return texto;
}

window.quiinAtualizarPilares = function (form) {
  var caixas = Array.from(form.querySelectorAll('input[name="pilares"]'));
  var total = caixas.filter(function (caixa) { return caixa.checked; }).length;
  var todos = form.querySelector('[data-pilares-todos]');
  todos.checked = total === caixas.length;
  todos.indeterminate = total > 0 && total < caixas.length;
  form.querySelector('.overview-selection-count').textContent = total;
  form.querySelector('#overview-pillars-summary').textContent = total === caixas.length
    ? 'Todos os pilares' : total ? total + ' pilares selecionados' : 'Selecionar pilares';
};

window.quiinSelecionarPilares = function (alvo, selecionar) {
  var form = alvo.closest('form');
  form.querySelectorAll('input[name="pilares"]').forEach(function (caixa) {
    caixa.checked = selecionar;
  });
  window.quiinAtualizarPilares(form);
};

document.addEventListener('click', function (event) {
  var button = event.target.closest('[data-project-group-toggle]');
  if (!button) return;
  var rows = document.getElementById(button.getAttribute('data-project-group-toggle'));
  if (!rows) return;
  rows.hidden = !rows.hidden;
  var label = rows.hidden ? 'Expandir' : 'Ocultar';
  button.setAttribute('aria-expanded', rows.hidden ? 'false' : 'true');
  button.setAttribute('aria-label', label + ' projetos: ' + rows.getAttribute('data-project-group-name'));
  button.querySelector('[data-project-group-label]').textContent = label;
});

document.addEventListener('click', function (event) {
  document.querySelectorAll('.overview-pillars[open], .overview-more-actions[open]').forEach(function (menu) {
    if (!menu.contains(event.target)) menu.open = false;
  });
});

var quiinEstadoImpressao = [];
var quiinGruposImpressao = [];
window.addEventListener('beforeprint', function () {
  if (quiinEstadoImpressao.length) return;
  quiinEstadoImpressao = Array.from(document.querySelectorAll('.overview-accordion')).map(function (painel) {
    var estado = { painel: painel, aberto: painel.open };
    painel.open = true;
    return estado;
  });
  quiinGruposImpressao = Array.from(document.querySelectorAll('[data-project-rows]')).map(function (grupo) {
    var estado = { grupo: grupo, oculto: grupo.hidden };
    grupo.hidden = false;
    return estado;
  });
});
window.addEventListener('afterprint', function () {
  quiinEstadoImpressao.forEach(function (estado) { estado.painel.open = estado.aberto; });
  quiinGruposImpressao.forEach(function (estado) { estado.grupo.hidden = estado.oculto; });
  quiinEstadoImpressao = [];
  quiinGruposImpressao = [];
});

/* A confirmação mantém o botão original para preservar ações como restaurar e baixar. */
var quiinEdicaoPendente = null;
var quiinEdicoesConfirmadas = new WeakSet();
document.addEventListener('submit', function (event) {
  var form = event.target;
  if (!form.matches('[data-confirm-edit]')) return;
  if (quiinEdicoesConfirmadas.has(form)) {
    quiinEdicoesConfirmadas.delete(form);
    return;
  }
  event.preventDefault();
  var dialog = document.getElementById('confirmar-edicao');
  if (!dialog || dialog.open) return;
  var restaurar = event.submitter && event.submitter.value === 'restaurar';
  dialog.querySelector('#confirmar-edicao-titulo').textContent = restaurar ? 'Restaurar valores importados?' : 'Confirmar alterações';
  dialog.querySelector('#confirmar-edicao-descricao').textContent = restaurar
    ? 'Deseja remover os ajustes manuais e restaurar os valores importados neste escopo?'
    : 'Deseja salvar as alterações? Os dados do dashboard serão atualizados.';
  dialog.querySelector('[data-save-edit]').textContent = restaurar ? 'Confirmar restauração' : 'Confirmar e salvar';
  quiinEdicaoPendente = { form: form, submitter: event.submitter };
  dialog.showModal();
});
document.addEventListener('click', function (event) {
  var cancel = event.target.closest('[data-cancel-edit]');
  var save = event.target.closest('[data-save-edit]');
  if (!cancel && !save) return;
  var dialog = event.target.closest('dialog');
  var pending = quiinEdicaoPendente;
  quiinEdicaoPendente = null;
  dialog.close();
  if (save && pending && pending.form.isConnected) {
    quiinEdicoesConfirmadas.add(pending.form);
    pending.form.requestSubmit(pending.submitter || undefined);
    quiinEdicoesConfirmadas.delete(pending.form);
  }
});

/* Toasts client-side (usados por HX-Trigger e ações de drag). */
window.quiinToast = function (texto, tipo) {
  var container = document.getElementById("toasts");
  if (!container || !texto) return;
  var div = document.createElement("div");
  div.className = "alert alert-" + (tipo || "info");
  div.setAttribute("role", "status");
  div.textContent = texto;
  container.appendChild(div);
  setTimeout(function () {
    div.remove();
  }, 6000);
};

document.addEventListener("quiin:toast", function (evento) {
  var detalhe = evento.detail || {};
  window.quiinToast(detalhe.texto || detalhe.value || "", detalhe.tipo || "info");
});

function quiinCsrfToken() {
  var match = document.cookie.match(/(^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[2]) : "";
}

document.addEventListener("alpine:init", function () {
  /* ---------- Lançamentos ---------- */
  Alpine.data("filtroIndicadores", function () {
    return {
      tipo: "TODOS",
      mostra: function (t) {
        return this.tipo === "TODOS" || this.tipo === t;
      },
      selecionar: function (t) {
        this.tipo = t;
      },
    };
  });

  Alpine.data("campoValor", function (inicial, tipo) {
    return {
      valor: inicial,
      erro: "",
      validar: function () {
        this.erro = "";
        if (this.valor === "" || this.valor === null) return;
        if (tipo === "TXT") return;
        var normalizado = quiinNormalizarDecimalStr(this.valor);
        if (normalizado === null || !/^[+-]?\d+(?:\.\d+)?$/.test(normalizado)) {
          this.erro = "Valor numérico inválido.";
          return;
        }
        if (tipo === "PER") {
          var inteiro = parseInt(normalizado.split(".")[0], 10);
          var fracao = normalizado.split(".")[1] || "";
          if (inteiro > 100 || (inteiro === 100 && /[1-9]/.test(fracao))) {
            this.erro = "Percentual não pode passar de 100.";
          }
        }
      },
      init: function () {
        var self = this;
        this.$watch("valor", function () {
          self.validar();
        });
      },
    };
  });

  /* ---------- Aprovação (kanban + devolução + timeline) ---------- */
  Alpine.data("painelAprovacao", function () {
    return {
      drawerAberto: false,
      devolver: { aberto: false, id: null, codigo: "" },
      abrirDevolucao: function (id, codigo) {
        this.devolver = { aberto: true, id: id, codigo: codigo };
        this.$nextTick(function () {
          var campo = document.getElementById("motivo-devolucao");
          if (campo) campo.focus();
        });
      },
      fecharDevolucao: function () {
        this.devolver = { aberto: false, id: null, codigo: "" };
      },
      abrirTimeline: function () {
        this.drawerAberto = true;
      },
      iniciarArrasto: function (evento, id) {
        if (!evento.dataTransfer) return;
        evento.dataTransfer.setData("text/plain", String(id));
        evento.dataTransfer.effectAllowed = "move";
      },
      soltar: function (evento, destino) {
        var id = evento.dataTransfer ? evento.dataTransfer.getData("text/plain") : "";
        if (!id) return;
        var card = document.querySelector('[data-card-id="' + id + '"]');
        if (!card) return;
        var url = card.getAttribute("data-mover-url");
        if (!url) return;
        if (destino === "DEVOLVIDO") {
          this.abrirDevolucao(id, card.getAttribute("data-codigo") || "");
          return;
        }
        htmx.ajax("POST", url, {
          values: { destino: destino, csrfmiddlewaretoken: quiinCsrfToken() },
          target: "#kanban",
          swap: "outerHTML",
        });
      },
    };
  });

  /* ---------- Preview de CSV ---------- */
  var CABECALHO = "competencia,pilar,tipo_recurso,valor_captado,valor_executado,observacao";
  var TIPOS = ["EMBRAPII", "AT", "OUTRAS_FONTES"];

  function validarLinha(colunas) {
    var erros = [];
    if (colunas.length !== 6) {
      return ["Colunas: esperado 6, encontrado " + colunas.length + "."];
    }
    var competencia = (colunas[0] || "").trim();
    if (!/^\d{4}-\d{2}/.test(competencia)) erros.push("Competência deve ser AAAA-MM.");
    if (!(colunas[1] || "").trim()) erros.push("Pilar vazio.");
    if (TIPOS.indexOf((colunas[2] || "").trim()) === -1) erros.push("Tipo deve ser EMBRAPII, AT ou OUTRAS_FONTES.");
    [3, 4].forEach(function (i) {
      var valor = (colunas[i] || "").trim();
      if (valor !== "" && quiinNormalizarDecimalStr(valor) === null) {
        erros.push("Coluna " + (i + 1) + " deve ser numérica.");
      }
    });
    return erros;
  }

  Alpine.data("previewCsv", function () {
    return {
      nomeArquivo: "",
      linhas: [],
      errosTotais: 0,
      erroCabecalho: "",
      valido: false,
      ler: function (evento) {
        var arquivo = evento.target.files[0];
        this.linhas = [];
        this.errosTotais = 0;
        this.erroCabecalho = "";
        this.valido = false;
        this.nomeArquivo = arquivo ? arquivo.name : "";
        if (!arquivo) return;
        var self = this;
        arquivo.text().then(function (texto) {
          var linhas = texto.split(/\r?\n/).filter(function (l) { return l.trim() !== ""; });
          var cabecalho = (linhas.shift() || "").trim().replace(/^\ufeff/, "");
          if (cabecalho !== CABECALHO) self.erroCabecalho = "Cabeçalho inesperado: " + cabecalho;
          self.linhas = linhas.map(function (linha, indice) {
            var colunas = linha.split(",");
            var erros = validarLinha(colunas);
            self.errosTotais += erros.length;
            return { numero: indice + 2, colunas: colunas, erros: erros, valida: erros.length === 0 };
          });
          if (self.erroCabecalho) self.errosTotais += 1;
          self.valido = self.errosTotais === 0 && self.linhas.length > 0;
        });
      },
    };
  });
});
