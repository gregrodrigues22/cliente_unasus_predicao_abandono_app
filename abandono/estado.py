"""Estado da tela de predição. Toda a lógica numérica fica em nucleo.predicao.

As funções puras deste módulo (textos e barras) são as que a tela usa e são
testadas em tests/test_interface.py.
"""
from __future__ import annotations

import json

import reflex as rx

from nucleo.predicao import (
    FAIXAS, LIMIAR_PADRAO, LIMIARES, RESPONDEU, ROTULOS, Matricula, Resultado, prever,
)

PADRAO = Matricula()
VERMELHO = "#d93a4a"   # empurra para o abandono / alerta
VERDE = "#00a87e"      # empurra para a conclusão / abaixo do limiar


def numero_br(x: float, casas: int = 1) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def pct(p: float, casas: int = 1) -> str:
    """Probabilidade em %, com o arredondamento do legado ({:.1%}) e vírgula decimal."""
    return f"{p:.{casas}%}".replace(".", ",")


def rotulo_limiar(chave: str) -> str:
    """'0.30 (triagem ampla)' -> '0,30 · triagem ampla'."""
    valor, resto = chave.split(" ", 1)
    return f"{valor.replace('.', ',')} · {resto.strip('()')}"


def texto_alerta(r: Resultado) -> str:
    if r.alerta:
        return f"Alerta: risco de abandono = {pct(r.prob_abandono)} ≥ limiar {r.limiar:.0%}"
    return f"Baixo risco de abandono = {pct(r.prob_abandono)} < limiar {r.limiar:.0%}"


def fatores_principais(r: Resultado, n: int = 5) -> list[dict[str, str]]:
    """Os n maiores |SHAP|. SHAP < 0 empurra para o abandono (↑ risco), como no legado."""
    return [{"rotulo": ROTULOS[f], "valor": f"{v:+.3f}".replace(".", ","),
             "seta": "↑ risco" if v < 0 else "↓ risco",
             "cor": VERMELHO if v < 0 else VERDE} for f, v in r.shap[:n]]


def barras_shap(r: Resultado) -> list[dict[str, str]]:
    """Barras divergentes a partir do centro, na ordem do SHAP (maior |SHAP| primeiro).

    À esquerda (vermelho): empurra para o abandono. À direita (verde): para a conclusão.
    Mesmas cores na tela de predição e na explicação (no legado elas se invertiam).
    """
    maior = max((abs(v) for _, v in r.shap), default=0.0)
    linhas = []
    for f, v in r.shap:
        meia = abs(v) / maior * 50 if maior else 0.0
        linhas.append({
            "rotulo": ROTULOS[f],
            "texto": f"{v:+.3f}".replace(".", ","),
            "esquerda": f"{50 - meia if v < 0 else 50:.2f}%",
            "largura": f"{meia:.2f}%",
            "cor": VERMELHO if v < 0 else VERDE,
        })
    return linhas


