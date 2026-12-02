# AP orchestration: waves of subagents

You are the orchestrator. Subagents execute subplans; you integrate, validate, and keep the DOCS
state true. Never read every subplan spec yourself - the subagents do.

## 1. Prepare

1. Read the three `architecting-plan/` files, the AP `references/` index, and the subplan names and
   statuses (`docs.py list --active --subplans`).
2. **Ask the user, in one message**, the preset and the maximum number of simultaneous agents
   (`presets.md`), offering the suggestion recorded in `03-execution-waves.md` as recommended.
   Record the answer under `## Notas` in the AP `status.md`.
3. Create the integration branch `ap/<slug>/integracao` from a commit that contains the plan, in
   **your own worktree** (the checkout may be shared). Run everything below from that worktree:
   subagent worktrees branch from your HEAD, and merges happen there.
4. `docs.py move <slug> running`, commit.

## 2. Run each wave

For each wave in `03-execution-waves.md`:

1. Mark the wave's subplans running (`docs.py move <slug>/<NN-slug> running`), commit.
2. Launch one subagent per subplan, up to the chosen parallelism:
   - isolated worktree (Claude Code: Agent tool with `isolation: "worktree"`), which starts from your
     HEAD; the brief tells it to create its branch `ap/<slug>/<NN-slug>` first;
   - model from the preset (Claude Code: the Agent tool's `model` parameter);
   - brief composed on the fly from the template below (never saved).
3. When a subagent returns, read its summary and its `reports/report.md` (which already contains
   `## Base do planejamento`). Do not re-read its diff unless integration fails.
4. Merge each finished subplan branch into `ap/<slug>/integracao` in the merge order. Resolve
   conflicts yourself or with a fixer agent.
5. Run the wave's heavy validation **once, on the integration branch, one command at a time**.
6. For each subplan that passed: `docs.py recycle <slug>/<NN-slug> --apply`, then
   `docs.py move <slug>/<NN-slug> completed`. Commit on the integration branch.
7. A subplan that failed: retry once with a sharper brief or a stronger model; if it still fails,
   `docs.py move <slug>/<NN-slug> blocked` with the reason and continue with independent work.

## 3. Close the AP

When every subplan is completed (or explicitly abandoned): final validation, `final-report.md`,
references updates, `docs-recycle` for the AP, `docs.py move <slug> completed`, commit. Remind the
user that `ap/<slug>/integracao` waits for review and merge; the merged `ap/<slug>/<NN-slug>`
branches can be deleted when they say so.

## Subagent brief template

```text
You execute subplan <NN-slug> of AP <slug> in repository <path>.
First: git switch -c ap/<slug>/<NN-slug> (your worktree starts at the integration branch).
Commit there. Do not push or merge.

Read, in this order, and nothing else unless they point to it:
1. <AP>/architecting-plan/01-vision.md (locked decisions - never violate; stop and report a conflict)
2. <AP>/architecting-plan/02-scope-and-modules.md (contracts)
3. <AP>/<NN-slug>/status.md, prd.md, spec.md
4. the AP references and code paths listed in spec.md

You own only the files listed under "Arquivos que este subplano possui". Touching anything else is a
conflict: stop and report it.
Run only light checks (typecheck, unit tests of touched files). Never run full builds, e2e or docker.
Use the dependencies already available (a worktree inside the repository usually resolves the
root's installed dependencies); do not install new ones or copy environment files unless the spec
says so. If light checks cannot run, say so in the report.
Do not stop because of context limits; keep the report current and continue.

When done: write <AP>/<NN-slug>/reports/report.md (template: help/templates/report.md) with what you
did, files, checks run and results, pending items, and a `## Base do planejamento` section that
summarizes prd/spec (problem, objective, decisions, boundaries). Set status.md "next:" to
"integracao" and commit. Reply in under 15 lines: done, files, checks, risks, conflicts.
```
