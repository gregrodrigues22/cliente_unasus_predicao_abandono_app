# Dados de exemplo

Só dados sintéticos ou públicos, com a mesma estrutura dos reais (mesmas colunas e tipos). É com eles que o Claude testa o código.
Dados reais ficam na pasta privada (`C:\Projetos\privado\<mesmo caminho>\dados\`) e só são usados em modo real, pelo Greg.

Arquivos (gerados por `scripts/gerar_exemplo.py`, semente fixa):
- `matriculas_sinteticas.csv`: 200 matrículas no formato que o modelo recebe (as 9 features com os nomes do treino). Usadas na paridade com o legado.
- `oof_sintetico.csv`: 5.000 linhas no esquema do `oof_all.parquet` (`y_true`, `y_pred_proba`, UF, escolaridade, profissão), com AP e RR raros para exercitar a supressão. Base do modo exemplo de `scripts/gerar_metricas_explicacao.py`.
