/* Combobox acessível de solicitante do BI SGC (Alpine.js, sem dependências). */
(function () {
  "use strict";

  function registrar() {
    if (!window.Alpine || window.__sgcSolicitanteRegistrado) return;
    window.__sgcSolicitanteRegistrado = true;
    window.Alpine.data("sgcSolicitante", function (valorInicial) {
      return {
        texto: valorInicial || "",
        url: "",
        resultados: [],
        aberto: false,
        ativo: -1,
        carregando: false,
        erro: false,
        selecionando: false,
        controle: null,

        get ativoId() {
          return this.ativo >= 0 ? "sgc-solicitante-opcao-" + this.ativo : "";
        },

        init: function () {
          this.url = this.$el.dataset.url || "";
        },

        abrir: function () {
          if (!this.aberto) {
            this.aberto = true;
            if (!this.resultados.length && !this.carregando) this.buscar();
          }
        },

        fechar: function () {
          this.aberto = false;
          this.ativo = -1;
        },

        limpar: function () {
          this.texto = "";
          this.resultados = [];
          this.ativo = -1;
          this.erro = false;
          this.aberto = false;
          if (this.$refs.input) this.$refs.input.focus();
        },

        buscar: async function () {
          if (!this.url || this.selecionando) return;
          if (this.controle) this.controle.abort();
          var controlador = new AbortController();
          this.controle = controlador;
          this.carregando = true;
          this.erro = false;
          this.aberto = true;
          try {
            var resposta = await fetch(
              this.url + "?q=" + encodeURIComponent(this.texto || ""),
              {
                headers: { Accept: "application/json" },
                signal: controlador.signal,
              }
            );
            if (!resposta.ok) throw new Error("HTTP " + resposta.status);
            var dados = await resposta.json();
            this.resultados = Array.isArray(dados.resultados) ? dados.resultados : [];
            this.ativo = this.resultados.length ? 0 : -1;
          } catch (erro) {
            if (erro && erro.name === "AbortError") return;
            this.resultados = [];
            this.ativo = -1;
            this.erro = true;
          } finally {
            if (!controlador.signal.aborted) this.carregando = false;
          }
        },

        rolarAtivo: function () {
          var self = this;
          setTimeout(function () {
            var elemento = document.getElementById(self.ativoId);
            if (elemento) elemento.scrollIntoView({ block: "nearest" });
          }, 0);
        },

        proximo: function () {
          if (!this.aberto) {
            this.abrir();
            return;
          }
          if (!this.resultados.length) return;
          this.ativo = (this.ativo + 1) % this.resultados.length;
          this.rolarAtivo();
        },

        anterior: function () {
          if (!this.aberto) {
            this.abrir();
            return;
          }
          if (!this.resultados.length) return;
          this.ativo = (this.ativo - 1 + this.resultados.length) % this.resultados.length;
          this.rolarAtivo();
        },

        selecionar: function (indice) {
          if (indice < 0 || indice >= this.resultados.length) return;
          if (this.controle) this.controle.abort();
          this.selecionando = true;
          this.texto = this.resultados[indice].nome;
          this.fechar();
          var self = this;
          setTimeout(function () {
            self.selecionando = false;
          }, 50);
        },

        selecionarAtivo: function () {
          if (!this.resultados.length) return;
          this.selecionar(this.ativo >= 0 ? this.ativo : 0);
        },
      };
    });
  }

  document.addEventListener("alpine:init", registrar);
  if (window.Alpine) registrar();
})();
