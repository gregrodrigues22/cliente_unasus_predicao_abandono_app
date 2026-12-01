# Cliente UNA-SUS - Predição de Abandono de Curso

Este arquivo é lido sozinho em toda conversa aberta nesta pasta. As regras gerais (segredos, terminal, nomes, qualidade) vêm de `C:\Projetos\codigo\CLAUDE.md`, que também é carregado sozinho: não repita aqui, só complemente.

## O que é
Reescrita em Reflex do app Streamlit `app_predicao_abandono_curso`, que estima a probabilidade de abandono de um curso da UNA-SUS a partir de 9 variáveis da matrícula, com um modelo CatBoost já treinado. Usuários: gestores e tutores da UNA-SUS, como apoio a ações de retenção. Pronto quando a predição bate com o legado (testes de paridade), a tela de explicação mostra só agregados gerados da base real, e o app está no ar na VM.

## Classificação
- Grupo: cliente
- Cliente ou tema: UNA-SUS, predição de abandono de curso
- Repositório: `cliente_unasus_predicao_abandono_app` (privado), GitHub
- Pasta privada: `C:\Projetos\privado\p2p\consultoria\publica\unasus\cliente_unasus_predicao_abandono_app` (`dados\oof_all.parquet`)
- Responsável pelas decisões: Greg

## Estrutura
```
nucleo/predicao.py        predição em Python puro: features na ordem do treino, Q03 condicional, CatBoost, alerta, SHAP
nucleo/metricas.py        agregados da explicação (ROC, PR, limiares, decis, histograma, grupos) com supressão
abandono/                 app Reflex: estado.py, estado_explicacao.py, componentes/layout.py, paginas/
modelos/                  model.cbm e metadata.json, copiados sem alteração do legado
assets/                   unasus_simbolo.png, estilo.css e metricas_explicacao.json (só agregados)
exemplo/                  matriculas_sinteticas.csv (200) e oof_sintetico.csv (5.000), ambos sintéticos
scripts/                  gerar_exemplo.py, gerar_referencia_legado.py, gerar_metricas_explicacao.py
tests/                    paridade com o legado, núcleo, métricas e tela
deploy/, Dockerfile       Docker + Caddy na vm-apps-sp (docs/deploy_vm.md)
_legado/                  clone do app antigo SEM o parquet, só consulta (fora do git)
```

## Como rodar
- Ambiente: `.venv` nesta pasta; `requirements.txt` (app) e `requirements-dev.txt` (testes e scripts).
- Modo exemplo (o Claude pode rodar): `reflex run` e abrir http://localhost:3000. A explicação usa o JSON gerado de dados sintéticos (`python -X utf8 scripts/gerar_metricas_explicacao.py --modo exemplo`).
- Modo real (só o Greg, no terminal dele): `rodar_real.ps1 scripts/gerar_metricas_explicacao.py --modo real`. Lê o parquet da pasta privada e grava `assets/metricas_explicacao.json`.
- Testes: `python -X utf8 -m pytest`
- Regerar a referência do legado (precisa de `_legado/` e de `requirements-dev.txt`): `python -X utf8 scripts/gerar_referencia_legado.py`

## Dados
| Fonte | Onde fica | Sensível? | Como o Claude acessa |
|---|---|---|---|
| OOF da validação (`oof_all.parquet`, cerca de 219 mil matrículas segundo o Greg: row_id, fold, y_true, y_pred_proba e as 9 features) | pasta privada, `dados\` | sim, dado individual de aluno | não acessa; só o esquema (nomes das colunas) |
| Métricas agregadas | `assets/metricas_explicacao.json` | não (agregado; sem resultados por UF, profissão ou escolaridade, porque o site é aberto) | leitura direta |
| Matrículas e OOF sintéticos | `exemplo/` | não | leitura direta |
| Modelo | `modelos/model.cbm` | não contém linhas da base | leitura direta |

## Deploy
VM compartilhada `vm-apps-sp`, Docker publicado só em `127.0.0.1:3022`, atrás do Caddy do sistema, sem senha por decisão do Greg (site aberto em https://app-predicaoabandonocurso.patients2python.com.br). Roteiro em `docs/deploy_vm.md`. Deploy é sempre do Greg ou com o ok dele.

## Regras deste projeto
- Dado individual de aluno NUNCA entra na pasta de código nem no repositório: nada de `.parquet`, CSV real, `row_id` ou linha da base. O OOF fica só na pasta privada e só o Greg o lê, em modo real.
- As telas mostram só probabilidades da simulação digitada e agregados. Não existe explicação local de matrícula real (o legado tinha; foi removida).
- O site é aberto: não publicar resultados por UF, profissão ou escolaridade sem ok do Greg e da UNA-SUS. Se voltar a publicar, todo agregado por grupo passa pela supressão de `nucleo/metricas.py` (n < 10 e supressão secundária) e pela `validar()`; o script recusa gravar se ela falhar.
- Nunca abrir, ler ou imprimir o `oof_all.parquet`. Para conferir colunas, só `pyarrow.parquet.read_schema(...).names`.
- `_legado/` é só consulta: nunca commit nem push nele. Clonar sempre sem o parquet (sparse-checkout com aspas simples no Git Bash).
- Toda mudança em `nucleo/predicao.py` precisa manter `tests/test_paridade.py` passando.
- Convenção: tudo em probabilidade de ABANDONO (classe 0); SHAP negativo = empurra para o abandono, em vermelho nas duas telas.

## Revisão
Antes de entregar algo grande (análise, versão do app, relatório), chame o agente `revisor` (`.claude/agents/revisor.md`) passando só o resultado e o objetivo, e aplique ou registre o que ele apontar.

## Decisões
Decisões e premissas ficam em `docs/decisoes.md`, uma por linha com data. Leia antes de propor mudar algo que já foi decidido.
