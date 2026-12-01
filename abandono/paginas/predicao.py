"""Simulador: perfil do aluno à esquerda, resultado ao vivo à direita (fixo na rolagem)."""
import reflex as rx

from abandono.componentes.layout import NAVY, cartao, chip, container, hero, pagina_base, titulo_cartao
from abandono.estado import VERDE, VERMELHO, EstadoPredicao as E, rotulo_limiar
from abandono.estado_explicacao import inteiro, metricas, num
from nucleo.predicao import ESCOLARIDADES, FAIXAS, LIMIARES, PROFISSOES, RESPONDEU, STATUS_FORMULARIO, UFS


def _rotulo(texto: str, valor=None) -> rx.Component:
    return rx.hstack(
        rx.text(texto, size="2", weight="medium", color=rx.color("gray", 12)),
        rx.spacer(),
        *([rx.text(valor, size="2", weight="bold", color=NAVY, font_variant_numeric="tabular-nums")]
          if valor is not None else []),
        width="100%", align="center",
    )


def _select(rotulo: str, campo: str, opcoes: list[str], valor) -> rx.Component:
    return rx.vstack(
        _rotulo(rotulo),
        rx.select(opcoes, value=valor, on_change=lambda v: E.definir_texto(campo, v), width="100%", size="3",
                  radius="large"),
        spacing="2", width="100%",
    )


def _slider(rotulo: str, campo: str, feature: str, valor, texto=None) -> rx.Component:
    lo, hi, passo = FAIXAS[feature]
    return rx.vstack(
        _rotulo(rotulo, texto if texto is not None else valor),
        rx.slider(min=lo, max=hi, step=passo, value=[valor], on_change=lambda v: E.definir_numero(campo, v),
                  width="100%", size="2", aria_label=rotulo),
        rx.hstack(rx.text(str(lo).replace(".", ","), size="1", color=rx.color("gray", 9)), rx.spacer(),
                  rx.text(str(hi).replace(".", ","), size="1", color=rx.color("gray", 9)), width="100%"),
        spacing="2", width="100%",
    )


def _grade(*filhos, colunas="3") -> rx.Component:
    return rx.grid(*filhos, columns=rx.breakpoints(initial="1", sm="2", lg=colunas), gap="20px", width="100%")


def formulario() -> rx.Component:
    return rx.vstack(
        cartao(
            titulo_cartao("briefcase", "Perfil profissional", "Escolaridade, UF de acesso e profissão"),
            _grade(
                _select("Escolaridade", "escolaridade", ESCOLARIDADES, E.escolaridade),
                _select("UF de acesso", "uf", UFS, E.uf),
                _select("Profissão", "profissao", PROFISSOES, E.profissao),
            ),
        ),
        cartao(
            titulo_cartao("history", "Histórico na UNA-SUS", "Cursos concluídos e abandonados antes desta matrícula"),
            _grade(
                _slider("Conclusões (total)", "hist_total_conclusoes", "hist_total_conclusoes",
                        E.hist_total_conclusoes),
                _slider("Conclusões (12 meses)", "hist_12m_conclusoes", "hist_12m_conclusoes", E.hist_12m_conclusoes),
                _slider("Abandonos (total)", "hist_total_abandonos", "hist_total_abandonos", E.hist_total_abandonos),
            ),
        ),
        cartao(
            titulo_cartao("calendar-clock", "Curso atual", "Tempo de matrícula e formulário inicial"),
            rx.vstack(
                _slider("Dias desde o ingresso", "dias_desde_ingresso", "matricula_ingresso_inicio_dias",
                        E.dias_desde_ingresso),
                rx.vstack(
                    _rotulo("Formulário inicial"),
                    rx.segmented_control.root(
                        *[rx.segmented_control.item(s, value=s) for s in STATUS_FORMULARIO],
                        value=E.status_formulario, on_change=lambda v: E.definir_texto("status_formulario", v),
                        width="100%", size="2", radius="large",
                    ),
                    spacing="2", width="100%",
                ),
                rx.cond(
                    E.respondeu,
                    _slider("Q03: nível de conhecimento (0 a 10)", "q03",
                            "form_inicial_atual_q03_nivel_conhecimento", E.q03, E.q03_texto),
                    rx.callout("Sem resposta ao formulário: a Q03 entra no modelo como 0.", icon="info",
                               color_scheme="gray", variant="surface", size="1", width="100%"),
                ),
                spacing="5", width="100%",
            ),
        ),
        rx.button(rx.icon("rotate-ccw", size=15), "Restaurar valores padrão", on_click=E.nova_simulacao,
                  variant="ghost", color_scheme="gray", size="2", align_self="start"),
        rx.cond(E.erro != "", rx.callout(E.erro, icon="triangle-alert", color_scheme="red", width="100%")),
        spacing="4", width="100%",
    )


