"""Comparação da explicação SHAP tolerante a empates.

O legado ordena por |SHAP| com np.argsort (não estável). Variáveis com |SHAP|
empatado podem trocar de posição entre plataformas; exige-se o mesmo valor por
posição e, dentro de cada grupo empatado, o mesmo conjunto de variáveis com o
mesmo SHAP com sinal.
"""
from __future__ import annotations

import pytest


def _grupos(itens: list, tol: float) -> list[list]:
    grupos: list[list] = []
    for nome, v in itens:
        if grupos and abs(abs(grupos[-1][0][1]) - abs(v)) <= tol:
            grupos[-1].append((nome, v))
        else:
            grupos.append([(nome, v)])
    return grupos


def assert_shap_equivalente(novo: list, ref: list, tol: float) -> None:
    assert len(novo) == len(ref)
    for (_, a), (_, b) in zip(novo, ref):
        assert abs(a) == pytest.approx(abs(b), abs=tol)
    grupos_novo, grupos_ref = _grupos(novo, tol), _grupos(ref, tol)
    assert len(grupos_novo) == len(grupos_ref)
    for gn, gr in zip(grupos_novo, grupos_ref):
        dn, dr = dict(gn), dict(gr)
        assert set(dn) == set(dr)
        for k in dn:
            assert dn[k] == pytest.approx(dr[k], abs=tol)
