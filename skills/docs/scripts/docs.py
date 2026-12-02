"""DOCS v2 command line helper.

Deterministic operations for the DOCS method. Judgment calls (what to write in reports and
references, how to recycle content) stay with the agent; this script only does the mechanical part
and prints JSON.

Subcommands: init, list, check, branches, new-sddr, new-ap, new-subplan, move, recycle, migrate.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

DOCS_DIR = "DOCS-Engenharia-de-Contexto"
STATUS_FOLDERS = {
    "draft": "01-draft",
    "ready": "02-ready",
    "running": "03-running",
    "completed": "04-completed",
    "blocked": "blocked",
    "abandoned": "abandoned",
}
FOLDER_STATUS = {folder: status for status, folder in STATUS_FOLDERS.items()}
# Unnumbered folder names written by an earlier migration attempt.
FOLDER_ALIASES = {"draft": "01-draft", "ready": "02-ready", "running": "03-running", "completed": "04-completed"}
REF_FOLDERS = [
    "architecture",
    "database-documentation",
    "api-documentations",
    "build-documentation",
    "integrations",
    "execution-references",
]
STATUS_ALIASES = {
    "draft": "draft",
    "rascunho": "draft",
    "ready": "ready",
    "pronto": "ready",
    "running": "running",
    "in-progress": "running",
    "in_progress": "running",
    "inprogress": "running",
    "executing": "running",
    "em-andamento": "running",
    "andamento": "running",
    "blocked": "blocked",
    "bloqueado": "blocked",
    "completed": "completed",
    "complete": "completed",
    "done": "completed",
    "executed": "completed",
    "concluido": "completed",
    "finalizado": "completed",
    "abandoned": "abandoned",
    "abandonado": "abandoned",
    "cancelled": "abandoned",
    "canceled": "abandoned",
}
LEGACY_PLAN_ROOTS = {
    "plans-to-be-executed": None,
    "plans-executed": "completed",
    "plans-abandoned": "abandoned",
}
STAGE_RE = re.compile(r"^\d{2}-sddd?$")
SUBPLAN_RE = re.compile(r"^(\d{2})-.+__sp$")
MANAGED_HELP = ["help/method.md", "help/templates"]
BIG_FILE_BYTES = 5 * 1024 * 1024
BOILERPLATE_README_PARENTS = {"reports", "final-reports", "references", "agent-audit", "architecting-plan"}
BOILERPLATE_README_MAX = 700
STATUS_MAX_LINES = 40
POINTER_BEGIN = "<!-- docs:begin -->"
POINTER_END = "<!-- docs:end -->"
POINTER_BLOCK = f"""{POINTER_BEGIN}
## DOCS

