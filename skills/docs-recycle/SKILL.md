---
name: docs-recycle
description: Recycle an executed DOCS plan - fold the planning basis into reports/report.md, move durable knowledge to references/, delete prd.md, spec.md and execution prompts (for an AP also architecting-plan/, writing final-report.md). Also micro-updates an existing report when a small later change touches a finished plan's area. Use after an SDDR, AP subplan or AP is executed, or when asked to reciclar/limpar/consolidar um plano concluido, apagar PRD/SPEC depois da execucao.
---

# docs-recycle

After execution, planning documents are disposable; reports and references remain. This skill does
the judgment part (what to keep, where) and lets `docs.py recycle` do the deletion.

`docs.py` means `python <docs skill directory>/scripts/docs.py` (`../docs/scripts/docs.py`).

## Recycle an SDDR or AP subplan

1. **Gate.** The plan was executed: there is evidence of execution with validation, in
   `reports/report.md` or in dated reports inside `reports/` (common in migrated plans). Abandoned
   plans are never recycled (they stay as they are).
2. **Read** `prd.md`, `spec.md`, `reports/` and `status.md` of the plan - skip whatever is already
   in your context (the executor usually has prd/spec loaded). Nothing else.
3. **Write `## Base do planejamento`** in `reports/report.md` (skip if it is already filled - AP
   subagents write it before returning). Create the report from `help/templates/report.md` if it
   does not exist; if the plan has many dated reports, keep them and make `report.md` the general
   report that summarizes and lists them. Include, in a few lines each:
   - problem and objective;
   - key decisions and why (including assumptions taken in autonomous mode);
   - scope boundaries that explain the result;
   - where it lives in the code (`## Onde olhar no codigo`).
   Summarize. Never paste the PRD or SPEC. Drop checklists, speculative steps, temporary commands.
4. **Promote durable truths.** Anything that describes how the system is now (not how the work was
   done) and is missing from `references/` goes there, with the header and an index line.
5. **Delete**: `docs.py recycle <slug or ap-slug/NN-slug>` (dry run) to see the list, then
   `--apply`. It removes `prd.md`, `spec.md`, `dependencies.md` and execution prompts; it keeps
   `status.md`, `reports/` and `references/`.
6. If the plan is not `completed` yet, the caller (`docs-execute` close-out) moves it next.

## Recycle an AP

1. Every subplan is completed (or abandoned) and recycled.
2. Write `final-report.md` from `help/templates/final-report.md`: what was built, one line per
   subplan, decisions that still hold, open risks. If an old `final-reports/` folder exists, fold it
   in.
3. Move durable architecture (locked decisions that still hold, module boundaries, contracts) from
   `architecting-plan/` and the AP `references/` into the global `references/architecture/` (and
   other domains as fits). Keep in the AP `references/` only what is useful to understand this AP.
4. `docs.py recycle <ap-slug> --apply` deletes `architecting-plan/` and `final-reports/`.

## Micro-update

A small later change in the area of a completed plan does not reopen it. Add a dated line under the
relevant section of that plan's `reports/report.md` (and fix `references/` if a truth changed).

## Output

Plan recycled, report path, references created or updated, files deleted.
