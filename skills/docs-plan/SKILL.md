---
name: docs-plan
description: Plan work under the DOCS method - decide between no plan, an SDDR or an AP, interview the user (grill with recommendations) and write the plan in `DOCS-Engenharia-de-Contexto/plans/`. Use when the user asks to plan, abrir/criar/planejar um SDDR ou AP, design a feature, rebuild or migration, break a big job into subplans for parallel agents, or turn a problem report / audio request / pedido.json into a plan (intake mode, no questions). Does not change product code.
---

# docs-plan

Planner. It never changes product code. Its output is a plan that agents can execute without
rediscovering anything.

`docs.py` means `python <docs skill directory>/scripts/docs.py` (the `docs` skill is installed next
to this one: `../docs/scripts/docs.py`).

## Workflow

1. **DOCS state.** Skip if the `docs` skill already ran its entry check this turn. Otherwise run
   `docs.py status`: `none` -> ask whether to create DOCS (bootstrap via the `docs` skill);
   `legacy`/`mixed` -> migrate first via the `docs` skill (never plan on top of an old layout).
2. **Intake?** If the input is a structured request (problem report, transcript + screen, a
   `pedido.json`), follow `references/intake.md` instead of the steps below. **Security audit or
   hardening of the whole system?** Load `../docs-plan-security-ap/SKILL.md` instead.
3. **Study before asking.** `docs.py list --active --subplans` (names only),
   `references/README.md`, then only the reference files and code the request touches. Everything
   you learn here is a question you do not ask.
4. **Decide the path** with `references/sizing.md`: no plan (hand to `docs-execute` direct mode),
   extend an active plan that already owns the scope, new SDDR, or new AP. Tell the user which and
   why in one line.
5. **Grill** until no blocking decision is open (`references/grill.md`).
6. **Write the plan.**
   - SDDR: `docs.py new-sddr --name "<name>"`, fill `prd.md` and `spec.md` (`references/sddr.md`).
   - AP: `docs.py new-ap --name "<name>"`, fill `architecting-plan/` and the AP `references/` first,
     then subplans with `docs.py new-subplan` and the waves (`references/ap.md`).
7. **Ready and committed.** When nothing is left to decide: `docs.py move <slug> ready` (for an AP
   this also readies its subplans), then commit the plan on the current branch
   (`docs(<slug>): plano`) so executors working in worktrees can see it.
8. **Hand off.** Report: plan path, one-paragraph summary, decisions taken, execution branch
   (`sddr/<slug>` or `ap/<slug>/integracao`), and for an AP the suggested preset. If the request
   implies doing the work ("quero adicionar", "implementa", "roda com agentes"), ask once:
   execute now? On yes, load `docs-execute`.

## Rules

- Be ambitious. Plan the whole job, not a timid slice; never shrink scope because of the context
  window - execution uses subagents and compaction.
- One feature = one SDDR. Never split related asks into several SDDRs.
- No plan for trivial changes.
- Plans point to code and references; they do not re-explain the system.
- Write an execution prompt only when execution will happen in another session; use
  `help/templates/execution-prompt.md` (under ~40 lines).
- All plan content in Portuguese (PT-BR); file and folder names without accents.

## Reference files

- `references/sizing.md` - no plan vs SDDR vs AP, with calibration examples.
- `references/grill.md` - how to interview.
- `references/sddr.md` - writing a good SDDR.
- `references/ap.md` - designing an AP for parallel agents.
- `references/intake.md` - autonomous mode for problem reports.