This repository uses the DOCS method. Before any non-trivial change, read
`{DOCS_DIR}/README.md` (short) and follow its read order. Trivial changes need no plan, but any
documented truth they change in `{DOCS_DIR}/references/` must be updated. Plan executions commit on
`sddr/*` or `ap/*` branches and are never merged or pushed without the user asking.
{POINTER_END}
"""


class DocsError(RuntimeError):
    pass


# ---------------------------------------------------------------- helpers


def out(payload: dict, code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=True, indent=2))
    return code


def today() -> str:
    return dt.date.today().isoformat()


def strip_accents(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))


def slugify(value: str) -> str:
    value = strip_accents(value).lower()
    for suffix in ("__sddr", "__ap", "__sp"):
        if value.endswith(suffix):
            value = value[: -len(suffix)]
    slug = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        raise DocsError(f"Could not derive a slug from {value!r}.")
    return slug


def git(repo: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def resolve_repo(repo_path: str | None, must_exist: bool = True) -> tuple[Path, Path]:
    start = Path(repo_path or Path.cwd()).expanduser().resolve()
    if start.name == DOCS_DIR:
        return start.parent, start
    if (start / DOCS_DIR).is_dir():
        return start, start / DOCS_DIR
    if repo_path is None:
        for parent in start.parents:
            if parent.name == DOCS_DIR:
                return parent.parent, parent
            if (parent / DOCS_DIR).is_dir():
                return parent, parent / DOCS_DIR
        top = git(start, "rev-parse", "--show-toplevel")
        if top:
            start = Path(top).resolve()
    if must_exist:
        raise DocsError(f"{DOCS_DIR} not found from {start}. Run `docs.py init` first.")
    return start, start / DOCS_DIR


def scaffold_source() -> Path:
    here = Path(__file__).resolve()
    candidates = [here.parents[1] / "assets" / DOCS_DIR]
    if len(here.parents) > 3:
        candidates.append(here.parents[3] / "scaffold" / DOCS_DIR)
    for candidate in candidates:
        if (candidate / "help" / "method.md").is_file():
            return candidate
    raise DocsError("Bundled DOCS scaffold not found. Reinstall the docs skills.")


def package_version() -> str:
    return (scaffold_source() / ".docs-version").read_text(encoding="utf-8").strip()


def version_tuple(value: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", value or "")
    return tuple(int(p) for p in parts) or (0,)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_new(path: Path, content: str) -> None:
    if path.exists():
        raise DocsError(f"Refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def render(template: str, **values: str) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def template_text(docs_root: Path, relative: str) -> str:
    for base in (docs_root / "help" / "templates", scaffold_source() / "help" / "templates"):
        candidate = base / relative
        if candidate.is_file():
            return read(candidate)
    raise DocsError(f"Template not found: {relative}")


def parse_status(text: str) -> str | None:
    for line in text.splitlines()[:60]:
        match = re.match(r"^[\W_]*status[\W_]*[:=][\s`*_]*([A-Za-zÀ-ſ_-]+)", line, re.IGNORECASE)
        if match:
            value = strip_accents(match.group(1)).lower()
            if value in STATUS_ALIASES:
                return STATUS_ALIASES[value]
    return None


def plan_status(plan_dir: Path) -> str | None:
    status_file = plan_dir / "status.md"
    if not status_file.is_file():
        return None
    return parse_status(read(status_file))


def set_status_text(text: str, status: str) -> str:
    lines = text.splitlines()
    replaced = False
    for index, line in enumerate(lines[:60]):
        if re.match(r"^[\W_]*status[\W_]*[:=]", line, re.IGNORECASE):
            lines[index] = f"status: {status}"
            replaced = True
            break
    if not replaced:
        lines.insert(0, f"status: {status}")
    for index, line in enumerate(lines[:60]):
        if re.match(r"^updated\s*:", line, re.IGNORECASE):
            lines[index] = f"updated: {today()}"
            break
    else:
        status_index = next(i for i, line in enumerate(lines) if line.startswith("status:"))
        lines.insert(status_index + 1, f"updated: {today()}")
    return "\n".join(lines) + "\n"


def plan_kind(path: Path) -> str:
    name = path.name
    if name.endswith("__ap"):
        return "ap"
    if name.endswith("__sddr"):
        return "sddr"
    if SUBPLAN_RE.match(name):
        return "subplan"
    return "unknown"


def iter_top_plans(docs_root: Path):
    plans = docs_root / "plans"
    for folder in STATUS_FOLDERS.values():
        base = plans / folder
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if entry.is_dir():
                yield folder, entry


def subplans_of(ap_dir: Path) -> list[Path]:
    return sorted(p for p in ap_dir.iterdir() if p.is_dir() and SUBPLAN_RE.match(p.name))


def find_plan(docs_root: Path, ref: str) -> Path:
    candidate = Path(ref)
    for base in (candidate, docs_root.parent / candidate, docs_root / candidate):
        if base.is_dir() and (base / "status.md").exists():
            return base.resolve()
    parts = ref.replace("\\", "/").strip("/").split("/")
    if len(parts) == 2:
        ap = find_plan(docs_root, parts[0])
        for sub in subplans_of(ap):
            if sub.name == parts[1] or sub.name.startswith(parts[1]) or slugify(sub.name.split("-", 1)[1]) == slugify(parts[1]):
                return sub
        raise DocsError(f"Subplan {parts[1]!r} not found in {ap}")
    wanted = slugify(parts[-1])
    matches = [entry for _, entry in iter_top_plans(docs_root) if slugify(entry.name) == wanted]
    if not matches:
        raise DocsError(f"Plan {ref!r} not found under plans/.")
    if len(matches) > 1:
        raise DocsError(f"Plan {ref!r} is ambiguous: {[str(m) for m in matches]}")
    return matches[0]


def ensure_v2(docs_root: Path) -> None:
    if not (docs_root / "plans").is_dir():
        raise DocsError("This DOCS root has no plans/ folder. Run `docs.py migrate` (or `init`) first.")


def detect_layout(docs_root: Path) -> tuple[str, list[str]]:
    if not docs_root.is_dir():
        return "none", []
    markers: list[str] = []
    for name in LEGACY_PLAN_ROOTS:
        if (docs_root / name).exists():
            markers.append(name)
    for rel in ["references/_generated", "references/global", "references/history", "help/inits",
                "help/conventions.md", "help/bootstrap-core.md", "help/guias"]:
        if (docs_root / rel).exists():
            markers.append(rel)
    for path in walk(docs_root):
        if path.is_dir() and (path.name == "agent-audit" or STAGE_RE.match(path.name)):
            markers.append(str(path.relative_to(docs_root)).replace("\\", "/"))
            if len(markers) > 40:
                break
    has_v2 = (docs_root / "plans").is_dir()
    if not markers:
        return ("v2" if has_v2 else "partial"), markers
    return ("mixed" if has_v2 else "legacy"), markers


def ensure_pointer(repo_root: Path) -> list[str]:
    touched = []
    names = [n for n in ("AGENTS.md", "CLAUDE.md") if (repo_root / n).exists()] or ["AGENTS.md", "CLAUDE.md"]
    for name in names:
        path = repo_root / name
        if path.exists():
            text = read(path)
            if POINTER_BEGIN in text and POINTER_END in text:
                new = re.sub(re.escape(POINTER_BEGIN) + r".*?" + re.escape(POINTER_END) + r"\n?", POINTER_BLOCK, text, flags=re.S)
            else:
                new = text.rstrip("\n") + "\n\n" + POINTER_BLOCK
            if new != text:
                path.write_text(new, encoding="utf-8")
                touched.append(name)
        else:
            path.write_text(POINTER_BLOCK, encoding="utf-8")
            touched.append(name)
    return touched


def refresh_managed(docs_root: Path) -> list[str]:
    source = scaffold_source()
    changed = []
    for rel in MANAGED_HELP:
        src, dst = source / rel, docs_root / rel
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        changed.append(rel)
    for rel in ["README.md", ".docs-version"]:
        shutil.copy2(source / rel, docs_root / rel)
        changed.append(rel)
    return changed


def ensure_structure(docs_root: Path) -> list[str]:
    source = scaffold_source()
    created = []
    for folder in STATUS_FOLDERS.values():
        path = docs_root / "plans" / folder
        if not path.exists():
            path.mkdir(parents=True)
            (path / ".gitkeep").write_text("", encoding="utf-8")
            created.append(f"plans/{folder}")
    for folder in REF_FOLDERS:
        path = docs_root / "references" / folder
        if not path.exists():
            path.mkdir(parents=True)
            (path / ".gitkeep").write_text("", encoding="utf-8")
            created.append(f"references/{folder}")
    for rel in ["references/README.md", "utilities/README.md"]:
        path = docs_root / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / rel, path)
            created.append(rel)
    return created


# ---------------------------------------------------------------- init / list / branches


def cmd_init(args) -> int:
    repo_root, docs_root = resolve_repo(args.repo_path, must_exist=False)
    layout, markers = detect_layout(docs_root)
    if layout == "none":
        shutil.copytree(scaffold_source(), docs_root)
        pointer = [] if args.no_pointer else ensure_pointer(repo_root)
        return out({"action": "created", "repo_root": str(repo_root), "docs_root": str(docs_root),
                    "pointer_files": pointer,
                    "next": "Bootstrap: study the system and write references/ (see the docs skill, bootstrap mode)."})
    if layout in ("legacy", "mixed"):
        return out({"action": "needs-migration", "layout": layout, "docs_root": str(docs_root),
                    "legacy_markers": markers[:40],
                    "next": "Run `docs.py migrate` (dry run), show the manifest to the user, then `--apply`."})
    created = ensure_structure(docs_root)
    version_file = docs_root / ".docs-version"
    current = read(version_file).strip() if version_file.exists() else "0"
    refreshed: list[str] = []
    if args.force_help or version_tuple(current) < version_tuple(package_version()) or not (docs_root / "help" / "method.md").exists():
        refreshed = refresh_managed(docs_root)
    pointer = [] if args.no_pointer else ensure_pointer(repo_root)
    action = "normalized" if (created or refreshed or pointer) else "validated"
    return out({"action": action, "repo_root": str(repo_root), "docs_root": str(docs_root),
                "created": created, "refreshed": refreshed, "pointer_files": pointer,
                "docs_version": package_version() if refreshed else current})


def cmd_list(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    ensure_v2(docs_root)
    result: dict[str, list] = {}
    for status, folder in STATUS_FOLDERS.items():
        if args.active and status in ("completed", "abandoned"):
            continue
        names = []
        base = docs_root / "plans" / folder
        if base.is_dir():
            for entry in sorted(base.iterdir()):
                if not entry.is_dir():
                    continue
                if args.subplans and plan_kind(entry) == "ap":
                    names.append({entry.name: [s.name for s in subplans_of(entry)]})
                else:
                    names.append(entry.name)
        result[status] = names
    unknown = [p.name for p in (docs_root / "plans").iterdir() if p.is_dir() and p.name not in FOLDER_STATUS]
    return out({"plans": result, "unknown_folders": unknown})


def default_branch(repo_root: Path) -> str | None:
    head = git(repo_root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    candidates = []
    if head:
        candidates.append(head.split("/", 1)[1] if "/" in head else head)
        candidates.append(head)
    candidates += ["main", "master"]
    for name in candidates:
        if git(repo_root, "rev-parse", "--verify", "--quiet", name) is not None:
            return name
    return None


def docs_branches(repo_root: Path) -> dict:
    base = default_branch(repo_root)
    if base is None:
        return {"base": None, "pending": [], "note": "not a git repository or no main/master branch"}
    unmerged = git(repo_root, "branch", "--no-merged", base, "--format=%(refname:short)") or ""
    unmerged_set = {line.strip() for line in unmerged.splitlines() if line.strip()}
    refs = git(repo_root, "for-each-ref", "--format=%(refname:short)|%(committerdate:short)|%(subject)",
               "refs/heads/sddr/", "refs/heads/ap/") or ""
    pending = []
    for line in refs.splitlines():
        name, date, subject = (line.split("|", 2) + ["", ""])[:3]
        if name in unmerged_set:
            pending.append({"branch": name, "last_commit": date, "subject": subject,
                            "plan_status": plan_status_on_branch(repo_root, name)})
    return {"base": base, "pending": pending}


def plan_status_on_branch(repo_root: Path, branch: str) -> str | None:
    parts = branch.split("/")
    if parts[0] == "sddr" and len(parts) >= 2:
        suffix = f"/{parts[1]}__sddr/status.md"
    elif parts[0] == "ap" and len(parts) >= 3:
        suffix = f"/{parts[1]}__ap/" + ("status.md" if parts[2] == "integracao" else f"{parts[2]}__sp/status.md")
    else:
        return None
    listing = git(repo_root, "ls-tree", "-r", "--name-only", branch, "--", f"{DOCS_DIR}/plans") or ""
    for path in listing.splitlines():
        if path.endswith(suffix):
            text = git(repo_root, "show", f"{branch}:{path}")
            return parse_status(text or "")
    return None


def cmd_status(args) -> int:
    repo_root, docs_root = resolve_repo(args.repo_path, must_exist=False)
    layout, markers = detect_layout(docs_root)
    payload: dict = {"repo_root": str(repo_root), "docs_root": str(docs_root), "layout": layout}
    if layout == "none":
        payload["next"] = ("No DOCS here. Do not create it unless the user asked for DOCS; "
                           "if they did, run `docs.py init` and follow bootstrap mode.")
    elif layout in ("legacy", "mixed"):
        payload["legacy_markers"] = markers[:15]
        payload["next"] = "Old layout: migrate mode (`docs.py migrate`, dry run first) before planning or executing."
    else:
        version_file = docs_root / ".docs-version"
        current = read(version_file).strip() if version_file.exists() else "0"
        payload["help_outdated"] = version_tuple(current) < version_tuple(package_version())
        waiting = {}
        for status in ("ready", "running", "blocked"):
            base = docs_root / "plans" / STATUS_FOLDERS[status]
            names = sorted(p.name for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
            if names:
                waiting[status] = names
        payload["active_plans"] = waiting
    payload["pending_branches"] = docs_branches(repo_root)["pending"]
    return out(payload)


def cmd_branches(args) -> int:
    repo_root, _ = resolve_repo(args.repo_path, must_exist=False)
    info = docs_branches(repo_root)
    if info["pending"]:
        info["reminder"] = ("Unmerged DOCS branches exist. Tell the user they can ask an agent to review, "
                            "validate and merge each one.")
    return out(info)


# ---------------------------------------------------------------- create / move


def all_plan_slugs(docs_root: Path) -> set[str]:
    return {slugify(entry.name) for _, entry in iter_top_plans(docs_root)}


def cmd_new_sddr(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    ensure_v2(docs_root)
    slug = slugify(args.name)
    if slug in all_plan_slugs(docs_root):
        raise DocsError(f"A plan named {slug} already exists.")
    plan = docs_root / "plans" / STATUS_FOLDERS[args.status] / f"{slug}__sddr"
    values = {"title": args.title or args.name, "slug": slug, "date": today(), "status": args.status}
    for name in ("status.md", "prd.md", "spec.md"):
        write_new(plan / name, render(template_text(docs_root, f"sddr/{name}"), **values))
    return out({"created": str(plan), "slug": slug, "branch": f"sddr/{slug}"})


def create_subplan(docs_root: Path, ap_dir: Path, name: str, number: int | None = None) -> Path:
    existing = [int(SUBPLAN_RE.match(p.name).group(1)) for p in subplans_of(ap_dir)]
    prefix = re.match(r"^(\d{2})[-_ ]+", name)
    number = number or (int(prefix.group(1)) if prefix else None) or (max(existing) + 1 if existing else 1)
    if number in existing:
        raise DocsError(f"Subplan number {number:02d} already exists in {ap_dir.name}.")
    slug = slugify(re.sub(r"^\d{2}[-_ ]+", "", name))
    sp = ap_dir / f"{number:02d}-{slug}__sp"
    ap_slug = slugify(ap_dir.name)
    values = {"title": re.sub(r"^\d{2}[-_ ]+", "", name), "slug": slug, "date": today(), "status": "draft",
              "ap": ap_slug, "number": f"{number:02d}"}
    for file in ("status.md", "prd.md", "spec.md"):
        write_new(sp / file, render(template_text(docs_root, f"ap/subplan/{file}"), **values))
    return sp


def cmd_new_ap(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    ensure_v2(docs_root)
    slug = slugify(args.name)
    if slug in all_plan_slugs(docs_root):
        raise DocsError(f"A plan named {slug} already exists.")
    ap = docs_root / "plans" / STATUS_FOLDERS["draft"] / f"{slug}__ap"
    values = {"title": args.title or args.name, "slug": slug, "date": today(), "status": "draft"}
    write_new(ap / "status.md", render(template_text(docs_root, "ap/status.md"), **values))
    for name in ("01-vision.md", "02-scope-and-modules.md", "03-execution-waves.md"):
        write_new(ap / "architecting-plan" / name, render(template_text(docs_root, f"ap/architecting-plan/{name}"), **values))
    subplans = [create_subplan(docs_root, ap, s).name for s in args.subplan]
    return out({"created": str(ap), "slug": slug, "branch": f"ap/{slug}/integracao", "subplans": subplans})


def cmd_new_subplan(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    ap = find_plan(docs_root, args.ap)
    if plan_kind(ap) != "ap":
        raise DocsError(f"{ap.name} is not an AP.")
    sp = create_subplan(docs_root, ap, args.name, args.number)
    return out({"created": str(sp), "branch": f"ap/{slugify(ap.name)}/{sp.name[:-4]}"})


def move_plan(docs_root: Path, plan: Path, status: str) -> dict:
    if status not in STATUS_FOLDERS:
        raise DocsError(f"Unknown status {status!r}. Use one of {list(STATUS_FOLDERS)}.")
    is_subplan = plan_kind(plan) == "subplan"
    target = plan if is_subplan else docs_root / "plans" / STATUS_FOLDERS[status] / plan.name
    must_move = target.resolve() != plan.resolve()
    if must_move and target.exists():
        raise DocsError(f"Destination already exists: {target}")
    status_file = plan / "status.md"
    text = read(status_file) if status_file.exists() else ""
    status_file.write_text(set_status_text(text, status), encoding="utf-8")
    warnings = []
    if status == "completed":
        leftovers = [n for n in ("prd.md", "spec.md", "execution-prompt.md", "architecting-plan") if (plan / n).exists()]
        if leftovers:
            warnings.append(f"Not recycled yet: {leftovers}. Run the docs-recycle skill before completing.")
    if is_subplan:
        return {"plan": str(plan), "status": status, "moved": False, "warnings": warnings}
    if plan_kind(plan) == "ap" and status == "ready":
        for sp in subplans_of(plan):
            if plan_status(sp) == "draft":
                (sp / "status.md").write_text(set_status_text(read(sp / "status.md"), "ready"), encoding="utf-8")
    moved = False
    if must_move:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(plan), str(target))
        moved = True
    return {"plan": str(target), "status": status, "moved": moved, "warnings": warnings}


def cmd_move(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    ensure_v2(docs_root)
    return out(move_plan(docs_root, find_plan(docs_root, args.plan), args.status))


# ---------------------------------------------------------------- recycle


def section_body(text: str, heading: str) -> str:
    match = re.search(rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    if not match:
        return ""
    body = "\n".join(l for l in match.group(1).strip().splitlines() if not l.strip().startswith("<"))
    return body.strip()


def cmd_recycle(args) -> int:
    _, docs_root = resolve_repo(args.repo_path)
    plan = find_plan(docs_root, args.plan)
    kind = plan_kind(plan)
    blockers: list[str] = []
    deletions: list[Path] = []
    if kind in ("sddr", "subplan"):
        report = plan / "reports" / "report.md"
        if not report.is_file():
            blockers.append("reports/report.md is missing.")
        elif not section_body(read(report), "Base do planejamento"):
            blockers.append("reports/report.md has no filled '## Base do planejamento' section.")
        deletions += [plan / n for n in ("prd.md", "spec.md", "dependencies.md", "execution-prompt.md")]
        deletions += [plan / "references" / "execution-prompt.md"]
        deletions += [p for p in plan.iterdir() if p.is_dir() and STAGE_RE.match(p.name)]
    elif kind == "ap":
        final = plan / "final-report.md"
        if not final.is_file() or len(read(final).strip()) < 200:
            blockers.append("final-report.md is missing or empty.")
        for sp in subplans_of(plan):
            state = plan_status(sp)
            if state not in ("completed", "abandoned"):
                blockers.append(f"Subplan {sp.name} is {state or 'without status'}.")
            if any((sp / n).exists() for n in ("prd.md", "spec.md")):
                blockers.append(f"Subplan {sp.name} is not recycled yet.")
        deletions += [plan / "architecting-plan", plan / "final-reports", plan / "execution-prompt.md"]
    else:
        raise DocsError(f"Cannot recycle {plan}: unknown plan type.")
    deletions = [p for p in deletions if p.exists()]
    rel = [str(p.relative_to(docs_root)).replace("\\", "/") for p in deletions]
    if blockers:
        return out({"plan": str(plan), "recycled": False, "blockers": blockers, "would_delete": rel}, 1)
    if not args.apply:
        return out({"plan": str(plan), "dry_run": True, "would_delete": rel})
    for path in deletions:
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    return out({"plan": str(plan), "recycled": True, "deleted": rel})


# ---------------------------------------------------------------- check


def reference_files(docs_root: Path) -> list[Path]:
    base = docs_root / "references"
    if not base.is_dir():
        return []
    return sorted(p for p in base.rglob("*.md") if p.name != "README.md")


def parse_reference_header(text: str) -> tuple[str | None, list[str]]:
    checked, sources = None, []
    for line in text.splitlines()[:12]:
        m = re.match(r"^\s*conferido em\s*:\s*(\d{4}-\d{2}-\d{2})", line, re.I)
        if m:
            checked = m.group(1)
        m = re.match(r"^\s*fontes\s*:\s*(.+)$", line, re.I)
        if m:
            sources = [s.strip().strip("`") for s in m.group(1).split(",") if s.strip() and not s.strip().startswith("<")]
    return checked, sources


def cmd_check(args) -> int:
    repo_root, docs_root = resolve_repo(args.repo_path)
    errors: list[str] = []
    warnings: list[str] = []
    layout, markers = detect_layout(docs_root)
    if layout in ("legacy", "mixed"):
        errors.append(f"Legacy DOCS layout ({layout}); run `docs.py migrate`. Markers: {markers[:15]}")
    plans_dir = docs_root / "plans"
    if not plans_dir.is_dir():
        errors.append("plans/ is missing.")
    else:
        for entry in plans_dir.iterdir():
            if entry.is_dir() and entry.name not in FOLDER_STATUS:
                errors.append(f"plans/{entry.name} is not a status folder.")
    for folder in REF_FOLDERS:
        if not (docs_root / "references" / folder).is_dir():
            warnings.append(f"references/{folder}/ is missing.")
    stale_limit = dt.date.today() - dt.timedelta(days=args.stale_days)
    counts = {s: 0 for s in STATUS_FOLDERS}
    for folder, plan in iter_top_plans(docs_root):
        rel = f"plans/{folder}/{plan.name}"
        expected = FOLDER_STATUS[folder]
        counts[expected] += 1
        kind = plan_kind(plan)
        if kind == "unknown":
            warnings.append(f"{rel}: name does not end with __sddr or __ap.")
        units = [plan] + (subplans_of(plan) if kind == "ap" else [])
        for unit in units:
            urel = str(unit.relative_to(docs_root)).replace("\\", "/")
            status_file = unit / "status.md"
            if not status_file.is_file():
                errors.append(f"{urel}: status.md missing.")
                continue
            text = read(status_file)
            state = parse_status(text)
            if unit is plan and state != expected:
                errors.append(f"{urel}: status is {state!r} but the folder says {expected!r}.")
            if len(text.splitlines()) > STATUS_MAX_LINES:
                warnings.append(f"{urel}: status.md has {len(text.splitlines())} lines; move history to reports/report.md.")
            if state == "running":
                m = re.search(r"^updated\s*:\s*(\d{4}-\d{2}-\d{2})", text, re.M | re.I)
                if m and dt.date.fromisoformat(m.group(1)) < stale_limit:
                    warnings.append(f"{urel}: running since at least {m.group(1)} without update.")
            if state == "completed" or (unit is not plan and expected == "completed"):
                leftovers = [n for n in ("prd.md", "spec.md", "execution-prompt.md") if (unit / n).exists()]
                if leftovers:
                    warnings.append(f"{urel}: completed but not recycled ({', '.join(leftovers)}).")
            for stage in (p for p in unit.iterdir() if p.is_dir() and STAGE_RE.match(p.name)):
                errors.append(f"{urel}/{stage.name}: stage folders are not used in DOCS v2; flatten into prd/spec.")
        if kind == "ap" and expected == "completed" and (plan / "architecting-plan").exists():
            warnings.append(f"{rel}: completed AP still has architecting-plan/ (recycle it).")
    index_text = read(docs_root / "references" / "README.md") if (docs_root / "references" / "README.md").exists() else ""
    for ref in reference_files(docs_root):
        rrel = str(ref.relative_to(docs_root / "references")).replace("\\", "/")
        checked, sources = parse_reference_header(read(ref))
        if rrel not in index_text and ref.name not in index_text:
            warnings.append(f"references/{rrel}: not listed in references/README.md.")
        if not checked:
            warnings.append(f"references/{rrel}: missing 'conferido em:' header.")
            continue
        for source in sources:
            source_path = repo_root / source
            if not source_path.exists():
                warnings.append(f"references/{rrel}: source {source} does not exist.")
                continue
            last = git(repo_root, "log", "-1", "--format=%cs", "--", source)
            if last and last > checked:
                warnings.append(f"references/{rrel}: stale (conferido em {checked}, {source} changed {last}).")
    for path in walk(docs_root):
        if not path.is_file():
            continue
        size = path.stat().st_size
        rel = str(path.relative_to(docs_root)).replace("\\", "/")
        if size > BIG_FILE_BYTES:
            warnings.append(f"{rel}: {size // (1024 * 1024)} MB inside DOCS; move it out and link to it.")
        elif size == 0 and path.name != ".gitkeep":
            warnings.append(f"{rel}: empty file.")
    version_file = docs_root / ".docs-version"
    current = read(version_file).strip() if version_file.exists() else "0"
    if version_tuple(current) < version_tuple(package_version()):
        warnings.append(f"help/ is version {current}; package is {package_version()}. Run `docs.py init`.")
    pending = docs_branches(repo_root)["pending"]
    payload = {"valid": not errors, "errors": errors, "warnings": warnings, "plan_counts": counts,
               "pending_branches": [b["branch"] for b in pending]}
    return out(payload, 0 if not errors else 1)


# ---------------------------------------------------------------- migrate


def walk(root: Path):
    """Every path under root, parents before children, skipping nested .git folders."""
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        base = Path(current)
        for name in dirs:
            yield base / name
        for name in sorted(files):
            yield base / name


class Manifest:
    def __init__(self, docs_root: Path):
        self.docs_root = docs_root
        self.ops: list[dict] = []
        self.deleted: set[Path] = set()
        self.alias_folders: list[Path] = []

    def rel(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.docs_root)).replace("\\", "/")
        except ValueError:
            return str(path)

    def is_deleted(self, path: Path) -> bool:
        return any(path == d or d in path.parents for d in self.deleted)

    def add(self, op: str, path: Path, dst: Path | None = None, reason: str = "", **extra) -> None:
        if op == "delete":
            if self.is_deleted(path):
                return
            self.deleted.add(path)
        item = {"op": op, "path": self.rel(path), "reason": reason}
        if dst is not None:
            item["dst"] = self.rel(dst)
        item.update(extra)
        self.ops.append(item)


def collect_plans(docs_root: Path, manifest: Manifest) -> list[tuple[Path, str]]:
    """Return (plan_dir, origin) pairs. origin: ptbe | executed | abandoned | v2:<status> | alias:<status>."""
    found: list[tuple[Path, str]] = []

    def scan(base: Path, origin: str, depth: int) -> None:
        for entry in sorted(base.iterdir()):
            if manifest.is_deleted(entry):
                continue
            if entry.is_file():
                if entry.name in (".gitkeep", "README.md") or entry.stat().st_size == 0:
                    manifest.add("delete", entry, reason="legacy placeholder")
                else:
                    manifest.add("flag", entry, reason="loose file in a legacy plans folder; decide where it belongs")
                continue
            if plan_kind(entry) in ("sddr", "ap") or (entry / "status.md").is_file():
                found.append((entry, origin))
            elif depth == 0:
                scan(entry, origin, 1)  # category folders such as APs/ and SDDRs/
            else:
                manifest.add("flag", entry, reason="unknown folder inside a legacy plans folder")

    origins = {"plans-to-be-executed": "ptbe", "plans-executed": "executed", "plans-abandoned": "abandoned"}
    for name, origin in origins.items():
        if (docs_root / name).is_dir():
            scan(docs_root / name, origin, 0)
    plans = docs_root / "plans"
    if plans.is_dir():
        for entry in sorted(p for p in plans.iterdir() if p.is_dir()):
            if entry.name in FOLDER_STATUS:
                found += [(p, f"v2:{FOLDER_STATUS[entry.name]}") for p in sorted(entry.iterdir()) if p.is_dir()]
            elif entry.name in FOLDER_ALIASES:
                status = FOLDER_STATUS[FOLDER_ALIASES[entry.name]]
                found += [(p, f"alias:{status}") for p in sorted(entry.iterdir()) if p.is_dir()]
                manifest.alias_folders.append(entry)
            else:
                manifest.add("flag", entry, reason="non-standard folder in plans/; move its plans into status folders or out of DOCS")
    return found


def decide_status(plan: Path, origin: str, manifest: Manifest) -> str:
    parsed = plan_status(plan)
    if origin == "abandoned":
        return "abandoned"
    if origin == "executed":
        if parsed and parsed != "completed":
            manifest.add("flag", plan, reason=f"was in plans-executed but status.md says {parsed}; assumed completed")
        return "completed"
    if origin.startswith(("v2:", "alias:")):
        folder_status = origin.split(":", 1)[1]
        if parsed and parsed != folder_status:
            manifest.add("flag", plan, reason=f"folder said {folder_status} but status.md says {parsed}; status.md wins")
        return parsed or folder_status
    if not parsed:
        manifest.add("flag", plan, reason="status not found in status.md; assumed draft")
    return parsed or "draft"


def stage_file_order(path: Path) -> tuple[int, str]:
    order = {"prd.md": 0, "spec.md": 1, "dependencies.md": 2}
    return order.get(path.name, 3), path.name


def plan_flatten_ops(unit: Path, final: Path, manifest: Manifest, completed: bool) -> None:
    """Read the current tree at `unit`; emit ops against `final` (the path after relocation)."""
    stages = sorted(p for p in unit.iterdir() if p.is_dir() and STAGE_RE.match(p.name))
    multi = len(stages) > 1
    for stage in stages:
        final_stage = final / stage.name
        for file in sorted(stage.iterdir(), key=stage_file_order):
            if manifest.is_deleted(file):
                continue
            final_file = final_stage / file.name
            if file.is_dir() and file.name == "reports":
                for report in sorted(file.iterdir()):
                    if not manifest.is_deleted(report):
                        manifest.add("move", final_file / report.name, final / "reports" / f"{stage.name}__{report.name}",
                                     reason="reports live at the plan root")
            elif file.name in ("prd.md", "spec.md"):
                target = final / file.name
                if multi or (unit / file.name).exists():
                    manifest.add("merge", final_file, target, reason="flatten stage into plan root",
                                 header=f"Etapa {stage.name[:2]}", always_header=True)
                else:
                    manifest.add("move", final_file, target, reason="flatten stage into plan root")
            elif file.name == "dependencies.md":
                manifest.add("merge", final_file, final / "spec.md", reason="dependencies become a spec section",
                             header="Dependencias" + (f" (etapa {stage.name[:2]})" if multi else ""), always_header=True)
            else:
                manifest.add("move", final_file, final / "references" / f"{stage.name}__{file.name}",
                             reason="non-standard file in a stage folder")
        manifest.add("rmdir", final_stage, reason="stage folder emptied")
    if (unit / "dependencies.md").is_file() and not manifest.is_deleted(unit / "dependencies.md"):
        manifest.add("merge", final / "dependencies.md", final / "spec.md", reason="dependencies become a spec section",
                     header="Dependencias", always_header=True)
    for prompt in (unit / "references" / "execution-prompt.md", unit / "execution-prompt.md"):
        if not prompt.exists():
            continue
        final_prompt = final / prompt.relative_to(unit)
        if completed:
            manifest.add("delete", final_prompt, reason="execution prompt of a completed plan (recycled)")
        elif prompt.parent.name == "references":
            if (unit / "execution-prompt.md").exists():
                manifest.add("flag", final_prompt, reason="two execution prompts; keep one at <plan>/execution-prompt.md and delete the other")
            else:
                manifest.add("move", final_prompt, final / "execution-prompt.md", reason="v2 prompt location")
    status_file = unit / "status.md"
    if status_file.exists() and len(read(status_file).splitlines()) > STATUS_MAX_LINES:
        manifest.add("flag", final / "status.md", reason="status.md is a diary; keep a short state card and move history to reports/report.md")
    if completed and ((unit / "prd.md").exists() or (unit / "spec.md").exists() or stages):
        manifest.add("flag", final, reason="completed but not recycled: fill '## Base do planejamento' in reports/report.md, then `docs.py recycle --apply`")


def cmd_migrate(args) -> int:
    repo_root, docs_root = resolve_repo(args.repo_path)
    layout, _ = detect_layout(docs_root)
    manifest = Manifest(docs_root)

    # 1. Cleanup on the current tree (runs first, so old paths are still valid).
    for path in walk(docs_root):
        if path.is_dir() and path.name == "agent-audit":
            manifest.add("delete", path, reason="agent-audit is not part of DOCS v2")
    refs = docs_root / "references"
    if refs.is_dir():
        for entry in sorted(refs.iterdir()):
            if entry.name == "_generated":
                manifest.add("delete", entry, reason="context registry retired in v2")
            elif entry.name == "history":
                small = all(p.stat().st_size < 1024 for p in entry.rglob("*") if p.is_file())
                if small:
                    manifest.add("delete", entry, reason="history index retired")
            elif entry.name == "global":
                if not any(p.is_file() and p.name != ".gitkeep" for p in entry.rglob("*")):
                    manifest.add("delete", entry, reason="empty global/")
    for name in ("plans-to-be-executed", "plans-executed", "plans-abandoned", "plans"):
        base = docs_root / name
        if not base.is_dir():
            continue
        for readme in base.rglob("README.md"):
            if readme.parent.name in BOILERPLATE_README_PARENTS and readme.stat().st_size <= BOILERPLATE_README_MAX:
                manifest.add("delete", readme, reason="template README")
    for path in walk(docs_root):
        if path.is_file() and path.stat().st_size == 0 and path.name != ".gitkeep":
            manifest.add("delete", path, reason="empty file")
    if (docs_root / "help").exists():
        manifest.add("delete", docs_root / "help", reason="replaced by the package help/")

    # 2. v2 skeleton.
    for folder in STATUS_FOLDERS.values():
        if not (docs_root / "plans" / folder).exists():
            manifest.add("mkdir", docs_root / "plans" / folder, reason="v2 status folder")
    for folder in REF_FOLDERS:
        if not (docs_root / "references" / folder).exists():
            manifest.add("mkdir", docs_root / "references" / folder, reason="v2 references folder")
    if not (docs_root / "utilities").exists():
        manifest.add("mkdir", docs_root / "utilities", reason="v2 utilities folder")

    # 3. Plans: relocate by status, then flatten.
    relocations: list[tuple[Path, Path]] = []
    taken: set[str] = set()
    for plan, origin in collect_plans(docs_root, manifest):
        status = decide_status(plan, origin, manifest)
        if not plan.name.endswith(("__sddr", "__ap")) or " " in plan.name:
            manifest.add("flag", plan, reason="non-canonical plan name (expected <slug>__sddr or <slug>__ap)")
        target = docs_root / "plans" / STATUS_FOLDERS[status] / plan.name
        key = str(target).lower()
        if key in taken or (target.exists() and target.resolve() != plan.resolve()):
            manifest.add("flag", plan, reason=f"destination {manifest.rel(target)} already taken; resolve by hand")
            continue
        taken.add(key)
        if target.resolve() != plan.resolve():
            manifest.add("move", plan, target, reason=f"{origin} -> {STATUS_FOLDERS[status]}")
            relocations.append((plan, target))
        if plan_status(plan) != status:
            manifest.add("set-status", target, reason=f"status line -> {status}", status=status)
        completed = status == "completed"
        if plan_kind(plan) == "ap":
            for child in sorted(p for p in plan.iterdir() if p.is_dir()):
                if plan_kind(child) in ("ap", "sddr"):
                    manifest.add("flag", target / child.name, reason="plan nested inside an AP; promote it to a top-level plan or fold it into a subplan")
            for sp in subplans_of(plan):
                plan_flatten_ops(sp, target / sp.name, manifest, completed or plan_status(sp) == "completed")
            if completed and not (plan / "final-report.md").exists():
                manifest.add("flag", target, reason="completed AP: write final-report.md (from final-reports/ if present), move durable architecture to references/architecture/, then `docs.py recycle --apply`")
        else:
            plan_flatten_ops(plan, target, manifest, completed)

    def relocate(path: Path) -> Path:
        for old, new in relocations:
            if path == old or old in path.parents:
                return new / path.relative_to(old)
        return path

    # 4. Things that need an agent's judgment.
    if refs.is_dir():
        for entry in sorted(refs.iterdir()):
            if entry.name in REF_FOLDERS or entry.name in ("README.md", ".gitkeep") or manifest.is_deleted(entry):
                continue
            reasons = {
                "global": "move each global/ file into the right references/<domain>/, then delete global/",
                "history": "history has content; keep what is useful in reports or references, then delete it",
                "prompts": "keep reusable prompts in utilities/; delete prompts written for a single plan",
            }
            manifest.add("flag", entry, reason=reasons.get(entry.name, "non-standard references entry; fold it into a domain folder or utilities/"))
        index = refs / "README.md"
        if not index.exists() or "| Arquivo |" not in read(index):
            manifest.add("flag", index, reason="rewrite references/README.md as the v2 index (one line per file)")
    for path in walk(docs_root):
        if path.is_file() and not manifest.is_deleted(path) and path.stat().st_size > BIG_FILE_BYTES:
            manifest.add("flag", relocate(path), reason=f"{path.stat().st_size // (1024 * 1024)} MB binary inside DOCS; ask the user, then move it out")
    allowed_root = {"README.md", ".docs-version", "help", "references", "utilities", "plans", ".gitignore",
                    "plans-to-be-executed", "plans-executed", "plans-abandoned"}
    for entry in sorted(docs_root.iterdir()):
        if entry.name not in allowed_root:
            reason = "nested git repository from an old clone; delete it" if entry.name == ".git" else "non-standard entry at the DOCS root"
            manifest.add("flag", entry, reason=reason)

    # 5. Finish.
    for name in ("plans-to-be-executed", "plans-executed", "plans-abandoned"):
        if (docs_root / name).exists():
            manifest.add("rmdir", docs_root / name, reason="legacy plans root (removed when empty)")
    for alias in manifest.alias_folders:
        manifest.add("rmdir", alias, reason="unnumbered status folder (removed when empty)")
    manifest.add("prune", docs_root / "plans", reason="remove folders left empty")
    manifest.add("write-managed", docs_root, reason="install v2 help/, README.md, .docs-version and missing READMEs")

    summary: dict[str, int] = {}
    for op in manifest.ops:
        summary[op["op"]] = summary.get(op["op"], 0) + 1
    flags = [o for o in manifest.ops if o["op"] == "flag"]

    def count_by(kind: str, key) -> dict[str, int]:
        counts: dict[str, int] = {}
        for op in manifest.ops:
            if op["op"] == kind:
                k = key(op)
                counts[k] = counts.get(k, 0) + 1
        return counts

    digest = {
        "plans_by_destination": count_by("move", lambda o: o["dst"].split("/")[1] if o["dst"].startswith("plans/") and o["dst"].count("/") == 2 else "files"),
        "deletes_by_reason": count_by("delete", lambda o: o["reason"]),
        "flags_by_reason": count_by("flag", lambda o: o["reason"].split(";")[0]),
    }
    payload = {"layout": layout, "docs_root": str(docs_root), "apply": bool(args.apply), "summary": summary,
               "ops": manifest.ops}
    if not args.apply:
        if args.out:
            Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return out({"layout": layout, "summary": summary, **digest, "manifest": args.out})
        return out(payload)

    done, failed, conflicts = 0, [], []
    for op in manifest.ops:
        try:
            apply_op(docs_root, op)
            done += 1
        except DocsError as exc:  # a conflict on one path: skip it, report it, keep going
            conflicts.append({"op": op, "error": str(exc)})
        except Exception as exc:  # unexpected: stop and report; a half-applied manifest must be visible
            failed.append({"op": op, "error": str(exc)})
            break
    pointer = [] if (failed or args.no_pointer) else ensure_pointer(repo_root)
    result = {"layout_before": layout, "applied": done, "total": len(manifest.ops), "failed": failed,
              "conflicts": conflicts, "pointer_files": pointer,
              "flags": flags if not args.out else digest["flags_by_reason"],
              "next": "Resolve every flag, recycle completed plans, fill references gaps, then run `docs.py check`."}
    if args.out:
        Path(args.out).write_text(json.dumps({**payload, **result}, ensure_ascii=False, indent=2), encoding="utf-8")
    return out(result, 0 if not failed else 1)


def remove_empty_dirs(path: Path) -> None:
    if not path.is_dir():
        return
    for child in sorted(path.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if child.is_file() and child.name == ".gitkeep":
            continue
        if child.is_dir() and not any(child.iterdir()):
            child.rmdir()
    remaining = [p for p in path.rglob("*") if p.is_file() and p.name != ".gitkeep"]
    if not remaining:
        shutil.rmtree(path)


def apply_op(docs_root: Path, op: dict) -> None:
    kind = op["op"]
    path = docs_root / op["path"]
    dst = docs_root / op["dst"] if "dst" in op else None
    if kind == "mkdir":
        path.mkdir(parents=True, exist_ok=True)
        if path.parent.name in ("plans", "references"):
            (path / ".gitkeep").write_text("", encoding="utf-8")
    elif kind == "move":
        if not path.exists():
            return
        if dst.exists():
            raise DocsError(f"Destination exists: {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dst))
    elif kind == "merge":
        if not path.exists():
            return
        content = read(path).strip()
        existing = read(dst) if dst.exists() else ""
        header = f"## {op.get('header', 'Merged')}\n\n"
        if existing:
            new = existing.rstrip("\n") + "\n\n" + header + content + "\n"
        else:
            new = (header if op.get("always_header") else "") + content + "\n"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(new, encoding="utf-8")
        path.unlink()
    elif kind == "set-status":
        status_file = path / "status.md"
        text = read(status_file) if status_file.exists() else ""
        status_file.parent.mkdir(parents=True, exist_ok=True)
        status_file.write_text(set_status_text(text, op["status"]), encoding="utf-8")
    elif kind == "delete":
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    elif kind == "rmdir":
        remove_empty_dirs(path)
    elif kind == "prune":
        keep = {path / folder for folder in STATUS_FOLDERS.values()}
        for child in sorted((p for p in walk(path) if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            if child not in keep and not any(child.iterdir()):
                child.rmdir()
    elif kind == "write-managed":
        refresh_managed(docs_root)
        ensure_structure(docs_root)
    elif kind == "flag":
        return
    else:
        raise DocsError(f"Unknown op {kind}")


# ---------------------------------------------------------------- main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DOCS v2 helper. Prints JSON.")
    parser.add_argument("--repo-path", help="Repository root or DOCS root. Defaults to the current directory.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Create DOCS, or refresh help/ and missing folders of a v2 DOCS.")
    p.add_argument("--force-help", action="store_true", help="Refresh help/ even when the version matches.")
    p.add_argument("--no-pointer", action="store_true", help="Do not add the DOCS block to AGENTS.md/CLAUDE.md.")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("list", help="Plan names by status (cheap; read this before opening any plan).")
    p.add_argument("--subplans", action="store_true")
    p.add_argument("--active", action="store_true", help="Only draft, ready, running and blocked plans.")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("check", help="Validate invariants, stale references, leftovers.")
    p.add_argument("--stale-days", type=int, default=21)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("branches", help="Unmerged sddr/* and ap/* branches.")
    p.set_defaults(func=cmd_branches)

    p = sub.add_parser("status", help="Read-only: layout, active plans, pending branches. Use on entry.")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("new-sddr", help="Create an SDDR from templates.")
    p.add_argument("--name", required=True)
    p.add_argument("--title")
    p.add_argument("--status", choices=["draft", "ready"], default="draft")
    p.set_defaults(func=cmd_new_sddr)

    p = sub.add_parser("new-ap", help="Create an AP (in 01-draft) with optional subplans.")
    p.add_argument("--name", required=True)
    p.add_argument("--title")
    p.add_argument("--subplan", action="append", default=[])
    p.set_defaults(func=cmd_new_ap)

    p = sub.add_parser("new-subplan", help="Add a subplan to an existing AP.")
    p.add_argument("--ap", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--number", type=int)
    p.set_defaults(func=cmd_new_subplan)

    p = sub.add_parser("move", help="Change a plan status and move its folder accordingly.")
    p.add_argument("plan", help="slug, folder name, path, or <ap-slug>/<subplan>")
    p.add_argument("status", choices=list(STATUS_FOLDERS))
    p.set_defaults(func=cmd_move)

    p = sub.add_parser("recycle", help="Delete planning files of an executed plan (dry run unless --apply).")
    p.add_argument("plan")
    p.add_argument("--apply", action="store_true")
    p.set_defaults(func=cmd_recycle)

    p = sub.add_parser("migrate", help="Convert a legacy DOCS to v2 (dry run unless --apply).")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--out", help="Write the full manifest to this JSON file.")
    p.add_argument("--no-pointer", action="store_true")
    p.set_defaults(func=cmd_migrate)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except DocsError as exc:
        return out({"error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())
