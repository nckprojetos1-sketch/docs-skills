"""Install the DOCS v2 skills for Claude Code and Codex.

Copies skills/<name> into each target skills directory, bundles scaffold/ into the docs skill,
validates the result, and moves legacy DOCS skills (v1 names) out of the way (backup, never deleted).
Symlinks/junctions pointing to legacy skills are removed (they hold no data).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SKILLS = ["docs", "docs-plan", "docs-plan-security-ap", "docs-execute", "docs-recycle", "docs-pdf-context"]
LEGACY = [
    "docs-init",
    "docs-analyze",
    "docs-executor",
    "docs-plan-ap",
    "docs-plan-sddr",
    "docs-reviewer",
    "docs-clean-plan-context",
    "xml-docs-init-executor",
    "xml-docs-init-plan-ap",
    "xml-docs-init-plan-sddr",
    "xml-docs-init-reviewer",
]
IMPLICIT = {"docs"}
DOCS_DIR = "DOCS-Engenharia-de-Contexto"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "tests", ".pytest_cache")


class InstallError(RuntimeError):
    pass


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def is_link(path: Path) -> bool:
    return path.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(path))


def remove_link(path: Path) -> None:
    """Remove a symlink or junction itself, never its target."""
    try:
        os.unlink(path)
    except OSError:
        os.rmdir(path)  # Windows junctions and directory symlinks


def validate_skill(skill_dir: Path) -> list[str]:
    name = skill_dir.name
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{name}: missing SKILL.md"]
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        errors.append(f"{name}: missing YAML frontmatter")
    if f"name: {name}\n" not in text.replace("\r\n", "\n"):
        errors.append(f"{name}: frontmatter name mismatch")
    if "description:" not in text:
        errors.append(f"{name}: missing description")
    if "[TODO" in text:
        errors.append(f"{name}: contains TODO placeholder")
    yaml_file = skill_dir / "agents" / "openai.yaml"
    if not yaml_file.is_file():
        errors.append(f"{name}: missing agents/openai.yaml")
    else:
        expected = "allow_implicit_invocation: " + ("true" if name in IMPLICIT else "false")
        if expected not in yaml_file.read_text(encoding="utf-8"):
            errors.append(f"{name}: expected policy missing: {expected}")
    validator = Path.home() / ".codex" / "skills" / ".system" / "skill-creator" / "scripts" / "quick_validate.py"
    if validator.is_file():
        result = subprocess.run([sys.executable, str(validator), str(skill_dir)], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            errors.append(f"{name}: quick_validate failed: {(result.stdout + result.stderr).strip()}")
    return errors


def install_skill(source: Path, destination: Path, backup_root: Path) -> str:
    action = "created"
    if is_link(destination):
        remove_link(destination)
        action = "replaced-link"
    elif destination.exists():
        backup_root.mkdir(parents=True, exist_ok=True)
        shutil.move(str(destination), str(backup_root / destination.name))
        action = "updated"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=IGNORE)
    if destination.name == "docs":
        scaffold = repo_root() / "scaffold" / DOCS_DIR
        if not (scaffold / "help" / "method.md").is_file():
            raise InstallError(f"Scaffold missing: {scaffold}")
        shutil.copytree(scaffold, destination / "assets" / DOCS_DIR)
    return action


def retire_legacy(target: Path, disabled_root: Path) -> list[str]:
    moved: list[str] = []
    if not target.is_dir():
        return moved
    for name in LEGACY:
        path = target / name
        if is_link(path):
            remove_link(path)
            moved.append(f"{path} (link removed)")
        elif path.exists():
            disabled_root.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(disabled_root / name))
            moved.append(f"{path} -> {disabled_root / name}")
    return moved


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install the DOCS v2 skills (Claude Code + Codex).")
    parser.add_argument("command", nargs="?", choices=["install", "update"], default="install",
                        help="Both copy the current version of this repository.")
    parser.add_argument("--target-root", help="Install under this folder instead of the home directory (for tests).")
    parser.add_argument("--only", choices=["claude", "codex", "agents"], action="append",
                        help="Limit installation to some targets (repeatable). Default: all three.")
    parser.add_argument("--keep-legacy", action="store_true", help="Do not retire the v1 DOCS skills.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    home = Path(args.target_root).expanduser().resolve() if args.target_root else Path.home()
    targets = {
        "claude": home / ".claude" / "skills",
        "codex": home / ".codex" / "skills",
        "agents": home / ".agents" / "skills",
    }
    if args.only:
        targets = {k: v for k, v in targets.items() if k in args.only}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_base = home / ".docs-skills-backups" / stamp
    source_root = repo_root() / "skills"
    try:
        errors = [e for name in SKILLS for e in validate_skill(source_root / name)]
        if errors:
            raise InstallError("Source validation failed: " + "; ".join(errors))
        installed: dict[str, str] = {}
        retired: list[str] = []
        for label, target in targets.items():
            if not args.keep_legacy:
                retired += retire_legacy(target, backup_base / "retired" / label)
            for name in SKILLS:
                destination = target / name
                installed[str(destination)] = install_skill(source_root / name, destination, backup_base / "previous" / label)
        errors = [e for target in targets.values() for name in SKILLS for e in validate_skill(target / name)]
        if errors:
            raise InstallError("Installed validation failed: " + "; ".join(errors))
        print(json.dumps({"valid": True, "installed": installed, "retired": retired,
                          "backups": str(backup_base),
                          "next": "Restart Claude Code / Codex to load the new skills."}, ensure_ascii=True, indent=2))
        return 0
    except InstallError as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, ensure_ascii=True, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
