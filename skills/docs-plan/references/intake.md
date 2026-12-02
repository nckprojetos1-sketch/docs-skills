# Intake: autonomous mode for structured requests

Input: a structured request such as the in-app "report a problem" button produces - audio
transcript, screen/route, visible sections, last control touched, user, time, attachments. Format:
`help/templates/intake.md`. It may arrive as a file path, a queue folder (e.g.
`melhorias/pendentes/<id>/pedido.json`), or pasted text. With several pending requests, process
the oldest first, one per run, unless told otherwise.

The user is not available. **Do not ask questions.** Ambiguities become assumptions written in
`prd.md` under `## Decisoes` ("Suposicao: ...").

## Steps

1. **Parse.** Required: transcript and route. Missing either -> stop, write the reason in
   `resultado.md` next to the request, report.
2. **Already done?** Search plans for the request `id` (`rg -l "<id>" DOCS-Engenharia-de-Contexto`
   and pending `sddr/*` branches). If found, report it and stop.
3. **Branch.** Create `sddr/<slug>` from the default branch, in a worktree when the checkout is
   shared. `<slug>`: 3-6 words describing the problem (e.g. `total-nao-atualiza-ao-salvar-itens`);
   add `-2` if taken. Everything below is committed on this branch; the base branch is never touched.
4. **Locate** the screen in the code (route -> page/component -> data sources). Read only what the
   request touches; use `docs.py list --active` names and `references/README.md` for context.
5. **Plan.** Always an SDDR: `docs.py new-sddr --name "<slug words>" --status ready`. `prd.md`
   quotes the transcript, names the screen and records the request `id`; `spec.md` lists files,
   steps and validation. For a small fix both files are a few lines.
6. **Safety stop.** Commit the plan and stop (status `ready`, note in `status.md`, reason in
   `resultado.md`) when the change would:
   - alter stored money values, invoices/NF-e, payments or financial integrations (a display-only
     total computed on screen is fine);
   - change who can see or do what (authentication, roles, permissions, tenant/obra scoping);
   - run destructive data operations, backfills or migrations on production data;
   - clearly exceed what the request asked.
7. **Execute** with `docs-execute` (SDDR mode, autonomous): validate with light checks only unless
   the repository has a safe local environment, write the report, recycle, `completed`, commit.
   No merge, no push.
8. **Close the request.** Write `resultado.md` next to the request (branch, status, what changed,
   validation, assumptions). If the queue has `pendentes/` and `concluidos/`, move the request
   folder to `concluidos/`. Do not commit the queue folder unless it is already tracked.
9. **Final output:** branch, what changed, validation evidence, assumptions, and the reminder that
   the branch waits for the user to ask an agent to review and merge it.
