# Bootstrap: document a repository that has no DOCS

`docs.py init` already created the empty structure and added a DOCS block to the repository's
`AGENTS.md`/`CLAUDE.md` (existing ones are updated; both are created only when neither exists; pass
`--no-pointer` if the user does not want them touched). Now fill `references/` so the next agent
understands the system without rediscovering it. Do not create plans here: plans appear later,
when there is work to do.

Work on a `docs/bootstrap` branch created from the default branch.

## 1. Study the system (code first, user last)

Write only the domains this system actually has (a static site has no database file). In a large
repository, fan out read-only subagents, one per domain, and write the files yourself from their
findings.

| Folder | Look at | Write (suggested files) |
| --- | --- | --- |
| `architecture/` | manifests (package.json, composer.json, pyproject), framework config, top-level source tree, entry points, README, existing docs | `system-overview.md`: what the system does, who uses it, roles, module map with paths, stack, main flows |
| `database-documentation/` | schema files (prisma/schema.prisma, migrations, models), ORM config, seeders | `schema.md`: main entities and relations, important constraints/indexes, pitfalls; `volumes.md` if live data was read |
| `api-documentations/` | route files, controllers, OpenAPI specs, middleware, auth | `endpoints.md`: endpoint groups, auth model, contracts other systems rely on |
| `build-documentation/` | Dockerfile, compose, CI workflows, deploy configs (Vercel, Coolify...), `.env.example` variable **names**, infra files | `deploy.md`: environments, how to build and deploy, servers and capacity, number of users and load |
| `integrations/` | SDK dependencies, env var names of external services, webhooks in/out, `.mcp.json` / MCP configs | `services.md`: each external service, what it is used for, where credentials live (never values) |
| `execution-references/` | README, CLAUDE.md/AGENTS.md, scripts, test config, lint config | `run-and-validate.md`: run locally, test, lint, typecheck; known pitfalls and fixes |

Split a file when it would exceed ~200 lines. Summaries, not copies: point to code paths.

## 2. Live database (optional, read-only)

Useful for facts the code cannot give: number of users, tenants, data volumes.

- Only when the repository has a connection variable and a client is available, and no harness or
  repository rule forbids it. If a rule says the default database is production and must not be
  touched, skip this step and ask the user instead.
- Load the variable inside the command; never print it, log it, or write it anywhere.
- Read-only session with a timeout. Postgres: `BEGIN READ ONLY; SET LOCAL statement_timeout = '5s';`
  then queries, then `ROLLBACK`. MySQL: `SET SESSION TRANSACTION READ ONLY; SET SESSION max_execution_time=5000;`.
- Aggregates only: `count(*)` of main tables, table sizes, server version, extensions. Never select
  rows with personal data.
- Record numbers with the date they were measured (`medido em: YYYY-MM-DD`) in
  `build-documentation/` (users and load) or `database-documentation/volumes.md` (data volumes).
  Volatile numbers have no `fontes:`; they are refreshed when someone needs them current.

## 3. Write the files

- Start each file from `help/templates/reference-file.md`: `conferido em:` today, `fontes:` the
  repo paths it summarizes (these drive staleness checks - list real files).
- Add one line per file to `references/README.md`.
- If you found reusable operating recipes (e.g. "how to regenerate X"), put them in `utilities/` and
  list them in `utilities/README.md`.

## 4. Ask only what you could not discover

Batch the questions in one message, each with your best guess, and keep working while the user
answers. Typical gaps: production server size, real number of active users (if the database was not
reachable), business vocabulary, the flows that must never break, who the users are.

## 5. Finish

Run `docs.py check` (expect zero errors), commit on `docs/bootstrap`, and report: files written,
gaps left, questions asked, and the pending-branch reminder.
