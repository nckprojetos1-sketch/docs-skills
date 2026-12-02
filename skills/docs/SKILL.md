---
name: docs
description: Entry point of the DOCS context-engineering method (folder `DOCS-Engenharia-de-Contexto/`). Use in a repository that has DOCS, or when the user asks to create one - to create DOCS and document the system (iniciar/criar o DOCS, documentar o sistema), migrate or clean an old DOCS layout (migrar/atualizar/limpar o DOCS), find which plan owns a change (qual plano e dono, onde esta o contexto), review DOCS health (revisar o DOCS, references desatualizadas), list pending sddr/ap branches, or route any DOCS request to docs-plan, docs-plan-security-ap, docs-execute, docs-recycle or docs-pdf-context. Also for /docs and /docs-init.
---

# docs

DOCS is context infrastructure written for AI agents. This skill is its entry point: it checks the
repository's DOCS state, routes the request, and keeps the user aware of pending branches.

`docs.py` below means `python <this skill's directory>/scripts/docs.py`. It prints JSON. Add
`--repo-path <repo>` when the current directory is not inside the target repository.

## Entry (once per task, when this skill is first loaded)

Run `docs.py status` (read-only) and act on `layout`:

- `none` - no DOCS here. Do not create one unless the user asked for DOCS. If they did, run
  `docs.py init` and continue in **bootstrap** mode (`references/bootstrap.md`).
- `legacy` / `mixed` - old layout. Propose **migrate** mode (`references/migrate.md`) before planning
  or executing anything; answer plain questions without migrating.
- `v2` - ready. If `help_outdated` is true, run `docs.py init` (it refreshes `help/` only) and
  commit that refresh together with the work. Then route.

Keep `pending_branches` for the end of the turn (see Rules).

## Route

| The user wants to... | Do |
| --- | --- |
| create/prepare DOCS, document the system | bootstrap mode |
| migrate, clean or update an old DOCS | migrate mode |
| plan a feature, a fix, a rebuild; open an SDDR or AP; turn a problem report into a plan | load `docs-plan` |
| plan a security audit, verification or hardening of the system (AP de seguranca) | load `docs-plan-security-ap` |
| implement, fix, change something, continue or execute a plan, review/merge an `sddr/*` or `ap/*` branch | load `docs-execute` |
| clean up a finished plan | load `docs-recycle` |
| turn a requirements PDF into context | load `docs-pdf-context` |
| know which plan owns something / where the context is | analyze mode (below) |
| check DOCS health | review mode (`references/review.md`) |

A small, obvious change never gets a plan: route it to `docs-execute` (direct mode).

Sibling skills are installed next to this one (`../docs-plan/SKILL.md`, ...). Load the selected
skill's `SKILL.md` and follow it; it becomes the contract for the rest of the turn (skip its own
entry check: you already ran `docs.py status`). If it cannot be found, tell the user which skill to
invoke. Ask the user only when the route is genuinely ambiguous and changes the outcome.

## Analyze mode

Goal: name the narrowest owner of the context, cheaply.

1. `docs.py list --active --subplans` - names only. Add completed plans (`docs.py list`) only when
   the question is about past work.
2. For at most two candidates whose names match, open only `status.md` and `reports/report.md`
   (or `prd.md` if active).
3. Confirm against the code the request touches.
4. Answer with `owner` (plan path or `none`), `evidence` (files read) and one `recommendation`:
   `direct-change`, `extend-active-plan`, `new-sddr` or `new-ap` (sizing rules:
   `DOCS-Engenharia-de-Contexto/help/method.md` section 4). Completed plans are never reopened: new
   work gets a new plan, or a direct change that adds a dated line to the old report.

## Rules that apply in every mode

- Read in funnel order: plan names -> `references/README.md` -> target files -> code. Never read
  every plan or a whole folder to get oriented. Open `help/method.md` only for the section you need.
- Never print, copy or store secrets, connection strings or personal data.
- Ask before deleting anything the method does not define as disposable (recycled planning files,
  items of a migration manifest the user approved).
- Bootstrap and migration work is committed on a `docs/<topic>` branch; never merge or push unless
  the user asks.
- **End of turn, once:** if `pending_branches` (from `docs.py status` or `docs.py branches`) is not
  empty, list them in one line each with their plan status, and tell the user they can ask an agent
  to review, validate and merge them.

## Reference files

- `references/bootstrap.md` - document a repository that has no DOCS yet.
- `references/migrate.md` - convert an old DOCS (plans-to-be-executed, 01-sddd, agent-audit...).
- `references/review.md` - health check and fixes.
