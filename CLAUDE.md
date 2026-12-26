# f1-roleplay

## Commits

Siga o [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/):
`tipo(escopo): descrição`, em português, no imperativo, com inicial minúscula e
sem ponto final.

- **Tipos:** `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`.
- **Escopo:** opcional; a parte afetada, como `gravador`, `consulta` ou `simulador`.
- **Quebra de compatibilidade:** `!` antes dos dois-pontos e rodapé `BREAKING CHANGE:`.

Exemplo: `feat(gravador): grava os danos do carro`

## Branches

`tipo/descricao-curta`, com os mesmos tipos dos commits, em minúsculas, sem
acentos e com hífens. Exemplo: `feat/resumo-corrida`.

- `main` guarda só o que já foi testado; não faça commits direto nela.
- Um branch por assunto, criado a partir da `main`.
