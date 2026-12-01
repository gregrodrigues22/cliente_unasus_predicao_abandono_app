"""Estado e funções puras da tela de explicação.

A tela lê SÓ assets/metricas_explicacao.json (agregados gerados por
scripts/gerar_metricas_explicacao.py). Nenhuma linha individual chega aqui.
Convenção: classe positiva = abandono; probabilidade = P(abandono).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import reflex as rx

ARQUIVO = Path(__file__).resolve().parents[1] / "assets" / "metricas_explicacao.json"
OTIMIZACOES = ["Youden (TPR - FPR)", "F1", "F0.5", "F2"]


@lru_cache(maxsize=1)
def metricas() -> dict:
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def num(x: float | None, casas: int = 3) -> str:
    return "n/d" if x is None else f"{x:.{casas}f}".replace(".", ",")


def inteiro(n: int | None) -> str:
    return "n/d" if n is None else f"{n:,}".replace(",", ".")


def limiares_publicados() -> list[float]:
    return [l["limiar"] for l in metricas()["limiares"]]


def limiar_inicial() -> float:
    """Limiar publicado mais próximo de 0,50 (o padrão do legado)."""
    return min(limiares_publicados(), key=lambda t: abs(t - 0.5))


def linha_do_limiar(t: float) -> dict:
    """Linha publicada (grade de 0,05, sem células pequenas) mais próxima do limiar pedido."""
    return min(metricas()["limiares"], key=lambda l: abs(l["limiar"] - t))


def _div(a: float, b: float) -> float:
    return a / b if b else 0.0


def relatorio(l: dict) -> list[dict[str, str]]:
    """Precisão, recall e F1 por classe a partir da matriz de confusão (alerta = prevê abandono)."""
    vp, fp, fn, vn = l["vp"], l["fp"], l["fn"], l["vn"]
    linhas = []
    for classe, acerto, falso_pos, falso_neg, suporte in (
        ("Abandono (0)", vp, fp, fn, vp + fn),
        ("Conclusão (1)", vn, fn, fp, vn + fp),
    ):
        p, r = _div(acerto, acerto + falso_pos), _div(acerto, acerto + falso_neg)
        linhas.append({"classe": classe, "precisao": num(p), "recall": num(r), "f1": num(_div(2 * p * r, p + r)),
                       "suporte": inteiro(suporte)})
    return linhas


def matriz(l: dict, normalizar: bool) -> list[dict[str, str]]:
    """Linhas: real abandono, real conclusão. Colunas: previsto abandono (alerta), previsto conclusão."""
    linhas = []
    for real, a, b in (("Real: abandono", l["vp"], l["fn"]), ("Real: conclusão", l["fp"], l["vn"])):
        tot = a + b
        if normalizar:
            linhas.append({"real": real, "prev_abandono": f"{num(100 * _div(a, tot), 1)}%",
                           "prev_conclusao": f"{num(100 * _div(b, tot), 1)}%"})
        else:
            linhas.append({"real": real, "prev_abandono": inteiro(a), "prev_conclusao": inteiro(b)})
    return linhas


def acuracia(l: dict) -> float:
    return _div(l["vp"] + l["vn"], l["vp"] + l["vn"] + l["fp"] + l["fn"])


def linhas_grupo(coluna: str) -> list[dict[str, str]]:
    for g in metricas()["grupos"]:
        if g["coluna"] == coluna:
            return [{"grupo": l["grupo"],
                     "n": "suprimido" if l["suprimido"] else inteiro(l["n"]),
                     "taxa": "n/d" if l["suprimido"] else f"{num(100 * l['taxa_observada'], 1)}%",
                     "p_media": "n/d" if l["suprimido"] else f"{num(100 * l['p_media'], 1)}%"}
                    for l in g["linhas"]]
    return []


def opcoes_grupo() -> dict[str, str]:
    """Rótulo -> coluna, só das variáveis presentes no JSON."""
    return {g["rotulo"]: g["coluna"] for g in metricas()["grupos"]}


class EstadoExplicacao(rx.State):
    limiar_manual: float = limiar_inicial()
    otimizacao: str = OTIMIZACOES[0]
    usar_sugerido: bool = False
    normalizar: bool = True
    grupo_rotulo: str = next(iter(opcoes_grupo()), "")

    @rx.var
    def texto_limiar_manual(self) -> str:
        return num(self.limiar_manual, 2)

    @rx.var
    def limiar_sugerido(self) -> float:
        return float(metricas()["limiares_otimos"][self.otimizacao])

    @rx.var
    def limiar_efetivo(self) -> float:
        return self.limiar_sugerido if self.usar_sugerido else self.limiar_manual

    @rx.var
    def texto_sugerido(self) -> str:
        return f"Usar limiar sugerido ({self.otimizacao}: {num(self.limiar_sugerido, 2)})"

    @rx.var
    def texto_limiar(self) -> str:
        l = linha_do_limiar(self.limiar_efetivo)
        extra = "" if abs(l["limiar"] - self.limiar_efetivo) < 1e-9 else \
            f" (matriz calculada no limiar publicado mais próximo, {num(l['limiar'], 2)})"
        return f"Limiar efetivo: {num(self.limiar_efetivo, 2)}{extra}"

    @rx.var
    def acuracia(self) -> str:
        return num(acuracia(linha_do_limiar(self.limiar_efetivo)))

    @rx.var
    def matriz(self) -> list[dict[str, str]]:
        return matriz(linha_do_limiar(self.limiar_efetivo), self.normalizar)

    @rx.var
    def relatorio(self) -> list[dict[str, str]]:
        return relatorio(linha_do_limiar(self.limiar_efetivo))

    @rx.var
    def linhas_grupo(self) -> list[dict[str, str]]:
        return linhas_grupo(opcoes_grupo().get(self.grupo_rotulo, ""))

    @rx.event
    def definir_limiar(self, valor: list[int | float]):
        self.limiar_manual = linha_do_limiar(float(valor[0]))["limiar"]

    @rx.event
    def definir_otimizacao(self, valor: str):
        if valor in OTIMIZACOES:
            self.otimizacao = valor

    @rx.event
    def definir_sugerido(self, valor: bool):
        self.usar_sugerido = bool(valor)

    @rx.event
    def definir_normalizar(self, valor: bool):
        self.normalizar = bool(valor)

    @rx.event
    def definir_grupo(self, valor: str):
        if valor in opcoes_grupo():
            self.grupo_rotulo = valor
