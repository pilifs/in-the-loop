"""python3 -m factory.campaign_rehearsal [results FOLDER | show NAME | example NAME | judge NAME FILE | compare]

Lists the scenarios and which of them have run, shows one, tells its invented good run as facts, judges the facts in a file, or
compares the invented runs of one objective in a campaign and under ordinary Pairs. Everything happens in a temporary folder.
No campaign, message, queue or line is touched."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

from . import examples, facts, objective, scenarios


def told(name):
    with tempfile.TemporaryDirectory(prefix="campaign-rehearsal-") as folder:
        return examples.example(name, objective.Repository(folder))


def results(folder=None):
    """One line for each scenario. FOLDER holds the kept report of each one that has run, as NAME.json. Its facts are judged again."""
    for name, one in scenarios.SCENARIOS.items():
        kept = Path(folder) / f"{name}.json" if folder else None
        said, state = json.loads(kept.read_bytes()) if kept and kept.exists() else None, "not run"
        if said:
            again = scenarios.report(name, said["facts"], **{key: said[key] for key in ("at", "versions", "stand_ins")})
            same = json.loads(json.dumps(again)) == said
            state = f"{said['at']}  " + ("demonstrated" if again["demonstrates"] else again["verdict"] + ", no demonstration") if same else "unusable, the file says something else than its facts do for this scenario"
            said = again if same else None
        print(f"{name:22}{state:12}  {one.title}")
        for gap in said["gaps"] if said else ():
            print(f"{'':22}- {gap}")
    return 0


def show(name):
    one = scenarios.SCENARIOS[name]
    print(f"{name} · {one.title}")
    for campaign, pairs in one.campaigns.items():
        print(f"  {campaign}: {', '.join(pairs)}")
    if one.ordinary:
        print(f"  ordinary work: {', '.join(one.ordinary)}")
    print()
    for number, (step, parts) in enumerate(one.steps, 1):
        print(f"  {number}. {step} ({parts})")
    print("\nHas to be seen")
    for text in one.sees:
        print(f"  - {text}")


def judge(name, file):
    result = scenarios.judge(name, json.loads(Path(file).read_bytes()))
    print(f"{name}: {result['verdict']}")
    for text, (word, why) in result["sees"].items():
        print(f"  {word:12}{text}" + (f" · {why}" if why else ""))
    for why in result["broken"]:
        print(f"  never allowed · {why}")
    for why in result["gaps"]:
        print(f"  open · {why}")
    return 0 if result["verdict"] == scenarios.SHOWN else 1


def compare():
    campaign, ordinary = facts.counts(told("five-pairs")), facts.counts(told("ordinary"))
    print(f"{'Invented runs, no result':48}{'campaign':>10}{'ordinary':>10}")
    for name, value in campaign.items():
        rows = [(f"{name}: {what}", value.get(what, 0), ordinary[name].get(what, 0)) for what in sorted({*value, *ordinary[name]})] if isinstance(value, dict) else [(name, value, ordinary[name])]
        for text, one, other in rows:
            print(f"{text:48}{'unknown' if one is None else one:>10}{'unknown' if other is None else other:>10}")


def main(words):
    if not words or words[0] == "results" and len(words) == 2:
        return results(*words[1:])
    if words[0] == "compare" and len(words) == 1:
        compare()
    elif len(words) > 1 and words[1] in scenarios.SCENARIOS and (words[0], len(words)) in (("show", 2), ("example", 2), ("judge", 3)):
        if words[0] == "judge":
            return judge(*words[1:])
        print(json.dumps(told(words[1]), indent=1)) if words[0] == "example" else show(words[1])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
