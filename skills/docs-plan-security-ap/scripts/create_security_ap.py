from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

DOCS_DIR_NAME = "DOCS-Engenharia-de-Contexto"
PENDING_MARKER = "PREENCHER:"
MAX_SUBPLANS = 6
VERIFICATION_SUBPLAN = "01-verificacao-geral__sp"
SKILL_REFERENCES = Path(__file__).resolve().parents[1] / "references"
AP_REFERENCE_DIR = Path("references") / "execution-references"
CRITERIA_FILE = "security-criteria.md"
REPORT_CONTRACT_FILE = "vulnerability-report.md"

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


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower())
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if not slug:
        raise ScriptError("Could not derive a slug.")
    return slug


def resolve_repo_root(repo_path: str | None) -> Path:
    candidate = Path(repo_path or Path.cwd()).expanduser().resolve()
    if candidate.name == DOCS_DIR_NAME:
        return candidate.parent
    if (candidate / DOCS_DIR_NAME).is_dir():
        return candidate
    if repo_path is not None:
        raise ScriptError(f"DOCS root not found at {candidate / DOCS_DIR_NAME}. Run docs-init first.")
    for parent in [candidate, *candidate.parents]:
        if (parent / DOCS_DIR_NAME).is_dir():
            return parent
        if parent.name == DOCS_DIR_NAME:
            return parent.parent
    raise ScriptError(f"DOCS root not found from {candidate}. Run docs-init first.")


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


def criteria_reference(ap_name: str) -> str:
    return f"`{ap_name}/{(AP_REFERENCE_DIR / CRITERIA_FILE).as_posix()}`"


def report_reference(ap_name: str) -> str:
    return f"`{ap_name}/{(AP_REFERENCE_DIR / REPORT_CONTRACT_FILE).as_posix()}`"


def system_context(summary: str) -> str:
    if summary.strip():
        return summary.strip()
    return f"{PENDING_MARKER} stack, superficies expostas, dados sensiveis, ambientes e infra do sistema."


def ap_status(objective: str) -> str:
    return (
        "status: draft\n\n"
        f"## Objetivo\n{objective}\n\n"
        "## Checklist inicial\n"
        "- [ ] objetivo do AP definido\n"
        "- [ ] subplanos iniciais criados\n"
        "- [ ] criterios SEC-01 a SEC-20 atribuidos a exatamente um subplano de teste e correcao\n"
        "- [ ] ambientes autorizados para testes definidos\n"
        "- [ ] gaveta `references/agent-audit/` pronta\n"
        "- [ ] handoff para executor pronto\n"
    )


def vision(ap_name: str, objective: str, summary: str) -> str:
    return (
        "# Visao\n\n"
        f"## Objetivo\n{objective}\n\n"
        "## Motivacao\n"
        "Garantir que o sistema atenda um conjunto minimo e auditavel de criterios de seguranca, "
        "primeiro diagnosticando o estado atual e depois testando e corrigindo cada grupo de criterios.\n\n"
        f"## Contexto do sistema\n{system_context(summary)}\n\n"
        "## Criterios cobertos\n"
        f"{criteria_lines(list(CRITERIA))}\n\n"
        f"Detalhe de cada criterio: {criteria_reference(ap_name)}.\n"
    )


def scope_and_modules(groups: list[tuple[str, list[str]]], subplan_names: list[str]) -> str:
    rows = [f"| `{VERIFICATION_SUBPLAN}` | verificacao | SEC-01 a SEC-20 |"]
    for (_, criteria), name in zip(groups, subplan_names[1:]):
        rows.append(f"| `{name}` | testes e correcoes | {', '.join(criteria)} |")
    return (
        "# Escopo e modulos\n\n"
        "## Escopo\n"
        "- verificacao geral de seguranca do sistema sem alteracoes\n"
        "- testes que comprovem conformidade ou falha de cada criterio\n"
        "- correcoes dos achados atribuidos a cada subplano\n\n"
        "## Fora de escopo\n"
        "- testes ativos ou destrutivos em producao\n"
        "- mudancas de produto sem relacao com os criterios\n"
        f"- {PENDING_MARKER} exclusoes especificas acordadas para este sistema\n\n"
        "## Modulos e areas impactadas\n"
        f"- {PENDING_MARKER} modulos, servicos, infra e pipelines do sistema\n\n"
        "## Mapa de subplanos\n"
        "| Subplano | Tipo | Criterios |\n"
        "|---|---|---|\n"
        + "\n".join(rows)
        + "\n\nCada criterio pertence a exatamente um subplano de testes e correcoes.\n"
    )


