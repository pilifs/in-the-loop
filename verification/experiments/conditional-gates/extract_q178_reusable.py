#!/usr/bin/env python3
"""Deterministically extract the general reusable Lean sections of Q140 and Q178 for Q202.

Registered as the `lean-kernel-recipe/v1` `"generator"` for `CycleGraphEquiv` and `GateClauseEquiv`
in `conditional-gates.lean-recipe.json` (verified by `lib/python/lean_kernel.py` against exact
SHA-256 pins of this script and the unmodified upstream Q140/Q178 `.lean` files), allowing
`ConditionalGates` and downstream layout applications to reuse Q140's `IdxTrie`/`PosTrie` lemmas
and Q178's `Valuation`/`Clause`/`evalCnf`/`gate_clause_templates_sound_and_complete`/
`eager_clauses_characterize_graph` theorems without recompiling Q114/Q140/Q178's concrete
802-variable `Blaster::cycled` tables on every new graph check.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

CYCLE_GRAPH_REL = "verification/experiments/cycle-graph/CycleGraphEquiv.lean"
GATE_CLAUSE_REL = "verification/experiments/gate-clauses/GateClauseEquiv.lean"

CYCLE_GRAPH_MARKER = "theorem offset0_and_offsetMax_dags_identical :"
GATE_CLAUSE_MARKER = "/-! ## 4. Concrete applications"


def resolve_root() -> Path:
    cwd = Path.cwd()
    if (cwd / CYCLE_GRAPH_REL).is_file() and (cwd / GATE_CLAUSE_REL).is_file():
        return cwd
    return Path(__file__).resolve().parents[2]


def extract_module_text(module_name: str, root: Path | None = None) -> str:
    base = root if root is not None else resolve_root()
    if module_name == "CycleGraphEquiv":
        src = (base / CYCLE_GRAPH_REL).read_text(encoding="utf-8")
        if CYCLE_GRAPH_MARKER not in src:
            raise ValueError(f"missing reusable boundary marker in {CYCLE_GRAPH_REL}")
        prefix = src.split(CYCLE_GRAPH_MARKER, 1)[0]
        return (
            prefix.replace("import ExportedBridge\n", "", 1)
            .replace("open CycleEncoding ExportedBridge", "open CycleEncoding", 1)
            .rstrip()
            + "\n\nend CycleGraphEquiv\n"
        )
    if module_name == "GateClauseEquiv":
        src = (base / GATE_CLAUSE_REL).read_text(encoding="utf-8")
        if GATE_CLAUSE_MARKER not in src:
            raise ValueError(f"missing reusable boundary marker in {GATE_CLAUSE_REL}")
        prefix = src.split(GATE_CLAUSE_MARKER, 1)[0]
        return (
            prefix.replace("import ExportedBridge\n", "", 1)
            .replace(
                "open CycleEncoding ExportedBridge CycleGraphEquiv",
                "open CycleEncoding CycleGraphEquiv",
                1,
            )
            .rstrip()
            + "\n\nend GateClauseEquiv\n"
        )
    raise ValueError(f"unsupported module {module_name!r}")


def extract_module_bytes(module_name: str, root: Path | None = None) -> bytes:
    return extract_module_text(module_name, root=root).encode("utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--module",
        required=True,
        choices=("CycleGraphEquiv", "GateClauseEquiv"),
        help="Upstream module whose reusable general section to emit on stdout.",
    )
    args = ap.parse_args()
    sys.stdout.buffer.write(extract_module_bytes(args.module))


if __name__ == "__main__":
    main()
