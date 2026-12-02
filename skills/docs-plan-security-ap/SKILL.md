---
name: docs-plan-security-ap
description: Open and document a security Architecting Plan (AP) for a system built with the DOCS method. Use when the user invokes `$docs-plan-security-ap`, asks to abrir/criar/planejar um AP de seguranca, wants a security audit plan, vulnerability verification, or tests and fixes for HTTPS, password hashing, MFA, rate limit, input validation, SQL injection, sanitization, migrations, rollback, access control, session expiration, secrets, CORS, security logs, backup, encryption, dependencies, least privilege, alert monitoring, or disaster recovery.
---

# docs-plan-security-ap

Use this skill only in a repository that contains `DOCS-Engenharia-de-Contexto/`. If it is missing, stop and route to `$docs-init`.

This is a planner skill specialized from `$docs-plan-ap`. Do not execute code, run security tests, or fix anything. The output is a security AP ready for `$docs-executor`.

## Fixed AP Shape

The security AP always has at most 6 subplans:

- `01-verificacao-geral__sp`: verification only. It inspects the whole system against all 20 criteria and emits `reports/report-vulnerabilidades.md`. It never changes code, config, data, or infra.
- `02` to `06`: test and fix subplans. Each owns a coherent group of criteria, proves the state of each criterion with tests, fixes failures, and prevents regression.

Default layout, defined in `references/security-criteria.md`:

| Subplano | Criterios |
|---|---|
| `02-borda-e-transporte__sp` | HTTPS, CORS, rate limit |
| `03-identidade-e-acesso__sp` | senhas com hash, MFA, expiracao de sessao, controle de acesso, menor privilegio |
| `04-entrada-de-dados__sp` | validacao, SQL injection, sanitizacao |
| `05-segredos-criptografia-e-dependencias__sp` | secrets fora do codigo, criptografia de dados sensiveis, dependencias |
| `06-continuidade-e-observabilidade__sp` | migrations, rollback, backup, plano de recuperacao, logs de seguranca, monitoramento de alertas |

## Zero-Text Entry

If invoked without extra text:

1. Confirm DOCS exists.
2. Run the Required Bootstrap and the System Recon below.
3. Explain in two lines that this skill opens a security AP with one verification subplan and up to five test/fix subplans, and will not execute.
4. Present a short summary of the system as you understood it and ask the first open question from the Planning Conversation.

## Required Bootstrap

Read, in this order:

1. `DOCS-Engenharia-de-Contexto/help/bootstrap-core.md`
2. `DOCS-Engenharia-de-Contexto/references/README.md`
3. `DOCS-Engenharia-de-Contexto/references/_generated/context-registry-bootstrap.json`
4. `best_entry_path` for system identity, architecture, auth, data, and infra topics, when found
5. `context-registry.json` only if the bootstrap index is not enough
6. human bucket mirror only if the search is still broad
7. `references/global/` documents that describe system identity or global contracts
8. `references/history/abandoned-index.md` only if a previous security plan was abandoned
9. `help/conventions.md` only for structural or governance conflicts
10. `help/inits/init-agents/init-plan-ap-agent.md`, then follow it as the repo-specific contract

Also inspect `plans-to-be-executed/` and `plans-executed/` for existing security plans. If an active security AP exists, recommend continuing it instead of opening a duplicate.

Read `references/security-criteria.md` before the planning conversation. Read `references/docs-method-core.md` only when the repo's own DOCS files are missing detail.

## System Recon

The planner must be contextualized on the real system before asking the user anything it can discover itself. Using live code as highest truth, map at a high level, without running tests:

- stack, frameworks, runtime, and package managers;
- exposed surfaces: HTTP routes, frontend, admin, webhooks, jobs, uploads;
- authentication and authorization mechanism;
- databases, ORM, migrations, and storage;
- infra, deploy, containers, CI, and environments;
- where secrets and configuration come from;
- which criteria appear clearly not applicable, with evidence.

Recon is mapping for the plan, not the verification itself. Do not classify vulnerabilities here; that is the job of subplan 01.

## Planning Conversation

Ask only what recon could not answer. Close these before creating files:

