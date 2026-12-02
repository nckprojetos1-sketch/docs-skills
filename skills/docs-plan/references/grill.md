# Grill: interview until no decision is open

The interview is the plan's quality gate. Its job is to surface every decision before execution, so
executors never guess.

## Rules

- **Research first.** Never ask what the code, `references/` or the plan names can answer.
- **Every question carries your recommendation** and the reason in one line. The user should be able
  to answer "ok" to most of them.
- **Batch independent questions** (up to 4 at a time). Ask dependent questions after their parents
  are answered. In Claude Code use the question tool with options (recommended first); elsewhere,
  numbered questions in text.
- **Accept dictated, rambling answers.** Extract the decisions, restate them briefly, move on.
- **Go until nothing blocking is open**: scope in/out, behavior in edge cases, data and migrations,
  contracts with other modules, permissions, validation, rollout. Stop when the remaining unknowns
  would not change the plan; the executor decides details while reading the code.
- **Be proportional.** A medium feature usually needs one round of up to 4 questions; a rebuild may
  need several rounds. More questions do not mean a better plan.
- **Record**, do not narrate: every decision goes to `## Decisoes` in `prd.md` (or
  `architecting-plan/01-vision.md` -> "Decisoes travadas" for an AP) with its reason.

## Topics checklist

- Problem and evidence; who is affected.
- Desired outcome the user will perceive.
- Scope boundaries; explicitly out of scope.
- Edge cases and error states.
- Data: schema changes, migrations, backfills, production data risk.
- Contracts: APIs, events, other modules, external services.
- Security and permissions.
- Validation: how we will know it works (commands, manual checks, screens).
- References that will become stale.
- For an AP: what can run in parallel, merge order, integration validation. (Do not ask the model
  preset: you suggest one in `03-execution-waves.md`; the user picks at execution time.)
