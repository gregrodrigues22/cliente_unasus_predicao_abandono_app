"""Predição de abandono de curso (UNA-SUS) em Python puro, sem interface.

Reproduz a inferência do app Streamlit legado (`_legado/app.py`):
- as 9 features na ORDEM EXATA do treino (a mesma de `modelos/metadata.json`);
- Q03 só existe quando o formulário inicial foi respondido; senão vale 0;
- `CatBoostClassifier.predict_proba` com `Pool(cat_features=[0, 2, 7, 8])`:
  classe 0 = abandono, classe 1 = conclusão;
- alerta quando P(abandono) >= limiar;
- SHAP nativo do CatBoost (log-odds da classe 1 = conclusão): valor negativo
  empurra para o abandono (aumenta o risco).

Tudo o que a tela mostra de numérico sai daqui; a paridade com o legado é
testada em tests/test_paridade.py.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from catboost import CatBoostClassifier, Pool

RAIZ = Path(__file__).resolve().parents[1]
MODELO = RAIZ / "modelos" / "model.cbm"
METADADOS = RAIZ / "modelos" / "metadata.json"

# Ordem exata do treino (não alterar). Conferida contra metadata.json e contra
# model.feature_names_ em tests/test_nucleo.py.
FEATURES: list[str] = [
    "status_formulario_inicial",                 # categórica
    "matricula_ingresso_inicio_dias",            # numérica
    "aluno_profissional_profissao_descricao",    # categórica
    "hist_12m_conclusoes",                       # numérica
    "hist_total_conclusoes",                     # numérica
    "hist_total_abandonos",                      # numérica
    "form_inicial_atual_q03_nivel_conhecimento", # numérica (0 a 10, condicional)
    "aluno_acesso_acesso_uf",                    # categórica
    "aluno_profissional_escolaridade_descricao", # categórica
]
CATEGORICAS: list[str] = [
    "status_formulario_inicial",
    "aluno_profissional_profissao_descricao",
    "aluno_acesso_acesso_uf",
    "aluno_profissional_escolaridade_descricao",
]
CAT_IDX: list[int] = [FEATURES.index(c) for c in CATEGORICAS]

# Rótulos de exibição (os mesmos do legado, função nice_label).
ROTULOS: dict[str, str] = {
    "status_formulario_inicial": "Status do formulário inicial",
    "matricula_ingresso_inicio_dias": "Dias desde o ingresso",
    "aluno_profissional_profissao_descricao": "Profissão",
    "hist_12m_conclusoes": "Conclusões (12m)",
    "hist_total_conclusoes": "Conclusões (total)",
    "hist_total_abandonos": "Abandonos (total)",
    "form_inicial_atual_q03_nivel_conhecimento": "Q03: nível de conhecimento",
    "aluno_acesso_acesso_uf": "UF de acesso",
    "aluno_profissional_escolaridade_descricao": "Escolaridade",
}

# Opções dos campos, na ordem do legado. Todas são reconhecidas pelo modelo
# (ver docs/decisoes.md); "Não respondeu" cai no ramo "diferente de Respondeu
# formulário", que é como o modelo trata a variável de dois níveis.
ESCOLARIDADES: list[str] = [
    "Ensino Fundamental", "Ensino Médio", "Técnico de Nível Médio", "Graduação",
    "Graduação Tecnológica", "Especialização", "Mestrado Profissional",
    "Mestrado Acadêmico", "Residência Médica", "Residência Multiprofissional",
    "Doutorado", "Não identificado",
]
UFS: list[str] = [
    "SP", "MG", "PE", "PR", "RJ", "BA", "RS", "CE", "SC", "GO", "ES", "DF", "PA", "MS",
    "PB", "AM", "MA", "SE", "MT", "RO", "RN", "AL", "PI", "TO", "AC", "AP", "RR",
    "Não identificado",
]
PROFISSOES: list[str] = [
    "Estudante", "Enfermeiro", "Médico", "Técnico de Enfermagem", "Farmacêutico",
    "Auxiliar de Enfermagem", "Biomédico", "Dentista", "Fisioterapeuta", "Biólogo",
    "Assistente Social", "Nutricionista", "Psicólogo", "Médico Veterinário",
    "Profissionais de Educação Física", "Fonoaudiólogo", "Terapeuta Ocupacional",
    "Agente Comunitário de Saúde", "Outros", "Não identificado",
]
RESPONDEU = "Respondeu formulário"
STATUS_FORMULARIO: list[str] = [RESPONDEU, "Não respondeu"]

# Faixas dos campos numéricos (as dos sliders do legado): (mínimo, máximo, passo).
FAIXAS: dict[str, tuple[float, float, float]] = {
    "hist_total_conclusoes": (0, 200, 1),
    "hist_12m_conclusoes": (0, 50, 1),
    "hist_total_abandonos": (0, 200, 1),
    "matricula_ingresso_inicio_dias": (0, 365, 1),
    "form_inicial_atual_q03_nivel_conhecimento": (0.0, 10.0, 0.5),
}

# Limiar de ALERTA sobre a probabilidade de abandono (classe 0), como no legado.
LIMIARES: dict[str, float] = {
    "0.30 (triagem ampla)": 0.30,
    "0.50 (padrão)": 0.50,
    "0.70 (mais precisão)": 0.70,
}
LIMIAR_PADRAO = "0.50 (padrão)"


@dataclass(frozen=True)
class Matricula:
    """Entrada de uma simulação. Valores padrão = os do formulário do legado."""
    escolaridade: str = "Graduação"
    uf: str = "SP"
    profissao: str = "Estudante"
    hist_total_conclusoes: int = 0
    hist_12m_conclusoes: int = 0
    hist_total_abandonos: int = 0
    dias_desde_ingresso: int = 30
    status_formulario: str = RESPONDEU
    q03: float = 5.0  # ignorado (vira 0) se o formulário não foi respondido

    def validar(self) -> None:
        if self.escolaridade not in ESCOLARIDADES:
            raise ValueError(f"Escolaridade fora das opções: {self.escolaridade!r}")
        if self.uf not in UFS:
            raise ValueError(f"UF fora das opções: {self.uf!r}")
        if self.profissao not in PROFISSOES:
            raise ValueError(f"Profissão fora das opções: {self.profissao!r}")
        if self.status_formulario not in STATUS_FORMULARIO:
            raise ValueError(f"Status do formulário fora das opções: {self.status_formulario!r}")
        numericos = {
            "hist_total_conclusoes": self.hist_total_conclusoes,
            "hist_12m_conclusoes": self.hist_12m_conclusoes,
            "hist_total_abandonos": self.hist_total_abandonos,
            "matricula_ingresso_inicio_dias": self.dias_desde_ingresso,
            "form_inicial_atual_q03_nivel_conhecimento": self.q03,
        }
        for nome, valor in numericos.items():
            lo, hi, _ = FAIXAS[nome]
            if not lo <= valor <= hi:
                raise ValueError(f"{ROTULOS[nome]} fora da faixa [{lo}, {hi}]: {valor}")

    @property
    def q03_efetivo(self) -> float:
        """Q03 que vai para o modelo: 0 quando o formulário não foi respondido (legado)."""
        return float(self.q03) if self.status_formulario == RESPONDEU else 0.0


@dataclass(frozen=True)
class Resultado:
    prob_abandono: float
    prob_conclusao: float
    limiar: float
    alerta: bool
    # (feature, SHAP em log-odds da conclusão), maior |SHAP| primeiro; as 9 features.
    shap: list[tuple[str, float]] = field(default_factory=list)
    shap_base: float = 0.0
    # Linha enviada ao modelo, com rótulos amigáveis (o "Dados enviados" do legado).
    dados_enviados: dict[str, object] = field(default_factory=dict)


@lru_cache(maxsize=1)
def carregar_modelo() -> CatBoostClassifier:
    if not MODELO.exists():
        raise FileNotFoundError(f"Modelo não encontrado: {MODELO}")
    m = CatBoostClassifier()
    m.load_model(str(MODELO))
    return m


@lru_cache(maxsize=1)
def metadados() -> dict:
    return json.loads(METADADOS.read_text(encoding="utf-8"))


def montar_linha(m: Matricula) -> list:
    """Linha para o modelo, na ordem exata de FEATURES e com os tipos do legado."""
    return [
        m.status_formulario,
        int(m.dias_desde_ingresso),
        m.profissao,
        int(m.hist_12m_conclusoes),
        int(m.hist_total_conclusoes),
        int(m.hist_total_abandonos),
        m.q03_efetivo,
        m.uf,
        m.escolaridade,
    ]


def prever(m: Matricula, limiar: float = LIMIARES[LIMIAR_PADRAO]) -> Resultado:
    m.validar()
    if not 0.0 < limiar < 1.0:
        raise ValueError(f"Limiar fora de (0, 1): {limiar}")
    modelo = carregar_modelo()
    linha = montar_linha(m)
    pool = Pool(data=[linha], cat_features=CAT_IDX)
    proba = modelo.predict_proba(pool)[0]  # [P(classe 0 = abandono), P(classe 1 = conclusão)]
    prob_abandono, prob_conclusao = float(proba[0]), float(proba[1])

    valores = modelo.get_feature_importance(data=pool, type="ShapValues")
    phi, base = valores[0, :-1], float(valores[0, -1])
    # Mesma ordenação do legado: argsort de |phi|, invertido.
    ordem = np.argsort(np.abs(phi))[::-1]
    shap = [(FEATURES[i], float(phi[i])) for i in ordem]

    return Resultado(
        prob_abandono=prob_abandono,
        prob_conclusao=prob_conclusao,
        limiar=float(limiar),
        alerta=prob_abandono >= limiar,
        shap=shap,
        shap_base=base,
        dados_enviados={ROTULOS[k]: v for k, v in zip(FEATURES, linha)},
    )
