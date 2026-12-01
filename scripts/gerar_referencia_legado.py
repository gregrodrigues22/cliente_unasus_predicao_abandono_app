"""Gera tests/referencia_legado.csv rodando o PRÓPRIO app Streamlit legado.

Não reimplementa nada: usa streamlit.testing (AppTest) para abrir `_legado/app.py`,
preencher o formulário com cada matrícula de `exemplo/matriculas_sinteticas.csv`,
escolher o limiar, clicar em "Enviar" e ler o que o app mostra: probabilidades
(do JSON do gráfico de barras, com precisão total), cartão de alerta, SHAP (do
gráfico de impactos) e "Dados enviados". Cada matrícula roda com os 3 limiares.

Requer o legado clonado em `_legado/` (sem o oof_all.parquet) e
`pip install -r requirements-dev.txt`.
Uso: python -X utf8 scripts/gerar_referencia_legado.py [caminho_do_legado]
"""
from __future__ import annotations

import csv
import json
import logging
import os
import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CASOS = RAIZ / "exemplo" / "matriculas_sinteticas.csv"
SAIDA = RAIZ / "tests" / "referencia_legado.csv"


def _valores(v) -> list[float]:
    """Lista do JSON do Plotly. Arrays numpy chegam como {"dtype", "bdata"} (base64)."""
    if isinstance(v, dict) and "bdata" in v:
        import base64

        import numpy as np
        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"])).tolist()
    return [float(x) for x in v]


def _por_rotulo(elementos) -> dict:
    return {e.label: e for e in elementos}


def main(legado: Path) -> None:
    if (legado / "oof_all.parquet").exists():
        raise SystemExit("Pare: _legado/oof_all.parquet existe. Apague-o antes de continuar.")
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    from streamlit.testing.v1 import AppTest

    sys.path.insert(0, str(RAIZ))
    from nucleo.predicao import LIMIARES, RESPONDEU, ROTULOS

    feature_por_rotulo = {v: k for k, v in ROTULOS.items()}
    os.chdir(legado)
    at = AppTest.from_file(str(legado / "app.py"), default_timeout=120).run()

    with CASOS.open(encoding="utf-8") as fh:
        casos = list(csv.DictReader(fh))

    linhas = []
    for i, c in enumerate(casos, 1):
        for rotulo_limiar in LIMIARES:
            sel = _por_rotulo(at.selectbox)
            sel["Escolaridade"].set_value(c["aluno_profissional_escolaridade_descricao"])
            sel["UF de acesso"].set_value(c["aluno_acesso_acesso_uf"])
            sel["Profissão"].set_value(c["aluno_profissional_profissao_descricao"])
            sel["Status do formulário inicial"].set_value(c["status_formulario_inicial"])
            sl = _por_rotulo(at.slider)
            sl["Conclusões (total)"].set_value(int(c["hist_total_conclusoes"]))
            sl["Conclusões (12 meses)"].set_value(int(c["hist_12m_conclusoes"]))
            sl["Abandonos (total)"].set_value(int(c["hist_total_abandonos"]))
            sl["Dias desde o ingresso (matrícula)"].set_value(int(c["matricula_ingresso_inicio_dias"]))
            _por_rotulo(at.radio)["Limiar para ALERTA de abandono (classe 0)"].set_value(rotulo_limiar)
            at.run()  # o slider da Q03 só existe depois que o status é aplicado
            if c["status_formulario_inicial"] == RESPONDEU:
                _por_rotulo(at.slider)["Q03: nível de conhecimento (0–10)"].set_value(
                    float(c["form_inicial_atual_q03_nivel_conhecimento"]))
            _por_rotulo(at.button)["Enviar"].click().run()
            if at.exception:
                raise RuntimeError(at.exception)

            graficos = at.get("plotly_chart")
            barras = json.loads(graficos[0].proto.spec)["data"][0]
            impactos = json.loads(graficos[1].proto.spec)["data"][0]
            # o legado inverte as listas para o gráfico; desfaz (maior |SHAP| primeiro)
            shap = [[feature_por_rotulo[n], float(v)] for n, v in zip(list(impactos["y"])[::-1], _valores(impactos["x"])[::-1])]
            # o alerta é um st.error; o "baixo risco", um st.success (o emoji vira ícone)
            cartoes = [(e.value, tipo) for tipo, lista in (("erro", at.error), ("sucesso", at.success))
                       for e in lista if "risco de abandono" in e.value]
            if len(cartoes) != 1:
                raise RuntimeError(f"caso {c['caso_id']}: esperado 1 cartão de alerta, achei {cartoes}")
            dados = at.json[0].value
            linhas.append({
                "caso_id": c["caso_id"],
                "limiar": rotulo_limiar,
                "prob_abandono": repr(_valores(barras["y"])[0]),
                "prob_conclusao": repr(_valores(barras["y"])[1]),
                "alerta": int(cartoes[0][1] == "erro"),
                "texto_alerta": cartoes[0][0],
                "shap": json.dumps(shap),
                "dados_enviados": json.dumps(dados if isinstance(dados, dict) else json.loads(dados),
                                             ensure_ascii=False),
            })
        if i % 25 == 0:
            print(f"{i}/{len(casos)} casos", flush=True)

    with SAIDA.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} linhas de referência em {SAIDA}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "_legado").resolve())
