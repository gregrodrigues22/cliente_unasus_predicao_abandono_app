"""Tela de explicação: textos do legado (com as correções de docs/decisoes.md) e
gráficos a partir de assets/metricas_explicacao.json, só com agregados."""
import reflex as rx

from abandono.componentes.layout import NAVY, TEAL, cartao, chip, container, hero, pagina_base, titulo_cartao
from abandono.estado_explicacao import (
    OTIMIZACOES, EstadoExplicacao as E, inteiro, limiares_publicados, metricas, num, opcoes_grupo,
)
from nucleo.predicao import FEATURES, ROTULOS, metadados

AZUL = "#1f4fd8"
CINZA = "#8b8d98"


def _md(texto: str) -> rx.Component:
    return rx.markdown(texto, width="100%")


TEXTO_CONTEXTO = """
A evasão reduz o impacto das ações formativas e encarece a política pública. Aqui estimamos a
**probabilidade de abandono do curso (classe 0)** e, complementarmente, a **probabilidade de conclusão
(classe 1 = 1 − probabilidade de abandono)**, para **apoiar ações de retenção** (mensagens, tutoria,
flexibilização de prazos etc.).
"""

TEXTO_SUBSTITUTOS = """
Regras fixas e indicadores isolados (por exemplo, dias desde o ingresso ou histórico de conclusões) ajudam,
mas não capturam **relações não lineares** nem **interações** entre variáveis, o que gera muitos falsos
positivos e falsos negativos.
"""

TEXTO_SOLUCAO = """
Treinamos um **CatBoost Classifier** com **9 variáveis** selecionadas por desempenho e estabilidade.
O modelo devolve as probabilidades das duas classes; esta aplicação apresenta tudo em termos de
**probabilidade de abandono**. Variáveis finais (ordem do treino):
""" + "\n".join(f"- {ROTULOS[f]} (`{f}`)" for f in FEATURES)

TEXTO_METODOLOGIA = """
1. **Validação cruzada** com predições fora da dobra (OOF) para estimar a generalização.
2. **Seleção de variáveis** por estabilidade e desempenho.
3. **Treino** do CatBoost com as variáveis categóricas tratadas nativamente.
4. **Avaliação OOF**: ROC/AUC, PR/AP, matriz de confusão e relatório no **limiar escolhido**, calibração por decil.
5. **Interpretação**: valores **SHAP** da simulação, na tela de predição.

As métricas abaixo vêm das predições OOF da validação cruzada e descrevem o procedimento de modelagem.
O modelo publicado (474 árvores, parada antecipada) foi ajustado à parte; o desempenho dele em produção deve
ser acompanhado com dados novos.
"""

TEXTO_INTERPRETAR = """
- **ROC/AUC**: separação entre **abandono** e **conclusão** em todos os limiares.
- **PR/AP**: precisão e recall para a classe **abandono**, útil quando as classes são desbalanceadas.
- **Matriz de confusão**: no **limiar atual**, mostra acertos e erros; ajuste o limiar à capacidade de intervenção.
- **Relatório**: precisão, recall e F1 por classe.
- **Calibração**: em cada decil de risco, compara a probabilidade média prevista com a taxa de abandono observada.
- **SHAP** (na tela de predição): valores **negativos** empurram para o **abandono**; **positivos**, para a
  **conclusão**.
"""

TEXTO_BOAS_PRATICAS = """
- Defina **limiares operacionais** (por exemplo, alerta se a probabilidade de abandono for ≥ 0,55) conforme o
  **custo e o benefício** das ações.
- Monitore as **métricas por subgrupos** (UF, profissão, escolaridade) para equidade.
- **Recalibre ou retreine** periodicamente (sazonalidade, mudança de público).
- O desempenho aqui é **OOF**; avalie também em produção. Os resultados são **probabilísticos**, não determinísticos.
"""


