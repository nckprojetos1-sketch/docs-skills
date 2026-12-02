# Close-out: Definition of Done

Run in this order, on the plan branch.

1. **Acceptance met.** Every criterion in `prd.md` is satisfied and validated; evidence is in
   `reports/report.md`.
2. **References current.** Update every file listed under "References a atualizar no fechamento",
   plus any other documented truth the change altered (schema, endpoints, env var names, deploy
   steps, integrations, how to run). Update `conferido em:` and `fontes:`; add new files to
   `references/README.md`. Durable knowledge about a module goes here, not in the plan.
3. **Recycle.** Load `docs-recycle`: `## Base do planejamento` in the report, then
   `docs.py recycle <slug> --apply` deletes prd, spec and any execution prompt.
4. **Complete.** `docs.py move <slug> completed` (for a subplan: `<ap-slug>/<NN-slug>`).
5. **Check.** `docs.py check`; fix errors about this plan and ignore warnings about unrelated files.
6. **Commit** on the plan branch. Message: `sddr(<slug>): <what changed>` or `ap(<slug>): ...`.
7. The end-of-turn branch reminder (SKILL.md) covers this branch; do not repeat it here.
