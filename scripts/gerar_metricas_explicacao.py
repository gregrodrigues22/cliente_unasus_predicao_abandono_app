"""Gera assets/metricas_explicacao.json, o único dado que a tela de explicação lê.

Dois modos:
- exemplo (padrão; o Claude pode rodar): lê exemplo/oof_sintetico.csv (sintético).
- real (só o Greg, no terminal dele): lê o oof_all.parquet da pasta privada, que nunca
  entra na pasta de código. Caminho padrão: o espelho privado do projeto (convenção do
  p2p_privado: C:/Projetos/codigo/... -> C:/Projetos/privado/...) + dados/oof_all.parquet;
  pode ser trocado com --entrada ou pela variável P2P_OOF_ABANDONO.

Em qualquer modo, o script lê só as colunas necessárias (alvo, probabilidade e as 3 de
grupo, se existirem), não imprime nenhuma linha, calcula os agregados com
nucleo/metricas.py e se recusa a gravar se a validação achar grupo visível com menos
de 10 alunos.

Uso:
  python -X utf8 scripts/gerar_metricas_explicacao.py --modo exemplo
  python -X utf8 scripts/gerar_metricas_explicacao.py --modo real
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from nucleo.metricas import GRUPOS, calcular_metricas, escolher_colunas, validar  # noqa: E402

SAIDA = RAIZ / "assets" / "metricas_explicacao.json"
EXEMPLO = RAIZ / "exemplo" / "oof_sintetico.csv"
REAL_FIXO = Path("C:/Projetos/privado/p2p/consultoria/publica/unasus/"
                 "cliente_unasus_predicao_abandono_app/dados/oof_all.parquet")


def caminho_real_padrao() -> Path:
    """Espelho privado deste projeto (convenção do p2p_privado): troca .../codigo/... por
    .../privado/... e acrescenta dados/oof_all.parquet. Se a pasta não seguir a convenção,
    usa o caminho fixo do PC do Greg."""
    partes = RAIZ.parts
    nomes = [p.lower() for p in partes]
    if "codigo" in nomes:
        i = nomes.index("codigo")
        return Path(*partes[:i], "privado", *partes[i + 1:], "dados", "oof_all.parquet")
    return REAL_FIXO


def ler_colunas(caminho: Path) -> list[str]:
    if caminho.suffix == ".parquet":
        import pyarrow.parquet as pq
        return list(pq.read_schema(caminho).names)
    import pandas as pd
    return list(pd.read_csv(caminho, nrows=0).columns)


def ler(caminho: Path, colunas: list[str]):
    import pandas as pd
    if caminho.suffix == ".parquet":
        return pd.read_parquet(caminho, columns=colunas)
    return pd.read_csv(caminho, usecols=colunas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--modo", choices=["exemplo", "real"], default="exemplo")
    ap.add_argument("--entrada", type=Path, help="caminho do OOF (troca o padrão do modo)")
    ap.add_argument("--saida", type=Path, default=SAIDA)
    args = ap.parse_args()

    if args.entrada and args.modo == "exemplo" and args.entrada.suffix == ".parquet":
        raise SystemExit("Pare: parquet só em --modo real (fora da pasta de código).")
    if args.entrada:
        entrada = args.entrada
    elif args.modo == "real":
        entrada = Path(os.environ.get("P2P_OOF_ABANDONO", caminho_real_padrao()))
    else:
        entrada = EXEMPLO
    entrada = entrada.resolve()
    if args.modo == "real" and RAIZ in entrada.parents:
        raise SystemExit("Pare: em modo real o OOF precisa estar fora da pasta de código (na pasta privada).")
    if not entrada.exists():
        raise SystemExit(f"Arquivo não encontrado: {entrada}")

    todas = ler_colunas(entrada)
    alvo, proba = escolher_colunas(todas)
    grupos_presentes = [c for c in GRUPOS if c in todas]
    print(f"Modo {args.modo}. Colunas no arquivo: {len(todas)}. Alvo: {alvo}. Probabilidade: {proba}.")
    print(f"Colunas de grupo encontradas: {grupos_presentes or 'nenhuma (a seção por grupo fica vazia)'}")

    df = ler(entrada, [alvo, proba, *grupos_presentes])
    metricas = calcular_metricas(df[alvo].to_numpy(), df[proba].to_numpy(),
                                 {c: df[c].tolist() for c in grupos_presentes})
    del df

    problemas = validar(metricas)
    if problemas:
        raise SystemExit("JSON NÃO gravado. Problemas:\n- " + "\n- ".join(problemas))

    metricas["fonte"] = ("OOF da validação cruzada" if args.modo == "real"
                         else f"sintético ({entrada.name})")
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(metricas, ensure_ascii=False, indent=1), encoding="utf-8")
    r = metricas["resumo"]
    suprimidos = sum(l["suprimido"] for g in metricas["grupos"] for l in g["linhas"])
    print(f"Gravado {args.saida} ({args.saida.stat().st_size / 1024:.0f} KB). n = {r['n']}, "
          f"AUC = {r['auc']:.3f}, AP (abandono) = {r['ap']:.3f}, grupos suprimidos = {suprimidos}.")
    print("Validação: nenhum grupo visível com menos de 10 alunos.")


if __name__ == "__main__":
    main()
