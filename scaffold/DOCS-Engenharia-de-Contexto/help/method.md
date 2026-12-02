# DOCS method (v2)

DOCS is context infrastructure for AI agents working in this repository. Humans do not operate it;
agents do. Every rule here exists to make the next agent faster and cheaper: find the right context
quickly, plan ambitiously, execute in parallel, and leave behind only what is still true.

This file is managed by the `docs-skills` package. Do not edit it inside a project repository; it is
refreshed by `docs.py init`.

---

## 1. Truth hierarchy

1. Live code (and the live database schema).
2. The relevant plan (`prd.md` / `spec.md` while active, `reports/` once done).
3. `references/` - the repository's source of truth, summarized.
4. Everything else (old reports, git history).

When two sources disagree, the higher one wins and the lower one must be fixed in the same run.

## 2. Layout

```text
DOCS-Engenharia-de-Contexto/
  README.md            entry point: read order and cost rules
  .docs-version        package version that produced help/
  help/                this method + templates (managed by the package)
  references/          source of truth about the system, kept current
  utilities/           reusable prompts, commands, checklists, MCP usage for this system
  plans/
    01-draft/  02-ready/  03-running/  04-completed/  blocked/  abandoned/
```

Nothing else lives at the DOCS root. Binaries larger than 5 MB never live in DOCS (link to them).

## 3. Context cost rules

Context is the scarce resource. Read in funnel order and stop as soon as you know enough:

1. **Names first.** `docs.py list` (or a directory listing of `plans/*/`) shows plan names only.
   Never open a plan just because it exists.
2. **Index second.** `references/README.md` lists every reference file in one line each.
3. **Target files third.** Open only the reference files and the one plan that match the task.
4. **Code last, but always.** Code is the highest truth; confirm anything you are about to rely on.

Never read every plan, every report, or a whole folder to "get oriented".

## 4. Do I need a plan?

Decide before doing anything else. Be ambitious: models are strong, subagents and context
compaction exist, and stopping or shrinking scope because of the context window is never a valid
reason.

| Situation | Path |
| --- | --- |
| Trivial or obvious change (copy text, a style tweak, a one-place bug with an evident fix, a config value) | **No plan.** Execute directly (section 9). |
| One coherent change set that one agent can carry end to end - even if large (a full feature, a refactor of one module, a set of related fixes) | **SDDR** |
| Work that pays off being split into parallel units, or that needs architecture decisions spanning several modules (rebuilds, new platforms, cross-cutting migrations) | **AP** with subplans |
| Not sure which existing plan owns the context | Run the `docs` skill in analyze mode first |

Sizing rules:

- **Group, do not shred.** Related requests become one SDDR ("one feature = one SDDR"), never four.
- **No plan for trivia.** Writing a PRD for a text change is waste.
- **Plans are finite.** A plan has a scope and an end. No plan becomes the permanent "owner of a
  module". Durable knowledge about a module goes to `references/`; new work on it opens a new plan
  (or, if small, executes directly and edits the old report).
- **AP subplans are sized for agents.** One subplan = one coherent deliverable that one or two
  agents can execute, touching files mostly disjoint from the other subplans of the same wave.
  60 subplans is fine when the work is that big; 1 subplan means it should have been an SDDR.

## 5. Plan lifecycle

Statuses: `draft`, `ready`, `running`, `blocked`, `completed`, `abandoned`.

| Status | Folder | Meaning |
| --- | --- | --- |
| draft | `plans/01-draft/` | being planned |
| ready | `plans/02-ready/` | planned, nothing left to decide |
| running | `plans/03-running/` | executing |
| blocked | `plans/blocked/` | waiting on an external dependency (say which in status.md) |
| completed | `plans/04-completed/` | Definition of Done reached and recycled |
| abandoned | `plans/abandoned/` | dropped; immutable; resuming means a new plan in `01-draft/` |

**Invariant:** a top-level plan (SDDR or AP) lives in the folder matching the `status:` line of its
`status.md`. When the status changes, move the folder (`docs.py move <slug> <status>` does both).
AP subplans stay nested inside their AP; only their `status.md` changes.

