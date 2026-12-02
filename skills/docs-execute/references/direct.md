# Direct mode: small changes without a plan

For trivial, obvious changes (text, a style tweak, a config value, a one-place bug with an evident
fix), requested interactively. No plan folder is created. (Autonomous requests never use this
mode: intake always creates an SDDR.)

1. **Cheap lookup.** `docs.py list --active` (names only) and a search of the DOCS folder for the
   term you are changing (`rg -l "<term>" DOCS-Engenharia-de-Contexto`).
2. **Open a plan only if** its name clearly matches the area you are changing; then skim its report
   (or `prd.md` if it is still active) for decisions about that exact thing. Otherwise go straight
   to the code.
3. Make the change. Validate it proportionally (typecheck, the affected test, a quick manual check).
4. **Did it change a documented truth?** The search in step 1 tells you where it is written:
   - a fact in `references/<domain>/...` -> edit that line and update `conferido em`;
   - a behavior described in a completed plan's report -> add a dated line under the relevant
     section of that `reports/report.md`.
   Never open a new plan for this.
5. Commit on the current branch following the user's normal workflow and repository rules.

If the change turns out bigger than it looked (decisions to make, several areas, risk), stop and
tell the user it needs an SDDR; hand to `docs-plan` with what you learned.
