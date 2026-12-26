"""Recount the measured answers: python3 report.py [--runs DIR] [--case I1 ...] [--labels baseline settled ...] [--open] [--page FILE]

One line a question and side: what was predicted, what a JVM said of every registered point, and the strict answer of each
measured checker with its seconds. Incomplete JVM measurements and conflicts across the selected batches exit 1 and leave
the page unchanged. --open adds what an open claim stopped at. --page writes the tables of a results page, between
`<!-- results:CASE -->` and `<!-- end -->`: the unmodified checker's answer beside the newest one, for the held-back set its first
answer beside the newest one, for the third set the classes against the laws (`<!-- results:laws -->`), for the unseen one the classes
against the laws that succeed them (`<!-- results:unseen -->`), for both the laws of a text of any length (`<!-- results:any-length -->`),
and for buffers the questions of short texts (`<!-- results:buffers -->`) and those of any (`<!-- results:any-buffer -->`).
For a combined merged batch, refresh only the published law rows. Check every registered side before changing the page.
"""
from pathlib import Path
import argparse
import collections
import json
import re
import sys

from sweep_results import complete, repeats

HERE = Path(__file__).resolve().parent
# In the order they were asked: the unmodified checker first, on the first questions and later on all of them.
# The coupled checker could apply Java's default to synthetic state. Keep its answers for comparison.
# Only the later repetitions count in the tables.
ORDER = ["baseline", "unmodified", "coupled", "settled", "held-back", "renewed", "related", "unmodified-laws", "laws", "related-laws",
         "unmodified-unseen-laws", "unseen-laws", "any-length", "any-length-laws", "buffers", "buffers-laws", "paced-laws", "heap-only", "review-heap"]
QUARANTINED = {
    "coupled": "predates the field default fix",
    "heap-only": "diagnostic with the earlier implicit UTF-8 default",
}


def conflicts(jvm, strict, side, opposite):
    """What a JVM and a strict answer disagree on: a proof that a registered point breaks, or a refutation that a JVM does not repeat
    at the input it names. Where the opposite of the rule is asked (a control on a side that follows the wrong rule), a point breaks
    the statement by making the rule true.
    """
    def breaks(points):
        # An exception violates either assertion. Only a normal false result satisfies !result.
        return points["points"] - points["false"] if opposite else points["false"] + points["threw"]

    if strict["verdict"] == "established" and jvm and "points" in jvm and breaks(jvm):
        return "proved, though a JVM breaks it"
    if strict["verdict"] == "refuted":
        replay = strict.get("replayed", {}).get(side)
        if not repeats(replay, opposite):
            return "refuted without a matching single-point JVM replay"
    return None


def compare(row, side, answers):
    """Check every strict answer, including a checker-only batch, against the same registered JVM points."""
    problems, jvms = [], {}
    for label, got in answers.items():
        if "jvm" in got:
            found = got["jvm"]
            if complete(found, row["points"]):
                jvms[json.dumps(found, sort_keys=True)] = found
            else:
                problems.append(f"{label} {row['id']} {side}: incomplete JVM measurement")
    if len(jvms) > 1:
        problems.append(f"{row['id']} {side}: two batches gave different JVM answers")
    jvm = next(iter(jvms.values()), None)
    proofs, replays = [], []
    for label, got in answers.items():
        if "strict" not in got:
            continue
        strict = got["strict"]
        if problem := conflicts(jvm, strict, side, row["post"][side] != "result"):
            problems.append(f"{label} {row['id']} {side}: {problem}")
        elif strict["verdict"] == "established":
            proofs.append(label)
        elif strict["verdict"] == "refuted":
            replays.append(label)
    if proofs and replays:
        problems.append(f"{row['id']} {side}: proved in {', '.join(proofs)}, but a JVM repeated a counterexample in {', '.join(replays)}")
    return jvm, problems


