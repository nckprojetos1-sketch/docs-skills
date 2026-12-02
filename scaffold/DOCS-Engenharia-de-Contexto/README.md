# DOCS - Engenharia de Contexto

This folder is context infrastructure for AI agents. If you are an agent about to change this
repository, read this page first (it is short), then follow the funnel below.

## Read order (stop as soon as you know enough)

1. Plan names only: `plans/*/` (or `python <docs skill>/scripts/docs.py list`). Do not open plans
   that do not match your task.
2. `references/README.md` - one line per reference file.
3. The reference files and the single plan that match your task.
4. The code. It is the highest truth.

## What lives here

| Path | Purpose |
| --- | --- |
| `references/` | source of truth about this system (architecture, database, API, build/deploy, integrations, how to run and validate). Keep it current. |
| `utilities/` | reusable prompts, commands, checklists, MCP usage for this system |
| `plans/<status>/` | active and finished plans (`__sddr`, `__ap`), placed by status |
| `help/method.md` | the full method: when to plan, plan anatomy, lifecycle, recycling, rules |
| `help/templates/` | templates for plans, reports, reference files, intake requests |

## Rules you must not skip

- Trivial change? No plan. Just do it, then fix any documented truth it changed.
- Changed a truth described in `references/`? Update that file and its `conferido em` date.
- Executing a plan? Work on `sddr/<slug>` or `ap/<ap>/<subplan>`, never merge or push unasked, and
  remind the user of unmerged DOCS branches at the end.
- Finished a plan? Recycle it: planning basis goes into `reports/report.md`, then delete
  `prd.md`, `spec.md` and any execution prompt.

Skills that operate this folder: `docs` (entry, bootstrap, migrate, analyze, review),
`docs-plan`, `docs-plan-security-ap`, `docs-execute`, `docs-recycle`, `docs-pdf-context`.
