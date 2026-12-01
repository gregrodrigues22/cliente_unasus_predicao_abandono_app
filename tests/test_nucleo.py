"""Unidade do núcleo de predição."""
import pytest
from catboost import Pool

from nucleo.predicao import (
    CAT_IDX, ESCOLARIDADES, FEATURES, LIMIARES, PROFISSOES, UFS, Matricula, carregar_modelo,
    metadados, montar_linha, prever,
)


def test_ordem_das_features_igual_ao_treino():
    assert FEATURES == metadados()["feature_order"] == carregar_modelo().feature_names_
    assert CAT_IDX == carregar_modelo().get_cat_feature_indices()


def test_q03_zerada_quando_nao_respondeu():
    m = Matricula(status_formulario="Não respondeu", q03=9.5)
    assert montar_linha(m)[FEATURES.index("form_inicial_atual_q03_nivel_conhecimento")] == 0.0
    assert prever(m).prob_abandono == prever(Matricula(status_formulario="Não respondeu", q03=0.0)).prob_abandono


def test_probabilidades_somam_um_e_alerta_segue_o_limiar():
    r = prever(Matricula(status_formulario="Não respondeu"), LIMIARES["0.30 (triagem ampla)"])
    assert r.prob_abandono + r.prob_conclusao == pytest.approx(1.0)
    assert r.alerta == (r.prob_abandono >= 0.30)
    assert len(r.shap) == 9 and {f for f, _ in r.shap} == set(FEATURES)


def test_perfil_padrao_igual_ao_legado():
    # valor lido do gráfico do app legado com o formulário no padrão (streamlit.testing)
    assert prever(Matricula()).prob_abandono == pytest.approx(0.03640819543972651, abs=1e-12)


@pytest.mark.parametrize("campo,valor", [
    ("uf", "XX"), ("escolaridade", "Pós-doc"), ("profissao", "Astronauta"),
    ("status_formulario", "Talvez"), ("hist_12m_conclusoes", 51), ("dias_desde_ingresso", -1), ("q03", 10.5),
])
def test_entradas_fora_das_opcoes_sao_recusadas(campo, valor):
    with pytest.raises(ValueError):
        prever(Matricula(**{campo: valor}))


@pytest.mark.parametrize("campo,idx,opcoes", [("uf", 7, UFS), ("escolaridade", 8, ESCOLARIDADES),
                                              ("profissao", 2, PROFISSOES)])
def test_opcoes_da_tela_sao_conhecidas_pelo_modelo(campo, idx, opcoes):
    """Categoria desconhecida dá a mesma probabilidade que um texto qualquer; as da tela não."""
    linha = montar_linha(Matricula())

    def prob(valor):
        l = list(linha)
        l[idx] = valor
        return carregar_modelo().predict_proba(Pool([l], cat_features=CAT_IDX))[0][0]

    desconhecida = prob("zzz_inexistente")
    assert all(prob(o) != desconhecida for o in opcoes)