def dependencies_doc(subplan_names: list[str]) -> str:
    followers = "\n".join(f"- `{name}` depende de `{VERIFICATION_SUBPLAN}` em `completed`" for name in subplan_names[1:])
    return (
        "# Dependencias\n\n"
        "## Dependencias entre subplanos\n"
        f"{followers}\n\n"
        "Os subplanos de testes e correcoes nao dependem entre si por padrao e podem rodar em paralelo "
        "depois do subplano 01.\n\n"
        "## Dependencias externas\n"
        f"- {PENDING_MARKER} acessos, ambientes, ferramentas e responsaveis necessarios\n"
    )


def execution_and_merge(ap_name: str) -> str:
    return (
        "# Execucao e merge\n\n"
        "## Sequencia\n"
        f"1. executar `{VERIFICATION_SUBPLAN}` e emitir `reports/report-vulnerabilidades.md` "
        f"conforme {report_reference(ap_name)};\n"
        "2. priorizar os subplanos seguintes pela maior severidade atribuida a cada um;\n"
        "3. em cada subplano: teste que evidencia o problema, correcao, teste passando, regressao;\n"
        "4. consolidar em `final-reports/` e reexecutar a matriz de cobertura para comparar antes e depois.\n\n"
        "## Regras de ambiente\n"
        f"- ambientes autorizados para testes: {PENDING_MARKER} listar\n"
        "- producao: somente leitura e verificacao passiva, salvo autorizacao explicita registrada aqui\n"
        "- rollback, restore e recuperacao: somente em ambiente isolado\n\n"
        "## Merge\n"
        "- cada subplano entrega suas correcoes com `report-success.md`\n"
        "- conflitos entre subplanos geram `report-merge.md` no subplano que integrou por ultimo\n"
        "- segredo exposto encontrado em qualquer etapa exige rotacao antes do merge\n"
    )


def subplan_status(kind: str) -> str:
    return (
        "status: draft\n\n"
        f"## Objetivo\nRegistrar o estado oficial do subplano de {kind}.\n\n"
        "## Regra\n"
        "- este arquivo e a autoridade de estado do `__sp`\n"
        "- os `xx-sddd` detalham a etapa local\n"
        "- `reports/` documenta o que foi executado e os handoffs\n"
    )


def verification_prd(ap_name: str, summary: str) -> str:
    return (
        "# PRD - 01-sddd\n\n"
        "## Contexto\n"
        f"{system_context(summary)}\n\n"
        "Este subplano e somente de verificacao. Ele nao corrige nada.\n\n"
        "## Objetivo\n"
        "Verificar o sistema contra os 20 criterios de seguranca e emitir um relatorio de possiveis "
        "vulnerabilidades que oriente os subplanos de testes e correcoes.\n\n"
        "## Escopo\n"
        "- entra: leitura de codigo, configuracao, infra, CI e dependencias\n"
        "- entra: comandos de auditoria nao destrutivos e inspecao passiva de ambientes autorizados\n"
        "- fica fora: qualquer alteracao de codigo, configuracao, dados ou infra\n"
        "- fica fora: testes ativos, de carga ou destrutivos\n\n"
        "## Criterios verificados\n"
        f"{criteria_lines(list(CRITERIA))}\n\n"
        "## Criterios de aceite\n"
        f"- `reports/report-vulnerabilidades.md` existe e segue {report_reference(ap_name)}\n"
        "- todos os criterios SEC-01 a SEC-20 aparecem uma vez na matriz com status\n"
        "- todo achado tem evidencia, severidade e subplano destino\n"
        "- nenhum valor de segredo ou dado pessoal aparece no report\n"
        "- nenhum arquivo fora de `DOCS-Engenharia-de-Contexto/` foi alterado\n"
    )