`status.md` is a state card, not a diary. Keep it under ~25 lines:

```text
status: running
updated: 2026-12-01
type: sddr
branch: sddr/<slug>
next: <the single next step>
```

followed by `## Bloqueios` and at most a few lines of `## Notas`. History goes in `reports/`.

## 6. SDDR anatomy

```text
plans/<status>/<slug>__sddr/
  status.md        state card
  prd.md           what and why: problem, objective, scope in/out, decisions, acceptance criteria
  spec.md          how: areas and files, contracts, steps, dependencies, validation commands,
                   references to update at close-out
  references/      optional: material needed only by this plan
  reports/
    report.md      the plan's general report (one section per execution)
```

There are no `xx-sddd/` stage folders. Stages are sections of `spec.md`; dependencies are a
section of `spec.md`.

## 7. AP anatomy

```text
plans/<status>/<slug>__ap/
  status.md
  architecting-plan/
    01-vision.md              objective, motivation, locked decisions (what executors must not violate)
    02-scope-and-modules.md   scope, modules, contracts between subplans
    03-execution-waves.md     dependency graph, waves of parallel subplans, files owned by each
                              subplan, merge order, suggested execution preset
  references/                 AP-level context, built together with architecting-plan/
  NN-<slug>__sp/              subplans: status.md, prd.md, spec.md, reports/report.md
  final-report.md             written at close-out
```

Design order: `architecting-plan/` and `references/` first (use the global `references/` as input),
then decompose into subplans, then waves. A good AP is designed for parallel execution: each wave is
a set of subplans that can run at the same time without touching the same files.

Size caps (every subagent rereads these): `01-vision.md` ~80 lines, `02-scope-and-modules.md`
~150 lines, AP `references/` only what two or more subplans need (~200 lines per file), subplan
`prd.md` ~40 lines and `spec.md` ~100 lines.

## 8. Branches and review

- **Planning** (interactive) commits the plan on the current branch once it is `ready`, so
  executors working in worktrees can see it.
- **SDDR execution** commits on `sddr/<slug>`, branched from a commit that contains the plan.
- **AP execution** integrates on `ap/<ap-slug>/integracao`; each subplan commits on
  `ap/<ap-slug>/<NN-slug>`, branched from the integration branch. (`ap/<ap-slug>` alone is never a
  branch: git cannot hold it next to `ap/<ap-slug>/...`.)
- **Autonomous work** (intake) never touches the base branch: plan and execution both live on
  `sddr/<slug>`.
- Every DOCS change made by an execution (status moves, reports, references updates) is committed on
  the execution branch, so the branch carries the full story.
- Agents do not push or merge unless the user asks.
- **Always remind the user, once per turn, at the end:** `docs.py branches` lists unmerged `sddr/*`
  and `ap/*` branches with the plan status found on each; tell the user which wait for review and
  that they can ask an agent to review, validate and merge them.

## 9. Execution

**Direct (no plan).** Run `docs.py list --active` (names only) and search the DOCS folder for the
term you are changing (for example `rg -l "<term>" DOCS-Engenharia-de-Contexto`). Open a plan only
if its name clearly matches the area you are changing; then skim its report (or `prd.md` if it is
still active) for decisions about that exact thing. Otherwise just change the code. At the end ask:
did this change a documented truth? If yes, make the smallest edit to the reference file or report
that states it (a dated line in a report). Do not open a new plan.

**SDDR.** Move to `running`, execute against `prd.md`/`spec.md`, validate, then close out
(section 10).

**AP.** Orchestrated by the `docs-execute` skill: the user picks a model preset and the maximum
number of simultaneous agents (the planner only suggests them); each subplan runs in its own
worktree and branch, wave by wave.
Agents run light checks only (typecheck, unit tests of touched files); heavy commands (full build,
e2e, docker) run one at a time, by the orchestrator, on the integration branch.