def _bloco(icone: str, titulo: str, texto: str) -> rx.Component:
    return cartao(titulo_cartao(icone, titulo), _md(texto))


def _textos() -> rx.Component:
    return rx.grid(
        _bloco("target", "Contexto e motivação", TEXTO_CONTEXTO),
        _bloco("scale", "Substitutos e abordagens tradicionais", TEXTO_SUBSTITUTOS),
        _bloco("cpu", "Solução proposta", TEXTO_SOLUCAO),
        _bloco("flask-conical", "Metodologia (resumo)", TEXTO_METODOLOGIA),
        _bloco("chart-line", "Como interpretar os gráficos", TEXTO_INTERPRETAR),
        _bloco("shield-check", "Boas práticas e limitações", TEXTO_BOAS_PRATICAS),
        columns=rx.breakpoints(initial="1", md="2"), gap="16px", width="100%",
    )


def _metrica(titulo: str, valor, ajuda: str | None = None) -> rx.Component:
    return cartao(rx.vstack(
        rx.text(titulo, size="1", weight="medium", color=rx.color("gray", 10), text_transform="uppercase",
                letter_spacing="0.04em"),
        rx.text(valor, size="7", weight="bold", class_name="titulo", color=NAVY, font_variant_numeric="tabular-nums"),
        *([rx.text(ajuda, size="1", color=rx.color("gray", 9))] if ajuda else []),
        spacing="1"), padding="16px")


def _metadados() -> rx.Component:
    meta = metadados()
    criado = meta.get("created_at", "n/d")
    if len(criado) == 15 and criado[8] == "-":  # 20250921-105348
        criado = f"{criado[6:8]}/{criado[4:6]}/{criado[:4]} {criado[9:11]}:{criado[11:13]}"
    params = "\n".join(f"{k}: {v}" for k, v in meta.get("params", {}).items())
    return rx.vstack(
        rx.grid(_metrica("Criado em", criado), _metrica("CatBoost", meta.get("catboost_version", "n/d")),
                _metrica("Nº de variáveis", str(len(FEATURES))),
                columns=rx.breakpoints(initial="1", sm="3"), spacing="3", width="100%"),
        rx.accordion.root(rx.accordion.item(
            header=rx.text("Parâmetros e variáveis do treino", size="2", weight="medium"),
            content=rx.grid(
                rx.code_block(params, language="yaml", width="100%"),
                rx.vstack(rx.text("Variáveis (ordem):", weight="bold", size="2"),
                          *[rx.text(f"{i}. {f}", size="1", font_family="monospace") for i, f in enumerate(FEATURES, 1)],
                          rx.text("Categóricas:", weight="bold", size="2", margin_top="6px"),
                          rx.text(", ".join(meta.get("cat_features", [])), size="1", font_family="monospace"),
                          spacing="1"),
                columns=rx.breakpoints(initial="1", md="2"), spacing="4"),
        ), collapsible=True, type="single", variant="outline", width="100%"),
        spacing="3", width="100%",
    )


def _grafico_linha(dados: list[dict], x: str, y: str, nome_y: str, rotulo_x: str, rotulo_y: str,
                   diagonal: str | None = None, pontos: bool = False) -> rx.Component:
    series = [rx.recharts.line(data_key=y, name=nome_y, stroke=AZUL, stroke_width=2,
                               dot=pontos, is_animation_active=False)]
    if diagonal:
        series.append(rx.recharts.line(data_key=diagonal, name="Referência", stroke=CINZA, stroke_dasharray="5 5",
                                       dot=False, is_animation_active=False))
    return rx.recharts.line_chart(
        rx.recharts.cartesian_grid(stroke_dasharray="3 3"),
        *series,
        rx.recharts.x_axis(data_key=x, type_="number", domain=[0, 1], tick_count=6,
                           label={"value": rotulo_x, "position": "insideBottom", "offset": -4}),
        rx.recharts.y_axis(type_="number", domain=[0, 1], tick_count=6,
                           label={"value": rotulo_y, "angle": -90, "position": "insideLeft"}),
        rx.recharts.tooltip(),
        rx.recharts.legend(vertical_align="top"),
        data=dados, width="100%", height=320, margin={"bottom": 16, "left": 8, "right": 8},
    )


