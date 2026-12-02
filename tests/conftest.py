"""Shared helpers and fixtures for the docs.py test suite.

Every test works inside pytest's `tmp_path`. The script is always run as a subprocess from its real
location (it resolves the bundled scaffold relative to its own path) with an isolated git config.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills" / "docs" / "scripts" / "docs.py"
SCAFFOLD = REPO_ROOT / "scaffold" / "DOCS-Engenharia-de-Contexto"
DOCS_DIR = "DOCS-Engenharia-de-Contexto"
STATUS_FOLDERS = ["01-draft", "02-ready", "03-running", "04-completed", "blocked", "abandoned"]
REF_FOLDERS = [
    "architecture",
    "database-documentation",
    "api-documentations",
    "build-documentation",
    "integrations",
    "execution-references",
]
LEGACY_ROOTS = ["plans-to-be-executed", "plans-executed", "plans-abandoned"]
POINTER_BEGIN = "<!-- docs:begin -->"
POINTER_END = "<!-- docs:end -->"
STAGE_RE = re.compile(r"^\d{2}-sddd?$")

REPORT_FILLED = """# Report - plano

## Resumo
Entregue e validado.

## Base do planejamento
<preenchido na reciclagem: problema, objetivo, decisoes e por que, limites de escopo>
Problema: o fluxo de pagamento falhava em boletos vencidos.
Decisao: recalcular juros no backend.

## Execucoes
### 2026-11-30 - agente
- Feito: tudo
"""

FINAL_REPORT = """# Final report - Portal

## O que foi construido
Portal completo com modelo de dados e telas, integrado ao backend existente sem regressao.

## Subplanos
- 01-modelo: schema novo com migracoes reversiveis e seeds.
- 02-tela: telas de listagem e detalhe com testes de componente.

