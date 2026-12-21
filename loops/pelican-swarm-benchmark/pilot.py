"""Plan or run the three-vehicle synthetic pilot. Plan mode makes no calls."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys

from art import VEHICLES
from packet import dump
from providers import PROFILES, STOP_ERRORS

HERE = Path(__file__).resolve().parent


def schedule(root, profile, size, workers, pairs, kit, binary, judge):
    """Issue the same ceiling across all three workflows. Freeze all entries before judging."""
    productions, panels = [], []
    for vehicle in VEHICLES:
        for start in range(1, 4):
            block = f"{vehicle}-{start}"
            for workflow in ("solo", "portfolio", "swarm"):
                name = block + "-" + workflow
                productions.append(dict(name=name, command=[
                    "press.py", "run", "--output", str(root / name), "--kit", str(kit), "--itl", binary,
                    "--workflow", workflow, "--profile", profile, "--size", str(size),
                    "--workers", str(workers), "--credits", str(size + max(4, size//10)),
                    "--vehicle", vehicle, "--start", str(start), "--deadline", "600"]))
                if workflow != "swarm":
                    match = block + "-vs-" + workflow
                    first = block + "-swarm"
                    panels.append(dict(name=match, needs=[first, name], command=[
                        "panel.py", str(root / first), str(root / name), str(root / match),
                        "--judge", judge, "--pairs", str(pairs), "--workers", str(workers),
                        "--seed", str(42 + len(panels)), "--deadline", "600"]))
    return productions + panels


def conduct(root, steps):
    if root.resolve().is_relative_to(HERE.parents[1]):
        raise ValueError("choose a new directory outside the checkout")
    root.mkdir(mode=0o700)
    dump(root / "schedule.json", steps)
    outcomes = {}
    for step in steps:
        if any(outcomes[dep] != "complete" for dep in step.get("needs", [])):
            status = "unpaired"
        else:
            script, *args = step["command"]
            result = subprocess.run([sys.executable, str(HERE / script), *args])
            record = root / step["name"] / "run.json"
            status = json.loads(record.read_bytes())["status"] if record.is_file() else "failed"
            if status != "partial" and (result.returncode or status != "complete"):
                status = "failed"
        outcomes[step["name"]] = status
        dump(root / "outcomes.json", outcomes)
        if status in ("failed", "partial"):
            events = root / step["name"] / "events.jsonl"
            if events.exists() and any(json.loads(line).get("error") in STOP_ERRORS
                                       for line in events.read_text().splitlines()):
                break
    return sum(s == "complete" for s in outcomes.values()) == len(steps)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--itl", default="itl")
    parser.add_argument("--profile", choices=PROFILES, default="mixed")
    parser.add_argument("--size", type=int, choices=(10, 100), default=10)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--pairs", type=int, default=10)
    parser.add_argument("--judge", choices=("claude", "codex", "agy"), default="codex")
    args = parser.parse_args()
    if not 1 <= args.workers <= 64 or args.pairs < 1:
        parser.error("need 1–64 workers and positive pairs")
    steps = schedule(args.directory, args.profile, args.size, args.workers, args.pairs,
                     args.kit, args.itl, args.judge)
    if args.action == "plan":
        print(json.dumps(steps, indent=2))
    else:
        try:
            raise SystemExit(0 if conduct(args.directory, steps) else 1)
        except (OSError, ValueError) as error:
            parser.error(str(error))