def _desempenho() -> rx.Component:
    m = metricas()
    r = m["resumo"]
    roc = [{**p, "aleatorio": p["fpr"]} for p in m["roc"]]
    return rx.vstack(
        rx.grid(
            cartao(titulo_cartao("chart-spline", "Curva ROC", f"AUC = {num(r['auc'])}"),
                   _grafico_linha(roc, "fpr", "tpr", "ROC", "Falsos positivos (FPR)",
                                  "Verdadeiros positivos (TPR)", diagonal="aleatorio")),
            cartao(titulo_cartao("crosshair", "Precisão × recall do abandono", f"AP = {num(r['ap'])}"),
                   _grafico_linha(m["pr"], "recall", "precisao", "PR", "Recall (abandono)", "Precisão (abandono)")),
            columns=rx.breakpoints(initial="1", md="2"), spacing="4", width="100%",
        ),
        rx.text(f"Base da avaliação: {inteiro(r['n'])} matrículas, {inteiro(r['abandonos'])} abandonos. "
                f"Fonte: {m.get('fonte', 'OOF')}.", size="1", color=rx.color("gray", 10)),
        spacing="3", width="100%",
    )


def _tabela(cabecalhos: list[str], linhas, campos: list[str]) -> rx.Component:
    return rx.table.root(
        rx.table.header(rx.table.row(*[rx.table.column_header_cell(c) for c in cabecalhos])),
        rx.table.body(
            *([rx.table.row(*[rx.table.cell(l[c]) for c in campos]) for l in linhas] if isinstance(linhas, list)
              else [rx.foreach(linhas, lambda l: rx.table.row(*[rx.table.cell(l[c]) for c in campos]))])),
        variant="surface", size="1", width="100%",
    )


def _celula(rotulo, valor, cor: str) -> rx.Component:
    return rx.vstack(rx.text(rotulo, size="1", color=rx.color("gray", 11)),
                     rx.text(valor, size="6", weight="bold", class_name="titulo", font_variant_numeric="tabular-nums"),
                     spacing="1", padding="14px", border_radius="12px", background=cor, width="100%")


def _linha_matriz(l) -> rx.Component:
    return rx.fragment(
        rx.center(rx.text(l["real"], size="2", weight="medium"), justify="start"),
        rx.cond(l["real"] == "Real: abandono",
                _celula("acerto: alerta correto", l["prev_abandono"], "rgba(0,168,126,0.12)"),
                _celula("falso alarme", l["prev_abandono"], "rgba(217,58,74,0.10)")),
        rx.cond(l["real"] == "Real: abandono",
                _celula("abandono não sinalizado", l["prev_conclusao"], "rgba(217,58,74,0.10)"),
                _celula("acerto: sem alerta", l["prev_conclusao"], "rgba(0,168,126,0.12)")),
    )


