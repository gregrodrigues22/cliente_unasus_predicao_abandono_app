"""App Reflex: Predição de Abandono de Curso (UNA-SUS)."""
import reflex as rx

from abandono.componentes.layout import FONTES
from abandono.estado import EstadoPredicao
from abandono.paginas.explicacao import pagina_explicacao
from abandono.paginas.predicao import pagina_predicao
from nucleo.predicao import carregar_modelo

# Carrega o modelo quando o backend sobe, e não no primeiro clique.
carregar_modelo()

app = rx.App(
    stylesheets=[FONTES, "/estilo.css"],
    head_components=[rx.el.link(rel="icon", type="image/png", href="/unasus_simbolo.png")],
)
app.add_page(pagina_predicao, route="/", title="Predição de abandono de curso",
             description="Apoio à decisão para gestores e tutores da UNA-SUS.", on_load=EstadoPredicao.enviar)
app.add_page(pagina_explicacao, route="/explicacao", title="Explicação do modelo",
             description="Desempenho e interpretação do modelo de predição de abandono.")