- objective and motivation of the security AP (incident, audit, launch, compliance such as LGPD);
- system scope: which repos, services, and environments are in and out;
- environments authorized for active tests, and confirmation that production is passive-only unless the user explicitly authorizes otherwise;
- sensitive data handled by the system;
- tools allowed for verification and tests (dependency audit, secret scanning, static analysis, DAST);
- criteria that are `nao-aplicavel` and why;
- whether the default 5-group layout fits or needs regrouping;
- owners or contacts for infra, backup, and recovery topics;
- known risks, constraints, and open questions.

Keep questions short and grouped. Do not go deeper into implementation than needed for handoff.

## Regrouping Rules

Prefer the default layout. Regroup only when the system context justifies it (for example, a system without a database and without user accounts can merge small groups). When regrouping:

- never exceed 6 subplans in total;
- subplan 01 is always `01-verificacao-geral__sp` and always covers all 20 criteria;
- every criterion `SEC-01` to `SEC-20` belongs to exactly one test/fix subplan;
- groups must be coherent by attack surface or operational concern; record the reason in `architecting-plan-02-scope-and-modules.md`;
- non-applicable criteria stay in their group and are closed as `nao-aplicavel` with justification, never removed.

## Creating The AP

After the conversation, run:

```powershell
python scripts/create_security_ap.py --repo-path <repo> --name "<name>" --objective "<objective>" --system-summary "<recon summary>"
```

For a custom layout, pass one `--group "nome:SEC-01,SEC-02"` per test/fix subplan. The script validates the 6-subplan limit and full criteria coverage, refuses to overwrite, and prints JSON with the created subplans and `files_with_pending_marker`.

The script creates the canonical AP structure, copies `security-criteria.md` and `vulnerability-report.md` into `<ap>/references/execution-references/`, and pre-fills PRD, SPEC, and dependencies with the criteria of each subplan.

## Filling The Plan

Every line marked `PREENCHER:` must be replaced with system-specific content from recon and the conversation:

- vision: system context and motivation;
- scope: modules, exclusions, and N/A criteria with justification;
- dependencies: external access, tools, and owners;
- execution: authorized environments;
- each `01-sddd/prd.md`: how the criteria show up in this system;
- each `01-sddd/spec.md`: target files and areas, allowed commands, test environment, and validation commands of the real stack.

When a value is genuinely unknown, write it as an explicit open question in the plan instead of leaving the marker. Do not write verification findings into the plan; findings belong to the report of subplan 01.

## Safety Rules For The Planned Work

Write these into the plan so executors inherit them:

- subplan 01 is read-only;
- active, load, or destructive tests run only in authorized non-production environments;
- rollback, restore, and recovery exercises run only in isolated environments;
- reports never contain secret values or personal data, only locations and masked values;
- any secret found exposed requires rotation, not only removal from code.

## References Updates

Evaluate whether the new AP changes topic navigation. If so, update:

- `references/_generated/context-registry-bootstrap.json`
- `references/_generated/context-registry.json`
- `references/_generated/context-registry-for-humans/`

Do not promote the security criteria to `references/global/` unless the user wants them as a repo-wide standard.

## Audit

Record the planning run in:

- `<ap>/references/agent-audit/YYYY-MM-DD__planner-security-ap__slug/run.md`

Record recon sources, decisions on layout and N/A criteria, and authorized environments. Do not put handoff in `agent-audit`.

## Quality Checks

Before returning, verify:

- `grep -r "PREENCHER:" <ap>` returns nothing;
- the scope document maps all 20 criteria to exactly one test/fix subplan;
- the AP has at most 6 subplans and `01-verificacao-geral__sp` is verification-only;
- every subplan has `status.md`, `reports/`, and `01-sddd/` with `prd.md`, `spec.md`, and `dependencies.md`;
- test/fix subplans depend on subplan 01 being `completed`;
- no product code was changed.

## Final Output

Return:

- created AP path
- subplans and their criteria
- N/A criteria with justification
- authorized environments and safety constraints
- open questions left in the plan
- handoff for executor: start with `01-verificacao-geral__sp`
- whether references/indexes were updated
