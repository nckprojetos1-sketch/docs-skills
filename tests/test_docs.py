"""Independent tests for skills/docs/scripts/docs.py (DOCS v2 helper)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from conftest import (
    DOCS_DIR,
    FINAL_REPORT,
    LEGACY_ROOTS,
    POINTER_BEGIN,
    POINTER_END,
    REF_FOLDERS,
    REPORT_FILLED,
    SCAFFOLD,
    STAGE_RE,
    STATUS_FOLDERS,
    make_mixed,
    read,
    snapshot,
    status_lines,
    subdirs,
    write,
)

TODAY = dt.date.today().isoformat()
PACKAGE_VERSION = read(SCAFFOLD / ".docs-version").strip()


def plan_dir(docs: Path, folder: str, name: str) -> Path:
    return docs / "plans" / folder / name


# ================================================================ init


class TestInit:
    def test_creates_full_tree_and_pointer_blocks(self, sb, repo):
        data = sb.ok(repo, "init")
        docs = repo / DOCS_DIR
        assert data["action"] == "created"
        assert Path(data["docs_root"]) == docs.resolve()
        assert sorted(data["pointer_files"]) == ["AGENTS.md", "CLAUDE.md"]
        for folder in STATUS_FOLDERS:
            assert (docs / "plans" / folder).is_dir(), folder
        for folder in REF_FOLDERS:
            assert (docs / "references" / folder).is_dir(), folder
        for rel in ["README.md", ".docs-version", "help/method.md", "references/README.md", "utilities/README.md",
                    "help/templates/sddr/status.md", "help/templates/ap/subplan/spec.md"]:
            assert (docs / rel).is_file(), rel
        assert read(docs / ".docs-version").strip() == PACKAGE_VERSION
        assert subdirs(docs / "plans") == set(STATUS_FOLDERS)
        for name in ("AGENTS.md", "CLAUDE.md"):
            text = read(repo / name)
            assert text.count(POINTER_BEGIN) == 1 and text.count(POINTER_END) == 1
            assert DOCS_DIR in text

    def test_second_run_is_idempotent(self, sb, repo):
        sb.ok(repo, "init")
        before = {n: read(repo / n) for n in ("AGENTS.md", "CLAUDE.md")}
        tree_before = snapshot(repo / DOCS_DIR)
        data = sb.ok(repo, "init")
        assert data["action"] == "validated"
        assert data["pointer_files"] == []
        assert data["created"] == [] and data["refreshed"] == []
        for name, text in before.items():
            assert read(repo / name) == text
            assert read(repo / name).count(POINTER_BEGIN) == 1
        assert snapshot(repo / DOCS_DIR) == tree_before

    def test_pointer_appended_to_existing_agents_md_once(self, sb, repo):
        write(repo / "AGENTS.md", "# Regras do projeto\n\nUse pnpm.\n")
        sb.ok(repo, "init")
        sb.ok(repo, "init")
        text = read(repo / "AGENTS.md")
        assert text.startswith("# Regras do projeto\n\nUse pnpm.\n")
        assert text.count(POINTER_BEGIN) == 1

    def test_no_pointer_skips_agents_and_claude(self, sb, repo):
        data = sb.ok(repo, "init", "--no-pointer")
        assert data["action"] == "created"
        assert data["pointer_files"] == []
        assert not (repo / "AGENTS.md").exists()
        assert not (repo / "CLAUDE.md").exists()

    def test_legacy_returns_needs_migration_and_changes_nothing(self, sb, legacy):
        repo, docs = legacy
        before = snapshot(repo)
        data = sb.ok(repo, "init")
        assert data["action"] == "needs-migration"
        assert data["layout"] == "legacy"
        assert "plans-to-be-executed" in data["legacy_markers"]
        assert snapshot(repo) == before
        assert not (repo / "AGENTS.md").exists()

    def test_older_version_refreshes_help_but_keeps_index_and_plans(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Plano X")
        plan = plan_dir(docs, "01-draft", "plano-x__sddr")
        write(plan / "prd.md", "# meu prd escrito a mao\n")
        write(plan / "reports" / "report.md", "# meu report\n")
        write(docs / ".docs-version", "1.0.0\n")
        write(docs / "help" / "method.md", "metodo velho\n")
        write(docs / "help" / "templates" / "sddr" / "prd.md", "template customizado\n")
        custom_index = "# Meu indice\n\n| Arquivo | Para que serve | Conferido em |\n| --- | --- | --- |\n| x.md | y | 2026-01-01 |\n"
        write(docs / "references" / "README.md", custom_index)
        write(docs / "references" / "architecture" / "overview.md", "# Overview\nconferido em: 2026-01-01\n")
        plan_before = snapshot(plan)

        data = sb.ok(repo, "init", "--no-pointer")
        assert data["action"] == "normalized"
        assert "help/method.md" in data["refreshed"] and "help/templates" in data["refreshed"]
        assert data["docs_version"] == PACKAGE_VERSION
        assert (docs / "help" / "method.md").read_bytes() == (SCAFFOLD / "help" / "method.md").read_bytes()
        assert read(docs / "help" / "templates" / "sddr" / "prd.md") == read(SCAFFOLD / "help" / "templates" / "sddr" / "prd.md")
        assert read(docs / ".docs-version").strip() == PACKAGE_VERSION
        assert read(docs / "references" / "README.md") == custom_index
        assert read(docs / "references" / "architecture" / "overview.md") == "# Overview\nconferido em: 2026-01-01\n"
        assert snapshot(plan) == plan_before

    def test_same_version_does_not_touch_help(self, sb, v2):
        repo, docs = v2
        write(docs / "help" / "method.md", "editado localmente\n")
        data = sb.ok(repo, "init", "--no-pointer")
        assert data["action"] == "validated"
        assert data["refreshed"] == []
        assert read(docs / "help" / "method.md") == "editado localmente\n"

    def test_recreates_missing_folders(self, sb, v2):
        repo, docs = v2
        import shutil

        shutil.rmtree(docs / "references" / "integrations")
        shutil.rmtree(docs / "plans" / "blocked")
        data = sb.ok(repo, "init", "--no-pointer")
        assert data["action"] == "normalized"
        assert set(data["created"]) == {"references/integrations", "plans/blocked"}
        assert (docs / "references" / "integrations").is_dir()
        assert (docs / "plans" / "blocked").is_dir()


# ================================================================ new-sddr / new-ap / new-subplan / list


class TestCreate:
    def test_new_sddr_draft(self, sb, v2):
        repo, docs = v2
        data = sb.ok(repo, "new-sddr", "--name", "Checkout rapido", "--title", "Checkout em 1 clique")
        plan = plan_dir(docs, "01-draft", "checkout-rapido__sddr")
        assert Path(data["created"]) == plan.resolve()
        assert data["slug"] == "checkout-rapido"
        assert data["branch"] == "sddr/checkout-rapido"
        assert sorted(p.name for p in plan.iterdir()) == ["prd.md", "spec.md", "status.md"]
        status = read(plan / "status.md")
        assert status_lines(plan / "status.md") == ["status: draft"]
        assert f"updated: {TODAY}" in status
        assert "branch: sddr/checkout-rapido" in status
        assert "{{" not in status
        assert "Checkout em 1 clique" in read(plan / "prd.md")

    def test_new_sddr_ready_folder(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Relatorio", "--status", "ready")
        plan = plan_dir(docs, "02-ready", "relatorio__sddr")
        assert plan.is_dir()
        assert status_lines(plan / "status.md") == ["status: ready"]
        assert not plan_dir(docs, "01-draft", "relatorio__sddr").exists()

    def test_new_sddr_slug_from_accented_name(self, sb, v2):
        repo, docs = v2
        data = sb.ok(repo, "new-sddr", "--name", "Integração de Pagamentos — Ágil!")
        assert data["slug"] == "integracao-de-pagamentos-agil"
        assert plan_dir(docs, "01-draft", "integracao-de-pagamentos-agil__sddr").is_dir()

    def test_new_sddr_duplicate_slug_refused_across_statuses(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Relatório Mensal", "--status", "ready")
        result = sb.run(repo, "new-sddr", "--name", "relatorio mensal")
        assert result.code == 1, result
        assert "already exists" in result.data["error"]
        assert not plan_dir(docs, "01-draft", "relatorio-mensal__sddr").exists()
        # an AP with the same slug is refused too
        result = sb.run(repo, "new-ap", "--name", "Relatorio-Mensal")
        assert result.code == 1, result
        assert not plan_dir(docs, "01-draft", "relatorio-mensal__ap").exists()

    def test_new_sddr_without_plans_folder_fails(self, sb, legacy):
        repo, _ = legacy
        result = sb.run(repo, "new-sddr", "--name", "x")
        assert result.code == 1
        assert "plans/" in result.data["error"]

    def test_new_ap_with_subplans_numbering(self, sb, v2):
        repo, docs = v2
        data = sb.ok(repo, "new-ap", "--name", "Portal do Cliente", "--subplan", "Modelo de dados",
                     "--subplan", "03-API pública", "--subplan", "Front")
        ap = plan_dir(docs, "01-draft", "portal-do-cliente__ap")
        assert Path(data["created"]) == ap.resolve()
        assert data["branch"] == "ap/portal-do-cliente/integracao"
        assert data["subplans"] == ["01-modelo-de-dados__sp", "03-api-publica__sp", "04-front__sp"]
        assert status_lines(ap / "status.md") == ["status: draft"]
        assert sorted(p.name for p in (ap / "architecting-plan").iterdir()) == [
            "01-vision.md", "02-scope-and-modules.md", "03-execution-waves.md"]
        sp = ap / "03-api-publica__sp"
        assert sorted(p.name for p in sp.iterdir()) == ["prd.md", "spec.md", "status.md"]
        assert status_lines(sp / "status.md") == ["status: draft"]
        assert "branch: ap/portal-do-cliente/03-api-publica" in read(sp / "status.md")
        assert "API pública" in read(sp / "prd.md")

    def test_new_subplan(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo")
        ap = plan_dir(docs, "01-draft", "portal__ap")
        data = sb.ok(repo, "new-subplan", "--ap", "portal", "--name", "Relatórios")
        assert Path(data["created"]) == (ap / "02-relatorios__sp").resolve()
        assert data["branch"] == "ap/portal/02-relatorios"
        data = sb.ok(repo, "new-subplan", "--ap", "portal__ap", "--name", "Busca", "--number", "7")
        assert Path(data["created"]).name == "07-busca__sp"
        data = sb.ok(repo, "new-subplan", "--ap", "portal", "--name", "05-Exportação")
        assert Path(data["created"]).name == "05-exportacao__sp"
        data = sb.ok(repo, "new-subplan", "--ap", "portal", "--name", "Notificações")
        assert Path(data["created"]).name == "08-notificacoes__sp"
        result = sb.run(repo, "new-subplan", "--ap", "portal", "--name", "Outra", "--number", "2")
        assert result.code == 1, result
        assert "already exists" in result.data["error"]
        assert subdirs(ap) == {"architecting-plan", "01-modelo__sp", "02-relatorios__sp", "05-exportacao__sp",
                               "07-busca__sp", "08-notificacoes__sp"}

    def test_new_subplan_refuses_non_ap(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Solo")
        result = sb.run(repo, "new-subplan", "--ap", "solo", "--name", "x")
        assert result.code == 1
        assert "is not an AP" in result.data["error"]

    def test_list_and_subplans(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Alpha")
        sb.ok(repo, "new-sddr", "--name", "Beta", "--status", "ready")
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo", "--subplan", "Tela")
        (docs / "plans" / "estranho").mkdir()
        data = sb.ok(repo, "list")
        assert data["plans"] == {"draft": ["alpha__sddr", "portal__ap"], "ready": ["beta__sddr"], "running": [],
                                 "completed": [], "blocked": [], "abandoned": []}
        assert data["unknown_folders"] == ["estranho"]
        data = sb.ok(repo, "list", "--subplans")
        assert data["plans"]["draft"] == ["alpha__sddr", {"portal__ap": ["01-modelo__sp", "02-tela__sp"]}]
        assert data["plans"]["ready"] == ["beta__sddr"]


# ================================================================ move


class TestMove:
    def test_top_level_move_relocates_and_rewrites_status(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Checkout")
        src = plan_dir(docs, "01-draft", "checkout__sddr")
        text = read(src / "status.md").replace(f"updated: {TODAY}", "updated: 2020-01-01")
        write(src / "status.md", text)
        data = sb.ok(repo, "move", "checkout", "running")
        dst = plan_dir(docs, "03-running", "checkout__sddr")
        assert data["moved"] is True and data["status"] == "running"
        assert Path(data["plan"]).resolve() == dst.resolve()
        assert not src.exists() and dst.is_dir()
        status = read(dst / "status.md")
        assert status_lines(dst / "status.md") == ["status: running"]
        assert f"updated: {TODAY}" in status and "2020-01-01" not in status
        assert "type: sddr" in status and "branch: sddr/checkout" in status
        assert (dst / "prd.md").is_file() and (dst / "spec.md").is_file()

    def test_move_normalizes_legacy_status_line(self, sb, v2):
        repo, docs = v2
        plan = plan_dir(docs, "01-draft", "velho__sddr")
        write(plan / "status.md", "# Estado\n\n- **Status:** `draft`\n")
        sb.ok(repo, "move", "velho", "blocked")
        moved = plan_dir(docs, "blocked", "velho__sddr")
        assert status_lines(moved / "status.md") == ["status: blocked"]
        assert f"updated: {TODAY}" in read(moved / "status.md")
        assert "**Status:**" not in read(moved / "status.md")

    def test_subplan_move_only_rewrites_status(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo", "--subplan", "Tela")
        ap = plan_dir(docs, "01-draft", "portal__ap")
        data = sb.ok(repo, "move", "portal/01", "running")
        assert data["moved"] is False
        sp = ap / "01-modelo__sp"
        assert sp.is_dir()
        assert status_lines(sp / "status.md") == ["status: running"]
        assert status_lines(ap / "status.md") == ["status: draft"]
        assert not plan_dir(docs, "03-running", "01-modelo__sp").exists()
        # by slug of the subplan as well
        data = sb.ok(repo, "move", "portal/tela", "blocked")
        assert data["moved"] is False
        assert status_lines(ap / "02-tela__sp" / "status.md") == ["status: blocked"]

    def test_refuses_existing_destination(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Conflito")
        src = plan_dir(docs, "01-draft", "conflito__sddr")
        dst = plan_dir(docs, "03-running", "conflito__sddr")
        write(dst / "status.md", "status: running\n")
        write(dst / "prd.md", "outro plano\n")
        result = sb.run(repo, "move", str(src), "running")
        assert result.code == 1, result
        assert "Destination already exists" in result.data["error"]
        assert src.is_dir() and (src / "prd.md").is_file()
        assert read(dst / "prd.md") == "outro plano\n"
        assert read(dst / "status.md") == "status: running\n"

    def test_refused_move_leaves_source_status_untouched(self, sb, v2):
        """A refused move must not leave the plan in 01-draft with `status: running` (invariant broken)."""
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Conflito")
        src = plan_dir(docs, "01-draft", "conflito__sddr")
        original = read(src / "status.md")
        write(plan_dir(docs, "03-running", "conflito__sddr") / "status.md", "status: running\n")
        result = sb.run(repo, "move", str(src), "running")
        assert result.code == 1, result
        assert status_lines(src / "status.md") == ["status: draft"]
        assert read(src / "status.md") == original

    def test_completing_non_recycled_plan_warns(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Fim")
        data = sb.ok(repo, "move", "fim", "completed")
        assert data["moved"] is True
        assert plan_dir(docs, "04-completed", "fim__sddr").is_dir()
        assert len(data["warnings"]) == 1
        assert "Not recycled yet" in data["warnings"][0]
        assert "prd.md" in data["warnings"][0] and "spec.md" in data["warnings"][0]

    def test_completing_recycled_plan_has_no_warning(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Limpo")
        plan = plan_dir(docs, "01-draft", "limpo__sddr")
        (plan / "prd.md").unlink()
        (plan / "spec.md").unlink()
        data = sb.ok(repo, "move", "limpo", "completed")
        assert data["warnings"] == []

    def test_completing_ap_with_architecting_plan_warns(self, sb, v2):
        """`check` warns about a completed AP that still has architecting-plan/; `move` should warn too."""
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo")
        data = sb.ok(repo, "move", "portal", "completed")
        assert data["moved"] is True
        assert plan_dir(docs, "04-completed", "portal__ap").is_dir()
        check = sb.ok(repo, "check")
        assert "plans/04-completed/portal__ap: completed AP still has architecting-plan/ (recycle it)." in check["warnings"]
        assert data["warnings"], "move to completed gave no warning for an AP that was never recycled"

    def test_move_unknown_plan(self, sb, v2):
        repo, _ = v2
        result = sb.run(repo, "move", "nao-existe", "running")
        assert result.code == 1
        assert "not found" in result.data["error"]


# ================================================================ recycle


class TestRecycle:
    def _sddr(self, sb, repo, docs, name="Pagamento") -> Path:
        sb.ok(repo, "new-sddr", "--name", name)
        return plan_dir(docs, "01-draft", "pagamento__sddr")

    def test_blocked_without_report(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        result = sb.run(repo, "recycle", "pagamento")
        assert result.code == 1
        assert result.data["recycled"] is False
        assert result.data["blockers"] == ["reports/report.md is missing."]
        assert (plan / "prd.md").is_file() and (plan / "spec.md").is_file()

    def test_blocked_with_template_placeholders_only(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        write(plan / "reports" / "report.md", read(SCAFFOLD / "help" / "templates" / "report.md"))
        result = sb.run(repo, "recycle", "pagamento", "--apply")
        assert result.code == 1
        assert any("Base do planejamento" in b for b in result.data["blockers"])
        assert (plan / "prd.md").is_file()

    def test_blocked_with_missing_or_empty_section(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        write(plan / "reports" / "report.md", "# Report\n\n## Resumo\nok\n\n## Base do planejamento\n\n<a preencher>\n   <outro>\n\n## Execucoes\n- x\n")
        assert sb.run(repo, "recycle", "pagamento").code == 1
        write(plan / "reports" / "report.md", "# Report\n\n## Resumo\nNada sobre base.\n")
        assert sb.run(repo, "recycle", "pagamento").code == 1

    def test_placeholders_do_not_count_but_real_text_does(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        write(plan / "reports" / "report.md", "# Report\n\n## Base do planejamento\n<placeholder>\nProblema real descrito aqui.\n")
        data = sb.ok(repo, "recycle", "pagamento")
        assert data["dry_run"] is True

    def test_dry_run_lists_files_and_deletes_nothing(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        write(plan / "reports" / "report.md", REPORT_FILLED)
        write(plan / "dependencies.md", "deps\n")
        write(plan / "execution-prompt.md", "prompt\n")
        write(plan / "references" / "execution-prompt.md", "prompt antigo\n")
        write(plan / "references" / "notas.md", "material util\n")
        write(plan / "01-sddd" / "prd.md", "estagio antigo\n")
        before = snapshot(plan)
        data = sb.ok(repo, "recycle", "pagamento")
        assert data["dry_run"] is True
        base = "plans/01-draft/pagamento__sddr"
        assert sorted(data["would_delete"]) == sorted(
            f"{base}/{n}" for n in ("prd.md", "spec.md", "dependencies.md", "execution-prompt.md",
                                     "references/execution-prompt.md", "01-sddd"))
        assert snapshot(plan) == before

    def test_apply_deletes_planning_files_and_keeps_the_rest(self, sb, v2):
        repo, docs = v2
        plan = self._sddr(sb, repo, docs)
        write(plan / "reports" / "report.md", REPORT_FILLED)
        write(plan / "reports" / "anexo.md", "evidencia\n")
        write(plan / "dependencies.md", "deps\n")
        write(plan / "execution-prompt.md", "prompt\n")
        write(plan / "references" / "execution-prompt.md", "prompt antigo\n")
        write(plan / "references" / "notas.md", "material util\n")
        data = sb.ok(repo, "recycle", "pagamento", "--apply")
        assert data["recycled"] is True
        assert len(data["deleted"]) == 5
        for name in ("prd.md", "spec.md", "dependencies.md", "execution-prompt.md", "references/execution-prompt.md"):
            assert not (plan / name).exists(), name
        assert (plan / "status.md").is_file()
        assert read(plan / "reports" / "report.md") == REPORT_FILLED
        assert (plan / "reports" / "anexo.md").is_file()
        assert read(plan / "references" / "notas.md") == "material util\n"
        # status is not changed by recycling
        assert status_lines(plan / "status.md") == ["status: draft"]

    def test_ap_recycle_flow(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo", "--subplan", "Tela")
        ap = plan_dir(docs, "01-draft", "portal__ap")

        result = sb.run(repo, "recycle", "portal", "--apply")
        assert result.code == 1
        blockers = "\n".join(result.data["blockers"])
        assert "final-report.md is missing or empty." in blockers
        assert "Subplan 01-modelo__sp is draft." in blockers
        assert "Subplan 01-modelo__sp is not recycled yet." in blockers
        assert "Subplan 02-tela__sp is draft." in blockers
        assert (ap / "architecting-plan").is_dir()

        # subplan 01: completed and recycled
        sb.ok(repo, "move", "portal/01", "completed")
        write(ap / "01-modelo__sp" / "reports" / "report.md", REPORT_FILLED)
        data = sb.ok(repo, "recycle", "portal/01", "--apply")
        assert data["recycled"] is True
        assert sorted(p.name for p in (ap / "01-modelo__sp").iterdir()) == ["reports", "status.md"]

        blockers = "\n".join(sb.run(repo, "recycle", "portal").data["blockers"])
        assert "01-modelo__sp" not in blockers
        assert "Subplan 02-tela__sp is draft." in blockers

        # subplan 02: completed but not recycled -> still blocked
        sb.ok(repo, "move", "portal/02", "completed")
        result = sb.run(repo, "recycle", "portal")
        assert result.code == 1
        blockers = "\n".join(result.data["blockers"])
        assert "Subplan 02-tela__sp is not recycled yet." in blockers
        assert "is draft" not in blockers

        write(ap / "02-tela__sp" / "reports" / "report.md", REPORT_FILLED)
        sb.ok(repo, "recycle", "portal/02", "--apply")
        result = sb.run(repo, "recycle", "portal")
        assert result.code == 1
        assert result.data["blockers"] == ["final-report.md is missing or empty."]

        # a too-short final report still blocks
        write(ap / "final-report.md", "# Final\n\nok\n")
        assert sb.run(repo, "recycle", "portal").code == 1

        write(ap / "final-report.md", FINAL_REPORT)
        data = sb.ok(repo, "recycle", "portal")
        assert data["dry_run"] is True
        assert data["would_delete"] == ["plans/01-draft/portal__ap/architecting-plan"]
        assert (ap / "architecting-plan").is_dir()

        data = sb.ok(repo, "recycle", "portal", "--apply")
        assert data["recycled"] is True
        assert not (ap / "architecting-plan").exists()
        assert (ap / "status.md").is_file() and (ap / "final-report.md").is_file()
        assert {"01-modelo__sp", "02-tela__sp"} <= subdirs(ap)

    def test_ap_recycle_accepts_abandoned_subplan(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Portal", "--subplan", "Modelo")
        ap = plan_dir(docs, "01-draft", "portal__ap")
        sb.ok(repo, "move", "portal/01", "abandoned")
        (ap / "01-modelo__sp" / "prd.md").unlink()
        (ap / "01-modelo__sp" / "spec.md").unlink()
        write(ap / "final-report.md", FINAL_REPORT)
        data = sb.ok(repo, "recycle", "portal", "--apply")
        assert data["recycled"] is True


# ================================================================ check


class TestCheck:
    def test_fresh_init_is_valid(self, sb, v2):
        repo, _ = v2
        data = sb.ok(repo, "check")
        assert data["valid"] is True
        assert data["errors"] == []
        assert data["warnings"] == []
        assert data["pending_branches"] == []
        assert data["plan_counts"] == {s: 0 for s in ("draft", "ready", "running", "completed", "blocked", "abandoned")}

    def test_counts_and_status_formats(self, sb, v2):
        repo, docs = v2
        cases = {
            ("01-draft", "a__sddr"): "status: draft\n",
            ("03-running", "b__sddr"): "# Status\n\n- **Status:** `running`\n",
            ("04-completed", "c__sddr"): "Status: concluído\n",
            ("04-completed", "d__sddr"): "Status: CONCLUÍDO\n",
            ("04-completed", "e__sddr"): "**Status**: concluido\n",
            ("abandoned", "f__sddr"): "status: cancelado\nstatus: abandonado\n",
        }
        for (folder, name), text in cases.items():
            write(plan_dir(docs, folder, name) / "status.md", text)
        data = sb.ok(repo, "check")
        assert data["errors"] == []
        assert data["plan_counts"]["completed"] == 3
        assert data["plan_counts"]["running"] == 1

    def test_status_folder_mismatch_is_error(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Errado")
        plan = plan_dir(docs, "01-draft", "errado__sddr")
        write(plan / "status.md", read(plan / "status.md").replace("status: draft", "status: running"))
        result = sb.run(repo, "check")
        assert result.code == 1
        assert result.data["valid"] is False
        assert result.data["errors"] == [
            "plans/01-draft/errado__sddr: status is 'running' but the folder says 'draft'."]

    def test_missing_status_md_is_error(self, sb, v2):
        repo, docs = v2
        (docs / "plans" / "02-ready" / "sem-status__sddr").mkdir()
        result = sb.run(repo, "check")
        assert result.code == 1
        assert "plans/02-ready/sem-status__sddr: status.md missing." in result.data["errors"]

    def test_stage_folder_is_error(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Etapas")
        write(plan_dir(docs, "01-draft", "etapas__sddr") / "01-sddd" / "prd.md", "x\n")
        result = sb.run(repo, "check")
        assert result.code == 1
        assert any("plans/01-draft/etapas__sddr/01-sddd: stage folders are not used" in e
                   for e in result.data["errors"]), result

    def test_non_status_folder_in_plans_is_error(self, sb, v2):
        repo, docs = v2
        (docs / "plans" / "em-andamento").mkdir()
        result = sb.run(repo, "check")
        assert result.code == 1
        assert result.data["errors"] == ["plans/em-andamento is not a status folder."]

    def test_stale_reference_warning(self, sb, v2):
        repo, docs = v2
        sb.git(repo, "init", "-q", "-b", "main")
        write(repo / "src" / "app.py", "print('ola')\n")
        sb.git(repo, "add", "src/app.py")
        sb.git(repo, "commit", "-q", "-m", "app", date="2024-05-05T12:00:00")
        write(docs / "references" / "architecture" / "overview.md",
              "# Overview\nconferido em: 2024-01-01\nfontes: `src/app.py`\n\nResumo.\n")
        write(docs / "references" / "architecture" / "fresh.md",
              "# Fresh\nconferido em: 2024-06-01\nfontes: src/app.py, src/missing.py\n\nResumo.\n")
        index = docs / "references" / "README.md"
        write(index, read(index) + "| architecture/overview.md | visao | 2024-01-01 |\n| architecture/fresh.md | x | 2024-06-01 |\n")
        data = sb.ok(repo, "check")
        warnings = data["warnings"]
        assert "references/architecture/overview.md: stale (conferido em 2024-01-01, src/app.py changed 2024-05-05)." in warnings
        assert not any("fresh.md: stale" in w for w in warnings)
        assert "references/architecture/fresh.md: source src/missing.py does not exist." in warnings
        assert not any("not listed" in w for w in warnings)
        assert data["valid"] is True

    def test_reference_header_and_index_warnings(self, sb, v2):
        repo, docs = v2
        write(docs / "references" / "integrations" / "stripe.md", "# Stripe\n\nSem cabecalho.\n")
        data = sb.ok(repo, "check")
        assert "references/integrations/stripe.md: missing 'conferido em:' header." in data["warnings"]
        assert "references/integrations/stripe.md: not listed in references/README.md." in data["warnings"]

    def test_big_status_md_warning(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Diario")
        status = plan_dir(docs, "01-draft", "diario__sddr") / "status.md"
        write(status, read(status) + "".join(f"- {i}: fiz mais uma coisa\n" for i in range(45)))
        data = sb.ok(repo, "check")
        assert any(w.startswith("plans/01-draft/diario__sddr: status.md has ") for w in data["warnings"])

    def test_large_file_warning(self, sb, v2):
        repo, docs = v2
        big = docs / "utilities" / "dump.bin"
        with open(big, "wb") as handle:
            handle.truncate(5 * 1024 * 1024 + 1)
        data = sb.ok(repo, "check")
        assert "utilities/dump.bin: 5 MB inside DOCS; move it out and link to it." in data["warnings"]

    def test_empty_file_warning_but_not_gitkeep(self, sb, v2):
        repo, docs = v2
        write(docs / "utilities" / "vazio.md", "")
        data = sb.ok(repo, "check")
        assert data["warnings"] == ["utilities/vazio.md: empty file."]

    def test_completed_not_recycled_and_stale_running_warnings(self, sb, v2):
        repo, docs = v2
        write(plan_dir(docs, "04-completed", "pronto__sddr") / "status.md", "status: completed\n")
        write(plan_dir(docs, "04-completed", "pronto__sddr") / "prd.md", "x\n")
        write(plan_dir(docs, "03-running", "parado__sddr") / "status.md", "status: running\nupdated: 2020-01-01\n")
        data = sb.ok(repo, "check")
        assert "plans/04-completed/pronto__sddr: completed but not recycled (prd.md)." in data["warnings"]
        assert "plans/03-running/parado__sddr: running since at least 2020-01-01 without update." in data["warnings"]

    def test_old_docs_version_warning(self, sb, v2):
        repo, docs = v2
        write(docs / ".docs-version", "1.0.0\n")
        data = sb.ok(repo, "check")
        assert any("help/ is version 1.0.0" in w for w in data["warnings"])

    def test_check_on_legacy_layout(self, sb, legacy):
        repo, _ = legacy
        result = sb.run(repo, "check")
        assert result.code == 1
        assert result.data["errors"][0].startswith("Legacy DOCS layout (legacy)")
        assert "plans/ is missing." in result.data["errors"]

    def test_pending_branches_reported(self, sb, v2):
        repo, _ = v2
        sb.git(repo, "init", "-q", "-b", "main")
        write(repo / "a.txt", "a\n")
        sb.git(repo, "add", "a.txt")
        sb.git(repo, "commit", "-q", "-m", "base")
        sb.git(repo, "checkout", "-q", "-b", "sddr/pendente")
        write(repo / "b.txt", "b\n")
        sb.git(repo, "add", "b.txt")
        sb.git(repo, "commit", "-q", "-m", "trabalho")
        data = sb.ok(repo, "check")
        assert data["pending_branches"] == ["sddr/pendente"]


# ================================================================ repository resolution


class TestResolve:
    def test_repo_path_may_be_the_docs_root(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Alpha")
        data = sb.ok(docs, "list")
        assert data["plans"]["draft"] == ["alpha__sddr"]

    def test_without_repo_path_walks_up_from_cwd(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-sddr", "--name", "Alpha")
        deep = repo / "src" / "modulo"
        deep.mkdir(parents=True)
        assert sb.ok(None, "list", cwd=deep)["plans"]["draft"] == ["alpha__sddr"]
        inside = docs / "plans" / "01-draft"
        assert sb.ok(None, "list", cwd=inside)["plans"]["draft"] == ["alpha__sddr"]

    def test_missing_docs_is_an_error(self, sb, repo):
        result = sb.run(repo, "list")
        assert result.code == 1
        assert "not found" in result.data["error"]


# ================================================================ init on other layouts


class TestInitLayouts:
    def test_mixed_layout_needs_migration(self, sb, repo):
        docs = make_mixed(sb, repo)
        before = snapshot(repo)
        data = sb.ok(repo, "init")
        assert data["action"] == "needs-migration"
        assert data["layout"] == "mixed"
        assert snapshot(repo) == before

    def test_partial_docs_folder_is_normalized(self, sb, repo):
        docs = repo / DOCS_DIR
        write(docs / "references" / "README.md", "# indice antigo\n")
        data = sb.ok(repo, "init", "--no-pointer")
        assert data["action"] == "normalized"
        assert subdirs(docs / "plans") == set(STATUS_FOLDERS)
        assert (docs / "help" / "method.md").is_file()
        assert read(docs / "references" / "README.md") == "# indice antigo\n"
        assert sb.ok(repo, "check")["errors"] == []

    def test_force_help_refreshes_same_version(self, sb, v2):
        repo, docs = v2
        write(docs / "help" / "method.md", "editado\n")
        data = sb.ok(repo, "init", "--no-pointer", "--force-help")
        assert "help/method.md" in data["refreshed"]
        assert (docs / "help" / "method.md").read_bytes() == (SCAFFOLD / "help" / "method.md").read_bytes()


# ================================================================ branches


class TestBranches:
    def test_pending_lists_only_unmerged_docs_branches(self, sb, repo):
        sb.git(repo, "init", "-q", "-b", "main")
        write(repo / "base.txt", "base\n")
        sb.git(repo, "add", ".")
        sb.git(repo, "commit", "-q", "-m", "base")
        for branch in ("sddr/a", "sddr/b", "ap/x/01-y", "feature/z"):
            sb.git(repo, "checkout", "-q", "-b", branch, "main")
            write(repo / (branch.replace("/", "_") + ".txt"), branch + "\n")
            sb.git(repo, "add", ".")
            sb.git(repo, "commit", "-q", "-m", f"work on {branch}")
        sb.git(repo, "checkout", "-q", "main")
        sb.git(repo, "merge", "-q", "--no-ff", "-m", "merge sddr/b", "sddr/b")
        data = sb.ok(repo, "branches")
        assert data["base"] == "main"
        assert sorted(b["branch"] for b in data["pending"]) == ["ap/x/01-y", "sddr/a"]
        assert {b["subject"] for b in data["pending"]} == {"work on sddr/a", "work on ap/x/01-y"}
        assert "reminder" in data

    def test_no_git_repository(self, sb, repo):
        data = sb.ok(repo, "branches")
        assert data["base"] is None
        assert data["pending"] == []
        assert "reminder" not in data


# ================================================================ migrate


def _flags(data: dict) -> list[dict]:
    return data["flags"]


def _flag_paths(data: dict) -> set[str]:
    return {f["path"] for f in data["flags"]}


class TestMigrate:
    def test_dry_run_changes_nothing(self, sb, legacy):
        repo, docs = legacy
        before = snapshot(repo)
        data = sb.ok(repo, "migrate")
        assert snapshot(repo) == before
        assert data["layout"] == "legacy"
        assert data["apply"] is False
        ops = data["ops"]
        assert {"op": "delete", "path": "references/agent-audit", "reason": "agent-audit is not part of DOCS v2"} in ops
        assert any(o["op"] == "delete" and o["path"] == "references/_generated" for o in ops)
        assert any(o["op"] == "delete" and o["path"] == "help" for o in ops)
        moves = {o["path"]: o["dst"] for o in ops if o["op"] == "move"}
        assert moves["plans-to-be-executed/alpha__sddr"] == "plans/01-draft/alpha__sddr"
        assert moves["plans-executed/SDDRs/epsilon__sddr"] == "plans/04-completed/epsilon__sddr"
        assert moves["plans-abandoned/eta__sddr"] == "plans/abandoned/eta__sddr"
        assert not any(o["path"].startswith(".git") and o["op"] != "flag" for o in ops)
        assert data["summary"]["move"] >= 8

    def test_out_writes_manifest_without_touching_tree(self, sb, legacy, tmp_path):
        repo, docs = legacy
        before = snapshot(repo)
        manifest = tmp_path / "manifest.json"
        data = sb.ok(repo, "migrate", "--out", manifest)
        assert snapshot(repo) == before
        assert Path(data["manifest"]) == manifest
        assert data["layout"] == "legacy"
        # With --out, stdout carries only digests; the full flag list lives in the manifest file.
        assert "flags" not in data
        assert data["flags_by_reason"] and data["deletes_by_reason"]
        import json

        saved = json.loads(read(manifest))
        assert saved["apply"] is False
        assert saved["summary"] == data["summary"]
        assert len(saved["ops"]) == sum(data["summary"].values())
        flags = [o for o in saved["ops"] if o["op"] == "flag"]
        assert sum(data["flags_by_reason"].values()) == len(flags)

    def test_apply_legacy(self, sb, legacy):
        repo, docs = legacy
        result = sb.run(repo, "migrate", "--apply")
        assert result.code == 0, result
        data = result.data
        assert data["failed"] == []
        assert data["applied"] == data["total"]
        assert data["layout_before"] == "legacy"

        # legacy roots gone, plans in the right status folders
        for name in LEGACY_ROOTS:
            assert not (docs / name).exists(), name
        assert subdirs(docs / "plans") == set(STATUS_FOLDERS)
        expected = {
            "01-draft": {"alpha__sddr"},
            "02-ready": {"gamma__sddr"},
            "03-running": {"beta__sddr", "delta__ap"},
            "04-completed": {"theta__sddr", "epsilon__sddr", "zeta__sddr"},
            "blocked": set(),
            "abandoned": {"eta__sddr"},
        }
        for folder, names in expected.items():
            assert subdirs(docs / "plans" / folder) == names, folder

        # status lines rewritten only where needed
        eta = plan_dir(docs, "abandoned", "eta__sddr")
        assert status_lines(eta / "status.md") == ["status: abandoned"]
        zeta = plan_dir(docs, "04-completed", "zeta__sddr")
        assert status_lines(zeta / "status.md") == ["status: completed"]
        assert read(plan_dir(docs, "04-completed", "theta__sddr") / "status.md") == "Status: concluído\n"

        # no stage folders left anywhere
        stages = [p for p in (docs / "plans").rglob("*") if p.is_dir() and STAGE_RE.match(p.name)]
        assert stages == []

        # single stage flattened, dependencies merged into spec under a heading
        alpha = plan_dir(docs, "01-draft", "alpha__sddr")
        assert "Objetivo alpha." in read(alpha / "prd.md")
        spec = read(alpha / "spec.md")
        assert spec.index("Passos alpha.") < spec.index("## Dependencias") < spec.index("Depende do modulo X.")
        assert not (alpha / "dependencies.md").exists()
        assert not (alpha / "notes.md").exists()  # empty file
        assert not (alpha / "reports" / "README.md").exists()  # boilerplate README
        assert not (alpha / "agent-audit").exists()

        # multi-stage merged with stage headings
        gamma = plan_dir(docs, "02-ready", "gamma__sddr")
        prd = read(gamma / "prd.md")
        assert prd.index("## Etapa 01") < prd.index("PRD etapa um gamma.") < prd.index("## Etapa 02") < prd.index("PRD etapa dois gamma.")
        spec = read(gamma / "spec.md")
        assert spec.index("## Etapa 01") < spec.index("SPEC etapa um gamma.") < spec.index("## Etapa 02") < spec.index("SPEC etapa dois gamma.")
        dep_heading = [l for l in spec.splitlines() if l.startswith("## Dependencias")]
        assert len(dep_heading) == 1
        assert spec.index(dep_heading[0]) < spec.index("Dependencia etapa dois gamma.")

        # root dependencies.md of a plan without spec.md -> spec.md with the heading
        assert read(eta / "spec.md").startswith("## Dependencias\n")
        assert "Dependencia do eta." in read(eta / "spec.md")
        assert not (eta / "dependencies.md").exists()

        # execution prompts: deleted for completed plans, moved to <plan>/execution-prompt.md for active ones
        beta = plan_dir(docs, "03-running", "beta__sddr")
        assert read(beta / "execution-prompt.md") == "Execute o beta.\n"
        assert not (beta / "references" / "execution-prompt.md").exists()
        for name in ("theta__sddr", "epsilon__sddr"):
            plan = plan_dir(docs, "04-completed", name)
            assert not (plan / "execution-prompt.md").exists(), name
            assert not (plan / "references" / "execution-prompt.md").exists(), name
            assert (plan / "reports" / "report.md").is_file(), name
            assert (plan / "prd.md").is_file() and (plan / "spec.md").is_file(), name
        assert "## Dependencias" in read(plan_dir(docs, "04-completed", "epsilon__sddr") / "spec.md")

        delta = plan_dir(docs, "03-running", "delta__ap")
        assert (delta / "architecting-plan" / "01-vision.md").is_file()
        core, ui = delta / "01-core__sp", delta / "02-ui__sp"
        assert (core / "prd.md").is_file() and (core / "spec.md").is_file()
        assert not (core / "01-sddd").exists()
        assert not (core / "execution-prompt.md").exists() and not (core / "references" / "execution-prompt.md").exists()
        assert read(ui / "execution-prompt.md") == "Execute a ui.\n"
        assert not (ui / "references" / "execution-prompt.md").exists()

        # cleanup of retired material, v2 help installed
        refs = docs / "references"
        assert not (refs / "agent-audit").exists()
        assert not (refs / "_generated").exists()
        assert not (refs / "global").exists()
        assert not (docs / "help" / "inits").exists()
        assert not (docs / "help" / "conventions.md").exists()
        assert (docs / "help" / "method.md").read_bytes() == (SCAFFOLD / "help" / "method.md").read_bytes()
        assert read(docs / ".docs-version").strip() == PACKAGE_VERSION
        for folder in REF_FOLDERS:
            assert (refs / folder).is_dir(), folder
        assert (docs / "utilities" / "README.md").is_file()

        # nested .git untouched and flagged
        assert (docs / ".git" / "empty-file").is_file()
        git_flags = [f for f in _flags(data) if f["path"] == ".git"]
        assert len(git_flags) == 1 and "nested git" in git_flags[0]["reason"]

        # judgment items flagged
        paths = _flag_paths(data)
        assert "plans-executed/zeta__sddr" in paths
        assert "plans/04-completed/theta__sddr" in paths
        assert "plans/04-completed/epsilon__sddr" in paths
        assert "plans/03-running/delta__ap/01-core__sp" in paths
        assert "references/README.md" in paths

        # pointer installed
        assert read(repo / "AGENTS.md").count(POINTER_BEGIN) == 1

        # check afterwards: no errors
        check = sb.run(repo, "check")
        assert check.data["errors"] == [], check
        assert check.code == 0

    def test_apply_legacy_keeps_and_flags_nonempty_global(self, sb, legacy_global):
        repo, docs = legacy_global
        data = sb.ok(repo, "migrate", "--apply", "--no-pointer")
        assert data["failed"] == []
        assert not (repo / "AGENTS.md").exists()
        assert read(docs / "references" / "global" / "arquitetura-geral.md").startswith("# Arquitetura geral")
        global_flags = [f for f in _flags(data) if f["path"] == "references/global"]
        assert len(global_flags) == 1
        flagged = _flag_paths(data)
        # the only check errors are about flagged items (references/global is still a legacy marker)
        check = sb.run(repo, "check")
        assert check.code == 1
        errors = check.data["errors"]
        assert len(errors) == 1, errors
        assert errors[0].startswith("Legacy DOCS layout (mixed)")
        assert errors[0].endswith("Markers: ['references/global']")
        assert "references/global" in flagged

    def test_mixed_layout(self, sb, repo):
        docs = make_mixed(sb, repo)
        data = sb.ok(repo, "migrate", "--apply", "--no-pointer")
        assert data["layout_before"] == "mixed"
        assert data["failed"] == []
        omega_old = plan_dir(docs, "03-running", "omega__sddr")
        omega = plan_dir(docs, "04-completed", "omega__sddr")
        assert not omega_old.exists()
        assert omega.is_dir()
        assert status_lines(omega / "status.md") == ["status: completed"]
        wins = [f for f in _flags(data) if f["path"] == "plans/03-running/omega__sddr" and "status.md wins" in f["reason"]]
        assert len(wins) == 1
        assert not (docs / "plans" / "draft").exists()
        assert plan_dir(docs, "01-draft", "pi__sddr").is_dir()
        assert subdirs(docs / "plans") == set(STATUS_FOLDERS)
        assert not (docs / "references" / "_generated").exists()
        check = sb.run(repo, "check")
        assert check.data["errors"] == [], check

    def test_mixed_layout_alias_folder_with_gitkeep_is_removed(self, sb, repo):
        """Status folders get a .gitkeep, so an unnumbered alias from an earlier attempt usually has one too."""
        docs = make_mixed(sb, repo, alias_gitkeep=True)
        data = sb.ok(repo, "migrate", "--apply", "--no-pointer")
        assert data["failed"] == []
        assert plan_dir(docs, "01-draft", "pi__sddr").is_dir()
        assert not (docs / "plans" / "draft").exists(), sorted(p.name for p in (docs / "plans" / "draft").iterdir())
        check = sb.run(repo, "check")
        assert check.data["errors"] == [], check

    def test_active_plan_with_two_execution_prompts_does_not_abort_apply(self, sb, legacy):
        """Two prompts in one active plan are flagged (not moved), so apply never dies half-way."""
        repo, docs = legacy
        write(docs / "plans-to-be-executed" / "beta__sddr" / "execution-prompt.md", "Prompt novo do beta.\n")
        dry = sb.ok(repo, "migrate")
        prompt_ops = [o for o in dry["ops"] if o["path"] == "plans/03-running/beta__sddr/references/execution-prompt.md"]
        assert [o["op"] for o in prompt_ops] == ["flag"]
        result = sb.run(repo, "migrate", "--apply")
        assert result.data["failed"] == [], result
        assert result.code == 0
        assert not (docs / "plans-to-be-executed").exists()

    def test_second_apply_is_a_no_op_for_plans(self, sb, legacy):
        repo, docs = legacy
        sb.ok(repo, "migrate", "--apply", "--no-pointer")
        plans_before = snapshot(docs / "plans")
        data = sb.ok(repo, "migrate", "--apply", "--no-pointer")
        assert data["failed"] == []
        assert data["layout_before"] == "v2"
        assert snapshot(docs / "plans") == plans_before
        assert (docs / ".git" / "empty-file").is_file()
        assert sb.run(repo, "check").data["errors"] == []

    def test_migrate_dry_run_on_mixed_changes_nothing(self, sb, repo):
        make_mixed(sb, repo)
        before = snapshot(repo)
        data = sb.ok(repo, "migrate")
        assert data["layout"] == "mixed"
        assert snapshot(repo) == before
        moves = {o["path"]: o["dst"] for o in data["ops"] if o["op"] == "move"}
        assert moves["plans/03-running/omega__sddr"] == "plans/04-completed/omega__sddr"
        assert moves["plans/draft/pi__sddr"] == "plans/01-draft/pi__sddr"


# ================================================================ status / list --active / annotated branches


class TestStatusAndActive:
    def test_status_without_docs_is_read_only(self, sb, repo):
        before = snapshot(repo)
        data = sb.ok(repo, "status")
        assert data["layout"] == "none"
        assert "Do not create it" in data["next"]
        assert snapshot(repo) == before

    def test_status_on_legacy_points_to_migrate(self, sb, legacy):
        repo, _ = legacy
        before = snapshot(repo)
        data = sb.ok(repo, "status")
        assert data["layout"] == "legacy"
        assert "migrate" in data["next"]
        assert snapshot(repo) == before

    def test_status_on_v2_lists_active_plans(self, sb, v2):
        repo, _ = v2
        sb.ok(repo, "new-sddr", "--name", "Pronto", "--status", "ready")
        sb.ok(repo, "new-sddr", "--name", "Rascunho")
        data = sb.ok(repo, "status")
        assert data["layout"] == "v2"
        assert data["help_outdated"] is False
        assert data["active_plans"] == {"ready": ["pronto__sddr"]}

    def test_list_active_hides_finished_plans(self, sb, v2):
        repo, _ = v2
        sb.ok(repo, "new-sddr", "--name", "Velho")
        sb.ok(repo, "move", "velho", "abandoned")
        sb.ok(repo, "new-sddr", "--name", "Novo")
        data = sb.ok(repo, "list", "--active")
        assert "abandoned" not in data["plans"] and "completed" not in data["plans"]
        assert data["plans"]["draft"] == ["novo__sddr"]

    def test_ap_ready_readies_draft_subplans(self, sb, v2):
        repo, docs = v2
        sb.ok(repo, "new-ap", "--name", "Grande", "--subplan", "base", "--subplan", "api")
        sb.ok(repo, "move", "grande", "ready")
        ap = docs / "plans" / "02-ready" / "grande__ap"
        assert status_lines(ap / "01-base__sp" / "status.md")[0] == "status: ready"
        assert status_lines(ap / "02-api__sp" / "status.md")[0] == "status: ready"

    def test_branches_report_plan_status_on_branch(self, sb, v2):
        repo, _ = v2
        sb.git(repo, "init", "-q", "-b", "main")
        sb.git(repo, "add", ".")
        sb.git(repo, "commit", "-q", "-m", "base")
        sb.git(repo, "checkout", "-q", "-b", "sddr/feito")
        sb.ok(repo, "new-sddr", "--name", "Feito", "--status", "ready")
        sb.git(repo, "add", ".")
        sb.git(repo, "commit", "-q", "-m", "plano")
        sb.git(repo, "checkout", "-q", "main")
        pending = sb.ok(repo, "branches")["pending"]
        assert [(b["branch"], b["plan_status"]) for b in pending] == [("sddr/feito", "ready")]
