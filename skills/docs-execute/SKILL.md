---
name: docs-execute
description: Execute work under the DOCS method - small direct changes without a plan, an SDDR end to end, or an AP orchestrated with parallel subagents in worktrees (asks the model preset and parallelism first), then close out (references updated, plan recycled, moved to completed, committed on its sddr/* or ap/* branch). Also reviews and merges pending sddr/ap branches when the user asks. Use when the user asks to executar, implementar, corrigir, continuar um plano, rodar o AP, or revisar/mergear uma branch sddr.
---

# docs-execute

Executor and orchestrator. Code is the highest truth; the plan is the contract; `references/` is
the map.

`docs.py` means `python <docs skill directory>/scripts/docs.py` (the `docs` skill is installed next
to this one: `../docs/scripts/docs.py`).

## Entry

Skip if the `docs` skill already ran its entry check this turn. Otherwise run `docs.py status`:
`legacy`/`mixed` -> stop and propose migrate mode (`docs` skill); `none` -> no DOCS, so just do the
work normally without DOCS steps (do not create DOCS unasked).

## Pick the mode

| Situation | Mode | Read |
| --- | --- | --- |
| No plan named and the change is trivial | direct | `references/direct.md` |
| An SDDR (by name, path, or found with `docs.py list --active`) | SDDR | `references/sddr.md` |
| An AP | AP orchestration | `references/ap-orchestration.md` + `references/presets.md` |
| "review / validate / merge branch sddr/... or ap/..." | review-merge | `references/review-merge.md` |

Non-trivial work without a plan: load `docs-plan` first (full workflow, grill limited to blocking
questions), then come back and execute.

## Always

- Funnel reading: plan names -> the one plan -> the references it points to -> code.
- Never stop or shrink scope because of the context window. Delegate parts to subagents, rely on
  compaction, and keep `reports/report.md` current as the handoff.
- Plan executions commit on their branch (`sddr/<slug>`, `ap/<slug>/<NN-slug>`,
  `ap/<slug>/integracao`). Never push or merge into the base branch unless the user asks.
- When the checkout is shared with other sessions or has uncommitted work, execute in a worktree.
- Heavy commands (full build, e2e, docker) run one at a time and never inside parallel worktrees.
  Repository and harness rules about worktrees, databases and environment files take precedence;
  for model choice, the preset the user picks for this run takes precedence (`presets.md`).
- Close out every plan with `references/close-out.md`.
- **End of turn, once:** `docs.py branches`; list each pending branch with its plan status and tell
  the user they can ask an agent to review, validate and merge it.

## Reference files

- `references/direct.md` - small changes without a plan.
- `references/sddr.md` - executing an SDDR.
- `references/ap-orchestration.md` - waves of subagents in worktrees.
- `references/presets.md` - model presets and parallelism.
- `references/close-out.md` - Definition of Done, references, recycle, commit, reminder.
- `references/review-merge.md` - reviewing and merging a pending branch.
