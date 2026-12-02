# Review and merge a pending branch

Only when the user asks. "Revisar" alone means review and report; merge only when they asked to
merge (or to "botar pra entrar se passar").

1. `docs.py branches` to confirm the branch and the base. Read the plan's `reports/report.md` on
   that branch (`git show <branch>:<path>`), and the diff against the base
   (`git diff <base>...<branch> --stat`, then the relevant files).
2. **Review**: does the diff deliver the plan's result? Bugs, regressions, files outside the plan's
   scope, secrets, leftovers (debug code, prd/spec not recycled), references updated?
3. **Validate** on the branch: the validation commands recorded in the report, heavy ones one at a
   time. Use a worktree if the current checkout has uncommitted work. Run `docs.py check` on the
   branch.
4. **Verdict**:
   - fails -> report findings with paths; offer to fix on the same branch;
   - passes and the user asked to merge -> merge into the base following the repository convention
     (fast-forward or merge commit), then run the quickest smoke check on the base.
5. Push only if the user asked. Delete the merged branch only when the user confirms.
6. Finish with the updated pending-branch list.
