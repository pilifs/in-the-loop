#!/usr/bin/env python3
"""Export the C2 cycle-decision contract, provider, manifest, and separate cases for external use.

Standard library only (Python 3.11+); zero repository imports. Pair with
`itl python --plugins DEST/python` from the minimal engine CLI to assemble an
external distribution outside this checkout.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BUNDLE_SCHEMA = "itl-orchestration-bundle/v1"
PROVIDER_ID = "core.cycle-decision"
INTERFACE_ID = "cycle-decision/v1"

SOURCES = {
    "contracts/cycle-decision.toml": "cycle-decision.toml",
    "providers/cycle_decision.py": "cycle_decision.py",
    "cases/cycle_cases.py": "cycle_cases.py",
}

COMPONENT_MANIFEST = (
    'schema = "itl-component/v1"\n'
    f'id = "{PROVIDER_ID}"\n'
    'version = "1.0.0"\n'
    'owner = "core"\n'
    f'provides = ["{INTERFACE_ID}"]\n'
    'public = ["cycle_decision.evaluate"]\n'
    'effects = ["read-observations"]\n'
)


def _checked_source(name: str) -> bytes:
    path = HERE / name
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError(f"missing or indirect bundle source: {name}")
    return path.read_bytes()


def _checked_target(root: Path, rel: str) -> Path:
    target = root / rel
    for parent in (root, *target.parents):
        if parent == root.parent:
            break
        if parent.is_symlink():
            raise ValueError(f"indirect bundle destination: {parent}")
    if target.is_symlink():
        raise ValueError(f"indirect bundle file: {rel}")
    return target


def export(destination: str | Path) -> dict:
    """Write the C2 bundle into DESTINATION and return its bundle.json inventory."""
    root = Path(destination)
    if root.is_symlink():
        raise ValueError(f"indirect bundle destination: {root}")
    payloads = {rel: _checked_source(src) for rel, src in SOURCES.items()}
    payloads["providers/component.toml"] = COMPONENT_MANIFEST.encode("utf-8")

    root.mkdir(parents=True, exist_ok=True)
    digests = {}
    for rel, raw in sorted(payloads.items()):
        target = _checked_target(root, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        digests[rel] = sha256(raw).hexdigest()

    manifest = {
        "schema": BUNDLE_SCHEMA,
        "id": PROVIDER_ID,
        "interface": INTERFACE_ID,
        "contract": "contracts/cycle-decision.toml",
        "manifest": "providers/component.toml",
        "runtime": "providers/cycle_decision.py",
        "cases": "cases/cycle_cases.py",
        "files": digests,
    }
    index = _checked_target(root, "bundle.json")
    index.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export the C2 cycle-decision distribution bundle.")
    parser.add_argument("destination", help="Directory to write contracts/, providers/, cases/, and bundle.json into.")
    args = parser.parse_args(argv)
    manifest = export(args.destination)
    print(f"Wrote {len(manifest['files'])} files to {args.destination} ({manifest['id']} · {manifest['interface']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
