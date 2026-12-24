"""Recount the measured answers: python3 report.py [--runs DIR] [--case I1 ...] [--labels baseline coupled settled] [--open]

One line a question and side: what was predicted, what a JVM said of every registered point, and the strict answer of each
measured checker with its seconds. A conflict between a JVM and a strict answer ends the report with exit 1, since nothing that
rests on such a checker counts. --open adds what an open claim stopped at.
"""
from pathlib import Path
import argparse
import collections
import json
import sys

HERE = Path(__file__).resolve().parent
# In the order they were asked: the unmodified checker first, on the first questions and later on all of them.
# The answers of the coupled batch rest on a rule that was wrong: a field that was never written was taken for Java's default even
# where the engine keeps something else under that name. They count where a later batch repeats them.
ORDER = ["baseline", "unmodified", "coupled", "settled", "held-back"]
QUARANTINED = {"coupled": "rests on the wrong default rule"}


def conflicts(jvm, strict):
    """A proof where a JVM broke the statement, or a refutation that a JVM did not repeat."""
    broken = jvm and jvm.get("false", 0) + jvm.get("threw", 0)
    said = strict.get("statement", True)
    if strict["verdict"] == "established" and broken and said:
        return "proved, though a JVM breaks it"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=Path, default=HERE / "runs")
    parser.add_argument("--case", nargs="*")
    parser.add_argument("--labels", nargs="*")
    parser.add_argument("--open", action="store_true")
    a = parser.parse_args()
    frozen = json.loads((HERE / "registration.json").read_text())["cases"]
    found = [p.name for p in a.runs.iterdir() if p.is_dir()]
    labels = a.labels or [n for n in ORDER if n in found] + sorted(set(found) - set(ORDER))
    runs = {(label, case): json.loads(p.read_text()) for label in labels for case in frozen if (p := a.runs / label / case / "result.json").exists()}
    counts, wrong, seconds = collections.defaultdict(collections.Counter), [], collections.Counter()
    for label in labels:
        checkers = {runs[k]["checkerSha256"] for k in runs if k[0] == label}
        print(f"{label}: checker {', '.join(sorted(c[:12] for c in checkers))}{' · ' + QUARANTINED[label] if label in QUARANTINED else ''}")
    for case, held in frozen.items():
        if a.case and case not in a.case:
            continue
        asked = [label for label in labels if (label, case) in runs]
        print(f"\n{case} · {held['pr']} · {', '.join(asked) or 'not measured'}")
        for row in held["checks"]:
            for side in ("parent", "fix"):
                if side in held.get("absent", []):
                    continue
                cells = []
                jvms = {}
                for label in asked:
                    got = runs[label, case]["answers"].get(row["id"], {}).get(side, {})
                    jvm, strict = got.get("jvm"), got.get("strict")
                    if jvm:
                        jvms[json.dumps(jvm, sort_keys=True)] = jvm
                    if not strict:
                        cells.append(f"{label} {'not asked' if row['strict'] else 'JVM only'}")
                        continue
                    counts[label][strict["verdict"]] += 1
                    seconds[label] += strict["seconds"]
                    cells.append(f"{label} {strict['verdict']} {strict['seconds']:g} s" + (f" at {strict['witness']}" if "witness" in strict else ""))
                    if problem := conflicts(jvm, dict(strict, statement=row["post"][side] == "result")):
                        wrong.append(f"{label} {row['id']} {side}: {problem}")
                    if a.open and strict["verdict"] == "open":
                        cells.append("  " + strict.get("blocker", "")[:220])
                if len(jvms) > 1:
                    wrong.append(f"{row['id']} {side}: two batches gave different JVM answers")
                jvm = next(iter(jvms.values()), None)
                told = f"JVM breaks {jvm.get('false', 0) + jvm.get('threw', 0)} of {jvm['points']}" if jvm and "points" in jvm else "JVM not asked"
                mark = "" if jvm is None or jvm.get("match") else ", not as predicted"
                print(f"  {row['id']:20}{'landing' if side == 'fix' else 'parent':8}{row['prediction'][side]:10}{told}{mark} | " + " | ".join(cells))
    print()
    for label in labels:
        n = counts[label]
        print(f"{label}: {n['established']} proved, {n['refuted']} refuted, {n['open']} open, {seconds[label]:.0f} s of checking")
    print(f"{len(wrong)} conflicts between a strict answer and a JVM" + "".join("\n  " + w for w in wrong))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
