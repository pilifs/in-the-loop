"""Recount the measured answers: python3 report.py [--runs DIR] [--case I1 ...] [--labels baseline settled ...] [--open] [--page FILE]

One line a question and side: what was predicted, what a JVM said of every registered point, and the strict answer of each
measured checker with its seconds. A conflict between a JVM and a strict answer ends the report with exit 1, since nothing that
rests on such a checker counts. --open adds what an open claim stopped at. --page writes the tables of a results page, between
`<!-- results:CASE -->` and `<!-- end -->`: the unmodified checker's answer beside the newest one.
"""
from pathlib import Path
import argparse
import collections
import json
import re
import sys

HERE = Path(__file__).resolve().parent
# In the order they were asked: the unmodified checker first, on the first questions and later on all of them.
# The answers of the coupled batch rest on a rule that was wrong: a field that was never written was taken for Java's default even
# where the engine keeps something else under that name. They count where a later batch repeats them.
ORDER = ["baseline", "unmodified", "coupled", "settled", "held-back"]
QUARANTINED = {"coupled": "rests on the wrong default rule"}


def conflicts(jvm, strict, side, opposite):
    """What a JVM and a strict answer disagree on: a proof that a registered point breaks, or a refutation that a JVM does not repeat
    at the input it names. Where the opposite of the rule is asked (a control on a side that follows the wrong rule), a point breaks
    the statement by making the rule true.
    """
    def breaks(points):
        failed = points.get("false", 0) + points.get("threw", 0)
        return points["points"] - failed if opposite else failed

    if strict["verdict"] == "established" and jvm and "points" in jvm and breaks(jvm):
        return "proved, though a JVM breaks it"
    if strict["verdict"] == "refuted":
        replay = strict.get("replayed", {}).get(side)
        if not replay or not replay.get("points"):
            return "refuted at an input that no JVM was asked"
        if not breaks(replay):
            return "refuted at an input where a JVM finds it true"
    return None


def barrier(text):
    """What an open claim stopped at, in a few words."""
    if found := re.search(r"\(--gaps strict\): [\w-]+:([\w.$]+)\.(<?\w+>?)\(", text):
        owner, method = found.group(1).split(".")[-1], found.group(2)
        return {"<clinit>": f"initializer of `{owner}`", "<init>": f"constructor of `{owner}`"}.get(method, f"`{owner}.{method}`")
    if found := re.search(r"not fully unwound with --unwind \d+ \((?:[\w$]+\.)*([\w$]+\.<?\w+>?) at pc", text):
        return f"a loop in `{found.group(1)}`"
    if "does not reproduce" in text:
        return "a candidate that no run repeats"
    if "requires an independent JVM observation" in text:
        return "a candidate that needs a JVM"
    return "time" if "time limit" in text else text.split("(")[0].strip()[:80]


def told(strict):
    if not strict:
        return "not asked"
    if strict["verdict"] == "open":
        return f"open: {barrier(strict.get('blocker', ''))}"
    said = {"established": "proved", "refuted": "refuted"}[strict["verdict"]]
    return f"{said}, {strict['seconds']:.2g} s" if strict["seconds"] < 10 else f"{said}, {strict['seconds']:.0f} s"


def table(case, held, runs, labels):
    """The questions of a case, one row each: a JVM's count, then the unmodified checker's answer and the newest one on each side."""
    before = [n for n in ("unmodified", "baseline") if n in labels]
    now = [n for n in reversed(labels) if n not in ("unmodified", "baseline") and n not in QUARANTINED]

    def strict(names, row, side):
        return next((s for n in names if (n, case) in runs and (s := runs[n, case]["answers"].get(row, {}).get(side, {}).get("strict"))), None)

    def jvm(row, side):
        found = next((j for n in now + before if (n, case) in runs and (j := runs[n, case]["answers"].get(row, {}).get(side, {}).get("jvm")) and "points" in j), None)
        return None if found is None else (found["false"] + found["threw"], found["points"])

    lines = ["| ID | What is asked | A JVM breaks | Parent, before | Parent, now | Landing, before | Landing, now |", "|---|---|---|---|---|---|---|"]
    for row in held["checks"]:
        sides = [side for side in ("parent", "fix") if side not in held.get("absent", [])]
        seen = {side: jvm(row["id"], side) for side in sides}
        points = {f"{n[1]:,}" for n in seen.values() if n}
        counts = " and ".join(f"{n[0]:,}" if n else "?" for n in seen.values()) + f" of {', '.join(sorted(points))}" if points else "not asked"
        cells = []
        for side in ("parent", "fix"):
            if side not in sides:
                cells += ["no such code"] * 2
            elif not row["strict"]:
                cells += ["JVM only"] * 2
            else:
                got = strict(now, row["id"], side)
                wrong = got and got["verdict"] != "open" and row["prediction"][side] != {"established": "establish", "refuted": "refute"}[got["verdict"]]
                asked = " The opposite was asked." if row["post"][side] != "result" else ""
                cells += [told(strict(before, row["id"], side)), told(got) + ("." if asked else "") + asked + (" (not as predicted)" if wrong else "")]
        lines.append(f"| {row['id']} | {row['what']} | {counts} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=Path, default=HERE / "runs")
    parser.add_argument("--case", nargs="*")
    parser.add_argument("--labels", nargs="*")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--page", type=Path)
    a = parser.parse_args()
    frozen = json.loads((HERE / "registration.json").read_text())["cases"]
    found = [p.name for p in a.runs.iterdir() if p.is_dir()]
    labels = a.labels or [n for n in ORDER if n in found] + sorted(set(found) - set(ORDER))
    runs = {(label, case): json.loads(p.read_text()) for label in labels for case in frozen if (p := a.runs / label / case / "result.json").exists()}
    if a.page:
        page = a.page.read_text()
        for case, held in frozen.items():
            begin = f"<!-- results:{case} -->"
            page, n = re.subn(re.escape(begin) + r".*?<!-- end -->", lambda _: f"{begin}\n\n{table(case, held, runs, labels)}\n\n<!-- end -->", page, flags=re.S)
            if n != 1:
                sys.exit(f"{a.page} has {n} places for the results of {case}")
        a.page.write_text(page)
        return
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
                    if problem := conflicts(jvm, strict, side, row["post"][side] != "result"):
                        wrong.append(f"{label} {row['id']} {side}: {problem}")
                    if a.open and strict["verdict"] == "open":
                        cells.append("  " + strict.get("blocker", "")[:220])
                if len(jvms) > 1:
                    wrong.append(f"{row['id']} {side}: two batches gave different JVM answers")
                jvm = next(iter(jvms.values()), None)
                told = f"JVM breaks {jvm.get('false', 0) + jvm.get('threw', 0)} of {jvm['points']}" if jvm and "points" in jvm else "JVM not asked"
                mark = ("" if jvm is None or jvm.get("match") else ", not as predicted") + (", the opposite asked" if row["post"][side] != "result" else "")
                print(f"  {row['id']:20}{'landing' if side == 'fix' else 'parent':8}{row['prediction'][side]:10}{told}{mark} | " + " | ".join(cells))
    print()
    for label in (n for n in labels if counts[n]):
        n = counts[label]
        print(f"{label}: {n['established']} proved, {n['refuted']} refuted, {n['open']} open, {seconds[label]:.0f} s of checking")
    print(f"{len(wrong)} conflicts between a strict answer and a JVM" + "".join("\n  " + w for w in wrong))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
