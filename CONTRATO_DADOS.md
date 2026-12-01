# Contrato dos dados

Os dados reais ficam na pasta privada (espelho deste projeto, em dados/). O Claude não vê.
Aqui fica só a descrição, para escrever e testar o código com a amostra em `exemplo/oof_sintetico.csv`.

## oof_all.parquet
- O que é: predições fora da dobra (OOF) da validação cruzada do modelo CatBoost de abandono.
- Uma linha representa: uma matrícula de aluno em um curso da UNA-SUS (dado individual).
- Tamanho aproximado (linhas): cerca de 219 mil, segundo o Greg; 4.187 KB.
- Quem lê: só `scripts/gerar_metricas_explicacao.py --modo real`, que usa apenas `y_true` e `y_pred_proba` (sem colunas de grupo desde 2026-12-01), não imprime linhas e grava só agregados em `assets/metricas_explicacao.json`.
- Colunas (nomes conferidos com `pyarrow.parquet.read_schema` em 2026-12-01; tipos e faixas segundo o código do legado e o treino):

| coluna | tipo | descrição | valores possíveis ou faixa |
|---|---|---|---|
| row_id | inteiro | identificador da linha | não usado |
| fold | inteiro | dobra da validação cruzada | não usado |
| y_true | inteiro | desfecho observado | 1 = conclusão, 0 = abandono |
| y_pred_proba | real | P(conclusão) prevista fora da dobra | 0 a 1 |
| status_formulario_inicial | texto | respondeu o formulário inicial | "Respondeu formulário" ou outro nível |
| matricula_ingresso_inicio_dias | inteiro | dias desde o ingresso | 0 ou mais |
| aluno_profissional_profissao_descricao | texto | profissão | as 20 opções da tela e outras |
| hist_12m_conclusoes | inteiro | conclusões nos últimos 12 meses | 0 ou mais |
| hist_total_conclusoes | inteiro | conclusões no total | 0 ou mais |
| hist_total_abandonos | inteiro | abandonos no total | 0 ou mais |
| form_inicial_atual_q03_nivel_conhecimento | real | Q03 do formulário inicial | 0 a 10 |
| aluno_acesso_acesso_uf | texto | UF de acesso | 27 UFs e "Não identificado" |
| aluno_profissional_escolaridade_descricao | texto | escolaridade | as 12 opções da tela e outras |
