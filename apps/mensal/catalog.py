"""Catálogo oficial da aba 'Prévia mensal' e 'base de metas' da planilha EMBRAPII."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from typing import Optional

ZERO = Decimal("0")


def _d(val) -> Optional[Decimal]:
    if val is None:
        return None
    return Decimal(str(val))


def _roundup_int(val: Decimal) -> Decimal:
    return val.to_integral_value(rounding=ROUND_CEILING)


# Espelho fiel da aba oculta 'base de metas' do QuIIN na planilha oficial EMBRAPII
BASE_METAS_TEC = {
    "tec_1": {1: Decimal("5"), 2: Decimal("5"), 3: Decimal("5"), 4: Decimal("3")},
    "tec_3": {1: Decimal("11"), 2: Decimal("29"), 3: Decimal("39"), 4: Decimal("50")},
    "tec_5": {1: Decimal("10"), 2: Decimal("15"), 3: Decimal("20"), 4: Decimal("5")},
    "tec_6": {1: Decimal("10"), 2: Decimal("8"), 3: Decimal("3"), 4: Decimal("5")},
    "tec_7": {1: Decimal("75"), 2: Decimal("200"), 3: Decimal("300"), 4: Decimal("225")},
    "tec_8": {1: Decimal("0"), 2: Decimal("2"), 3: Decimal("4"), 4: Decimal("3")},
    "tec_9": {1: Decimal("0"), 2: Decimal("3"), 3: Decimal("7"), 4: Decimal("11")},
}

BASE_METAS_FIN = {
    "fin_1": {  # AFCCT / PDI
        "E": {1: Decimal("7368760.10"), 2: Decimal("8827439.43"), 3: Decimal("8722439.43"), 4: Decimal("4081361.05")},
        "AT": {1: ZERO, 2: Decimal("1200000"), 3: Decimal("1500000"), 4: Decimal("300000")},
        "OF": {1: ZERO, 2: Decimal("350000"), 3: Decimal("800000"), 4: Decimal("1500000")},
    },
    "fin_2": {  # FCRH
        "E": {1: Decimal("4000000"), 2: Decimal("4500000"), 3: Decimal("4300000"), 4: Decimal("1200000")},
        "AT": {1: ZERO, 2: Decimal("500000"), 3: Decimal("600000"), 4: Decimal("400000")},
        "OF": {1: ZERO, 2: Decimal("300000"), 3: Decimal("600000"), 4: Decimal("600000")},
    },
    "fin_3": {  # AT
        "E": {1: ZERO, 2: ZERO, 3: ZERO, 4: ZERO},
        "AT": {1: Decimal("700000"), 2: Decimal("700000"), 3: Decimal("600000"), 4: Decimal("300000")},
        "OF": {1: ZERO, 2: ZERO, 3: ZERO, 4: ZERO},
    },
    "fin_4": {  # ACS
        "E": {1: Decimal("1500000"), 2: Decimal("2300000"), 3: Decimal("2200000"), 4: Decimal("1000000")},
        "AT": {1: ZERO, 2: Decimal("100000"), 3: Decimal("100000"), 4: Decimal("70000")},
        "OF": {1: ZERO, 2: Decimal("300000"), 3: Decimal("500000"), 4: ZERO},
    },
    "fin_5": {  # INFRA
        "E": {1: Decimal("4420120"), 2: Decimal("3440083"), 3: Decimal("2087033"), 4: Decimal("72765")},
        "AT": {1: Decimal("280000"), 2: Decimal("200000"), 3: Decimal("200000"), 4: ZERO},
        "OF": {1: Decimal("50000"), 2: Decimal("200000"), 3: Decimal("500000"), 4: ZERO},
    },
}


@dataclass(frozen=True)
class IndicadorSpec:
    codigo: str
    row: int
    numero_label: str
    descricao: str
    tipo: str  # "INT", "MON", "PCT"
    base_2024: Optional[Decimal]
    base_2025: Optional[Decimal]
    meta_total: Optional[Decimal]
    fonte_primaria: str  # "DASHBOARD_FIN", "DASHBOARD_KPI", "SEMESTRAL", "FORMULA", "MANUAL"
    fonte_ref: str
    fonte_descricao: str
    is_formula_h: bool = False
    subitem: bool = False
    default_outubro_2026: Optional[Decimal] = None


INDICADORES_PREVIA: tuple[IndicadorSpec, ...] = (
    IndicadorSpec(
        codigo="IND_01", row=14, numero_label="Indicador 1",
        descricao="Startups criadas",
        tipo="INT", base_2024=_d(0), base_2025=_d(2), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="ACS_STARTUPS_CRIADAS",
        fonte_descricao="Semestral ACS (Aba 5 · Empresas envolvidas — Criadas) / complemento manual",
        default_outubro_2026=_d(5),
    ),
    IndicadorSpec(
        codigo="IND_02", row=15, numero_label="Indicador 2",
        descricao="Startups atraídas para o CC",
        tipo="INT", base_2024=_d(12), base_2025=_d(44), meta_total=_d(50),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-05",
        fonte_descricao="Dashboard Físico (PE-05) · cruzado com Semestral ACS",
        default_outubro_2026=_d(12),
    ),
    IndicadorSpec(
        codigo="IND_03", row=16, numero_label="Indicador 3",
        descricao="Empresas Associadas",
        tipo="INT", base_2024=_d(4), base_2025=_d(3), meta_total=_d(129),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-03",
        fonte_descricao="Dashboard Físico (PE-03) · cruzado com Gestão da AT e Semestral FIN",
    ),
    IndicadorSpec(
        codigo="IND_04", row=17, numero_label="Indicador 4",
        descricao="Parcerias Nacionais Concretizadas",
        tipo="INT", base_2024=_d(7), base_2025=_d(7), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FIN_COOP_NACIONAL",
        fonte_descricao="Semestral FIN (Aba 14 · Cooperação Nacional aprovadas)",
    ),
    IndicadorSpec(
        codigo="IND_05", row=18, numero_label="Indicador 5",
        descricao="Parcerias Internacionais Concretizadas",
        tipo="INT", base_2024=_d(5), base_2025=_d(3), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FIN_COOP_INTERNACIONAL",
        fonte_descricao="Semestral FIN (Aba 15 · Cooperação Internacional aprovadas)",
    ),
    IndicadorSpec(
        codigo="IND_06", row=19, numero_label="Indicador 6",
        descricao="Aquisição de Infraestrutura (Embrapii)",
        tipo="MON", base_2024=_d("2524767.96"), base_2025=_d("3966945.89"), meta_total=_d("10000001"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="INFRA:realizado",
        fonte_descricao="Dashboard Financeiro (Infraestrutura · Realizado)",
    ),
    IndicadorSpec(
        codigo="IND_07", row=20, numero_label="Indicador 7",
        descricao="Aquisição de Infraestrutura (AT)",
        tipo="MON", base_2024=_d(0), base_2025=_d(0), meta_total=_d("680000"),
        fonte_primaria="SEMESTRAL", fonte_ref="AT_INFRA",
        fonte_descricao="Semestral AT (atividades de infraestrutura aprovadas) / manual",
        default_outubro_2026=_d(0),
    ),
    IndicadorSpec(
        codigo="IND_08", row=21, numero_label="Indicador 8",
        descricao="Aquisição de Infraestrutura (Outras Fontes)",
        tipo="MON", base_2024=_d(0), base_2025=_d(0), meta_total=_d("750000"),
        fonte_primaria="SEMESTRAL", fonte_ref="OF_INFRA",
        fonte_descricao="Semestral FIN Outras Fontes (Infraestrutura) / manual",
        default_outubro_2026=_d(0),
    ),
    IndicadorSpec(
        codigo="IND_09", row=22, numero_label="Indicador 9",
        descricao="Alavancagem Financeira",
        tipo="PCT", base_2024=_d("0.0159"), base_2025=_d("0.0123"), meta_total=None,
        fonte_primaria="FORMULA", fonte_ref="H30/H23",
        fonte_descricao="Fórmula nativa EMBRAPII (H30/H23 e (I28+I30)/I23)",
        is_formula_h=True,
    ),
    IndicadorSpec(
        codigo="IND_10", row=23, numero_label="Indicador 10",
        descricao="Recurso Financeiro Embrapii (EXECUTADO TOTAL)",
        tipo="MON", base_2024=_d("6539542.77"), base_2025=_d("17933656.68"), meta_total=_d("60000001"),
        fonte_primaria="FORMULA", fonte_ref="H24+H25+H26+H19",
        fonte_descricao="Fórmula nativa EMBRAPII (AFCCT + FCRH + ACS + Infraestrutura)",
        is_formula_h=True,
    ),
    IndicadorSpec(
        codigo="IND_10_AFCCT", row=24, numero_label="",
        descricao="Recurso Financeiro Embrapii (ação de AFCCT)",
        tipo="MON", base_2024=_d("3083824.80"), base_2025=_d("9318764.66"), meta_total=_d("29000000"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="PDI:realizado",
        fonte_descricao="Dashboard Financeiro (PDI / AFCCT · Realizado)",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_10_FCRH", row=25, numero_label="",
        descricao="Recurso Financeiro Embrapii (ação de FCRH)",
        tipo="MON", base_2024=_d("908303.56"), base_2025=_d("4200353.98"), meta_total=_d("14000000"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="FORMACAO:realizado",
        fonte_descricao="Dashboard Financeiro (Formação / FCRH · Realizado)",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_10_ACS", row=26, numero_label="",
        descricao="Recurso Financeiro Embrapii (ação de ACS)",
        tipo="MON", base_2024=_d("22646.45"), base_2025=_d("447592.15"), meta_total=_d("7000000"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="STARTUPS:realizado",
        fonte_descricao="Dashboard Financeiro (Startups / ACS · Realizado)",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_11", row=27, numero_label="Indicador 11",
        descricao="Recurso Financeiro Outras Fontes (CAPTADO)",
        tipo="MON", base_2024=_d("97000"), base_2025=_d("145112.13"), meta_total=None,
        fonte_primaria="DASHBOARD_FIN", fonte_ref="OUTRASFONTES:captado",
        fonte_descricao="Dashboard Financeiro (Outras Fontes · Captado)",
    ),
    IndicadorSpec(
        codigo="IND_12", row=28, numero_label="Indicador 12",
        descricao="Recurso Financeiro Outras Fontes (EXECUTADO)",
        tipo="MON", base_2024=_d("97000"), base_2025=_d("145112.13"), meta_total=_d("6300000"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="OUTRASFONTES:realizado",
        fonte_descricao="Dashboard Financeiro (Outras Fontes · Realizado) + Semestral FIN",
    ),
    IndicadorSpec(
        codigo="IND_13", row=29, numero_label="Indicador 13",
        descricao="Recurso Financeiro Associação (CAPTADO)",
        tipo="MON", base_2024=_d("126000"), base_2025=_d("220200"), meta_total=None,
        fonte_primaria="DASHBOARD_FIN", fonte_ref="AT:captado",
        fonte_descricao="Dashboard Financeiro (AT · Captado) + Semestral FIN Associadas",
    ),
    IndicadorSpec(
        codigo="IND_14", row=30, numero_label="Indicador 14",
        descricao="Recurso Financeiro Associação (EXECUTADO)",
        tipo="MON", base_2024=_d("17300"), base_2025=_d("145923.04"), meta_total=_d("7750000"),
        fonte_primaria="DASHBOARD_FIN", fonte_ref="AT:realizado",
        fonte_descricao="Dashboard Financeiro (AT · Realizado) + Semestral AT",
    ),
    IndicadorSpec(
        codigo="IND_15", row=31, numero_label="Indicador 15",
        descricao="Publicação de periódicos",
        tipo="INT", base_2024=_d(4), base_2025=_d(11), meta_total=_d(21),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-09",
        fonte_descricao="Dashboard Físico (PE-09) · cruzado com Semestral AFCCT/ACS",
    ),
    IndicadorSpec(
        codigo="IND_16", row=32, numero_label="Indicador 16",
        descricao="Pedidos de PI",
        tipo="INT", base_2024=_d(0), base_2025=_d(10), meta_total=_d(9),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-08",
        fonte_descricao="Dashboard Físico (PE-08) · cruzado com Semestral AFCCT/ACS",
    ),
    IndicadorSpec(
        codigo="IND_17", row=33, numero_label="Indicador 17",
        descricao="Projetos de P&D (sem contar os de inovação aberta)",
        tipo="INT", base_2024=_d(5), base_2025=_d(10), meta_total=_d(18),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-01",
        fonte_descricao="Dashboard Físico (PE-01 · Meta 1 PE) · cruzado com Semestral AFCCT",
    ),
    IndicadorSpec(
        codigo="IND_18", row=34, numero_label="Indicador 18",
        descricao="Projetos de inovação aberta com o envolvimento de empresas de base tecnológica",
        tipo="INT", base_2024=_d(0), base_2025=_d(0), meta_total=_d(26),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-06",
        fonte_descricao="Dashboard Físico (PE-06 · Meta 6 PE) · cruzado com Semestral ACS",
    ),
    IndicadorSpec(
        codigo="IND_19", row=35, numero_label="Indicador 19",
        descricao="Formação e Capacitação (EM FORMAÇÃO)",
        tipo="INT", base_2024=_d(466), base_2025=_d(253), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FCRH_EM_FORMACAO",
        fonte_descricao="Semestral FCRH/ACS/AFCCT (em formação no ano) / manual",
    ),
    IndicadorSpec(
        codigo="IND_20_CURTA", row=36, numero_label="Indicador 20",
        descricao='Formação e Capacitação (formados em "curta duração")',
        tipo="INT", base_2024=None, base_2025=_d(2288), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FCRH_FORMADOS_CURTA",
        fonte_descricao="Semestral FCRH/ACS/AFCCT (curta duração) / manual",
    ),
    IndicadorSpec(
        codigo="IND_20_ESP", row=37, numero_label="",
        descricao='Formação e Capacitação (formados em "especialização")',
        tipo="INT", base_2024=None, base_2025=_d(19), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FCRH_FORMADOS_ESP",
        fonte_descricao="Semestral FCRH/ACS/AFCCT (especialização) / manual",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_20_LATO", row=38, numero_label="",
        descricao='Formação e Capacitação (formados em "especialização lato sensu")',
        tipo="INT", base_2024=None, base_2025=_d(19), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FCRH_FORMADOS_LATO",
        fonte_descricao="Semestral FCRH/ACS/AFCCT (especialização lato sensu) / manual",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_20_OUTROS", row=39, numero_label="",
        descricao='Formação e Capacitação (formados em "outros")',
        tipo="INT", base_2024=None, base_2025=_d(44), meta_total=None,
        fonte_primaria="SEMESTRAL", fonte_ref="FCRH_FORMADOS_OUTROS",
        fonte_descricao="Semestral FCRH/ACS/AFCCT (outros) / manual",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_20_TOTAL", row=40, numero_label="",
        descricao="Formação e Capacitação (total FORMADOS)",
        tipo="INT", base_2024=None, base_2025=_d(2370), meta_total=_d(800),
        fonte_primaria="DASHBOARD_KPI", fonte_ref="PE-07",
        fonte_descricao="Dashboard Físico (PE-07) · cruzado com soma das modalidades acima",
        subitem=True,
    ),
    IndicadorSpec(
        codigo="IND_21", row=41, numero_label="Indicador 21",
        descricao="Brasileiros que retornaram ao Brasil para o Centro",
        tipo="INT", base_2024=None, base_2025=_d(0), meta_total=None,
        fonte_primaria="MANUAL", fonte_ref="MANUAL",
        fonte_descricao="Input manual Master/Admin (herda mês anterior)",
        default_outubro_2026=_d(0),
    ),
    IndicadorSpec(
        codigo="IND_22", row=42, numero_label="Indicador 22",
        descricao="Estrangeiros que vieram ao Brasil por conta do Centro",
        tipo="INT", base_2024=None, base_2025=_d(1), meta_total=None,
        fonte_primaria="MANUAL", fonte_ref="MANUAL",
        fonte_descricao="Input manual Master/Admin (herda mês anterior)",
        default_outubro_2026=_d(0),
    ),
)

INDICADORES_POR_CODIGO = {spec.codigo: spec for spec in INDICADORES_PREVIA}
INDICADORES_POR_ROW = {spec.row: spec for spec in INDICADORES_PREVIA}

EIXOS_KANBAN_CONTADORES = (
    ("Ações Estratégicas", 3),
    ("PEO-CC", 4),
    ("Execução Financeira", 5),
    ("Projetos de PD&I e Formação", 6),
    ("Associadas", 7),
    ("Startups", 8),
)


def calcular_previsto_parcial(codigo: str, mes_dados: int) -> Optional[Decimal]:
    """Replica exatamente as fórmulas da coluna J ('Previsto parcial') da planilha oficial."""
    m = Decimal(mes_dados)
    if codigo == "IND_02":
        t = BASE_METAS_TEC["tec_5"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(18)))
    if codigo == "IND_03":
        t = BASE_METAS_TEC["tec_3"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(18)))
    if codigo == "IND_06":
        f = BASE_METAS_FIN["fin_5"]["E"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_07":
        f = BASE_METAS_FIN["fin_5"]["AT"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_08":
        f = BASE_METAS_FIN["fin_5"]["OF"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_10":
        return (
            calcular_previsto_parcial("IND_10_AFCCT", mes_dados)
            + calcular_previsto_parcial("IND_10_FCRH", mes_dados)
            + calcular_previsto_parcial("IND_10_ACS", mes_dados)
            + calcular_previsto_parcial("IND_06", mes_dados)
        )
    if codigo == "IND_10_AFCCT":
        f = BASE_METAS_FIN["fin_1"]["E"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_10_FCRH":
        f = BASE_METAS_FIN["fin_2"]["E"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_10_ACS":
        f = BASE_METAS_FIN["fin_4"]["E"]
        return f[1] + f[2] + f[3] * (m / Decimal(12))
    if codigo == "IND_12":
        # Soma OF: fin_1(y1,y2) + fin_2(y1,y2) + fin_3(y1,y2) + fin_4(y1) + fin_5(y1,y2)
        # + (fin_1..fin_5 y3) * m/12  — espelha exatamente a fórmula da célula J28
        fixo = (
            BASE_METAS_FIN["fin_1"]["OF"][1] + BASE_METAS_FIN["fin_1"]["OF"][2]
            + BASE_METAS_FIN["fin_2"]["OF"][1] + BASE_METAS_FIN["fin_2"]["OF"][2]
            + BASE_METAS_FIN["fin_3"]["OF"][1] + BASE_METAS_FIN["fin_3"]["OF"][2]
            + BASE_METAS_FIN["fin_4"]["OF"][1]
            + BASE_METAS_FIN["fin_5"]["OF"][1] + BASE_METAS_FIN["fin_5"]["OF"][2]
        )
        ano3 = sum(BASE_METAS_FIN[f"fin_{i}"]["OF"][3] for i in range(1, 6))
        return fixo + ano3 * (m / Decimal(12))
    if codigo == "IND_14":
        fixo = sum(
            BASE_METAS_FIN[f"fin_{i}"]["AT"][1] + BASE_METAS_FIN[f"fin_{i}"]["AT"][2]
            for i in range(1, 6)
        )
        ano3 = sum(BASE_METAS_FIN[f"fin_{i}"]["AT"][3] for i in range(1, 6))
        return fixo + ano3 * (m / Decimal(12))
    if codigo == "IND_15":
        t = BASE_METAS_TEC["tec_9"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(12)))
    if codigo == "IND_16":
        t = BASE_METAS_TEC["tec_8"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(12)))
    if codigo == "IND_17":
        t = BASE_METAS_TEC["tec_1"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(12)))
    if codigo == "IND_18":
        t = BASE_METAS_TEC["tec_6"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(12)))
    if codigo == "IND_20_TOTAL":
        t = BASE_METAS_TEC["tec_7"]
        return _roundup_int(t[1] + t[2] + t[3] * (m / Decimal(18)))
    return None
