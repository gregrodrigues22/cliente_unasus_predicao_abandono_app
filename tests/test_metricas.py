"""Métricas agregadas da explicação: conferência com o sklearn e regras de supressão."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.metricas import N_MIN, calcular_metricas, escolher_colunas, suprimir, validar

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def oof():
    rng = np.random.default_rng(7)
    p_conc = rng.beta(5, 2, 3000)
    y = (rng.random(3000) < p_conc).astype(int)
    ufs = np.array(["SP"] * 1500 + ["MG"] * 1480 + ["AC"] * 12 + ["RR"] * 5 + ["AP"] * 3)
    return y, p_conc, {"aluno_acesso_acesso_uf": ufs.tolist()}


def test_auc_ap_youden_e_matriz_batem_com_sklearn(oof):
    sk = pytest.importorskip("sklearn.metrics")
    y, p, g = oof
    m = calcular_metricas(y, p, g)
    ya, pa = 1 - y, 1 - p
    assert m["resumo"]["auc"] == pytest.approx(sk.roc_auc_score(ya, pa), abs=1e-4)
    assert m["resumo"]["ap"] == pytest.approx(sk.average_precision_score(ya, pa), abs=1e-4)
    fpr, tpr, thr = sk.roc_curve(ya, pa)
    assert m["limiares_otimos"]["Youden (TPR - FPR)"] == round(float(thr[np.argmax(tpr - fpr)]), 2)
    for linha in m["limiares"]:
        cm = sk.confusion_matrix(ya, (pa >= linha["limiar"]).astype(int), labels=[0, 1])
        assert [linha["vn"], linha["fp"], linha["fn"], linha["vp"]] == cm.ravel().tolist()


def test_supressao_primaria_e_secundaria():
    assert suprimir({"A": 500, "B": 30, "C": 4}) == {"C", "B"}         # 4 < 10: leva o próximo menor
    assert suprimir({"A": 500, "B": 30, "C": 4, "D": 7}) == {"C", "D"}  # 11 >= 10: basta
    assert suprimir({"A": 500, "B": 30}) == set()
    assert suprimir({"A": 500, "B": 12, "C": 0 + 9}) == {"C", "B"}


def test_grupos_suprimidos_sem_valores_e_validacao_ok(oof):
    y, p, g = oof
    m = calcular_metricas(y, p, g)
    linhas = {l["grupo"]: l for l in m["grupos"][0]["linhas"]}
    assert linhas["RR"]["suprimido"] and linhas["AP"]["suprimido"]
    assert linhas["AC"]["suprimido"]  # secundária: 5 + 3 < 10
    assert all(linhas[u]["n"] is None and linhas[u]["taxa_observada"] is None for u in ("RR", "AP", "AC"))
    assert not linhas["SP"]["suprimido"] and linhas["SP"]["n"] == 1500
    assert validar(m) == []


def test_validar_recusa_grupo_pequeno_visivel(oof):
    y, p, g = oof
    m = calcular_metricas(y, p, g)
    m["grupos"][0]["linhas"].append({"grupo": "XX", "n": 3, "taxa_observada": 0.3, "p_media": 0.2,
                                     "suprimido": False})
    assert any("XX" in problema for problema in validar(m))


def test_recusa_probabilidade_invertida(oof):
    y, p, g = oof
    with pytest.raises(ValueError, match="AUC"):
        calcular_metricas(y, 1 - p, g)


def test_sem_colunas_de_grupo_a_secao_fica_vazia(oof):
    y, p, _ = oof
    assert calcular_metricas(y, p)["grupos"] == []


def test_escolher_colunas_aceita_alternativas_do_legado():
    assert escolher_colunas(["target", "pred_1"]) == ("target", "pred_1")
    with pytest.raises(ValueError):
        escolher_colunas(["matricula_id", "y_true"])


def test_json_publicado_passa_na_validacao():
    m = json.loads((RAIZ / "assets" / "metricas_explicacao.json").read_text(encoding="utf-8"))
    assert validar(m) == []
    assert m["n_min_grupo"] >= N_MIN


def test_limiares_sem_celula_ou_faixa_pequena(oof):
    y, p, g = oof
    m = calcular_metricas(y, p, g)
    ant = None
    for l in m["limiares"]:
        assert all(v == 0 or v >= N_MIN for v in (l["vp"], l["fp"], l["fn"], l["vn"]))
        if ant:
            assert all(v == 0 or v >= N_MIN for v in (ant["vp"] - l["vp"], ant["fp"] - l["fp"]))
        ant = l
    assert all(round(t, 2) == t for t in m["limiares_otimos"].values())


def test_validar_recusa_limiar_com_celula_pequena(oof):
    y, p, g = oof
    m = calcular_metricas(y, p, g)
    m["limiares"].append({"limiar": 0.99, "vp": 1, "fp": 0, "fn": 5, "vn": 7})
    assert any("0.99" in problema for problema in validar(m))


def test_decis_sem_escore_individual(oof):
    y, p, g = oof
    for d in calcular_metricas(y, p, g)["decis"]:
        assert set(d) == {"decil", "n", "p_media", "taxa_observada", "lift"}


def test_histograma_com_supressao_secundaria():
    rng = np.random.default_rng(3)
    # quase todos com P(conclusão) alta (P(abandono) baixa); 3 na faixa 0,95 a 1,00 de P(abandono)
    p = np.r_[rng.uniform(0.80, 0.99, 2000), [0.02, 0.03, 0.01]]
    y = (rng.random(len(p)) < p).astype(int)
    y[:5] = 0
    h = calcular_metricas(y, p)["histograma"]
    ocultas = [f for f in h if f["suprimido"]]
    assert ocultas and all(f["n"] is None for f in ocultas)
    soma_oculta = len(p) - sum(f["n"] for f in h if not f["suprimido"])
    assert soma_oculta >= N_MIN


def test_grupo_vazio_vira_nao_identificado(oof):
    pd = pytest.importorskip("pandas")
    y, p, _ = oof
    ufs = ["SP"] * (len(y) - 30) + [None] * 10 + [float("nan")] * 10 + [pd.NA] * 10
    linhas = calcular_metricas(y, p, {"aluno_acesso_acesso_uf": ufs})["grupos"][0]["linhas"]
    nomes = {l["grupo"] for l in linhas}
    assert nomes == {"SP", "Não identificado"}
