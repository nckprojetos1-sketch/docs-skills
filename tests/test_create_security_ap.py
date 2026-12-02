from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "skills" / "docs-plan-security-ap" / "scripts" / "create_security_ap.py"
DOCS_SCRIPT = REPO_ROOT / "skills" / "docs" / "scripts" / "docs.py"


def run(script: Path, repo: Path, *extra: str) -> tuple[int, dict]:
    result = subprocess.run(
        [sys.executable, str(script), "--repo-path", str(repo), *extra],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


class CreateSecurityApTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        code, payload = run(DOCS_SCRIPT, self.repo, "init", "--no-pointer")
        self.assertEqual(code, 0, payload)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_default_layout_creates_six_v2_subplans(self) -> None:
        code, payload = run(SCRIPT_PATH, self.repo)

        self.assertEqual(code, 0, payload)
        ap_root = Path(payload["ap_root"])
        self.assertEqual(ap_root.name, "seguranca__ap")
        self.assertEqual(ap_root.parent.name, "01-draft")
        self.assertEqual(payload["branch"], "ap/seguranca/integracao")
        self.assertEqual(len(payload["subplans"]), 6)
        self.assertEqual(len(payload["subplans"]["01-verificacao-geral__sp"]), 20)

        fix_criteria = [item for name, items in payload["subplans"].items() if name != "01-verificacao-geral__sp" for item in items]
        self.assertEqual(sorted(fix_criteria), [f"SEC-{n:02d}" for n in range(1, 21)])

        for name in payload["subplans"]:
            for relative in ("status.md", "prd.md", "spec.md"):
                self.assertTrue((ap_root / name / relative).is_file(), f"{name}/{relative}")
            self.assertFalse((ap_root / name / "01-sddd").exists())
            self.assertIn(f"branch: ap/seguranca/{name[:-4]}", (ap_root / name / "status.md").read_text(encoding="utf-8"))

        for name in ("01-vision.md", "02-scope-and-modules.md", "03-execution-waves.md"):
            self.assertTrue((ap_root / "architecting-plan" / name).is_file(), name)
        self.assertTrue((ap_root / "references" / "security-criteria.md").is_file())
        self.assertTrue((ap_root / "references" / "vulnerability-report.md").is_file())
        self.assertFalse((ap_root / "final-reports").exists())
        self.assertFalse((ap_root / "references" / "agent-audit").exists())
        self.assertIn("architecting-plan/01-vision.md", payload["files_with_pending_marker"])

    def test_plan_is_valid_for_docs_check_and_list(self) -> None:
        self.assertEqual(run(SCRIPT_PATH, self.repo)[0], 0)
        code, check = run(DOCS_SCRIPT, self.repo, "check")
        self.assertEqual(code, 0, check)
        self.assertEqual(check["errors"], [])
        code, listing = run(DOCS_SCRIPT, self.repo, "list", "--subplans")
        self.assertEqual(listing["plans"]["draft"][0]["seguranca__ap"][0], "01-verificacao-geral__sp")
        code, moved = run(DOCS_SCRIPT, self.repo, "move", "seguranca", "ready")
        self.assertEqual(code, 0, moved)

    def test_requires_docs_v2(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            legacy = Path(other) / "DOCS-Engenharia-de-Contexto" / "plans-to-be-executed"
            legacy.mkdir(parents=True)
            code, payload = run(SCRIPT_PATH, Path(other))
            self.assertEqual(code, 1)
            self.assertIn("not a DOCS v2 root", payload["error"])

    def test_custom_groups_require_full_coverage(self) -> None:
        code, payload = run(SCRIPT_PATH, self.repo, "--group", "borda:SEC-01,SEC-02")

        self.assertEqual(code, 1)
        self.assertIn("not assigned", payload["error"])

    def test_custom_groups_reject_duplicates_and_excess(self) -> None:
        all_ids = ",".join(f"SEC-{n:02d}" for n in range(1, 21))
        code, payload = run(SCRIPT_PATH, self.repo, "--group", f"a:{all_ids}", "--group", "b:SEC-01")
        self.assertEqual(code, 1)
        self.assertIn("more than one group", payload["error"])

        groups = [arg for n in range(1, 7) for arg in ("--group", f"g{n}:SEC-{n:02d}")]
        code, payload = run(SCRIPT_PATH, self.repo, *groups)
        self.assertEqual(code, 1)
        self.assertIn("At most 5", payload["error"])

    def test_refuses_duplicate_plan_name(self) -> None:
        self.assertEqual(run(SCRIPT_PATH, self.repo)[0], 0)
        code, payload = run(SCRIPT_PATH, self.repo)
        self.assertEqual(code, 1)
        self.assertIn("already exists", payload["error"])


if __name__ == "__main__":
    unittest.main()
