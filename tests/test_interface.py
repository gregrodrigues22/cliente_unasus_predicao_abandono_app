"""Camada de tela: textos e números que a interface mostra, conferidos contra a referência do legado."""
import csv
import json
from pathlib import Path

import pytest

from abandono import estado_explicacao as ex
from abandono.estado import barras_shap, fatores_principais, pct, rotulo_limiar, texto_alerta, VERMELHO
from nucleo.predicao import LIMIARES, Matricula, prever
from tests.test_paridade import CASOS, matricula_do_csv

RAIZ = Path(__file__).resolve().parents[1]
with (RAIZ / "tests" / "referencia_legado.csv").open(encoding="utf-8") as fh:
    REFERENCIA = list(csv.DictReader(fh))


def test_texto_do_alerta_tem_o_mesmo_numero_do_legado_em_todas_as_linhas():
    for ref in REFERENCIA:
        r = prever(matricula_do_csv(CASOS[ref["caso_id"]]), LIMIARES[ref["limiar"]])
        novo = texto_alerta(r)
        # legado: "... (classe 0) = 31.4% ≥ limiar 30%"; novo: "... = 31,4% ≥ limiar 30%"
        assert novo.split("= ")[1] == ref["texto_alerta"].split("= ")[1].replace(".", ",")
        assert novo.startswith("Alerta") == (ref["alerta"] == "1")


def test_fatores_e_barras_com_sinal_e_cor_consistentes():
    r = prever(Matricula(status_formulario="Não respondeu"))
    fatores = fatores_principais(r)
    assert len(fatores) == 5
    for f, (_, v) in zip(fatores, r.shap):
        assert f["seta"] == ("↑ risco" if v < 0 else "↓ risco")
    barras = barras_shap(r)
    assert len(barras) == 9
    assert all((b["texto"].startswith("-")) == (b["cor"] == VERMELHO) for b in barras)
    assert max(float(b["largura"].rstrip("%")) for b in barras) == pytest.approx(50.0)


def test_formatos_pt_br():
    assert pct(0.03640819543972651) == "3,6%"
    assert rotulo_limiar("0.30 (triagem ampla)") == "0,30 · triagem ampla"


def test_explicacao_le_so_agregados():
    m = ex.metricas()
    texto = json.dumps(m, ensure_ascii=False)
    for proibida in ("row_id", "fold", "matricula_ingresso_inicio_dias", "hist_total_abandonos"):
        assert proibida not in texto


def test_relatorio_e_matriz_coerentes_com_a_grade():
    l = ex.linha_do_limiar(ex.limiar_inicial())
    rel = ex.relatorio(l)
    assert [r["classe"] for r in rel] == ["Abandono (0)", "Conclusão (1)"]
    tot = l["vp"] + l["fp"] + l["fn"] + l["vn"]
    assert tot == ex.metricas()["resumo"]["n"]
    m = ex.matriz(l, normalizar=True)
    assert m[0]["real"] == "Real: abandono"
    publicados = ex.limiares_publicados()
    assert ex.linha_do_limiar(0.183)["limiar"] == min(publicados, key=lambda t: abs(t - 0.183))