def barrier(text):
    """What an open claim stopped at, in a few words."""
    if found := re.search(r"\(--gaps strict\): [\w-]+:([\w.$]+)\.(<?\w+>?)\(", text):
        owner, method = found.group(1).split(".")[-1], found.group(2)
        return {"<clinit>": f"initializer of `{owner}`", "<init>": f"constructor of `{owner}`"}.get(method, f"`{owner}.{method}`")
    if found := re.search(r"not fully unwound with --unwind \d+ \((?:[\w$]+\.)*([\w$]+\.<?\w+>?) at pc", text):
        return f"a loop in `{found.group(1)}`"
    if "exhausted at --unwind" in text:
        named = [".".join(n.split(".")[-2:]) for n in dict.fromkeys(re.findall(r"([\w.$]+\.<?\w+>?) \(line", text))]
        return f"a loop in `{named[0]}`" if len(named) == 1 else "the loops in " + ", ".join(f"`{n}`" for n in named)
    if "none whose arrays have" in text:
        return "a counterexample too long to write down"
    if found := re.search(r"reads static field ([\w.$]+)\.([\w$]+) from", text):
        return f"the static field `{found.group(1).split('.')[-1]}.{found.group(2)}`"
    if "String.format made" in text:
        return "a text that `String.format` made"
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
    """The questions of a case, one row each: a JVM's count, then an earlier answer and the newest one on each side. Earlier is the
    unmodified checker's. Of a held-back case it is the first answer, by a checker that no work on that case had touched."""
    first = held.get("role") == "transfer" and any((n, case) in runs for n in labels if n not in ("unmodified", "baseline", "held-back"))
    before = [n for n in (["held-back"] if first else ["unmodified", "baseline"]) if n in labels]
    now = [n for n in reversed(labels) if n not in ("unmodified", "baseline", *before) and n not in QUARANTINED]

    def strict(names, row, side):
        return next((s for n in names if (n, case) in runs and (s := runs[n, case]["answers"].get(row, {}).get(side, {}).get("strict"))), None)

    def jvm(row, side):
        found = next((j for n in now + before if (n, case) in runs and (j := runs[n, case]["answers"].get(row, {}).get(side, {}).get("jvm")) and "points" in j), None)
        return None if found is None else (found["false"] + found["threw"], found["points"])

    then = "first" if first else "before"
    lines = [f"| ID | What is asked | A JVM breaks | Parent, {then} | Parent, now | Landing, {then} | Landing, now |", "|---|---|---|---|---|---|---|"]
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


ACROSS = {"skips": "Skip", "empties": "Read of none", "slices": "Read of some", "resets": "Reset to a mark", "unmarked": "Reset without a mark", "history": "Any history"}
SEATS = {"seeks": "Seek", "refuses": "Negative place", "cuts": "Cut", "writes": "Write", "history": "Any history"}


FAR = ", any length"


def combined(label):
    return label == "merged" or label.startswith("merged-")


def require_combined(frozen, runs, label):
    """An incomplete rerun must not be filled in with older results when writing a page."""
    for case, held in frozen.items():
        answers = runs.get((label, case), {}).get("answers", {})
        for row in held["checks"]:
            for side in ("parent", "fix"):
                if side in held.get("absent", []):
                    continue
                got = answers.get(row["id"], {}).get(side, {})
                if not got.get("jvm") or bool(got.get("strict")) != row["strict"]:
                    raise ValueError(f"incomplete {label} batch. The results page is unchanged")


def refresh_laws(previous, measured):
    """Preserve the page's choice of rows. A rerun can replace results without expanding publication."""
    def key(line):
        # The two formats start with library and class, or ID and class.
        return tuple(line.split("|", 3)[1:3]) if line.startswith("| ") else None

    shown = collections.Counter(k for line in previous.splitlines() if (k := key(line)))
    rows = []
    for line in measured.splitlines():
        k = key(line)
        if k is not None:
            if not shown[k]:
                continue
            shown[k] -= 1
        rows.append(line)
    if not shown or any(shown.values()):
        raise ValueError("cannot match the published law rows to this measurement")
    def shape(lines):
        return [(key(line), line.count("|")) for line in lines if key(line)]
    if shape(previous.splitlines()) != shape(rows):
        raise ValueError("published law columns or row order changed")
    return "\n".join(rows)


