---
name: git
description: Convenções de Git para todos os repositórios. Carregue antes da primeira operação com Git ou PRs na sessão, inclusive consultas de status, histórico e diffs, ou trabalho com branches, commits, pushes e merges.
---

# Git

Se o repositório tiver convenções próprias (no `CLAUDE.md`, no `AGENTS.md` ou numa skill `git` do projeto), elas valem por cima destas.

- Use [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/): `tipo(escopo): descrição` ou `tipo: descrição` se o escopo não ajudar. Escolha o tipo pelo propósito (`feat`, `fix`, `docs`, `refactor`, `test`, `ci`, `chore`). Use uma descrição curta em português, no imperativo e sem ponto final. Vale também para commits de automações.
- Use uma branch por sessão e abra uma PR para a branch principal, ou reutilize a PR dessa branch.
- Não faça push direto na branch principal.
- Assim que confirmar o merge da PR, volte para a branch principal com `git switch <principal>` e sincronize com `git pull --ff-only origin <principal>`. Se isso não for possível sem afetar alterações locais, preserve-as e informe o bloqueio.
- Nunca mova nem apague uma tag existente.