def _limiar() -> rx.Component:
    return rx.vstack(
        titulo_cartao("sliders-horizontal", "Escolha do limiar de alerta",
                      "Alerta quando P(abandono) ≥ limiar. Ajuste à capacidade de acompanhar os alunos sinalizados."),
        rx.grid(
            rx.vstack(rx.hstack(rx.text("Limiar manual", size="2", weight="medium"), rx.spacer(),
                                rx.text(E.texto_limiar_manual, size="2", weight="bold", color=NAVY), width="100%"),
                      rx.slider(min=min(limiares_publicados()), max=max(limiares_publicados()), step=0.05,
                                value=[E.limiar_manual], on_change=E.definir_limiar, aria_label="Limiar manual"),
                      spacing="2", width="100%"),
            rx.vstack(rx.text("Otimizar limiar para", size="2", weight="medium"),
                      rx.select(OTIMIZACOES, value=E.otimizacao, on_change=E.definir_otimizacao, width="100%"),
                      spacing="2", width="100%"),
            rx.vstack(rx.text("Usar o sugerido", size="2", weight="medium"),
                      rx.checkbox(E.texto_sugerido, checked=E.usar_sugerido, on_change=E.definir_sugerido),
                      spacing="2", width="100%"),
            columns=rx.breakpoints(initial="1", md="3"), gap="20px", width="100%",
        ),
        rx.callout(E.texto_limiar, icon="info", size="1", color_scheme="blue", variant="surface", width="100%"),
        rx.hstack(rx.text("Matriz de confusão", size="3", weight="bold", class_name="titulo"),
                  rx.badge("acurácia ", E.acuracia, radius="full", variant="soft"), rx.spacer(),
                  rx.checkbox("Percentual por linha", checked=E.normalizar, on_change=E.definir_normalizar),
                  width="100%", wrap="wrap", align="center", margin_top="8px"),
        rx.grid(
            rx.box(),
            rx.text("Previsto: abandono (alerta)", size="1", weight="bold", color=rx.color("gray", 11)),
            rx.text("Previsto: conclusão", size="1", weight="bold", color=rx.color("gray", 11)),
            rx.foreach(E.matriz, _linha_matriz),
            columns="minmax(90px, 0.6fr) 1fr 1fr", gap="10px", width="100%", align_items="center",
        ),
        rx.text("Relatório por classe", size="3", weight="bold", class_name="titulo", margin_top="8px"),
        _tabela(["Classe", "Precisão", "Recall", "F1", "Suporte"], E.relatorio,
                ["classe", "precisao", "recall", "f1", "suporte"]),
        spacing="3", width="100%",
    )


def _decis_e_calibracao() -> rx.Component:
    m = metricas()
    decis = [{"decil": f"{d['decil']}", "n": inteiro(d["n"]),
              "p_media": num(d["p_media"]), "taxa": num(d["taxa_observada"]), "lift": num(d["lift"], 2)}
             for d in m["decis"]]
    calib = sorted(({"p_media": d["p_media"], "taxa_observada": d["taxa_observada"], "perfeito": d["p_media"]}
                    for d in m["decis"]), key=lambda d: d["p_media"])
    hist = [{"faixa": f"{num(h['de'], 2)} a {num(h['ate'], 2)}", "n": h["n"]} for h in m["histograma"]]
    suprimidas = sum(h["suprimido"] for h in m["histograma"])
    return rx.vstack(
        rx.grid(
            cartao(titulo_cartao("git-compare", "Calibração por decil", "Previsto × observado; a diagonal é o ideal"),
                   _grafico_linha(calib, "p_media", "taxa_observada", "Observado", "P(abandono) média no decil",
                                  "Taxa de abandono observada", diagonal="perfeito", pontos=True)),
            cartao(titulo_cartao("chart-column", "Distribuição das probabilidades", "Matrículas por faixa de P(abandono)"),
                   rx.recharts.bar_chart(
                       rx.recharts.cartesian_grid(stroke_dasharray="3 3"),
                       rx.recharts.bar(data_key="n", name="Matrículas", fill=AZUL, is_animation_active=False),
                       rx.recharts.x_axis(data_key="faixa", interval=3, tick={"fontSize": 11}),
                       rx.recharts.y_axis(), rx.recharts.tooltip(),
                       data=hist, width="100%", height=320),
                   *([rx.text(f"{suprimidas} faixa(s) suprimida(s) (sem barra): menos de 10 matrículas, ou suprimida(s) para que "
                              "nenhuma faixa pequena possa ser deduzida do total.",
                              size="1", color=rx.color("gray", 10))] if suprimidas else [])),
            columns=rx.breakpoints(initial="1", md="2"), spacing="4", width="100%",
        ),
        cartao(titulo_cartao("layers", "Decis de risco", "Do maior para o menor risco; lift = taxa do decil ÷ taxa geral"),
               _tabela(["Decil", "Matrículas", "P(abandono) média", "Taxa de abandono", "Lift"], decis,
                       ["decil", "n", "p_media", "taxa", "lift"])),
        spacing="4", width="100%",
    )