class EstadoPredicao(rx.State):
    escolaridade: str = PADRAO.escolaridade
    uf: str = PADRAO.uf
    profissao: str = PADRAO.profissao
    hist_total_conclusoes: int = PADRAO.hist_total_conclusoes
    hist_12m_conclusoes: int = PADRAO.hist_12m_conclusoes
    hist_total_abandonos: int = PADRAO.hist_total_abandonos
    dias_desde_ingresso: int = PADRAO.dias_desde_ingresso
    status_formulario: str = PADRAO.status_formulario
    q03: float = PADRAO.q03
    limiar_chave: str = LIMIAR_PADRAO

    mostrar: bool = False
    erro: str = ""
    alerta: bool = False
    texto_alerta: str = ""
    prob_abandono: float = 0.0
    prob_conclusao: float = 0.0
    fatores: list[dict[str, str]] = []
    barras: list[dict[str, str]] = []
    dados_enviados: str = ""

    @rx.var
    def respondeu(self) -> bool:
        return self.status_formulario == RESPONDEU

    @rx.var
    def limiar(self) -> float:
        return LIMIARES[self.limiar_chave]

    @rx.var
    def limiar_pct(self) -> str:
        return f"{self.limiar * 100:.0f}%"

    @rx.var
    def q03_texto(self) -> str:
        return numero_br(self.q03)

    @rx.var
    def texto_prob_abandono(self) -> str:
        return pct(self.prob_abandono)

    @rx.var
    def texto_prob_conclusao(self) -> str:
        return pct(self.prob_conclusao)

    @rx.var
    def largura_abandono(self) -> str:
        return f"{self.prob_abandono * 100:.2f}%"

    @rx.var
    def largura_conclusao(self) -> str:
        return f"{self.prob_conclusao * 100:.2f}%"

    @rx.var
    def posicao_limiar_conclusao(self) -> str:
        return f"{(1 - self.limiar) * 100:.0f}%"

    @rx.var
    def cor_risco(self) -> str:
        return VERMELHO if self.alerta else VERDE

    @rx.var
    def anel(self) -> str:
        """Medidor circular: arco preenchido até P(abandono)."""
        graus = self.prob_abandono * 360
        cor = VERMELHO if self.alerta else VERDE
        return f"conic-gradient({cor} 0deg {graus:.1f}deg, #e8ebf3 {graus:.1f}deg 360deg)"

    @rx.var
    def rotulo_alerta(self) -> str:
        return "Alerta de abandono" if self.alerta else "Abaixo do limiar"

    @rx.var
    def resumo(self) -> str:
        return (f"Probabilidade estimada de {pct(self.prob_abandono)} de abandonar e "
                f"{pct(self.prob_conclusao)} de concluir. Alerta a partir de {self.limiar_pct}.")

    # O resultado é recalculado a cada mudança (o legado pedia "Enviar").
    def _mudou(self):
        self.enviar()

    @rx.event
    def definir_texto(self, campo: str, valor: str):
        if campo in ("escolaridade", "uf", "profissao", "status_formulario", "limiar_chave"):
            setattr(self, campo, valor)
            self._mudou()

    @rx.event
    def definir_numero(self, campo: str, valor: list[int | float]):
        if campo not in FAIXAS_CAMPOS:
            return
        lo, hi, passo = FAIXAS[FAIXAS_CAMPOS[campo]]
        v = min(hi, max(lo, round(float(valor[0]) / passo) * passo))
        setattr(self, campo, float(v) if campo == "q03" else int(v))
        self._mudou()

    @rx.event
    def nova_simulacao(self):
        self.reset()
        self.enviar()

    @rx.event
    def enviar(self):
        m = Matricula(
            escolaridade=self.escolaridade, uf=self.uf, profissao=self.profissao,
            hist_total_conclusoes=self.hist_total_conclusoes, hist_12m_conclusoes=self.hist_12m_conclusoes,
            hist_total_abandonos=self.hist_total_abandonos, dias_desde_ingresso=self.dias_desde_ingresso,
            status_formulario=self.status_formulario, q03=self.q03,
        )
        try:
            r = prever(m, self.limiar)
        except ValueError as e:
            self.erro, self.mostrar = str(e), False
            return
        self.erro = ""
        self.prob_abandono, self.prob_conclusao = r.prob_abandono, r.prob_conclusao
        self.alerta = r.alerta
        self.texto_alerta = texto_alerta(r)
        self.fatores = fatores_principais(r)
        self.barras = barras_shap(r)
        self.dados_enviados = json.dumps(r.dados_enviados, ensure_ascii=False, indent=2)
        self.mostrar = True


# Campo do estado -> nome da feature (para as faixas dos sliders).
FAIXAS_CAMPOS: dict[str, str] = {
    "hist_total_conclusoes": "hist_total_conclusoes",
    "hist_12m_conclusoes": "hist_12m_conclusoes",
    "hist_total_abandonos": "hist_total_abandonos",
    "dias_desde_ingresso": "matricula_ingresso_inicio_dias",
    "q03": "form_inicial_atual_q03_nivel_conhecimento",
}
