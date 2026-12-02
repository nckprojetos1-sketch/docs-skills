"""Create a DOCS v2 security AP: one verification subplan plus up to five test/fix subplans.

The AP is created in `DOCS-Engenharia-de-Contexto/plans/01-draft/<slug>__ap/` following the DOCS v2
layout (architecting-plan/01-03, AP references/, flat subplans with status/prd/spec). Every line
marked `PREENCHER:` must be filled by the planner agent before the plan is ready.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

DOCS_DIR_NAME = "DOCS-Engenharia-de-Contexto"
PENDING_MARKER = "PREENCHER:"
MAX_SUBPLANS = 6
VERIFICATION_SUBPLAN = "01-verificacao-geral__sp"
SKILL_REFERENCES = Path(__file__).resolve().parents[1] / "references"
CRITERIA_FILE = "security-criteria.md"
REPORT_CONTRACT_FILE = "vulnerability-report.md"
VULN_REPORT = "reports/report-vulnerabilidades.md"

CRITERIA = {
    "SEC-01": "Protocolo HTTPS",
    "SEC-02": "CORS configurado",
    "SEC-03": "Rate limit nas rotas",
    "SEC-04": "Senhas com hash",
    "SEC-05": "MFA",
    "SEC-06": "Expiracao de sessao",
    "SEC-07": "Controle de acesso",
    "SEC-08": "Principio do menor privilegio",
    "SEC-09": "Validacao de dados",
    "SEC-10": "Protecao contra SQL Injection",
    "SEC-11": "Sanitizacao de dados",
    "SEC-12": "Secrets fora do codigo",
    "SEC-13": "Criptografia de dados sensiveis",
    "SEC-14": "Dependencias atualizadas",
    "SEC-15": "Migrations",
    "SEC-16": "Rollback",
    "SEC-17": "Backup automatico",
    "SEC-18": "Plano de recuperacao",
    "SEC-19": "Logs de seguranca",
    "SEC-20": "Monitoramento de alertas",
}

DEFAULT_GROUPS = [
    ("borda-e-transporte", ["SEC-01", "SEC-02", "SEC-03"]),
    ("identidade-e-acesso", ["SEC-04", "SEC-05", "SEC-06", "SEC-07", "SEC-08"]),
    ("entrada-de-dados", ["SEC-09", "SEC-10", "SEC-11"]),
    ("segredos-criptografia-e-dependencias", ["SEC-12", "SEC-13", "SEC-14"]),
    ("continuidade-e-observabilidade", ["SEC-15", "SEC-16", "SEC-17", "SEC-18", "SEC-19", "SEC-20"]),
]


class ScriptError(RuntimeError):
    pass


def today() -> str:
    return dt.date.today().isoformat()


def slugify(value: str) -> str:
    value = "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c)).lower()
    if value.endswith("__ap"):
        value = value[:-4]
    slug = re.sub(r"[^a-z0-9]+", "-", value)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if not slug:
        raise ScriptError("Could not derive a slug.")
    return slug


def resolve_docs_root(repo_path: str | None) -> Path:
    candidate = Path(repo_path or Path.cwd()).expanduser().resolve()
    roots = [candidate] + ([] if repo_path else list(candidate.parents))
    for root in roots:
        if root.name == DOCS_DIR_NAME:
            docs = root
        elif (root / DOCS_DIR_NAME).is_dir():
            docs = root / DOCS_DIR_NAME
        else:
            continue
        if not (docs / "plans").is_dir():
            raise ScriptError(f"{docs} is not a DOCS v2 root (no plans/). Migrate it with the docs skill first.")
        return docs
    raise ScriptError(f"DOCS root not found from {candidate}. Create it with the docs skill first.")


def write_new(path: Path, content: str) -> None:
    if path.exists():
        raise ScriptError(f"Refusing to overwrite existing path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def parse_groups(raw_groups: list[str]) -> list[tuple[str, list[str]]]:
    if not raw_groups:
        return DEFAULT_GROUPS

    groups: list[tuple[str, list[str]]] = []
    for raw in raw_groups:
        if ":" not in raw:
            raise ScriptError(f"Invalid --group '{raw}'. Use 'nome:SEC-01,SEC-02'.")
        name, ids = raw.split(":", 1)
        criteria = [item.strip().upper() for item in ids.split(",") if item.strip()]
        if not criteria:
            raise ScriptError(f"Group '{name}' has no criteria.")
        unknown = [item for item in criteria if item not in CRITERIA]
        if unknown:
            raise ScriptError(f"Group '{name}' has unknown criteria: {', '.join(unknown)}")
        groups.append((slugify(name), criteria))

    if len(groups) > MAX_SUBPLANS - 1:
        raise ScriptError(f"At most {MAX_SUBPLANS - 1} test/fix groups are allowed; subplan 01 is reserved for verification.")

    assigned = [item for _, criteria in groups for item in criteria]
    duplicated = sorted({item for item in assigned if assigned.count(item) > 1})
    missing = [item for item in CRITERIA if item not in assigned]
    if duplicated:
        raise ScriptError(f"Criteria assigned to more than one group: {', '.join(duplicated)}")
    if missing:
        raise ScriptError(f"Criteria not assigned to any group: {', '.join(missing)}")
    return groups


def criteria_lines(criteria: list[str]) -> str:
    return "\n".join(f"- `{item}` {CRITERIA[item]}" for item in criteria)


def ap_ref(file: str) -> str:
    return f"`references/{file}` do AP"


def system_context(summary: str) -> str:
    if summary.strip():
        return summary.strip()
    return f"{PENDING_MARKER} stack, superficies expostas, dados sensiveis, ambientes e infra do sistema."


# ------------------------------------------------------------------ AP root


def ap_status(slug: str) -> str:
    return (
        "status: draft\n"
        f"updated: {today()}\n"
        "type: ap\n"
        f"branch: ap/{slug}/integracao\n"
        "next: preencher os PREENCHER: e mover para ready\n\n"
        "## Bloqueios\n"
        "- nenhum\n\n"
        "## Notas\n"
        "- preset e paralelismo escolhidos na execucao: \n"
    )


def vision(objective: str, summary: str) -> str:
    return (
        "# Visao - AP de seguranca\n\n"
        f"## Objetivo\n{objective}\n\n"
        "## Motivacao\n"
        f"{PENDING_MARKER} por que agora (incidente, auditoria, lancamento, LGPD, cliente).\n\n"
        f"## Contexto do sistema\n{system_context(summary)}\n\n"
        "## Decisoes travadas\n"
        f"- o subplano `{VERIFICATION_SUBPLAN}` e somente leitura: nao altera codigo, configuracao, dados ou infra;\n"
        "- testes ativos, de carga ou destrutivos so em ambientes nao produtivos autorizados (03-execution-waves.md);\n"
        "- producao: somente verificacao passiva, salvo autorizacao explicita registrada em 03-execution-waves.md;\n"
        "- rollback, restore e recuperacao so em ambiente isolado;\n"
        "- reports nunca contem valores de segredos nem dados pessoais, so local e valor mascarado;\n"
        "- segredo exposto encontrado exige rotacao, nao apenas remocao do codigo.\n\n"
        "## Criterios cobertos\n"
        f"{criteria_lines(list(CRITERIA))}\n\n"
        f"Detalhe de cada criterio: {ap_ref(CRITERIA_FILE)}.\n\n"
        "## Criterios de aceite do AP\n"
        f"- [ ] `{VERIFICATION_SUBPLAN}/{VULN_REPORT}` emitido conforme {ap_ref(REPORT_CONTRACT_FILE)}\n"
        "- [ ] cada criterio SEC-01 a SEC-20 conforme, com risco aceito formalmente, ou `nao-aplicavel` justificado\n"
        "- [ ] matriz de cobertura reexecutada no fim (antes e depois em `final-report.md`)\n"
    )


def scope_and_modules(groups: list[tuple[str, list[str]]], subplan_names: list[str]) -> str:
    rows = [f"| `{VERIFICATION_SUBPLAN}` | verificacao | SEC-01 a SEC-20 |"]
    for (_, criteria), name in zip(groups, subplan_names[1:]):
        rows.append(f"| `{name}` | testes e correcoes | {', '.join(criteria)} |")
    return (
        "# Escopo e modulos - AP de seguranca\n\n"
        "## Escopo\n"
        "- Entra: verificacao geral de seguranca do sistema sem alteracoes; testes que comprovem conformidade "
        "ou falha de cada criterio; correcoes dos achados atribuidos a cada subplano.\n"
        "- Fica fora: testes ativos ou destrutivos em producao; mudancas de produto sem relacao com os criterios; "
        f"{PENDING_MARKER} exclusoes especificas acordadas para este sistema.\n\n"
        "## Modulos e areas impactadas\n"
        "| Modulo | Caminhos | O que muda |\n"
        "| --- | --- | --- |\n"
        f"| {PENDING_MARKER} | | |\n\n"
        "## Mapa de subplanos\n"
        "| Subplano | Tipo | Criterios |\n"
        "| --- | --- | --- |\n"
        + "\n".join(rows)
        + "\n\nCada criterio pertence a exatamente um subplano de testes e correcoes. Criterio `nao-aplicavel` "
        "continua no seu grupo e e fechado com justificativa.\n\n"
        "## Contratos entre subplanos\n"
        f"- `{VERIFICATION_SUBPLAN}` entrega `{VULN_REPORT}` ({ap_ref(REPORT_CONTRACT_FILE)}); "
        "cada subplano de testes e correcoes consome os achados dos seus criterios.\n"
        f"- {PENDING_MARKER} arquivos compartilhados entre grupos (middlewares, config de servidor, CI) e quem e o dono.\n"
    )


def execution_waves(slug: str, subplan_names: list[str]) -> str:
    fixes = ", ".join(f"`{name}`" for name in subplan_names[1:])
    ownership = "\n".join(f"| `{name}` | {PENDING_MARKER} |" for name in subplan_names[1:])
    deps = "\n".join(f"- `{name}` depende de `{VERIFICATION_SUBPLAN}` em `completed`" for name in subplan_names[1:])
    return (
        "# Ondas de execucao - AP de seguranca\n\n"
        "## Grafo de dependencias\n"
        f"{deps}\n\n"
        "Os subplanos de testes e correcoes nao dependem entre si por padrao.\n\n"
        "## Ondas\n"
        "| Onda | Subplanos (rodam em paralelo) | Pre-requisito |\n"
        "| --- | --- | --- |\n"
        f"| 1 | `{VERIFICATION_SUBPLAN}` | nenhum |\n"
        f"| 2 | {fixes} | `{VULN_REPORT}` emitido; priorizar pela maior severidade atribuida |\n\n"
        "## Posse de arquivos\n"
        "| Subplano | Arquivos/pastas que so ele altera |\n"
        "| --- | --- |\n"
        f"| `{VERIFICATION_SUBPLAN}` | somente `reports/` do proprio subplano |\n"
        f"{ownership}\n\n"
        "## Integracao e merge\n"
        f"- cada subplano commita em `ap/{slug}/<NN-slug>`; o orquestrador integra em `ap/{slug}/integracao`;\n"
        "- depois da onda 2: regressao completa do sistema, uma validacao pesada por vez;\n"
        "- segredo exposto encontrado em qualquer etapa exige rotacao antes do merge;\n"
        "- no fechamento: reexecutar a matriz de cobertura e registrar antes e depois em `final-report.md`.\n\n"
        "## Ambientes\n"
        f"- autorizados para testes ativos: {PENDING_MARKER} listar\n"
        "- producao: somente verificacao passiva, salvo autorizacao explicita registrada aqui\n"
        "- rollback, restore e recuperacao: somente em ambiente isolado\n\n"
        "## Preset sugerido\n"
        "Pesado na verificacao (onda 1); Balanceado nas correcoes (onda 2). Maximo de agentes simultaneos: 3.\n"
    )


# ------------------------------------------------------------------ subplans


def subplan_status(slug: str, name: str) -> str:
    return (
        "status: draft\n"
        f"updated: {today()}\n"
        "type: subplan\n"
        f"branch: ap/{slug}/{name[:-4]}\n"
        "next: preencher prd.md e spec.md\n\n"
        "## Bloqueios\n"
        "- nenhum\n"
    )


def verification_prd(summary: str) -> str:
    return (
        "# PRD - 01 Verificacao geral (AP seguranca)\n\n"
        "## Entrega\n"
        f"`{VULN_REPORT}`: o sistema verificado contra os 20 criterios, com evidencia, severidade e subplano "
        "destino de cada achado. Este subplano e somente de verificacao; ele nao corrige nada.\n\n"
        f"Contexto do sistema: {system_context(summary)}\n\n"
        "## Escopo\n"
        "- Entra: leitura de codigo, configuracao, infra, CI e dependencias; comandos de auditoria nao destrutivos "
        "e inspecao passiva de ambientes autorizados.\n"
        "- Fica fora: qualquer alteracao de codigo, configuracao, dados ou infra; testes ativos, de carga ou destrutivos.\n\n"
        "## Criterios verificados\n"
        f"{criteria_lines(list(CRITERIA))}\n\n"
        "## Criterios de aceite\n"
        f"- [ ] `{VULN_REPORT}` existe e segue {ap_ref(REPORT_CONTRACT_FILE)}\n"
        "- [ ] todos os criterios SEC-01 a SEC-20 aparecem uma vez na matriz com status\n"
        "- [ ] todo achado tem evidencia, severidade e subplano destino\n"
        "- [ ] nenhum valor de segredo ou dado pessoal aparece no report\n"
        "- [ ] nenhum arquivo fora de `DOCS-Engenharia-de-Contexto/` foi alterado\n"
    )


def verification_spec() -> str:
    return (
        "# SPEC - 01 Verificacao geral (AP seguranca)\n\n"
        "## Onda e dependencias\n"
        "- Onda: 1\n"
        f"- Depende de: {PENDING_MARKER} acesso de leitura aos repositorios, configs e ambientes inspecionados\n\n"
        "## Arquivos que este subplano possui\n"
        "- somente `reports/` deste subplano; nenhum arquivo de produto\n\n"
        "## Contratos que entrega ou consome\n"
        f"- entrega `{VULN_REPORT}` ({ap_ref(REPORT_CONTRACT_FILE)})\n\n"
        "## Etapas\n"
        "1. inventariar superficies: rotas, autenticacao, banco, storage, infra, CI e dependencias;\n"
        f"2. percorrer cada criterio usando os blocos `verificar` e `onde olhar` de {ap_ref(CRITERIA_FILE)};\n"
        "3. registrar evidencia por criterio e classificar status e severidade;\n"
        "4. atribuir cada achado ao subplano destino do criterio;\n"
        f"5. escrever `{VULN_REPORT}` e `reports/report.md` (com `## Base do planejamento`).\n\n"
        "## Comandos permitidos\n"
        f"- {PENDING_MARKER} auditoria de dependencias, secret scanning e analise estatica da stack\n\n"
        "## Validacao leve (o agente roda)\n"
        "- matriz com 20 linhas e nenhum criterio sem status\n"
        "- `git status` sem alteracoes fora de `DOCS-Engenharia-de-Contexto/`\n\n"
        "## Validacao pesada (o orquestrador roda na integracao)\n"
        "- nenhuma\n\n"
        "## References a atualizar no fechamento\n"
        "- nenhuma (achados ficam no report; verdades do sistema so mudam nas correcoes)\n"
    )


def fix_prd(title: str, criteria: list[str]) -> str:
    acceptance = "\n".join(
        f"- [ ] `{item}`: teste automatizado ou verificacao reproduzivel comprova conformidade, ou `nao-aplicavel` justificado"
        for item in criteria
    )
    return (
        f"# PRD - {title} (AP seguranca)\n\n"
        "## Entrega\n"
        "Cada criterio do grupo comprovado por teste, as falhas corrigidas e a regressao impedida. A entrada "
        f"oficial sao os achados destes criterios em `{VERIFICATION_SUBPLAN}/{VULN_REPORT}`.\n\n"
        f"{PENDING_MARKER} como estes criterios se manifestam neste sistema.\n\n"
        "## Criterios do grupo\n"
        f"{criteria_lines(criteria)}\n\n"
        "## Escopo\n"
        "- Entra: achados do report 01 atribuidos a este subplano; testes automatizados ou verificacoes "
        "reproduziveis para cada criterio do grupo; correcoes de codigo, configuracao e infra necessarias.\n"
        "- Fica fora: criterios de outros subplanos e refatoracoes sem relacao com seguranca.\n\n"
        "## Criterios de aceite\n"
        f"{acceptance}\n"
        "- [ ] achados `critica` e `alta` corrigidos ou com risco aceito formalmente em `reports/report.md`\n"
        "- [ ] suite de regressao do sistema passando\n"
    )


def fix_spec(criteria: list[str]) -> str:
    return (
        "# SPEC - testes e correcoes (AP seguranca)\n\n"
        "## Onda e dependencias\n"
        "- Onda: 2\n"
        f"- Depende de: `{VERIFICATION_SUBPLAN}` em `completed` e `{VULN_REPORT}` disponivel\n\n"
        "## Arquivos que este subplano possui\n"
        f"- {PENDING_MARKER} arquivos e areas apontados pelos achados do report 01 (sem sobrepor outros grupos)\n\n"
        "## Contratos que entrega ou consome\n"
        f"- {PENDING_MARKER} rotas, middlewares, configs ou contratos alterados pelas correcoes\n\n"
        "## Etapas\n"
        f"1. ler os achados de {', '.join(criteria)} no report do subplano 01;\n"
        f"2. para cada criterio, escrever o teste descrito no bloco `testar` de {ap_ref(CRITERIA_FILE)};\n"
        "3. confirmar que o teste evidencia o problema quando ha achado;\n"
        "4. aplicar a correcao seguindo o bloco `corrigir`;\n"
        "5. rodar o teste do criterio;\n"
        "6. registrar antes e depois de cada criterio em `reports/report.md`.\n\n"
        "## Ambiente de teste\n"
        f"- {PENDING_MARKER} ambiente autorizado e dados de teste\n\n"
        "## Validacao leve (o agente roda)\n"
        f"- {PENDING_MARKER} testes dos criterios do grupo\n\n"
        "## Validacao pesada (o orquestrador roda na integracao)\n"
        f"- {PENDING_MARKER} suite de regressao completa do sistema\n\n"
        "## References a atualizar no fechamento\n"
        f"- {PENDING_MARKER} references/ que descrevem auth, config de servidor, integracoes ou deploy alterados\n"
    )


def count_pending(root: Path) -> list[str]:
    return sorted(
        str(path.relative_to(root)).replace("\\", "/")
        for path in root.rglob("*.md")
        if PENDING_MARKER in path.read_text(encoding="utf-8")
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a DOCS v2 security AP with a verification subplan and test/fix subplans.")
    parser.add_argument("--repo-path", help="Repo root or DOCS root. Defaults to cwd.")
    parser.add_argument("--name", default="seguranca", help="AP name. Defaults to 'seguranca'.")
    parser.add_argument("--objective", default="", help="Short AP objective.")
    parser.add_argument("--system-summary", default="", help="System context written into vision and verification PRD.")
    parser.add_argument(
        "--group",
        action="append",
        default=[],
        help="Custom test/fix group as 'nome:SEC-01,SEC-02'. Repeat up to 5 times. Defaults to the canonical layout.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        groups = parse_groups(args.group)
        docs_root = resolve_docs_root(args.repo_path)
        slug = slugify(args.name)
        existing = [p for p in (docs_root / "plans").glob("*/*") if p.is_dir() and slugify(p.name.split("__")[0]) == slug]
        if existing:
            raise ScriptError(f"A plan named {slug} already exists: {existing[0]}")
        ap_root = docs_root / "plans" / "01-draft" / f"{slug}__ap"

        objective = args.objective or "Verificar, testar e corrigir o sistema contra os criterios minimos de seguranca do DOCS."
        subplan_names = [VERIFICATION_SUBPLAN] + [f"{index:02d}-{name}__sp" for index, (name, _) in enumerate(groups, start=2)]

        write_new(ap_root / "status.md", ap_status(slug))
        write_new(ap_root / "architecting-plan" / "01-vision.md", vision(objective, args.system_summary))
        write_new(ap_root / "architecting-plan" / "02-scope-and-modules.md", scope_and_modules(groups, subplan_names))
        write_new(ap_root / "architecting-plan" / "03-execution-waves.md", execution_waves(slug, subplan_names))
        for filename in (CRITERIA_FILE, REPORT_CONTRACT_FILE):
            destination = ap_root / "references" / filename
            if destination.exists():
                raise ScriptError(f"Refusing to overwrite existing path: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILL_REFERENCES / filename, destination)

        sp_root = ap_root / VERIFICATION_SUBPLAN
        write_new(sp_root / "status.md", subplan_status(slug, VERIFICATION_SUBPLAN))
        write_new(sp_root / "prd.md", verification_prd(args.system_summary))
        write_new(sp_root / "spec.md", verification_spec())

        for (title, criteria), name in zip(groups, subplan_names[1:]):
            sp_root = ap_root / name
            write_new(sp_root / "status.md", subplan_status(slug, name))
            write_new(sp_root / "prd.md", fix_prd(title, criteria))
            write_new(sp_root / "spec.md", fix_spec(criteria))

        payload = {
            "ap_root": str(ap_root),
            "slug": slug,
            "branch": f"ap/{slug}/integracao",
            "subplans": dict(zip(subplan_names, [list(CRITERIA)] + [criteria for _, criteria in groups])),
            "pending_marker": PENDING_MARKER,
            "files_with_pending_marker": count_pending(ap_root),
        }
        print(json.dumps(payload, ensure_ascii=True, indent=2))
        return 0
    except ScriptError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
