#!/usr/bin/env python3
"""A person's local preview and exact disclosure decisions. No network or filing."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from factory.base import person
import publication_guard


def run(root, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "history", "hold", "keep", "coordinate", "release", "withdraw"))
    parser.add_argument("unit", nargs="?")
    parser.add_argument("--generation", type=int)
    parser.add_argument("--reason")
    parser.add_argument("--follow-up", help="private reminder date, YYYY-MM-DD")
    parser.add_argument("--to", type=Path, help="new private directory outside the workspaces")
    args = parser.parse_args(argv)
    if not person.at_terminal():
        raise ValueError("disclosure requires a person at their own terminal")
    guard = publication_guard.current(root)
    if not guard:
        raise ValueError("no protected authority here")
    if args.action == "history":
        return [r for r in guard.history() if not args.unit or args.unit == r["unit"]]
    record = next((r for r in guard.worklist() if r["unit"] == args.unit), None)
    if not record:
        raise ValueError("select an exact unit from review_candidates.py worklist --disclosure")
    if args.action == "preview":
        if args.to:
            folder = args.to.resolve()
            if any((p / ".git").exists() or (p / ".jj").exists() for p in [folder, *folder.parents]):
                raise ValueError("choose a new local folder outside any checkout")
            files = guard.inspect(args.unit)
            folder.mkdir(mode=0o700)
            for name, content in files.items():
                path = (folder / name).resolve()
                if not path.is_relative_to(folder):
                    raise ValueError("preview member leaves destination folder")
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(content)
        return record
    if not args.reason or args.generation is None:
        raise ValueError("supply --reason and --generation from the selected preview")
    guard.decide(args.unit, args.action, generation=args.generation, reason=args.reason,
                 follow_up=args.follow_up)
    return {"action": args.action, "unit": args.unit, "delivery": "private decision recorded"}


if __name__ == "__main__":
    try:
        print(json.dumps(run(Path.cwd(), sys.argv[1:]), indent=2))
    except (ValueError, OSError) as e:
        sys.exit(str(e))