**Execution prompt.** Only write one when the execution will happen in another session or agent.
Keep it under ~40 lines, point to `prd.md`/`spec.md` instead of repeating them, and put it at
`<plan>/execution-prompt.md`. It is recycled at close-out. Subagent briefs built during AP
orchestration are composed on the fly and never saved.

## 10. Close-out and Definition of Done

A plan is done when:

1. the acceptance criteria are met and validated, with evidence in `reports/report.md`;
2. every reference file made stale by the change has been updated (section 12);
3. the plan has been recycled (section 11);
4. `status: completed` and the folder is `plans/04-completed/`;
5. the work is committed on the plan branch and the user has been reminded to review it.

## 11. Recycling

Planning documents are disposable once executed. Reports and references are what remain.

On completion of an SDDR or AP subplan, before moving it to `completed`:

1. Add a `## Base do planejamento` section to `reports/report.md`: problem, objective, key decisions
   and why, scope boundaries that explain the result. Summarize; never paste the PRD. Whoever
   executed the plan writes it while prd/spec are still in context.
2. Delete `prd.md`, `spec.md`, `execution-prompt.md` (and, in migrated plans, `dependencies.md` and
   leftover stage folders) with `docs.py recycle <plan> --apply`.
3. Keep `status.md`, `reports/` and `references/`.

On completion of an AP: write `final-report.md` (what was built, per-subplan summary, locked
decisions that still hold, open risks), move durable architecture to the global
`references/architecture/`, then delete `architecting-plan/`.

Later small changes in the same area do not reopen the plan: edit the existing report in place
(add a dated line under the relevant section).

## 12. references/

`references/` is the drawer of truths about this system. It is read often and must stay correct.

| Folder | Holds |
| --- | --- |
| `architecture/` | system overview, stack, modules and boundaries, key flows, locked architecture decisions, requirements packages |
| `database-documentation/` | schema summary, important tables and relations, indexes, data volumes, query pitfalls |
| `api-documentations/` | endpoints, contracts, auth, webhooks exposed by the system |
| `build-documentation/` | build, deploy, environments, servers and capacity, number of users and load, jobs and workers |
| `integrations/` | external services, MCP connections, credentials *location* (never values), webhooks consumed |
| `execution-references/` | how to run, test and validate locally; known pitfalls and their fixes |

Rules:

- Every reference file starts with:
  ```text
  # <title>
  conferido em: YYYY-MM-DD
  fontes: <comma-separated repo paths this file summarizes>
  ```
  `docs.py check` flags a file as stale when any source changed after `conferido em`.
- `references/README.md` lists every file in one line: path, one-sentence purpose, `conferido em`.
- A plan that changes a truth updates the reference file in the same branch, as part of its DoD.
- Summaries, not copies: point to code paths instead of pasting code or full schemas.
- Never store secrets, connection strings, personal data, or large binaries.

## 13. utilities/

Reusable material another agent may need to operate this system: prompts for recurring tasks
(e.g. "regenerate the price table"), command recipes, checklists, how to use a given MCP server here.
A prompt written to execute one specific plan never goes here - it belongs to the plan and is
recycled with it.

## 14. Autonomous intake

A plan can start from a structured request instead of a conversation (for example the in-app
"report a problem" button: audio transcript + screen/route + context). The `docs-plan` skill in
intake mode always turns it into an SDDR (a compact one when the fix is small) without asking
questions; the `docs-execute` skill executes it, recycles it and commits everything on
`sddr/<slug>`. Nothing is merged; the user is reminded of the branch and finds the report there.
Request format: `help/templates/intake.md`.

## 15. Anti-patterns

```text
x opening a plan for a trivial change
x splitting one feature into several SDDRs
x keeping a plan alive as the permanent owner of a module
x status.md used as a diary
x writing the same context in prd, spec, prompt and report
x keeping prd/spec/prompts after completion
x reading all plans or a whole folder to get oriented
x a plan folder whose location disagrees with its status line
x references that summarize code that has since changed
x secrets, personal data or binaries > 5 MB inside DOCS
x stopping or shrinking scope because of the context window
x merging or pushing without the user asking
```
