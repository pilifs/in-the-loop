#!/usr/bin/env python3
"""Deterministic generator for attempt-local same-basename `Check.lean` wrapper modules."""
from __future__ import annotations

import sys

MODULES = {
    "frame-induction": (
        "import FrameInduction\n"
        "\n"
        "namespace AttemptCheck\n"
        "open FrameInduction\n"
        "\n"
        "/-- Attempt-local entry wrapper for Lucene FrameInduction (same basename Check.lean as H4). -/\n"
        "def sampleEntry : Entry := ⟨(0x01020304 : Word), (0x0000007f : Word)⟩\n"
        "\n"
        "theorem sampleRoundTrip : readEntry false false (emit false false sampleEntry ++ []) = some (sampleEntry, []) :=\n"
        "  record_suffix false false false sampleEntry []\n"
        "end AttemptCheck\n"
    ),
    "seed-128": (
        "import Seed128\n"
        "\n"
        "namespace AttemptCheck\n"
        "open Seed128\n"
        "\n"
        "/-- Attempt-local entry wrapper for Commons Codec Seed128 (same basename Check.lean as H3). -/\n"
        "def sampleSeed : BitVec 32 := (0xffffffff : BitVec 32)\n"
        "\n"
        "theorem sampleSeedBoundary :\n"
        "    output [] (0, 0) 0 (sampleSeed.signExtend 64) = output [] (0, 0) 0 (sampleSeed.zeroExtend 64) ↔\n"
        "    sampleSeed.msb = false :=\n"
        "  signed_seed_boundary [] (0, 0) 0 sampleSeed\n"
        "end AttemptCheck\n"
    ),
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in MODULES:
        raise SystemExit(f"usage: {sys.argv[0]} {'|'.join(sorted(MODULES))}")
    sys.stdout.write(MODULES[sys.argv[1]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
