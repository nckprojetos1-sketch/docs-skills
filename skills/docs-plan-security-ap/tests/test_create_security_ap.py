from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "skills" / "docs-plan-security-ap" / "scripts" / "create_security_ap.py"


def run_script(repo: Path, *extra: str) -> tuple[int, dict]:
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--repo-path", str(repo), *extra],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


class CreateSecurityApTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        (self.repo / "DOCS-Engenharia-de-Contexto" / "plans-to-be-executed").mkdir(parents=True)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_default_layout_creates_six_canonical_subplans(self) -> None:
        code, payload = run_script(self.repo)

        self.assertEqual(code, 0, payload)
        ap_root = Path(payload["ap_root"])
        self.assertEqual(ap_root.name, "seguranca__ap")
        self.assertEqual(len(payload["subplans"]), 6)
        self.assertEqual(len(payload["subplans"]["01-verificacao-geral__sp"]), 20)

        fix_criteria = [item for name, items in payload["subplans"].items() if name != "01-verificacao-geral__sp" for item in items]
        self.assertEqual(sorted(fix_criteria), [f"SEC-{n:02d}" for n in range(1, 21)])

        for name in payload["subplans"]:
            for relative in ("status.md", "reports/README.md", "01-sddd/prd.md", "01-sddd/spec.md", "01-sddd/dependencies.md"):
                self.assertTrue((ap_root / name / relative).is_file(), f"{name}/{relative}")

        self.assertTrue((ap_root / "references" / "execution-references" / "security-criteria.md").is_file())
        self.assertTrue((ap_root / "references" / "execution-references" / "vulnerability-report.md").is_file())
        self.assertIn("architecting-plan/architecting-plan-01-vision.md", payload["files_with_pending_marker"])

    def test_custom_groups_require_full_coverage(self) -> None:
        code, payload = run_script(self.repo, "--group", "borda:SEC-01,SEC-02")

        self.assertEqual(code, 1)
        self.assertIn("not assigned", payload["error"])

    def test_custom_groups_reject_duplicates_and_excess(self) -> None:
        all_ids = ",".join(f"SEC-{n:02d}" for n in range(1, 21))
        code, payload = run_script(self.repo, "--group", f"a:{all_ids}", "--group", "b:SEC-01")
        self.assertEqual(code, 1)
        self.assertIn("more than one group", payload["error"])

        groups = [arg for n in range(1, 7) for arg in ("--group", f"g{n}:SEC-{n:02d}")]
        code, payload = run_script(self.repo, *groups)
        self.assertEqual(code, 1)
        self.assertIn("At most 5", payload["error"])

    def test_refuses_to_overwrite_existing_ap(self) -> None:
        self.assertEqual(run_script(self.repo)[0], 0)
        code, payload = run_script(self.repo)
        self.assertEqual(code, 1)
        self.assertIn("already exists", payload["error"])


if __name__ == "__main__":
    unittest.main()
