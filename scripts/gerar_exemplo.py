"""Gera os dados sintéticos de exemplo/ (nenhuma linha vem de aluno real).

1. exemplo/matriculas_sinteticas.csv: 200 matrículas no formato que o modelo recebe
   (as 9 features, com os nomes do treino), sorteadas dentro das opções e faixas da tela.
   Usadas na paridade com o legado e nos testes.
2. exemplo/oof_sintetico.csv: 5.000 linhas no esquema do oof_all.parquet (y_true,
   y_pred_proba e as colunas de grupo). y_pred_proba é a P(conclusão) do próprio modelo
   numa matrícula sintética e y_true é sorteado dela, então o "modelo" fica calibrado
   por construção. UFs AP e RR recebem poucas linhas de propósito, para exercitar a
   supressão de grupos pequenos.

Uso: python -X utf8 scripts/gerar_exemplo.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from nucleo.predicao import (  # noqa: E402
    CAT_IDX, ESCOLARIDADES, FEATURES, PROFISSOES, RESPONDEU, STATUS_FORMULARIO, UFS,
    carregar_modelo,
)

SEMENTE = 20261201


def sortear_matriculas(rng: np.random.Generator, n: int, ufs: list[str]) -> list[dict]:
    linhas = []
    for _ in range(n):
        status = STATUS_FORMULARIO[int(rng.random() < 0.35)]
        total = int(rng.choice([0, 0, 1, 2, 3, 5, 8, 15, 40, 120, 200]))
        doze = int(min(50, rng.integers(0, total + 1))) if total else 0
        linhas.append({
            "status_formulario_inicial": status,
            "matricula_ingresso_inicio_dias": int(rng.integers(0, 366)),
            "aluno_profissional_profissao_descricao": str(rng.choice(PROFISSOES)),
            "hist_12m_conclusoes": doze,
            "hist_total_conclusoes": total,
            "hist_total_abandonos": int(rng.choice([0, 0, 0, 1, 2, 4, 10, 30, 200])),
            "form_inicial_atual_q03_nivel_conhecimento":
                float(rng.integers(0, 21) / 2) if status == RESPONDEU else 0.0,
            "aluno_acesso_acesso_uf": str(rng.choice(ufs)),
            "aluno_profissional_escolaridade_descricao": str(rng.choice(ESCOLARIDADES)),
        })
    return linhas


def main() -> None:
    rng = np.random.default_rng(SEMENTE)

    casos = sortear_matriculas(rng, 200, UFS)
    # Garante os extremos das faixas e os dois status em pelo menos um caso cada.
    casos[0].update(hist_total_conclusoes=200, hist_12m_conclusoes=50, hist_total_abandonos=200,
                    matricula_ingresso_inicio_dias=365)
    casos[1].update(status_formulario_inicial=RESPONDEU, form_inicial_atual_q03_nivel_conhecimento=10.0,
                    matricula_ingresso_inicio_dias=0)
    casos[2].update(status_formulario_inicial="Não respondeu", form_inicial_atual_q03_nivel_conhecimento=0.0)
    saida = RAIZ / "exemplo" / "matriculas_sinteticas.csv"
    with saida.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["caso_id", *FEATURES])
        w.writeheader()
        for i, c in enumerate(casos, 1):
            w.writerow({"caso_id": i, **c})
    print(f"{len(casos)} matrículas sintéticas em {saida}")

    # OOF sintético: AP e RR raros (peso pequeno) para testar a supressão.
    pesos = np.array([0.02 if u in ("AP", "RR") else 1.0 for u in UFS])
    ufs_sorteio = list(rng.choice(UFS, size=5000, p=pesos / pesos.sum()))
    linhas = sortear_matriculas(rng, 5000, UFS)
    for linha, uf in zip(linhas, ufs_sorteio):
        linha["aluno_acesso_acesso_uf"] = str(uf)
    from catboost import Pool
    p_conclusao = carregar_modelo().predict_proba(
        Pool([[l[f] for f in FEATURES] for l in linhas], cat_features=CAT_IDX))[:, 1]
    y = (rng.random(len(linhas)) < p_conclusao).astype(int)
    saida_oof = RAIZ / "exemplo" / "oof_sintetico.csv"
    colunas = ["y_true", "y_pred_proba", "aluno_acesso_acesso_uf",
               "aluno_profissional_escolaridade_descricao", "aluno_profissional_profissao_descricao"]
    with saida_oof.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(colunas)
        for linha, yt, p in zip(linhas, y, p_conclusao):
            w.writerow([int(yt), repr(float(p)), *(linha[c] for c in colunas[2:])])
    print(f"{len(linhas)} linhas de OOF sintético em {saida_oof}")


if __name__ == "__main__":
    main()