def laws(frozen, runs, labels, first, sets, far=False):
    """The classes that the laws were asked of, one row each: the newest strict answer, whether the first one was open, and on how many of
    the points a JVM breaks the law. `far` picks the rows that put no bound on the text, and leaves out the others."""
    found, beside = {}, []
    # A merged batch asks both cases and laws. Keep the earlier law sets for comparison.
    now = [n for n in reversed(labels) if n not in QUARANTINED and not n.startswith("unmodified")
           and (n.endswith("laws") or combined(n))]
    for case, held in frozen.items():
        for row in held["checks"] if held.get("role") == "law" and held.get("set") in sets else []:
            if far != row["law"].endswith(FAR):
                continue
            answers = {n: got for n in now if (got := runs.get((n, case), {}).get("answers", {}).get(row["id"], {}).get("fix"))}
            jvm = next((got["jvm"] for got in answers.values() if "points" in got.get("jvm", {})), None)
            strict = next((got["strict"] for got in answers.values() if "strict" in got), None)
            broken = f"{jvm['false'] + jvm['threw']:,} of {jvm['points']:,}" if jvm else "not asked"
            answer = told(strict)
            if strict and strict["verdict"] != "open":
                if row["prediction"]["fix"] != {"established": "establish", "refuted": "refute"}[strict["verdict"]]:
                    answer += " (not as predicted)"
                if answers.get(first, {}).get("strict", {}).get("verdict") == "open":
                    answer += ", open at first"
            library = row.get("library") or {"L1": "Commons IO", "L2": "fastutil", "L3": "Avro", "L4": "Spring"}.get(case, "")
            kinds, law = "channels" if "channel-" in row["id"] else "streams", row["law"].removesuffix(FAR)
            if law in (SEATS if kinds == "channels" else ACROSS) and row["stream"] != "controls":
                cell = answer if broken.startswith(("0 of", "not")) else f"{answer}. A JVM breaks {broken}"
                found.setdefault(kinds, {}).setdefault(("JDK" if row["stream"].startswith("java.") else library, row["stream"]), {})[law] = cell
            else:
                beside.append(f"| {row['id']} | {row['stream']} | {row['what']} | {broken} | {answer} |")
    lines = []
    for kinds, streams in found.items():
        columns = {k: v for k, v in (SEATS if kinds == "channels" else ACROSS).items() if any(k in cells for cells in streams.values())}
        lines += ["| Library | Class | " + " | ".join(columns.values()) + " |", "|---|---|" + "---|" * len(columns)]
        lines += [f"| {library} | {stream} | " + " | ".join(cells.get(kind, "") for kind in columns) + " |" for (library, stream), cells in streams.items()]
        lines.append("")
    return "\n".join([*lines, "| ID | Class | What else is asked | A JVM breaks | The checker |", "|---|---|---|---|---|", *beside])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=Path, default=HERE / "runs")
    parser.add_argument("--case", nargs="*")
    parser.add_argument("--labels", nargs="*")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--page", type=Path)
    a = parser.parse_args()
    frozen = json.loads((HERE / "registration.json").read_text())["cases"]
    if not a.runs.is_dir():
        parser.error(f"no measurements in {a.runs}. Use --runs DIR with the collected job outputs")
    found = [p.name for p in a.runs.iterdir() if p.is_dir()]
    labels = a.labels or [n for n in ORDER if n in found] + sorted(set(found) - set(ORDER))
    runs = {(label, case): json.loads(p.read_text()) for label in labels for case in frozen if (p := a.runs / label / case / "result.json").exists()}
    if not runs:
        parser.error("no measured cases for the selected batches")
    wrong, observed = [], {}
    for case, held in frozen.items():
        if not a.page and a.case and case not in a.case:
            continue
        for row in held["checks"]:
            for side in ("parent", "fix"):
                if side in held.get("absent", []):
                    continue
                answers = {label: runs[label, case]["answers"].get(row["id"], {}).get(side, {}) for label in labels if (label, case) in runs}
                observed[row["id"], side], problems = compare(row, side, answers)
                wrong.extend(problems)
    if a.page:
        if wrong:
            sys.exit("\n".join(wrong))
        merged = next((n for n in reversed(labels) if combined(n)), None)
        if merged:
            require_combined(frozen, runs, merged)
        page = a.page.read_text()
        tables = {case: table(case, held, runs, labels) for case, held in frozen.items() if held.get("role") != "law"}
        for case, text in {**tables, "laws": laws(frozen, runs, labels, "laws", [None]), "unseen": laws(frozen, runs, labels, "unseen-laws", ["unseen"]),
                           "any-length": laws(frozen, runs, labels, "any-length-laws", [None, "unseen"], far=True),
                           "buffers": laws(frozen, runs, labels, "paced-laws", ["buffers"]),
                           "any-buffer": laws(frozen, runs, labels, "paced-laws", ["buffers"], far=True)}.items():
            begin = f"<!-- results:{case} -->"
            if case not in tables and merged:
                previous = page.partition(begin)[2].partition("<!-- end -->")[0]
                text = refresh_laws(previous, text)
            page, n = re.subn(re.escape(begin) + r".*?<!-- end -->", lambda _: f"{begin}\n\n{text}\n\n<!-- end -->", page, flags=re.S)
            if n != 1:
                sys.exit(f"{a.page} has {n} places for the results of {case}")
        a.page.write_text(page)
        return
    counts, seconds = collections.defaultdict(collections.Counter), collections.Counter()
    for label in labels:
        checkers = {runs[k]["checkerSha256"] for k in runs if k[0] == label}
        print(f"{label}: checker {', '.join(sorted(c[:12] if c else 'JVM only' for c in checkers))}{' · ' + QUARANTINED[label] if label in QUARANTINED else ''}")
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
                for label in asked:
                    got = runs[label, case]["answers"].get(row["id"], {}).get(side, {})
                    strict = got.get("strict")
                    if not strict:
                        cells.append(f"{label} {'not asked' if row['strict'] else 'JVM only'}")
                        continue
                    counts[label][strict["verdict"]] += 1
                    seconds[label] += strict["seconds"]
                    cells.append(f"{label} {strict['verdict']} {strict['seconds']:g} s" + (f" at {strict['witness']}" if "witness" in strict else ""))
                    if a.open and strict["verdict"] == "open":
                        cells.append("  " + strict.get("blocker", "")[:220])
                jvm = observed[row["id"], side]
                told = f"JVM breaks {jvm['false'] + jvm['threw']} of {jvm['points']}" if jvm else "no complete JVM measurement"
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
