---
paths:
  - "**/*.csv"
  - "**/*.parquet"
  - "**/*.xlsx"
  - "dados/**"
  - "data/**"
  - "exemplo/**"
---

Ao abrir arquivos de dados:
- Em `exemplo/`, os dados são sintéticos: pode ler e usar nos testes.
- Fora de `exemplo/`, leia só o cabeçalho e conte linhas. Não mostre linhas com nome, CPF, CNS, data de nascimento, endereço, telefone ou e-mail.
- Dados reais não deveriam estar nesta pasta. Se encontrar um, avise o Greg e sugira mover para a pasta privada com `mover_para_privado.ps1`.
