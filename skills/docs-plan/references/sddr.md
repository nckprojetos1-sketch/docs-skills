# Writing an SDDR

Files (from `docs.py new-sddr`): `status.md`, `prd.md`, `spec.md`. Reports and `references/` appear
during execution, only if needed.

## prd.md - what and why (aim for under ~80 lines)

- **Problema**: the current behavior, with evidence (screen/route, log, user report quote).
- **Objetivo**: the result the user perceives.
- **Escopo**: in and out, explicit.
- **Decisoes**: every decision from the grill with its reason.
- **Criterios de aceite**: testable checkboxes.

## spec.md - how (aim for under ~150 lines)

- **Areas e arquivos**: real paths. Point; do not paste code.
- **Contratos**: APIs, types, tables, events that change or are relied on.
- **Etapas**: ordered steps. Stages are sections here, never folders.
- **Dependencias**: other plans, services, data, people. Implicit dependencies are bugs.
- **Validacao**: real commands and expected evidence; manual checks when needed.
- **References a atualizar no fechamento**: the reference files this change makes stale.

## Quality bar

- An executor with no memory of the conversation can do the work from prd + spec + code.
- No re-explaining the system: link `references/` files instead.
- No speculative implementation detail that the executor should decide while reading the code.
- `status.md` gets `next:` filled with the first execution step.