def _medidor() -> rx.Component:
    return rx.center(
        rx.center(
            rx.vstack(
                rx.text(E.texto_prob_abandono, size="8", weight="bold", color=E.cor_risco, class_name="titulo",
                        font_variant_numeric="tabular-nums", line_height="1"),
                rx.text("de chance de abandono", size="1", color=rx.color("gray", 10)),
                spacing="1", align="center",
            ),
            width="148px", height="148px", border_radius="50%", background="white",
        ),
        width="176px", height="176px", border_radius="50%", background=E.anel,
        aria_label="Probabilidade de abandono", role="img", transition="background 0.3s",
    )


def _regua() -> rx.Component:
    """Régua 0 a 100% com a probabilidade e o limiar de alerta."""
    return rx.vstack(
        rx.box(
            rx.box(height="100%", width=E.largura_abandono, background=E.cor_risco, border_radius="999px",
                   transition="width 0.3s"),
            rx.box(position="absolute", left=E.limiar_pct, top="-5px", bottom="-5px", width="2px",
                   background=NAVY, border_radius="2px"),
            position="relative", height="10px", width="100%", background="#e8ebf3", border_radius="999px",
        ),
        rx.hstack(rx.text("0%", size="1", color=rx.color("gray", 9)), rx.spacer(),
                  rx.text("limiar ", E.limiar_pct, size="1", color=NAVY, weight="medium"), rx.spacer(),
                  rx.text("100%", size="1", color=rx.color("gray", 9)), width="100%"),
        spacing="1", width="100%",
    )


def _linha_shap(b) -> rx.Component:
    return rx.vstack(
        rx.hstack(rx.text(b["rotulo"], size="1", weight="medium"), rx.spacer(),
                  rx.text(b["texto"], size="1", color=rx.color("gray", 10), font_family="monospace"), width="100%"),
        rx.box(
            rx.box(position="absolute", left="50%", top="-2px", bottom="-2px", width="1px",
                   background=rx.color("gray", 7)),
            rx.box(position="absolute", left=b["esquerda"], width=b["largura"], top="0", bottom="0",
                   background=b["cor"], border_radius="999px"),
            position="relative", height="8px", width="100%", background="#f0f2f7", border_radius="999px",
        ),
        spacing="1", width="100%",
    )


