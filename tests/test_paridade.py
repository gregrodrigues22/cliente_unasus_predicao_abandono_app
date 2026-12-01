"""Paridade com o app legado.

`tests/referencia_legado.csv` foi gerado rodando o próprio app Streamlit antigo
(scripts/gerar_referencia_legado.py): 200 matrículas sintéticas x 3 limiares.
Aqui as mesmas matrículas passam pelo núcleo novo, que precisa reproduzir as
probabilidades, o alerta, o SHAP e os "Dados enviados".
"""
import csv
import json
from pathlib import Path

import pytest

from nucleo.predicao import LIMIARES, Matricula, prever
from tests.comparacao import assert_shap_equivalente

RAIZ = Path(__file__).resolve().parents[1]
TOL = 1e-6

with (RAIZ / "exemplo" / "matriculas_sinteticas.csv").open(encoding="utf-8") as fh:
    CASOS = {c["caso_id"]: c for c in csv.DictReader(fh)}
with (RAIZ / "tests" / "referencia_legado.csv").open(encoding="utf-8") as fh:
    REFERENCIA = list(csv.DictReader(fh))


def matricula_do_csv(c: dict) -> Matricula:
    return Matricula(
        escolaridade=c["aluno_profissional_escolaridade_descricao"],
        uf=c["aluno_acesso_acesso_uf"],
        profissao=c["aluno_profissional_profissao_descricao"],
        hist_total_conclusoes=int(c["hist_total_conclusoes"]),
        hist_12m_conclusoes=int(c["hist_12m_conclusoes"]),
        hist_total_abandonos=int(c["hist_total_abandonos"]),
        dias_desde_ingresso=int(c["matricula_ingresso_inicio_dias"]),
        status_formulario=c["status_formulario_inicial"],
        q03=float(c["form_inicial_atual_q03_nivel_conhecimento"]),
    )


def test_referencia_cobre_todos_os_casos_e_limiares():
    assert len(REFERENCIA) == len(CASOS) * len(LIMIARES)
    assert {r["limiar"] for r in REFERENCIA} == set(LIMIARES)


def test_referencia_tem_alertas_dos_dois_tipos():
    assert {r["alerta"] for r in REFERENCIA} == {"0", "1"}


@pytest.mark.parametrize("ref", REFERENCIA, ids=lambda r: f"caso{r['caso_id']}-{r['limiar'][:4]}")
def test_paridade(ref):
    r = prever(matricula_do_csv(CASOS[ref["caso_id"]]), LIMIARES[ref["limiar"]])
    assert r.prob_abandono == pytest.approx(float(ref["prob_abandono"]), abs=TOL)
    assert r.prob_conclusao == pytest.approx(float(ref["prob_conclusao"]), abs=TOL)
    assert int(r.alerta) == int(ref["alerta"])
    assert r.dados_enviados == json.loads(ref["dados_enviados"])
    assert_shap_equivalente(r.shap, json.loads(ref["shap"]), TOL)
