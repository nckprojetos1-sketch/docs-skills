# Migrate: convert an old DOCS to v2

Old layouts in the wild: `plans-to-be-executed/`, `plans-executed/`, `plans-abandoned/` (with
`APs/`/`SDDRs/` category folders), `xx-sddd/` stage folders, `agent-audit/`,
`references/_generated/`, `global/`, `history/`, `help/inits/`, `help/guias/`, mixed with partial
`plans/<status>/` layouts. The goal is v2 (see `help/method.md` after migration) plus a cleaned,
current `references/`.

Ignore DOCS copies inside worktree folders (`wt/`, `.claude/worktrees/`): migrate the main checkout
only.

## 1. Dry run and one confirmation

1. Check `git status -- DOCS-Engenharia-de-Contexto`. If there are uncommitted changes, stop and
   ask the user (they may belong to another session). Otherwise create `docs/migrate-v2` from the
   default branch (in a worktree when the checkout is shared with other sessions).
2. `docs.py migrate --out <scratch dir>/docs-migrate.json` (dry run; nothing changes). Stdout has
   the digests (`plans_by_destination`, `deletes_by_reason`, `flags_by_reason`); the full list of
   operations and flags is in the file.
3. Show the user, briefly: plans per destination status, deletions by reason, merges, and the flags
   by reason. Ask **one** confirmation covering the deletions.

## 2. Apply

`docs.py migrate --apply --out <scratch dir>/docs-migrate-applied.json`. Operations that hit a
conflict are skipped and listed in `conflicts` (resolve them by hand). It moves plans by status,
flattens stage folders (prd/spec to the plan root, dependencies merged into `spec.md`), deletes the
disposable items, installs the v2 `help/`, `README.md`, `.docs-version`, and the DOCS block in
`AGENTS.md`/`CLAUDE.md`. Commit this mechanical step on its own.

## 3. Resolve the flags (judgment)

| Flag | What to do |
| --- | --- |
| completed but not recycled | Recycle each plan with the `docs-recycle` skill. For dozens of plans, fan out subagents in batches (ask the user for the model preset, see `docs-execute/references/presets.md`). |
| status.md is a diary | Move the history into `reports/report.md` (section `## Historico`), leave a state card of ~25 lines. |
| running plan that behaves as a module owner (months running, many reports) | Propose to close it: durable knowledge to `references/`, recycle, `completed`. Ask the user. |
| `global/`, `history/`, `prompts/`, non-standard references entries | Classify each file: domain folder of `references/` (add the header), `utilities/` (reusable prompt or recipe), or delete (prompt written for one plan, obsolete notes). |
| plan nested inside an AP | Promote it to a top-level plan in the right status folder, or fold it into a subplan. |
| non-standard folder in plans/ | Find out what it is; move it out of DOCS or turn it into a plan. Ask if unclear. |
| destination already taken / non-canonical name | Rename by hand (`<slug>__sddr`, `<slug>__ap`). |
| status not found | Read the plan and set the real status with `docs.py move`. |
| binary > 5 MB | Ask the user; move it out of the repository or to a storage path and link to it. |
| nested `.git` at the DOCS root | A leftover clone; delete after telling the user. |
| completed AP | Write `final-report.md`, move durable architecture to `references/architecture/`, then recycle. |
| rewrite references/README.md | Build the v2 index: one line per file with `conferido em`. |

## 4. Bring references up to date

Old references are often stale (database docs behind the schema). For each domain folder, compare
with the code as in bootstrap mode, fix or rewrite files, add `conferido em:`/`fontes:` headers, and
fill missing domains. Anything the system has that is not documented must end up documented.

## 5. Finish

`docs.py check` must report zero errors; explain remaining warnings. Commit on `docs/migrate-v2`,
summarize what changed, and remind the user of this branch and any other pending ones. Never merge
or push unasked.
