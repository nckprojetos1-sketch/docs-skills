---
name: docs-plan-security-ap
description: Open and document a security Architecting Plan (AP) under the DOCS method - one read-only verification subplan against 20 security criteria plus up to five test-and-fix subplans, ready for parallel execution. Use when the user asks to abrir/criar/planejar um AP de seguranca, wants a security audit plan, vulnerability verification, or tests and fixes for HTTPS, password hashing, MFA, rate limit, input validation, SQL injection, sanitization, migrations, rollback, access control, session expiration, secrets, CORS, security logs, backup, encryption, dependencies, least privilege, alert monitoring, or disaster recovery. Does not run tests or fix anything.
---

# docs-plan-security-ap

A specialization of `docs-plan` for security. It never changes product code, never runs security
tests and never fixes anything: its output is a security AP that `docs-execute` runs in two waves.

`docs.py` means `python <docs skill directory>/scripts/docs.py` (the `docs` skill is installed next
to this one: `../docs/scripts/docs.py`). The general method lives in
`DOCS-Engenharia-de-Contexto/help/method.md`; planning conventions in `../docs-plan/SKILL.md`.

## Fixed AP shape

At most 6 subplans:

- `01-verificacao-geral__sp` (wave 1): verification only. Inspects the whole system against all 20
  criteria and emits `reports/report-vulnerabilidades.md`. Never changes code, config, data or infra.
- `02` to `06` (wave 2, in parallel): test and fix. Each owns a coherent group of criteria, proves
  the state of each one with tests, fixes failures and prevents regression.

Default layout (`references/security-criteria.md`):

| Subplano | Criterios |
|---|---|
| `02-borda-e-transporte__sp` | HTTPS, CORS, rate limit |
| `03-identidade-e-acesso__sp` | senhas com hash, MFA, expiracao de sessao, controle de acesso, menor privilegio |
| `04-entrada-de-dados__sp` | validacao, SQL injection, sanitizacao |
| `05-segredos-criptografia-e-dependencias__sp` | secrets fora do codigo, criptografia de dados sensiveis, dependencias |
| `06-continuidade-e-observabilidade__sp` | migrations, rollback, backup, plano de recuperacao, logs de seguranca, monitoramento de alertas |

## Workflow

1. **DOCS state.** Skip if the `docs` skill already ran its entry check this turn. Otherwise
   `docs.py status`: `none` -> ask whether to create DOCS first; `legacy`/`mixed` -> migrate first.
2. **Existing security plan?** `docs.py list --active --subplans`. If an active security AP exists,
   recommend continuing it instead of opening a duplicate.
3. **Read** `references/README.md` and only the reference files about architecture, auth, data,
   build/deploy and integrations; then this skill's `references/security-criteria.md`.
4. **System recon** (below), then the **planning conversation**: grill with recommendations, as in
   `../docs-plan/references/grill.md`, asking only what recon could not answer.
5. **Create** the AP:
   ```powershell
   python <this skill's directory>/scripts/create_security_ap.py --repo-path <repo> --name "<name>" --objective "<objective>" --system-summary "<recon summary>"
   ```
   For a custom layout pass one `--group "nome:SEC-01,SEC-02"` per test/fix subplan. The script
   validates the 6-subplan limit and full coverage, refuses to overwrite, creates the AP in
   `plans/01-draft/`, copies `security-criteria.md` and `vulnerability-report.md` into the AP
   `references/`, and prints `files_with_pending_marker`.
6. **Fill** every `PREENCHER:` (below).
7. **Ready and committed.** Run the quality checks, `docs.py move <slug> ready` (subplans follow),
   and commit the plan on the current branch (`docs(<slug>): plano de seguranca`).
8. **Hand off** (final output below).

## System recon

Map at a high level, with live code as the highest truth and without running tests:

- stack, frameworks, runtime and package managers;
- exposed surfaces: HTTP routes, frontend, admin, webhooks, jobs, uploads;
- authentication and authorization mechanism;
- databases, ORM, migrations and storage;
- infra, deploy, containers, CI and environments;
- where secrets and configuration come from (locations only, never values);
- which criteria look clearly not applicable, with evidence.

Recon is mapping for the plan, not the verification itself. Do not classify vulnerabilities here;
that is the job of subplan 01.

## Planning conversation

Close these before creating files:

- objective and motivation (incident, audit, launch, compliance such as LGPD);
- system scope: which repos, services and environments are in and out;
- environments authorized for active tests, and confirmation that production is passive-only unless
  the user explicitly authorizes otherwise;
- sensitive data handled by the system;
- tools allowed for verification and tests (dependency audit, secret scanning, static analysis, DAST);
- criteria that are `nao-aplicavel` and why;
- whether the default 5-group layout fits or needs regrouping;
- owners or contacts for infra, backup and recovery topics.

## Regrouping rules

Prefer the default layout. Regroup only when the system justifies it (e.g. no database and no user
accounts can merge small groups). When regrouping:

- never exceed 6 subplans in total;
- subplan 01 is always `01-verificacao-geral__sp` and always covers all 20 criteria;
- every criterion `SEC-01` to `SEC-20` belongs to exactly one test/fix subplan;
- groups are coherent by attack surface or operational concern; record the reason in
  `architecting-plan/02-scope-and-modules.md`;
- non-applicable criteria stay in their group and are closed as `nao-aplicavel` with
  justification, never removed.

## Filling the plan

Replace every `PREENCHER:` with system-specific content from recon and the conversation:

- `01-vision.md`: motivation and system context (the locked safety decisions are pre-filled);
- `02-scope-and-modules.md`: exclusions, modules with paths, shared files and their owner;
- `03-execution-waves.md`: authorized environments and the file ownership of each test/fix
  subplan - two subplans of wave 2 must not edit the same files;
- each subplan `prd.md`: how the criteria show up in this system;
- each subplan `spec.md`: owned files, allowed commands, test environment, light and heavy
  validation commands of the real stack, references to update.

When a value is genuinely unknown, write it as an explicit open question instead of leaving the
marker. Never write verification findings into the plan; findings belong to the report of
subplan 01. Respect the size caps of `help/method.md` section 7.

## Quality checks

- `rg "PREENCHER:" <ap>` returns nothing;
- the scope document maps all 20 criteria to exactly one test/fix subplan;
- at most 6 subplans; `01-verificacao-geral__sp` is verification-only;
- every subplan has `status.md`, `prd.md` and `spec.md`;
- wave 2 subplans depend on subplan 01 being `completed` and own disjoint files;
- no product code was changed.

## Final output

- created AP path and execution branch `ap/<slug>/integracao`;
- subplans and their criteria; `nao-aplicavel` criteria with justification;
- authorized environments and safety constraints;
- open questions left in the plan;
- handoff: execute with `docs-execute` (AP orchestration) - wave 1 is `01-verificacao-geral__sp`
  alone, wave 2 runs the test/fix subplans in parallel; suggested preset is in
  `03-execution-waves.md`.