## Decisoes que continuam valendo
- O portal le apenas pela API publica.
"""


@dataclass
class Result:
    code: int
    data: dict | None
    stdout: str
    stderr: str

    def __repr__(self) -> str:  # readable assertion messages
        return f"Result(code={self.code}, stdout={self.stdout[:3000]!r}, stderr={self.stderr[:2000]!r})"


def write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def snapshot(root: Path) -> dict[str, str]:
    """Every file and folder under root (dot folders included) with a content hash."""
    result: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        result[rel] = "<dir>" if path.is_dir() else hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def status_lines(path: Path) -> list[str]:
    return [line for line in read(path).splitlines() if line.lower().startswith("status:")]


def subdirs(path: Path) -> set[str]:
    return {p.name for p in path.iterdir() if p.is_dir()} if path.is_dir() else set()


class Sandbox:
    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.cwd = tmp_path / "cwd"  # neutral working directory: relative refs never resolve by accident
        self.cwd.mkdir()
        gitconfig = write(tmp_path / "isolated.gitconfig", "")
        env = dict(os.environ)
        for key in list(env):
            if key.startswith("GIT_"):
                env.pop(key)
        env.update(
            {
                "GIT_CONFIG_GLOBAL": str(gitconfig),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CEILING_DIRECTORIES": str(tmp_path),
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.com",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUTF8": "1",
            }
        )
        self.env = env

    def run(self, repo: Path | None, *args: object, cwd: Path | None = None) -> Result:
        cmd = [sys.executable, str(SCRIPT)]
        if repo is not None:
            cmd += ["--repo-path", str(repo)]
        cmd += [str(a) for a in args]
        proc = subprocess.run(
            cmd, cwd=cwd or self.cwd, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=180
        )
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = None
        return Result(proc.returncode, data, proc.stdout, proc.stderr)

    def ok(self, repo: Path | None, *args: object, cwd: Path | None = None) -> dict:
        result = self.run(repo, *args, cwd=cwd)
        assert result.code == 0, result
        assert isinstance(result.data, dict), result
        return result.data

    def git(self, repo: Path, *args: str, date: str | None = None) -> str:
        env = self.env if date is None else {**self.env, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        proc = subprocess.run(["git", "-C", str(repo), *args], env=env, capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, f"git {args} failed: {proc.stderr}"
        return proc.stdout.strip()


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    path.mkdir()
    return path


@pytest.fixture
def v2(sb: Sandbox, repo: Path) -> tuple[Path, Path]:
    """A repository with a fresh v2 DOCS (no AGENTS.md/CLAUDE.md pointers)."""
    data = sb.ok(repo, "init", "--no-pointer")
    assert data["action"] == "created"
    return repo, repo / DOCS_DIR


# ---------------------------------------------------------------- legacy fixture


def make_legacy(docs: Path, *, global_content: bool = False) -> None:
    """Build a legacy (pre-v2) DOCS tree under `docs`."""

    def w(rel: str, text: str = "conteudo\n") -> None:
        write(docs / rel, text)

    w("README.md", "# DOCS legado\n\nLeia help/inits primeiro.\n")
    # Nested git folder from an old clone: must be flagged, never deleted.
    w(".git/empty-file", "")
    # Old help.
    w("help/inits/init-prompt.md", "# Init antigo\n")
    w("help/conventions.md", "# Convencoes antigas\n")
    # References.
    w("references/README.md", "# Referencias antigas\n\n- global/\n")
    w("references/agent-audit/2026-01-01-audit.md", "# Auditoria\n\nlog do agente\n")
    w("references/_generated/context-registry.json", '{"files": []}\n')
    if global_content:
        w("references/global/arquitetura-geral.md", "# Arquitetura geral\n\nConteudo util que precisa de destino.\n")
    else:
        w("references/global/.gitkeep", "")

    ptbe = "plans-to-be-executed"
    w(f"{ptbe}/README.md", "# Planos a executar\n")
    # alpha: draft, one stage with dependencies, boilerplate reports README, empty file, agent-audit.
    w(f"{ptbe}/alpha__sddr/status.md", "status: draft\nupdated: 2026-10-01\n")
    w(f"{ptbe}/alpha__sddr/01-sddd/prd.md", "# PRD alpha\n\nObjetivo alpha.\n")
    w(f"{ptbe}/alpha__sddr/01-sddd/spec.md", "# SPEC alpha\n\nPassos alpha.\n")
    w(f"{ptbe}/alpha__sddr/01-sddd/dependencies.md", "Depende do modulo X.\n")
    w(f"{ptbe}/alpha__sddr/reports/README.md", "# Reports\n\nColoque aqui os relatorios deste plano.\n")
    w(f"{ptbe}/alpha__sddr/notes.md", "")
    w(f"{ptbe}/alpha__sddr/agent-audit/run-1.md", "# audit\n")
    # beta: running, bold markdown status line, active execution prompt under references/.
    w(f"{ptbe}/beta__sddr/status.md", "# Status\n\n- **Status:** `running`\n- **Branch:** sddr/beta\n")
    w(f"{ptbe}/beta__sddr/01-sddd/prd.md", "# PRD beta\n")
    w(f"{ptbe}/beta__sddr/01-sddd/spec.md", "# SPEC beta\n")
    w(f"{ptbe}/beta__sddr/references/execution-prompt.md", "Execute o beta.\n")
    # gamma: ready, multi-stage.
    w(f"{ptbe}/gamma__sddr/status.md", "status: ready\n")
    w(f"{ptbe}/gamma__sddr/01-sddd/prd.md", "PRD etapa um gamma.\n")
    w(f"{ptbe}/gamma__sddr/01-sddd/spec.md", "SPEC etapa um gamma.\n")
    w(f"{ptbe}/gamma__sddr/02-sddd/prd.md", "PRD etapa dois gamma.\n")
    w(f"{ptbe}/gamma__sddr/02-sddd/spec.md", "SPEC etapa dois gamma.\n")
    w(f"{ptbe}/gamma__sddr/02-sddd/dependencies.md", "Dependencia etapa dois gamma.\n")
    # theta: accented "concluído" in the to-be-executed root -> the parsed status wins (completed).
    w(f"{ptbe}/theta__sddr/status.md", "Status: concluído\n")
    w(f"{ptbe}/theta__sddr/01-sddd/prd.md", "# PRD theta\n")
    w(f"{ptbe}/theta__sddr/01-sddd/spec.md", "# SPEC theta\n")
    w(f"{ptbe}/theta__sddr/references/execution-prompt.md", "Execute o theta.\n")
    w(f"{ptbe}/theta__sddr/reports/report.md", REPORT_FILLED)
    # delta: running AP; one completed subplan (stage folder) and one running subplan, both with prompts.
    w(f"{ptbe}/delta__ap/status.md", "status: running\ntype: ap\n")
    w(f"{ptbe}/delta__ap/architecting-plan/01-vision.md", "# Visao delta\n")
    w(f"{ptbe}/delta__ap/01-core__sp/status.md", "Status: Concluído\n")
    w(f"{ptbe}/delta__ap/01-core__sp/01-sddd/prd.md", "# PRD core\n")
    w(f"{ptbe}/delta__ap/01-core__sp/01-sddd/spec.md", "# SPEC core\n")
    w(f"{ptbe}/delta__ap/01-core__sp/references/execution-prompt.md", "Execute o core.\n")
    w(f"{ptbe}/delta__ap/02-ui__sp/status.md", "status: running\n")
    w(f"{ptbe}/delta__ap/02-ui__sp/prd.md", "# PRD ui\n")
    w(f"{ptbe}/delta__ap/02-ui__sp/spec.md", "# SPEC ui\n")
    w(f"{ptbe}/delta__ap/02-ui__sp/references/execution-prompt.md", "Execute a ui.\n")

    # plans-executed, with a category folder.
    w("plans-executed/SDDRs/README.md", "# SDDRs executados\n")
    eps = "plans-executed/SDDRs/epsilon__sddr"
    w(f"{eps}/status.md", "Status: concluido\n")
    w(f"{eps}/01-sddd/prd.md", "# PRD epsilon\n")
    w(f"{eps}/01-sddd/spec.md", "# SPEC epsilon\n")
    w(f"{eps}/01-sddd/dependencies.md", "Dependencia epsilon.\n")
    w(f"{eps}/references/execution-prompt.md", "Execute o epsilon.\n")
    w(f"{eps}/reports/report.md", REPORT_FILLED)
    # zeta: executed but its status line still says running -> completed + flag.
    w("plans-executed/zeta__sddr/status.md", "status: running\n")
    w("plans-executed/zeta__sddr/reports/report.md", REPORT_FILLED)

    # plans-abandoned: abandoned regardless of the status line.
    w("plans-abandoned/eta__sddr/status.md", "status: draft\n")
    w("plans-abandoned/eta__sddr/prd.md", "# PRD eta\n")
    w("plans-abandoned/eta__sddr/dependencies.md", "Dependencia do eta.\n")


@pytest.fixture
def legacy(repo: Path) -> tuple[Path, Path]:
    docs = repo / DOCS_DIR
    make_legacy(docs, global_content=False)
    return repo, docs


@pytest.fixture
def legacy_global(repo: Path) -> tuple[Path, Path]:
    docs = repo / DOCS_DIR
    make_legacy(docs, global_content=True)
    return repo, docs


def make_mixed(sb: Sandbox, repo: Path, *, alias_gitkeep: bool = False) -> Path:
    """A v2 DOCS with leftovers of an earlier migration attempt."""
    sb.ok(repo, "init", "--no-pointer")
    docs = repo / DOCS_DIR
    omega = docs / "plans" / "03-running" / "omega__sddr"
    write(omega / "status.md", "status: completed\nupdated: 2026-11-01\ntype: sddr\n")
    write(omega / "prd.md", "# PRD omega\n")
    write(omega / "spec.md", "# SPEC omega\n")
    write(omega / "reports" / "report.md", REPORT_FILLED)
    alias = docs / "plans" / "draft"
    write(alias / "pi__sddr" / "status.md", "status: draft\n")
    write(alias / "pi__sddr" / "prd.md", "# PRD pi\n")
    if alias_gitkeep:
        write(alias / ".gitkeep", "")
    write(docs / "references" / "_generated" / "context-registry.json", "{}\n")
    return docs