def verification_spec(ap_name: str) -> str:
    return (
        "# SPEC - 01-sddd\n\n"
        "## Arquivos alvo\n"
        f"- {PENDING_MARKER} diretorios de codigo, configs, IaC, Dockerfiles, workflows de CI e manifests\n\n"
        "## Contratos e interfaces impactados\n"
        "- nenhum; o subplano e somente leitura\n"
        f"- contrato de saida: {report_reference(ap_name)}\n\n"
        "## Fluxo tecnico\n"
        "1. inventariar superficies: rotas, autenticacao, banco, storage, infra, CI e dependencias;\n"
        f"2. percorrer cada criterio usando os blocos `verificar` e `onde olhar` de {criteria_reference(ap_name)};\n"
        "3. registrar evidencia por criterio e classificar status e severidade;\n"
        "4. atribuir cada achado ao subplano destino do criterio;\n"
        "5. escrever `reports/report-vulnerabilidades.md` e `reports/report-success.md`.\n\n"
        "## Comandos permitidos\n"
        f"- {PENDING_MARKER} auditoria de dependencias, secret scanning e analise estatica da stack\n\n"
        "## Validacoes\n"
        "- matriz com 20 linhas e nenhum criterio sem status\n"
        "- `git status` sem alteracoes fora de `DOCS-Engenharia-de-Contexto/`\n"
    )


def verification_dependencies() -> str:
    return (
        "# dependencies - 01-sddd\n\n"
        "## Dependencias explicitas\n"
        f"- {PENDING_MARKER} acesso de leitura aos repositorios, configs e ambientes inspecionados\n\n"
        "## Bloqueios conhecidos\n"
        "- nenhum, se nao houver\n"
    )


def fix_prd(ap_name: str, title: str, criteria: list[str]) -> str:
    acceptance = "\n".join(
        f"- `{item}`: teste automatizado ou verificacao reproduzivel comprova conformidade, ou `nao-aplicavel` justificado"
        for item in criteria
    )
    return (
        "# PRD - 01-sddd\n\n"
        "## Contexto\n"
        f"Subplano de testes e correcoes do grupo `{title}`. A entrada oficial sao os achados destes criterios "
        f"em `{VERIFICATION_SUBPLAN}/reports/report-vulnerabilidades.md`.\n\n"
        f"{PENDING_MARKER} como estes criterios se manifestam neste sistema.\n\n"
        "## Objetivo\n"
        "Comprovar por testes o estado de cada criterio do grupo, corrigir as falhas encontradas e impedir regressao.\n\n"
        "## Criterios do grupo\n"
        f"{criteria_lines(criteria)}\n\n"
        "## Escopo\n"
        "- entra: achados do report 01 atribuidos a este subplano\n"
        "- entra: testes automatizados ou verificacoes reproduziveis para cada criterio do grupo\n"
        "- entra: correcoes de codigo, configuracao e infra necessarias\n"
        "- fica fora: criterios de outros subplanos e refatoracoes sem relacao com seguranca\n\n"
        "## Criterios de aceite\n"
        f"{acceptance}\n"
        "- achados `critica` e `alta` corrigidos ou com risco aceito formalmente em `reports/`\n"
        "- suite de regressao do sistema passando\n"
    )


def fix_spec(ap_name: str, criteria: list[str]) -> str:
    return (
        "# SPEC - 01-sddd\n\n"
        "## Arquivos alvo\n"
        f"- {PENDING_MARKER} arquivos e areas apontados pelos achados do report 01\n\n"
        "## Contratos e interfaces impactados\n"
        f"- {PENDING_MARKER} rotas, middlewares, configs ou contratos alterados pelas correcoes\n\n"
        "## Fluxo tecnico\n"
        f"1. ler os achados de {', '.join(criteria)} no report do subplano 01;\n"
        f"2. para cada criterio, escrever o teste descrito no bloco `testar` de {criteria_reference(ap_name)};\n"
        "3. confirmar que o teste evidencia o problema quando ha achado;\n"
        "4. aplicar a correcao seguindo o bloco `corrigir`;\n"
        "5. rodar o teste do criterio e a regressao completa;\n"
        "6. registrar antes e depois em `reports/report-success.md`.\n\n"
        "## Ambiente de teste\n"
        f"- {PENDING_MARKER} ambiente autorizado e dados de teste\n\n"
        "## Validacoes\n"
        f"- {PENDING_MARKER} comandos de teste do sistema\n"
    )


