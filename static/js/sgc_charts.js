/* Gráficos do BI SGC. Chart.js é vendorizado e carregado sob demanda. */
(function () {
  "use strict";

  var CORES = ["#1d72b9", "#3b249c", "#c27c0e", "#0f766e", "#b91c1c", "#6d28d9"];
  var CANVAS_IDS = [
    "sgc-grafico-mensal",
    "sgc-grafico-aging",
    "sgc-grafico-area",
    "sgc-grafico-classificacao",
    "sgc-grafico-andamento",
    "sgc-grafico-produto",
    "sgc-grafico-tecnicos",
  ];

  function lerJson(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (erro) {
      return null;
    }
  }

  function temCanvas() {
    return CANVAS_IDS.some(function (id) {
      return !!document.getElementById(id);
    });
  }

  function garantirChart(callback) {
    if (typeof Chart !== "undefined") {
      callback();
      return;
    }
    if (!temCanvas()) return;
    var meta = document.querySelector('meta[name="chart-url"]');
    if (!meta || !meta.content) return;
    if (window.__sgcChartCarregando) {
      document.addEventListener("sgc:chart-pronto", callback, { once: true });
      return;
    }
    window.__sgcChartCarregando = true;
    var script = document.createElement("script");
    script.src = meta.content;
    script.defer = true;
    script.onload = function () {
      document.dispatchEvent(new Event("sgc:chart-pronto"));
    };
    document.head.appendChild(script);
  }

  function opcoesBase(extras) {
    var base = {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { position: "bottom" } },
    };
    return Object.assign(base, extras || {});
  }

  function destruir() {
    var instancias = window.quiinSgcCharts || {};
    Object.keys(instancias).forEach(function (chave) {
      if (instancias[chave]) instancias[chave].destroy();
    });
    window.quiinSgcCharts = {};
  }

  function aplicarFiltro(campo, valor) {
    if (!campo || !valor) return;
    var url = new URL(window.location.href);
    url.searchParams.set(campo, valor);
    url.searchParams.delete("page");
    if (window.htmx) {
      window.htmx.ajax("GET", url.pathname + url.search, {
        target: "#sgc-painel",
        select: "#sgc-painel",
        swap: "outerHTML",
      });
      history.pushState({}, "", url.pathname + url.search);
    } else {
      window.location.href = url.toString();
    }
  }

  function opcoesComDrilldown(canvas, dados, extras) {
    var opcoes = opcoesBase(extras || {});
    var campo = canvas ? canvas.getAttribute("data-filtro") : "";
    if (!campo || !dados || !dados.length) return opcoes;
    opcoes.onClick = function (evento, elementos, chart) {
      var pontos = (elementos && elementos.length)
        ? elementos
        : chart.getElementsAtEventForMode(evento, "nearest", { intersect: true }, true);
      if (!pontos.length) return;
      var item = dados[pontos[0].index];
      if (item && item.rotulo) aplicarFiltro(campo, item.rotulo);
    };
    opcoes.onHover = function (evento, elementos) {
      if (evento.native && evento.native.target) {
        evento.native.target.style.cursor = (elementos && elementos.length)
          ? "pointer"
          : "default";
      }
    };
    return opcoes;
  }

  function criarBarra(id, dados, extras) {
    var canvas = document.getElementById(id);
    if (!canvas || !dados) return null;
    return new Chart(canvas, {
      type: "bar",
      data: {
        labels: dados.map(function (item) { return item.rotulo; }),
        datasets: [{
          label: "Chamados",
          data: dados.map(function (item) { return item.total; }),
          backgroundColor: CORES[0],
        }],
      },
      options: opcoesComDrilldown(canvas, dados, extras || {}),
    });
  }

  function inicializar() {
    if (!temCanvas()) return;
    garantirChart(function () {
      destruir();
      var instancias = {};

      var mensal = lerJson("sgc-dados-mensal");
      var canvasMensal = document.getElementById("sgc-grafico-mensal");
      if (canvasMensal && mensal && mensal.length) {
        instancias.mensal = new Chart(canvasMensal, {
          type: "bar",
          data: {
            labels: mensal.map(function (item) { return item.rotulo; }),
            datasets: [
              {
                label: "Aberturas",
                data: mensal.map(function (item) { return item.aberturas; }),
                backgroundColor: CORES[0],
              },
              {
                label: "Encerramentos",
                data: mensal.map(function (item) { return item.encerramentos; }),
                backgroundColor: CORES[2],
              },
            ],
          },
          options: opcoesBase({ scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }),
        });
      }

      var aging = lerJson("sgc-dados-aging");
      var canvasAging = document.getElementById("sgc-grafico-aging");
      if (canvasAging && aging) {
        instancias.aging = new Chart(canvasAging, {
          type: "bar",
          data: {
            labels: aging.rotulos || [],
            datasets: [{
              label: "Chamados abertos",
              data: aging.valores || [],
              backgroundColor: [CORES[3], CORES[0], CORES[2], CORES[4]],
            }],
          },
          options: opcoesBase({ scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }),
        });
      }

      var area = lerJson("sgc-dados-area");
      instancias.area = criarBarra("sgc-grafico-area", area, {
        indexAxis: "y",
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
      });

      var classificacao = lerJson("sgc-dados-classificacao");
      instancias.classificacao = criarBarra("sgc-grafico-classificacao", classificacao, {
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
      });

      var andamento = lerJson("sgc-dados-andamento");
      instancias.andamento = criarBarra("sgc-grafico-andamento", andamento, {
        indexAxis: "y",
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
      });

      var produto = lerJson("sgc-dados-produto");
      instancias.produto = criarBarra("sgc-grafico-produto", produto, {
        indexAxis: "y",
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
      });

      var tecnicos = lerJson("sgc-dados-tecnicos");
      var canvasTecnicos = document.getElementById("sgc-grafico-tecnicos");
      if (canvasTecnicos && tecnicos && tecnicos.length) {
        var dadosTecnicos = tecnicos.map(function (item) {
          return { rotulo: item.rotulo, total: item.abertos + item.resolvidos };
        });
        instancias.tecnicos = new Chart(canvasTecnicos, {
          type: "bar",
          data: {
            labels: tecnicos.map(function (item) { return item.rotulo; }),
            datasets: [
              {
                label: "Abertos",
                data: tecnicos.map(function (item) { return item.abertos; }),
                backgroundColor: CORES[0],
              },
              {
                label: "Resolvidos",
                data: tecnicos.map(function (item) { return item.resolvidos; }),
                backgroundColor: CORES[3],
              },
            ],
          },
          options: opcoesComDrilldown(canvasTecnicos, dadosTecnicos, {
            indexAxis: "y",
            scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
          }),
        });
      }

      window.quiinSgcCharts = instancias;
    });
  }

  // Exposto para o teste E2E do drill-down; o clique real usa a mesma função.
  window.quiinSgcAplicarFiltro = aplicarFiltro;

  document.addEventListener("DOMContentLoaded", inicializar);
  document.addEventListener("htmx:afterSwap", inicializar);
  document.addEventListener("sgc:chart-pronto", inicializar);
})();
