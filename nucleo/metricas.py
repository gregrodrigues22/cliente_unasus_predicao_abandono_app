"""Métricas agregadas da tela de explicação, em Python puro.

Entrada: o OOF da validação cruzada (uma linha por matrícula), no esquema do
oof_all.parquet: y_true (1 = conclusão) e y_pred_proba (P(conclusão)), mais as
colunas de grupo opcionais. Saída: um dicionário só com agregados, gravado em
assets/metricas_explicacao.json. A tela nunca vê linha individual.

Convenção da versão nova: tudo em ABANDONO (classe 0 do modelo). Por isso
y_abandono = 1 - y_true e p_abandono = 1 - y_pred_proba. A AUC não muda com a
troca; a curva PR e a AP passam a ser da classe abandono (ver docs/decisoes.md).

Proteção de grupos pequenos:
- grupos (UF, escolaridade, profissão) e faixas do histograma com 1 a 9 alunos
  aparecem como suprimidos (sem n, sem taxa); supressão secundária: se a soma dos
  suprimidos ficar abaixo de 10, os menores visíveis também são suprimidos até a
  soma chegar a 10, para que ninguém ache um grupo pequeno subtraindo do total;
- limiares: só os da grade de 0,05 em que as 4 células e a faixa até o limiar
  anterior têm 0 ou pelo menos 10 alunos;
- nenhum escore individual é publicado (sem mínimo/máximo de decil; Youden com 2 casas).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

N_MIN = 10
COLUNAS_ALVO = ("y_true", "target")
COLUNAS_PROBA = ("y_pred_proba", "pred_1", "proba", "p_class1")  # mesma ordem do legado
GRUPOS: dict[str, str] = {
    "aluno_acesso_acesso_uf": "UF de acesso",
    "aluno_profissional_escolaridade_descricao": "Escolaridade",
    "aluno_profissional_profissao_descricao": "Profissão",
}
GRADE_LIMIARES = [round(t, 2) for t in np.arange(0.05, 0.96, 0.05)]
PONTOS_CURVA = 201
FAIXAS_HISTOGRAMA = 20


def escolher_colunas(colunas: Sequence[str]) -> tuple[str, str]:
    """Colunas de alvo e de probabilidade, com as mesmas alternativas do legado."""
    alvo = next((c for c in COLUNAS_ALVO if c in colunas), None)
    proba = next((c for c in COLUNAS_PROBA if c in colunas), None)
    if alvo is None or proba is None:
        raise ValueError(f"O OOF precisa de uma coluna de alvo {COLUNAS_ALVO} e uma de probabilidade "
                         f"{COLUNAS_PROBA}. Colunas encontradas: {list(colunas)}")
    return alvo, proba


def _auc(y: np.ndarray, p: np.ndarray) -> float:
    """AUC pela estatística de Mann-Whitney, com empates contando meio."""
    ordem = np.argsort(p, kind="mergesort")
    p_ord = p[ordem]
    postos = np.empty(len(p), dtype=float)
    i = 0
    while i < len(p):
        j = i
        while j + 1 < len(p) and p_ord[j + 1] == p_ord[i]:
            j += 1
        postos[ordem[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    n1 = y.sum()
    n0 = len(y) - n1
    return float((postos[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _pontos_operacao(y: np.ndarray, p: np.ndarray):
    """VP e FP acumulados em cada limiar distinto (do maior para o menor), como no sklearn."""
    ordem = np.argsort(-p, kind="mergesort")
    p_ord, y_ord = p[ordem], y[ordem]
    ultimos = np.r_[np.where(np.diff(p_ord))[0], len(p_ord) - 1]
    vp = np.cumsum(y_ord)[ultimos]
    fp = (ultimos + 1) - vp
    return vp.astype(float), fp.astype(float), p_ord[ultimos]


def _ap(vp: np.ndarray, fp: np.ndarray, positivos: float) -> float:
    """Average precision (definição do sklearn: soma de (R_n - R_{n-1}) P_n)."""
    precisao = vp / (vp + fp)
    recall = vp / positivos
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precisao))


def _curvas(y: np.ndarray, p: np.ndarray) -> dict:
    vp, fp, _ = _pontos_operacao(y, p)
    pos, neg = y.sum(), len(y) - y.sum()
    tpr = np.r_[0.0, vp / pos]
    fpr = np.r_[0.0, fp / neg]
    grade = np.linspace(0, 1, PONTOS_CURVA)
    # ROC: maior TPR alcançável com FPR <= x (curva em degraus).
    idx = np.searchsorted(fpr, grade, side="right") - 1
    tpr_grade = np.maximum.accumulate(tpr)[idx]
    # PR: precisão interpolada (maior precisão com recall >= r), como é usual.
    precisao = vp / (vp + fp)
    recall = vp / pos
    prec_interp = np.maximum.accumulate(precisao[::-1])[::-1]
    idx_r = np.searchsorted(recall, grade, side="left")
    prec_grade = np.where(idx_r < len(prec_interp), prec_interp[np.minimum(idx_r, len(prec_interp) - 1)], np.nan)
    return {
        "roc": [{"fpr": round(float(x), 4), "tpr": round(float(t), 4)} for x, t in zip(grade, tpr_grade)],
        "pr": [{"recall": round(float(r), 4), "precisao": round(float(v), 4)}
               for r, v in zip(grade, prec_grade) if not np.isnan(v)],
        "auc": _auc(y, p),
        "ap": _ap(vp, fp, pos),
    }


def _fbeta(vp: float, fp: float, fn: float, beta: float) -> float:
    b2 = beta * beta
    den = (1 + b2) * vp + b2 * fn + fp
    return (1 + b2) * vp / den if den else 0.0


def _contagens(y: np.ndarray, p: np.ndarray, t: float) -> dict:
    alerta = p >= t
    return {"limiar": t, "vp": int(np.sum(alerta & (y == 1))), "fp": int(np.sum(alerta & (y == 0))),
            "fn": int(np.sum(~alerta & (y == 1))), "vn": int(np.sum(~alerta & (y == 0)))}


def _ok(*valores: int, n_min: int) -> bool:
    """Contagem publicável: 0 ou pelo menos n_min."""
    return all(v == 0 or v >= n_min for v in valores)


def _limiares(y: np.ndarray, p: np.ndarray, n_min: int) -> tuple[list[dict], dict]:
    """Matriz de confusão (alerta = p_abandono >= limiar) nos limiares publicáveis da grade de 0,05.

    Um limiar só entra se as 4 células forem 0 ou >= n_min e se a faixa entre ele e o limiar
    publicado anterior também tiver abandonos e conclusões 0 ou >= n_min (senão a diferença
    entre dois limiares revelaria uma faixa pequena).
    """
    linhas: list[dict] = []
    for t in GRADE_LIMIARES:
        l = _contagens(y, p, t)
        if not _ok(l["vp"], l["fp"], l["fn"], l["vn"], n_min=n_min):
            continue
        if linhas and not _ok(linhas[-1]["vp"] - l["vp"], linhas[-1]["fp"] - l["fp"], n_min=n_min):
            continue
        linhas.append(l)
    if not linhas:
        raise ValueError("Nenhum limiar da grade é publicável com as contagens mínimas.")
    # Youden sobre os limiares distintos da curva ROC (como no legado), publicado com 2 casas
    # para não expor o escore exato de um aluno.
    vp_r, fp_r, thr = _pontos_operacao(y, p)
    j = vp_r / y.sum() - fp_r / (len(y) - y.sum())
    otimos = {"Youden (TPR - FPR)": round(float(thr[int(np.argmax(j))]), 2)}
    for nome, beta in (("F1", 1.0), ("F0.5", 0.5), ("F2", 2.0)):
        pontuacoes = [_fbeta(l["vp"], l["fp"], l["fn"], beta) for l in linhas]
        otimos[nome] = linhas[int(np.argmax(pontuacoes))]["limiar"]
    return linhas, otimos


def _decis(y: np.ndarray, p: np.ndarray) -> list[dict]:
    """Faixas por decil de p_abandono (calibração e lift), do maior risco para o menor.

    Cortes nos quantis 10%, 20%, ..., 90%, como o qcut do legado (cortes repetidos são
    descartados, então pode haver menos de 10 faixas). Não publica mínimo nem máximo de
    cada faixa, que seriam escores exatos de alunos.
    """
    cortes = np.unique(np.quantile(p, np.linspace(0.1, 0.9, 9)))
    faixa = np.searchsorted(cortes, p, side="left")  # (c_{k-1}, c_k], como o qcut
    taxa_geral = y.mean()
    linhas = []
    for k in np.unique(faixa):
        m = faixa == k
        taxa = float(y[m].mean())
        linhas.append({
            "decil": int(k) + 1, "n": int(m.sum()), "p_media": round(float(p[m].mean()), 4),
            "taxa_observada": round(taxa, 4), "lift": round(taxa / taxa_geral, 3) if taxa_geral else None,
        })
    return linhas[::-1]


def _histograma(p: np.ndarray, n_min: int) -> list[dict]:
    """Faixas de 0,05 com supressão primária e secundária (mesma regra dos grupos)."""
    contagens, bordas = np.histogram(p, bins=FAIXAS_HISTOGRAMA, range=(0.0, 1.0))
    chaves = [f"{k}" for k in range(len(contagens))]
    # faixas vazias não precisam de supressão; as demais seguem suprimir()
    ocultas = suprimir({k: int(c) for k, c in zip(chaves, contagens) if c > 0}, n_min)
    return [{"de": round(float(a), 2), "ate": round(float(b), 2),
             "n": None if k in ocultas else int(c), "suprimido": k in ocultas}
            for k, a, b, c in zip(chaves, bordas[:-1], bordas[1:], contagens)]


def suprimir(contagens: Mapping[str, int], n_min: int = N_MIN) -> set[str]:
    """Grupos a suprimir: primária (n < n_min) e secundária (soma suprimida >= n_min)."""
    suprimidos = {g for g, n in contagens.items() if n < n_min}
    visiveis = sorted((n, g) for g, n in contagens.items() if g not in suprimidos)
    while suprimidos and sum(contagens[g] for g in suprimidos) < n_min and visiveis:
        suprimidos.add(visiveis.pop(0)[1])
    return suprimidos


def _vazio(v) -> bool:
    if v is None:
        return True
    try:
        return bool(v != v) or str(v) in ("<NA>", "nan", "NaT", "")  # NaN, pd.NA, NaT, vazio
    except TypeError:  # pd.NA != pd.NA levanta erro em contexto booleano
        return True


def _grupos(y: np.ndarray, p: np.ndarray, grupos: Mapping[str, Sequence], n_min: int) -> list[dict]:
    saida = []
    for coluna, rotulo in GRUPOS.items():
        if coluna not in grupos:
            continue
        valores = np.array(["Não identificado" if _vazio(v) else str(v) for v in grupos[coluna]])
        nomes, inversa, contagens = np.unique(valores, return_inverse=True, return_counts=True)
        por_grupo = dict(zip(nomes.tolist(), contagens.tolist()))
        ocultos = suprimir(por_grupo, n_min)
        linhas = []
        for k, nome in enumerate(nomes.tolist()):
            if nome in ocultos:
                linhas.append({"grupo": nome, "n": None, "taxa_observada": None, "p_media": None,
                               "suprimido": True})
                continue
            m = inversa == k
            linhas.append({"grupo": nome, "n": int(m.sum()), "taxa_observada": round(float(y[m].mean()), 4),
                           "p_media": round(float(p[m].mean()), 4), "suprimido": False})
        linhas.sort(key=lambda l: (l["suprimido"], -(l["n"] or 0), l["grupo"]))
        saida.append({"coluna": coluna, "rotulo": rotulo, "linhas": linhas})
    return saida


def calcular_metricas(y_true: Sequence[int], y_pred_proba: Sequence[float],
                      grupos: Mapping[str, Sequence] | None = None, n_min: int = N_MIN) -> dict:
    """Agregados da tela de explicação. y_true: 1 = conclusão; y_pred_proba: P(conclusão)."""
    y_conc = np.asarray(y_true, dtype=int)
    p_conc = np.asarray(y_pred_proba, dtype=float)
    if y_conc.shape != p_conc.shape or y_conc.ndim != 1:
        raise ValueError("y_true e y_pred_proba precisam ter o mesmo tamanho.")
    if not set(np.unique(y_conc)) <= {0, 1}:
        raise ValueError("y_true precisa ser 0/1.")
    if np.isnan(p_conc).any() or (p_conc < 0).any() or (p_conc > 1).any():
        raise ValueError("y_pred_proba precisa estar em [0, 1], sem vazios.")
    if len(y_conc) < n_min or y_conc.min() == y_conc.max():
        raise ValueError("O OOF precisa de pelo menos 10 linhas e das duas classes.")

    y = 1 - y_conc        # 1 = abandono
    p = 1.0 - p_conc      # P(abandono)
    curvas = _curvas(y, p)
    if curvas["auc"] < 0.5:
        raise ValueError(f"AUC de {curvas['auc']:.3f} < 0,5: confira se y_pred_proba é P(conclusão) "
                         "e y_true = 1 para conclusão.")
    limiares, otimos = _limiares(y, p, n_min)
    return {
        "versao": 1,
        "convencao": "classe positiva = abandono; probabilidade = P(abandono) = 1 - P(conclusão)",
        "n_min_grupo": n_min,
        "resumo": {"n": int(len(y)), "abandonos": int(y.sum()), "prevalencia_abandono": round(float(y.mean()), 4),
                   "auc": round(curvas["auc"], 4), "ap": round(curvas["ap"], 4)},
        "roc": curvas["roc"],
        "pr": curvas["pr"],
        "limiares": limiares,
        "limiares_otimos": {k: round(v, 4) for k, v in otimos.items()},
        "decis": _decis(y, p),
        "histograma": _histograma(p, n_min),
        "grupos": _grupos(y, p, grupos or {}, n_min),
    }


CHAVES = {"versao", "convencao", "n_min_grupo", "resumo", "roc", "pr", "limiares", "limiares_otimos",
          "decis", "histograma", "grupos"}


def validar(metricas: dict) -> list[str]:
    """Problemas que impedem publicar o JSON (lista vazia = ok)."""
    problemas = []
    chaves = set(metricas) - {"fonte"}
    if chaves != CHAVES:
        problemas.append(f"Chaves inesperadas: {sorted(chaves ^ CHAVES)}")
    n_min = metricas.get("n_min_grupo", N_MIN)
    if n_min < N_MIN:
        problemas.append(f"n_min_grupo = {n_min} < {N_MIN}")
    for g in metricas.get("grupos", []):
        visiveis = [l for l in g["linhas"] if not l["suprimido"]]
        ocultos = [l for l in g["linhas"] if l["suprimido"]]
        for l in visiveis:
            if l["n"] is None or l["n"] < n_min:
                problemas.append(f"{g['rotulo']} = {l['grupo']}: n = {l['n']} visível")
        for l in ocultos:
            if any(l[k] is not None for k in ("n", "taxa_observada", "p_media")):
                problemas.append(f"{g['rotulo']} = {l['grupo']}: suprimido mas com valores")
        soma_oculta = metricas["resumo"]["n"] - sum(l["n"] for l in visiveis)
        if ocultos and soma_oculta < n_min:
            problemas.append(f"{g['rotulo']}: soma dos suprimidos = {soma_oculta} < {n_min}")
    for f in metricas.get("histograma", []):
        if f["suprimido"] and f["n"] is not None:
            problemas.append(f"Histograma {f['de']}-{f['ate']}: suprimida mas com n")
        if f["n"] is not None and 0 < f["n"] < n_min:
            problemas.append(f"Histograma {f['de']}-{f['ate']}: n = {f['n']} visível")
    for chave in ("roc", "pr"):
        if len(metricas.get(chave, [])) > PONTOS_CURVA:
            problemas.append(f"{chave} com mais de {PONTOS_CURVA} pontos")
    for d in metricas.get("decis", []):
        if d["n"] < n_min:
            problemas.append(f"Decil {d['decil']} com n = {d['n']}")
        if set(d) - {"decil", "n", "p_media", "taxa_observada", "lift"}:
            problemas.append(f"Decil {d['decil']} com campos a mais: {sorted(set(d))}")
    anterior = None
    for l in metricas.get("limiares", []):
        if not _ok(l["vp"], l["fp"], l["fn"], l["vn"], n_min=n_min):
            problemas.append(f"Limiar {l['limiar']}: célula entre 1 e {n_min - 1}")
        if anterior and not _ok(anterior["vp"] - l["vp"], anterior["fp"] - l["fp"], n_min=n_min):
            problemas.append(f"Faixa entre os limiares {anterior['limiar']} e {l['limiar']} com menos de {n_min}")
        anterior = l
    hist = metricas.get("histograma", [])
    ocultas = [f for f in hist if f["suprimido"]]
    if ocultas:
        soma = metricas["resumo"]["n"] - sum(f["n"] or 0 for f in hist if not f["suprimido"])
        if soma < n_min:
            problemas.append(f"Histograma: soma das faixas suprimidas = {soma} < {n_min}")
    for nome, t in metricas.get("limiares_otimos", {}).items():
        if round(t, 2) != t:
            problemas.append(f"Limiar ótimo {nome} com mais de 2 casas: {t}")
    return problemas