def fix_dependencies() -> str:
    return (
        "# dependencies - 01-sddd\n\n"
        "## Dependencias explicitas\n"
        f"- `{VERIFICATION_SUBPLAN}` em `completed`\n"
        f"- `{VERIFICATION_SUBPLAN}/reports/report-vulnerabilidades.md` disponivel\n\n"
        "## Bloqueios conhecidos\n"
        "- nenhum, se nao houver\n"
    )


def count_pending(root: Path) -> list[str]:
    return sorted(
        str(path.relative_to(root)).replace("\\", "/")
        for path in root.rglob("*.md")
        if PENDING_MARKER in path.read_text(encoding="utf-8")
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a DOCS security AP with a verification subplan and test/fix subplans.")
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
        repo_root = resolve_repo_root(args.repo_path)
        ap_name = f"{slugify(args.name)}__ap"
        ap_root = repo_root / DOCS_DIR_NAME / "plans-to-be-executed" / ap_name
        if ap_root.exists():
            raise ScriptError(f"AP already exists: {ap_root}")

        objective = args.objective or "Verificar, testar e corrigir o sistema contra os criterios minimos de seguranca do DOCS."
        subplan_names = [VERIFICATION_SUBPLAN] + [f"{index:02d}-{name}__sp" for index, (name, _) in enumerate(groups, start=2)]

        write_new(ap_root / "status.md", ap_status(objective))
        write_new(ap_root / "architecting-plan" / "architecting-plan-01-vision.md", vision(ap_name, objective, args.system_summary))
        write_new(ap_root / "architecting-plan" / "architecting-plan-02-scope-and-modules.md", scope_and_modules(groups, subplan_names))
        write_new(ap_root / "architecting-plan" / "architecting-plan-03-dependencies.md", dependencies_doc(subplan_names))
        write_new(ap_root / "architecting-plan" / "architecting-plan-04-execution-and-merge.md", execution_and_merge(ap_name))
        write_new(ap_root / "final-reports" / "README.md", "# final-reports\n\nConsolidacao final do AP de seguranca, incluindo a matriz de cobertura antes e depois.\n")
        write_new(ap_root / "references" / "agent-audit" / "README.md", "# agent-audit\n\nMemoria operacional curta das runs deste AP.\n")

        for filename in (CRITERIA_FILE, REPORT_CONTRACT_FILE):
            destination = ap_root / AP_REFERENCE_DIR / filename
            if destination.exists():
                raise ScriptError(f"Refusing to overwrite existing path: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILL_REFERENCES / filename, destination)

        sp_root = ap_root / VERIFICATION_SUBPLAN
        write_new(sp_root / "status.md", subplan_status("verificacao"))
        write_new(sp_root / "reports" / "README.md", "# reports\n\nReport de vulnerabilidades, provas de execucao e handoffs deste subplano.\n")
        write_new(sp_root / "01-sddd" / "prd.md", verification_prd(ap_name, args.system_summary))
        write_new(sp_root / "01-sddd" / "spec.md", verification_spec(ap_name))
        write_new(sp_root / "01-sddd" / "dependencies.md", verification_dependencies())

        for (title, criteria), name in zip(groups, subplan_names[1:]):
            sp_root = ap_root / name
            write_new(sp_root / "status.md", subplan_status("testes e correcoes"))
            write_new(sp_root / "reports" / "README.md", "# reports\n\nProvas de execucao e handoffs deste subplano.\n")
            write_new(sp_root / "01-sddd" / "prd.md", fix_prd(ap_name, title, criteria))
            write_new(sp_root / "01-sddd" / "spec.md", fix_spec(ap_name, criteria))
            write_new(sp_root / "01-sddd" / "dependencies.md", fix_dependencies())

        payload = {
            "ap_root": str(ap_root),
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
