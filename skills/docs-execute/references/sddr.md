# Executing an SDDR

1. **Branch.** Work on `sddr/<slug>`, created from a commit that contains the plan (the planner
   commits it on the current branch when it becomes `ready`; in intake mode the branch already
   exists). Use a worktree when the checkout is shared or dirty. All work, including DOCS updates,
   is committed there.
2. **Read** `status.md`, `prd.md`, `spec.md` (skip what is already in your context), and only the
   references and code they point to. If something essential is undecided, stop and ask (in
   autonomous mode take the safest assumption and record it in `reports/report.md`).
3. **Start.** `docs.py move <slug> running`; check `branch:` and set `next:` in `status.md`.
4. **Execute** the steps of `spec.md`. For large SDDRs, delegate independent parts to subagents and
   integrate their results; keep going through compactions - the report is the memory.
5. **Validate** with the commands in `spec.md`. Record command and result.
6. **Report.** Create or update `reports/report.md` from `help/templates/report.md`: a section per
   execution with what was done, main files, validation evidence, pending items.
7. **Blocked?** `docs.py move <slug> blocked` and write the blocker in `status.md` (what, who, how
   to unblock). Commit and tell the user.
8. **Done?** Follow `close-out.md`.
