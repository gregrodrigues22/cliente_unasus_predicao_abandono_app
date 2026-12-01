"""Layout comum: barra superior fixa, cabeçalho com indicadores, cartões e rodapé."""
import reflex as rx

AVISO = "Apoio à decisão. O resultado é probabilístico e não substitui o acompanhamento do aluno."
NAVY = "#01017b"       # azul da identidade da UNA-SUS (fundo do logo)
TEAL = "#00a87e"       # verde dos arcos da identidade
FONTES = ("https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800"
          "&family=Inter:wght@400;500;600;700&display=swap")
LARGURA_MAX = "1240px"


def container(*filhos, **props) -> rx.Component:
    return rx.box(*filhos, max_width=LARGURA_MAX, margin_x="auto", padding_x=["16px", "24px", "32px"],
                  width="100%", **props)


def _aba(texto: str, href: str, ativo: bool) -> rx.Component:
    return rx.link(
        texto, href=href, underline="none", size="2", weight="medium",
        padding=["6px 10px", "8px 14px"], border_radius="999px", white_space="nowrap",
        color=NAVY if ativo else rx.color("gray", 11),
        background=rx.color("accent", 3) if ativo else "transparent",
        _hover={"background": rx.color("gray", 3), "color": NAVY},
    )


def navbar(pagina: str) -> rx.Component:
    return rx.box(
        container(
            rx.hstack(
                rx.link(
                    rx.hstack(
                        rx.image(src="/unasus_simbolo.png", width="34px", height="34px", border_radius="9px",
                                 alt="UNA-SUS"),
                        rx.vstack(
                            rx.text("Risco de abandono", size="3", weight="bold", color=NAVY, class_name="titulo",
                                    line_height="1.1", white_space="nowrap"),
                            rx.text("UNA-SUS · apoio à retenção", size="1", color=rx.color("gray", 10),
                                    display=["none", "block"]),
                            spacing="0", display=["none", "flex"],
                        ),
                        spacing="3", align="center",
                    ),
                    href="/", underline="none",
                ),
                rx.spacer(),
                rx.hstack(
                    _aba("Simulador", "/", pagina == "predicao"),
                    _aba("O modelo", "/explicacao", pagina == "explicacao"),
                    spacing="1", padding="4px", border_radius="999px", background=rx.color("gray", 2),
                    border=f"1px solid {rx.color('gray', 4)}",
                ),
                align="center", height="64px",
            ),
        ),
        position="sticky", top="0", z_index="50",
        background="rgba(255,255,255,0.85)", backdrop_filter="blur(10px)",
        border_bottom=f"1px solid {rx.color('gray', 4)}",
    )


def hero(rotulo: str, titulo: str, subtitulo: str, *extra: rx.Component) -> rx.Component:
    return rx.box(
        container(
            rx.vstack(
                rx.badge(rotulo, variant="surface", radius="full", size="2",
                         background="rgba(255,255,255,0.10)", color="white", border="1px solid rgba(255,255,255,0.25)"),
                rx.heading(titulo, as_="h1", class_name="titulo", size=rx.breakpoints(initial="7", md="8"),
                           color="white", weight="bold", max_width="760px"),
                rx.text(subtitulo, color="rgba(255,255,255,0.80)", size=rx.breakpoints(initial="2", md="3"),
                        max_width="680px"),
                *extra,
                spacing="3", align="start",
            ),
            padding_top=["28px", "40px"], padding_bottom=["32px", "44px"],
        ),
        background=f"radial-gradient(1200px 400px at 100% 0%, rgba(0,168,126,0.35), transparent 60%), "
                   f"linear-gradient(120deg, {NAVY} 0%, #0b1f8f 55%, #0f3a9e 100%)",
    )


def chip(icone: str, texto) -> rx.Component:
    return rx.hstack(
        rx.icon(icone, size=14, color="#7ee0c3"),
        rx.text(texto, size="1", color="white", weight="medium"),
        spacing="2", align="center", padding="6px 12px", border_radius="999px",
        background="rgba(255,255,255,0.08)", border="1px solid rgba(255,255,255,0.18)",
    )


def cartao(*filhos, **props) -> rx.Component:
    padrao = dict(width="100%", padding=["16px", "20px"], border_radius="16px", background="white",
                  border=f"1px solid {rx.color('gray', 4)}", box_shadow="0 1px 2px rgba(16,24,40,0.04)")
    padrao.update(props)
    return rx.box(*filhos, **padrao)


def titulo_cartao(icone: str, titulo: str, descricao: str | None = None) -> rx.Component:
    return rx.hstack(
        rx.center(rx.icon(icone, size=16, color=NAVY), width="32px", height="32px", border_radius="10px",
                  background=rx.color("accent", 3), flex_shrink="0"),
        rx.vstack(
            rx.text(titulo, size="3", weight="bold", class_name="titulo"),
            *([rx.text(descricao, size="1", color=rx.color("gray", 10))] if descricao else []),
            spacing="0",
        ),
        spacing="3", align="center", margin_bottom="14px",
    )


def rodape() -> rx.Component:
    return container(
        rx.separator(margin_y="20px"),
        rx.flex(
            rx.text(AVISO, size="1", color=rx.color("gray", 10)),
            rx.text("Modelo CatBoost treinado com dados da UNA-SUS", size="1", color=rx.color("gray", 9)),
            justify="between", gap="8px", direction=rx.breakpoints(initial="column", sm="row"),
        ),
        padding_bottom=["96px", "96px", "32px"],
    )


def pagina_base(pagina: str, *conteudo: rx.Component) -> rx.Component:
    return rx.box(
        navbar(pagina),
        *conteudo,
        rodape(),
        min_height="100vh", background="#f6f7fb",
    )
