"""For tests that build a small checkout from a few real tools: the code those tools import from here."""
from pathlib import Path
import shutil

from .base import area_map, layout

ROOT = Path(__file__).resolve().parents[1]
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
    package = root / layout.planned("factory/base")
    required = set()
    for source in (root / "factory/base").glob("*.py"):
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"missing or indirect base source: {source.relative_to(root)}")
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


def bring(root) -> None:
    """Copy this package into ROOT, and what lets the older folders there import it."""
    sources = [*base_sources(ROOT), *runtime_sources(ROOT)]
    for folder in ("factory", "llm-dlc/tools/factory", "jobs/factory"):
        if (Path(root) / folder).parent.is_dir():
            shutil.copytree(ROOT / folder, Path(root) / folder, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    for source in sources:
        target = Path(root) / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