def painel_resultado() -> rx.Component:
    return cartao(
        rx.vstack(
            rx.hstack(
                rx.text("Resultado", size="3", weight="bold", class_name="titulo"),
                rx.spacer(),
                rx.badge(rx.cond(E.alerta, rx.icon("bell-ring", size=13), rx.icon("circle-check", size=13)), E.rotulo_alerta,
                         color_scheme=rx.cond(E.alerta, "red", "green"), radius="full", size="2"),
                width="100%", align="center",
            ),
            _medidor(),
            _regua(),
            rx.vstack(
                rx.text("Limiar de alerta", size="1", weight="medium", color=rx.color("gray", 11)),
                rx.segmented_control.root(
                    *[rx.segmented_control.item(rotulo_limiar(k).split(" · ")[0], value=k) for k in LIMIARES],
                    value=E.limiar_chave, on_change=lambda v: E.definir_texto("limiar_chave", v),
                    width="100%", size="1", radius="large",
                ),
                rx.text("0,30 triagem ampla · 0,50 padrão · 0,70 mais precisão", size="1", color=rx.color("gray", 9)),
                spacing="2", width="100%",
            ),
            rx.text(E.resumo, size="2", color=rx.color("gray", 11)),
            rx.separator(width="100%"),
            rx.vstack(
                rx.text("O que pesou nesta estimativa", size="2", weight="bold"),
                rx.hstack(
                    rx.hstack(rx.box(width="8px", height="8px", border_radius="50%", background=VERMELHO),
                              rx.text("aumenta o risco", size="1", color=rx.color("gray", 10)), spacing="1",
                              align="center"),
                    rx.hstack(rx.box(width="8px", height="8px", border_radius="50%", background=VERDE),
                              rx.text("reduz o risco", size="1", color=rx.color("gray", 10)), spacing="1",
                              align="center"),
                    spacing="4",
                ),
                rx.vstack(rx.foreach(E.barras, _linha_shap), spacing="3", width="100%"),
                rx.text("Valores SHAP do modelo (log-odds de conclusão): servem para comparar o peso das variáveis "
                        "nesta simulação, não são probabilidades.", size="1", color=rx.color("gray", 9)),
                spacing="3", width="100%",
            ),
            rx.accordion.root(
                rx.accordion.item(header=rx.text("Dados enviados ao modelo", size="2", weight="medium"),
                                  content=rx.code_block(E.dados_enviados, language="json", width="100%",
                                                        font_size="12px")),
                collapsible=True, type="single", variant="ghost", width="100%",
            ),
            spacing="4", width="100%", align="center",
        ),
        position=["static", "static", "sticky"], top="88px",
    )


def barra_movel() -> rx.Component:
    """No celular, o resultado fica visível numa barra fixa embaixo."""
    return rx.box(
        rx.hstack(
            rx.vstack(rx.text("Chance de abandono", size="1", color=rx.color("gray", 10)),
                      rx.text(E.texto_prob_abandono, size="5", weight="bold", color=E.cor_risco), spacing="0"),
            rx.spacer(),
            rx.badge(E.rotulo_alerta, color_scheme=rx.cond(E.alerta, "red", "green"), radius="full", size="2"),
            align="center", width="100%",
        ),
        display=["block", "block", "none"], position="fixed", bottom="0", left="0", right="0", z_index="60",
        padding="10px 16px", background="rgba(255,255,255,0.95)", backdrop_filter="blur(8px)",
        border_top=f"1px solid {rx.color('gray', 5)}",
    )


def pagina_predicao() -> rx.Component:
    r = metricas()["resumo"]
    return pagina_base(
        "predicao",
        hero("Simulador", "Qual o risco de este aluno abandonar o curso?",
             "Preencha o perfil da matrícula e veja a estimativa do modelo na hora, com os fatores que mais pesaram. "
             "Use como apoio para priorizar ações de retenção.",
             rx.flex(chip("database", f"{inteiro(r['n'])} matrículas na validação"),
                     chip("activity", f"AUC {num(r['auc'], 2)}"),
                     chip("cpu", "CatBoost · 9 variáveis"), wrap="wrap", gap="8px", margin_top="6px")),
        container(
            rx.grid(
                formulario(),
                painel_resultado(),
                columns=rx.breakpoints(initial="1", md="1", lg="minmax(0, 1.55fr) minmax(340px, 1fr)"),
                gap="20px", width="100%", align_items="start",
            ),
            margin_top="-20px", position="relative",
        ),
        barra_movel(),
    )
