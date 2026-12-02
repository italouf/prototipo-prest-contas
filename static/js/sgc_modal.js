/* Modal nativo do detalhe do chamado SGC, integrado ao HTMX. */
(function () {
  "use strict";

  function dialogo() {
    return document.getElementById("sgc-chamado-modal");
  }

  function conteudo() {
    return document.getElementById("sgc-modal-conteudo");
  }

  function initDialogo() {
    var dialog = dialogo();
    if (!dialog || dialog.dataset.sgcModalInit === "1") return;
    dialog.dataset.sgcModalInit = "1";
    dialog.addEventListener("click", function (evento) {
      if (evento.target === dialog || evento.target.closest("[data-sgc-modal-close]")) {
        dialog.close();
      }
    });
    dialog.addEventListener("close", function () {
      var area = conteudo();
      if (area) {
        area.innerHTML = '<p class="text-sm text-text-muted">Selecione um chamado na tabela.</p>';
        area.setAttribute("aria-busy", "false");
      }
      document.body.classList.remove("sgc-modal-aberto");
      var gatilho = window.__sgcModalTrigger;
      if (gatilho && gatilho.isConnected) gatilho.focus();
      window.__sgcModalTrigger = null;
    });
  }

  function abrir(evento) {
    var dialog = dialogo();
    if (!dialog) return;
    window.__sgcModalTrigger =
      evento && evento.detail && evento.detail.elt
        ? evento.detail.elt
        : document.activeElement;
    var area = conteudo();
    if (area) {
      area.innerHTML = '<p class="text-sm text-text-muted">Carregando detalhe…</p>';
      area.setAttribute("aria-busy", "true");
    }
    if (!dialog.open) {
      try {
        dialog.showModal();
      } catch (erro) {
        /* Navegador sem suporte a showModal: mantém o conteúdo no diálogo. */
      }
    }
    document.body.classList.add("sgc-modal-aberto");
  }

  function erro() {
    var dialog = dialogo();
    var area = conteudo();
    if (area) {
      area.innerHTML =
        '<div class="alert alert-error" role="alert">' +
        "Não foi possível carregar o detalhe do chamado. Feche e tente novamente." +
        "</div>";
      area.setAttribute("aria-busy", "false");
    }
    if (dialog && !dialog.open) {
      try {
        dialog.showModal();
      } catch (erroModal) {
        /* mantém o conteúdo visível quando showModal não existe */
      }
      document.body.classList.add("sgc-modal-aberto");
    }
  }

  function initListeners() {
    if (window.__sgcModalListeners) return;
    window.__sgcModalListeners = true;
    document.addEventListener("htmx:afterSwap", function (evento) {
      if (evento.detail && evento.detail.target && evento.detail.target.id === "sgc-modal-conteudo") {
        evento.detail.target.setAttribute("aria-busy", "false");
      }
    });
    document.addEventListener("htmx:responseError", function (evento) {
      if (evento.detail && evento.detail.target && evento.detail.target.id === "sgc-modal-conteudo") {
        erro();
      }
    });
    document.addEventListener("htmx:sendError", function (evento) {
      if (evento.detail && evento.detail.target && evento.detail.target.id === "sgc-modal-conteudo") {
        erro();
      }
    });
    document.addEventListener("htmx:afterSwap", initDialogo);
  }

  window.quiinSgcAbrirModal = abrir;
  window.quiinSgcErroModal = erro;
  window.quiinSgcFecharModal = function () {
    var dialog = dialogo();
    if (dialog && dialog.open) dialog.close();
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      initDialogo();
      initListeners();
    });
  } else {
    initDialogo();
    initListeners();
  }
})();