def _grupos() -> rx.Component:
    opcoes = list(opcoes_grupo())
    if not opcoes:
        return rx.callout("As métricas publicadas não trazem colunas de UF, escolaridade ou profissão.",
                          icon="info", color_scheme="gray", width="100%")
    return rx.vstack(
        rx.select(opcoes, value=E.grupo_rotulo, on_change=E.definir_grupo, width=["100%", "320px"]),
        _tabela(["Grupo", "Matrículas", "Taxa de abandono observada", "P(abandono) média prevista"],
                E.linhas_grupo, ["grupo", "n", "taxa", "p_media"]),
        rx.text(f"Grupos com menos de {metricas()['n_min_grupo']} matrículas aparecem como \"suprimido\". Se a soma "
                "dos suprimidos ainda for pequena, o menor grupo seguinte também é suprimido, para que nenhum grupo "
                "pequeno possa ser deduzido por subtração do total.", size="1", color=rx.color("gray", 10)),
        spacing="3", width="100%",
    )


def _aba(titulo: str, *conteudo: rx.Component) -> rx.Component:
    return rx.tabs.content(rx.vstack(*conteudo, spacing="4", width="100%", padding_top="16px"), value=titulo)


def pagina_explicacao() -> rx.Component:
    m = metricas()
    r = m["resumo"]
    abas = ["Desempenho", "Limiar de decisão", "Calibração", "Subgrupos", "Metodologia"]
    return pagina_base(
        "explicacao",
        hero("O modelo", "Como o modelo estima o risco de abandono",
             "Desempenho medido em validação cruzada, escolha do limiar de alerta, calibração e resultados por "
             "subgrupo. Tudo calculado a partir de agregados: nenhum dado individual de aluno aparece aqui.",
             rx.flex(chip("database", f"{inteiro(r['n'])} matrículas"), chip("cpu", "CatBoost · 9 variáveis"),
                     chip("shield-check", f"grupos com menos de {m['n_min_grupo']} alunos suprimidos"),
                     wrap="wrap", gap="8px", margin_top="6px")),
        container(
            rx.grid(
                _metrica("AUC", num(r["auc"]), "separação entre abandono e conclusão"),
                _metrica("AP do abandono", num(r["ap"]), "precisão média na curva PR"),
                _metrica("Taxa de abandono", f"{num(100 * r['prevalencia_abandono'], 1)}%",
                         f"{inteiro(r['abandonos'])} de {inteiro(r['n'])}"),
                _metrica("Limiar de Youden", num(m["limiares_otimos"]["Youden (TPR - FPR)"], 2),
                         "melhor equilíbrio TPR × FPR"),
                columns=rx.breakpoints(initial="2", md="4"), gap="12px", width="100%",
            ),
            rx.tabs.root(
                rx.tabs.list(*[rx.tabs.trigger(a, value=a) for a in abas], size="2", overflow_x="auto",
                             overflow_y="hidden", white_space="nowrap"),
                _aba("Desempenho", _desempenho()),
                _aba("Limiar de decisão", cartao(_limiar())),
                _aba("Calibração", _decis_e_calibracao()),
                _aba("Subgrupos", cartao(titulo_cartao("users", "Resultados por subgrupo",
                                                      "Equidade e operação: compare a taxa observada com a prevista"),
                                         _grupos())),
                _aba("Metodologia", _textos(), cartao(titulo_cartao("settings-2", "Metadados do modelo"),
                                                      _metadados())),
                default_value="Desempenho", width="100%", margin_top="20px",
            ),
            margin_top="-20px", position="relative",
        ),
    )
