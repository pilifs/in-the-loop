"""For tests that build a small checkout from a few real tools: the code those tools import from here."""
import os
from pathlib import Path
import shutil

from .base import area_map, layout

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ("planning/briefs", "planning/intake")    # code of factory/briefs that the old names there lead to
PARTS = ("build/orchestration", "build/landing", "build/observability", "build/publication")    # with the schemas and event kinds beside the code
RUNTIME_FILES = ("core/orchestration/cycle_decision.py",)


def runtime_sources(root):
    """Runtime files outside factory/ that copied tools or scripts load directly."""
    sources = []
    for rel in RUNTIME_FILES:
        path = root / rel
        if not path.exists() and not path.is_symlink():
            continue
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"missing or indirect runtime source: {rel}")
        sources.append(path)
    return sources


def base_sources(root):
    """The first moved package, without adjacent build outputs. Validate before starting a copy."""
    return package_sources(root, "factory/base", (root / "factory/base").glob("*.py"))


def package_sources(root, old, forwards):
    """Include each local implementation once, with the initializers needed to import it."""
    package = root / layout.planned(old)
    required = set()
    for source in forwards:
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"missing or indirect source: {source.relative_to(root)}")
        with source.open() as stream:
            header = stream.readline()
            if header.startswith("#!"):
                header = stream.readline()
        if target := area_map.MOVED.match(header):
            required.add(root / (target[1] + ".py"))
    if not required and not (package / "__init__.py").exists():
        return []
    initializer = package.parent / "__init__.py"
    required.update((initializer, package / "__init__.py"))
    sources = {initializer, *(p for p in package.glob("*.py") if not p.name.startswith("test_"))}
    for path in sorted(sources | required):
        if path not in sources or path.resolve() != path or not path.is_file():
            raise ValueError(f"missing or indirect build source: {path.relative_to(root)}")
    return sorted(sources)


def place(source, target) -> None:
    """Copy one file. One that is started by its path alone stays a program."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if os.access(source, os.X_OK):
        shutil.copymode(source, target)


def bring(root) -> None:
    """Copy this package into ROOT, and what lets the older folders there import it."""
    support = [p for p in (ROOT / "factory").glob("*.py") if (layout.planned(f"factory/{p.name}") or "").startswith("build/commands/")]
    commands = package_sources(ROOT, "factory/commands", [*support, *(ROOT / "factory/commands").glob("*.py")])
    sources = sorted(set(base_sources(ROOT) + commands))
    entry = ROOT / "build/__main__.py"
    if entry.exists() or entry.is_symlink():
        if entry.resolve() != entry or not entry.is_file():
            raise ValueError("missing or indirect build entry point")
        sources.append(entry)
    # The decisions used to come along with the factory tree. Copy only their records.
    rules = ROOT / layout.planned("factory/deprecations")
    for rule in sorted(rules.glob("*.json")):
        if rule.resolve() != rule or not rule.is_file():
            raise ValueError(f"missing or indirect rule: {rule.relative_to(ROOT)}")
        sources.append(rule)
    sources.extend(p for place in PLANNING for p in (ROOT / place).glob("*.py") if not p.name.startswith("test_"))
    sources.extend(p for part in PARTS for p in sorted((ROOT / part).rglob("*")) if p.suffix in (".py", ".json", ".toml", ".mjs") and not p.name.startswith("test_"))
    sources.extend(runtime_sources(ROOT))
    for folder in ("factory", "llm-dlc/tools/factory", "jobs/factory"):
        if (Path(root) / folder).parent.is_dir():
            shutil.copytree(ROOT / folder, Path(root) / folder, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    for source in sources:
        target = Path(root) / source.relative_to(ROOT)
        place(source, target)
