# Designing an AP for parallel agents

An AP is a weapon when it is designed for parallel execution: each subplan is a self-contained brief
for one or two agents, and waves let many agents work at once without stepping on each other.

## Order of work

1. **`architecting-plan/01-vision.md`**: objective, motivation, locked decisions (stack, database,
   contracts, what not to use), AP acceptance criteria.
2. **AP `references/`**: the context every subplan needs - current architecture of the affected
   area, data model, external contracts, requirement packages. Build it from the global
   `references/` and the code. This is what keeps subplan briefs short.
3. **`architecting-plan/02-scope-and-modules.md`**: scope, impacted modules with paths, contracts
   between subplans (who produces, who consumes).
4. **Subplans** (`docs.py new-subplan --ap <slug> --name "<name>"`), each with a short `prd.md`
   (deliverable, scope, acceptance) and `spec.md` (wave, owned files, contracts, steps, light and
   heavy validation, references to update).
5. **`architecting-plan/03-execution-waves.md`**: dependency graph, waves, file ownership table,
   merge order, heavy validations between waves, suggested preset and parallelism.

## Cutting subplans

- One coherent deliverable, verifiable on its own.
- Fits one or two agents in one execution (compaction allowed).
- Owns a set of files that no other subplan in the same wave edits. Shared files (schema, routes
  registry, shared types) get a dedicated early subplan or a clear owner.
- Depends on contracts, not on another subplan's internals.
- Numbered in execution order (`01-`, `02-`...). Foundations first (runtime, database, auth), then
  features in parallel, then integration (frontend wiring, build/deploy).

## Waves

- Wave 1: foundations nobody else can start without.
- Middle waves: as wide as possible.
- Final wave: integration, end-to-end validation, deploy configuration.
- Record per wave the heavy validation the orchestrator runs after merging it.

## Size caps

Every subagent rereads the vision, the scope and the AP references, so keep them tight:
`01-vision.md` ~80 lines, `02-scope-and-modules.md` ~150, AP `references/` only what two or more
subplans need (~200 lines per file), subplan `prd.md` ~40 and `spec.md` ~100.

## Suggested preset

Without asking the user, record in `03-execution-waves.md` a suggested preset (Pesado, Balanceado,
Economico - see `docs-execute/references/presets.md`) and a maximum number of simultaneous agents.
The user picks at execution time.
