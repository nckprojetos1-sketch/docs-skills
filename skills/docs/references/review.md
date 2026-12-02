# Review: DOCS health check

Not a product code review. The question is: will the next agent find correct context cheaply?

## 1. Mechanical checks

Run `docs.py check` and `docs.py branches`. Errors break the method (status/folder mismatch, stage
folders, legacy layout, unknown folders in `plans/`); fix them first. Warnings point to rot.

## 2. Judgment checks

- **Stale references.** For each stale or header-less reference file, compare with the code and
  rewrite what changed. Update `conferido em`.
- **Missing truths.** Skim the code areas changed by the last completed plans: is each new truth in
  `references/`?
- **Stuck plans.** Plans in `running` without recent updates, or alive for months: close, block with
  a reason, or abandon. Ask the user when the decision is theirs.
- **Fragmented plans.** Several SDDRs for one feature: merge the active ones into one.
- **Unrecycled plans.** Completed plans with prd/spec: recycle with `docs-recycle`.
- **Utilities hygiene.** Prompts written for one plan do not belong in `utilities/`.
- **Pending branches.** Remind the user; offer review and merge via `docs-execute`.

## 3. Output

Findings first, most severe first, each with the evidence (path) and the concrete fix. Apply the
mechanical fixes when the user asked for fixes; ask before deleting anything not covered by the
method.
