# Predição de Abandono de Curso (UNA-SUS)

App de apoio à decisão para gestores e tutores da UNA-SUS: estima a probabilidade de abandono de um curso a partir de 9 variáveis da matrícula (modelo CatBoost) e explica o desempenho do modelo com métricas agregadas.

## Como usar
1. Crie o ambiente: `python -m venv .venv`, ative e instale `pip install -r requirements-dev.txt`.
2. Gere as métricas de exemplo (dados sintéticos): `python -X utf8 scripts/gerar_metricas_explicacao.py --modo exemplo`.
3. Rode o app: `reflex run` e abra http://localhost:3000.
4. Testes: `python -X utf8 -m pytest`.

## Estrutura
- `nucleo/`: predição e métricas em Python puro, sem interface.
- `abandono/`: telas em Reflex (predição e explicação do modelo).
- `modelos/`: modelo CatBoost e metadados do treino.
- `assets/metricas_explicacao.json`: único dado lido pela tela de explicação, só com agregados.
- `exemplo/`: matrículas e OOF sintéticos.
- `scripts/`: geração dos dados sintéticos, da referência de paridade com o app antigo e das métricas.
- `tests/`: paridade com o app antigo, núcleo, métricas e tela.
- `deploy/`, `Dockerfile`, `docs/deploy_vm.md`: publicação em VM com Docker e Caddy.

## Dados
Os dados individuais dos alunos não ficam neste repositório. O arquivo de predições da validação cruzada é lido só por `scripts/gerar_metricas_explicacao.py --modo real`, fora da pasta do código, e o que entra aqui é o JSON de agregados, com grupos de menos de 10 alunos suprimidos. Acesso à base: solicitar à UNA-SUS.

## Contato
Gregório Victor Rodrigues · Patients2Python · contato@patients2python.com.br
