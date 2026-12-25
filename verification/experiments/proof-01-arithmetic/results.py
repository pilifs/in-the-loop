#!/usr/bin/env python3
"""Every registered obligation with the baseline's answer beside the newest one, from the collected jobs.

    python3 results.py [CASE ...] [--open] [--runs DIR]   the table on the terminal, with what the two checkers cost
    python3 results.py --write PAGE [--runs DIR]          the tables of the page, between its markers

A row is one obligation on one side. "Newest" is the answer of the last job that asked for it, so an answer that a later
checker lost would show here. A row with no baseline job, or none at all, says so. The jobs that compared the checker with
a JVM on random methods are counted below the table. A run in which the checker held each of its steps to real arithmetic
costs more, so it is told apart and has a line of its own.
"""
from pathlib import Path
import argparse
import json
import re
import sys

HERE = Path(__file__).resolve().parent
WORDS = {"established": "proved", "refuted": "refuted", "undecided": "open"}


def registered():
    """The obligations in the order they were registered, a successor's row in the place of the one it restates."""
    rows = {}
    for name in ("registration.json", "registration.overloads.json", "registration.calendar.json", "registration.divisors.json", "registration.leaps.json", "registration.periods.json", "registration.months.json"):
        path = HERE / name
        for case, entry in json.loads(path.read_text())["cases"].items() if path.is_file() else ():
            for check in entry["checks"]:
                rows[check["id"]] = (case, entry["title"], check)
    return rows


def steps_checked(summary):
    return (summary["checker"].get("settings") or {}).get("JVMCONTRACT_CHECK_STEPS") == "1"


def answers(runs, steps=False):
    """The jobs' answers by obligation and side, oldest first, without checked steps or with them."""
    found = {}
    for path in sorted(Path(runs).glob("*/*/summary.json")):
        summary = json.loads(path.read_text())
        if summary.get("checks") and steps_checked(summary) != steps:
            continue
        for check in summary.get("checks", ()):
            row = {**check, "label": summary["label"], "job": summary.get("job") or "", "checker": summary["checker"]["sha256"][:12]}
            found.setdefault((check["id"], check["side"]), []).append(row)
    for rows in found.values():
        rows.sort(key=lambda r: r["job"])
    return found


def compared(runs):
    """What each batch's random methods beside a JVM came to: a line for each checker, the last batch's last."""
    found = {}
    for path in sorted(Path(runs).glob("*/random-*/summary.json")):
        summary = json.loads(path.read_text())
        found.setdefault((path.parts[-3], summary["checker"][:12]), []).append(summary)
    for (label, checker), all_of in found.items():
        rows = [row for summary in all_of for row in summary["rows"]]
        decided = sum(count for row in rows for answer, count in row["answers"].items() if answer.endswith((": verified", ": violation")))
        yield (f"random methods in {label}, checker {checker}: {sum(row['methods'] for row in rows):,} methods, {sum(row['questions'] for row in rows):,} claims, "
               f"{decided:,} decided, {sum(len(summary['wrong']) for summary in all_of)} wrong")


def said(row):
    if row is None:
        return "not asked"
    size = f", {row['peakBytes'] / 1e6:.0f} MB" if row.get("peakBytes") else ""
    return f"{WORDS[row['outcome']]} {row['seconds']:.2f} s{size}"


def table(case, runs):
    lines = []
    for name, (owner, _, check) in registered().items():
        if owner != case:
            continue
        predicted = check["predict"] if isinstance(check["predict"], dict) else {"pair": check["predict"]}
        for side, expected in predicted.items():
            rows = runs.get((name, side), [])
            first = next((r for r in rows if r["label"] == "baseline"), None)
            last = rows[-1] if rows else None
            lines.append((name, side, check.get("domain", ""), expected, first, last))
    return lines


def markdown(case, runs):
    out = ["| ID | Side | Domain | Registered | Baseline | Newest | Job label |", "|---|---|---|---|---|---|---|"]
    for name, side, domain, expected, first, last in table(case, runs):
        mark = "" if last is None or last["asPredicted"] else " · **not as registered**" if last["outcome"] != "undecided" else ""
        out.append(f"| {name} | {side} | {domain.replace('|', chr(92) + '|')} | {expected} | {said(first)} | {said(last)}{mark} | {last['label'] if last else ''} |")
    return "\n".join(out)


def checkers(runs):
    """The checker of each batch, by its digest and the commit it was built from, with the rows that it was asked, in time order."""
    found = {}
    for path in sorted(Path(runs).glob("*/*/summary.json")):
        summary = json.loads(path.read_text())
        if summary.get("checks") and summary.get("job"):
            key = summary["label"], summary["checker"]["sha256"][:12], (summary.get("source") or "")[:12]
            found.setdefault(key, []).append((summary["job"], summary["checks"]))
    out = ["| Batch | Checker | Built from | Jobs | Rows asked | As registered |", "|---|---|---|---|---|---|"]
    for (label, checker, source), jobs in sorted(found.items(), key=lambda item: min(job for job, _ in item[1])):
        rows = [row for _, checks in jobs for row in checks]
        out.append(f"| {label} | `{checker}` | `{source}` | {len(jobs)} | {len(rows)} | {sum(row['asPredicted'] for row in rows)} |")
    return "\n".join(out)


def costs(runs, names):
    """What named rows cost on both checkers, the solver's own numbers included."""
    out = ["| Row | Checker | Answer | Elapsed | CPU | Peak memory | Solver calls | Clauses | Circuits built |", "|---|---|---|---|---|---|---|---|---|"]
    for name in names:
        name, _, side = name.partition("/")
        rows = runs.get((name, side), [])
        for word, row in (("baseline", next((r for r in rows if r["label"] == "baseline"), None)), ("newest", rows[-1] if rows else None)):
            if row is None:
                continue
            n = row.get("statistics") or {}
            built = f"{n.get('divisions_built', 0) + n.get('multiplications_built', 0)} of {n.get('divisions', 0) + n.get('multiplications', 0)}"
            out.append(f"| {name} {side} | {word} | {WORDS[row['outcome']]} | {row['seconds']:.2f} s | {row['cpuSeconds']:.2f} s | {(row.get('peakBytes') or 0) / 1e6:.0f} MB "
                       f"| {n.get('solver_calls', 0):,} | {n.get('clauses', 0):,} | {built} |")
    return "\n".join(out)


def both(runs):
    """The rows both checkers decided: how many, and what each spent on them. An answer that changed is a regression."""
    pairs = [(first, last) for case in sorted({owner for owner, _, _ in registered().values()}) for *_, first, last in table(case, runs)
             if first and last and last["job"] != first["job"] and first["outcome"] != "undecided"]
    lost = [last["id"] for first, last in pairs if last["outcome"] != first["outcome"]]
    slower = [f"{last['id']} {last['side']} {first['seconds']:.2f} to {last['seconds']:.2f} s" for first, last in pairs if last["seconds"] > 1.5 * first["seconds"] + 0.1]
    return (f"{len(pairs)} rows that the baseline decided were asked again, {len(lost)} came out differently. They took "
            f"{sum(f['seconds'] for f, _ in pairs):.1f} s before and {sum(l['seconds'] for _, l in pairs):.1f} s now. Slower by half or more: {', '.join(slower) or 'none'}.")


def held(runs):
    """What the runs with checked steps came to, against the newest ones without."""
    plain, rows = answers(runs), [asked[-1] for asked in answers(runs, steps=True).values()]
    if not rows:
        return "No run has checked its steps."
    twins = [plain.get((row["id"], row["side"]), [None])[-1] for row in rows]
    same = sum(twin is not None and twin["outcome"] == row["outcome"] for row, twin in zip(rows, twins))
    checks = [(row.get("statistics") or {}).get("step_checks", 0) for row in rows]
    stopped = sum(bool(row.get("crashed")) for row in rows)
    return (f"With every step held to real arithmetic, {same} of {len(rows)} rows have the same answer, and the checker {f'stopped itself in {stopped}' if stopped else 'never stopped itself'}. "
            f"In {sum(n > 0 for n in checks)} rows there were steps and inputs to compare, {sum(checks):,} times in all. "
            f"They took {sum(row['seconds'] for row in rows):.0f} s, and {sum(twin['seconds'] for twin in twins if twin):.0f} s without.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--open", action="store_true", help="only the rows whose newest answer is not the registered one")
    parser.add_argument("--runs", type=Path, default=HERE / "runs")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    runs = answers(args.runs)
    if not runs:
        sys.exit(f"no collected job under {args.runs}")
    if args.write:
        text = args.write.read_text()
        for case in re.findall(r"<!-- results:(\w+) -->", text):
            block = f"<!-- results:{case} -->\n\n{markdown(case, runs)}\n\n<!-- end -->"
            text = re.sub(rf"<!-- results:{case} -->.*?<!-- end -->", lambda _: block, text, count=1, flags=re.S)
        text = re.sub(r"<!-- checkers -->.*?<!-- end -->", lambda _: f"<!-- checkers -->\n\n{checkers(args.runs)}\n\n{held(args.runs)}\n\n<!-- end -->", text, count=1, flags=re.S)
        for names in re.findall(r"<!-- costs:([^>]*) -->", text):
            block = f"<!-- costs:{names} -->\n\n{costs(runs, names.split(','))}\n\n{both(runs)}\n\n<!-- end -->"
            text = re.sub(rf"<!-- costs:{re.escape(names)} -->.*?<!-- end -->", lambda _: block, text, count=1, flags=re.S)
        args.write.write_text(text)
        return
    total = decided = before = 0
    for case in sorted({owner for owner, _, _ in registered().values()}):
        if args.cases and case not in args.cases:
            continue
        for name, side, domain, expected, first, last in table(case, runs):
            good, was = (r is not None and r["asPredicted"] for r in (last, first))
            total, decided, before = total + 1, decided + good, before + was
            if args.open and good:
                continue
            why = "" if last is None or last["outcome"] != "undecided" else (last.get("gaps") or [last.get("blocker") or ""])[0]
            why = str(why).replace("\n", " ")[:110]
            print(f"{name:<24}{side:<7}{expected:<11}{said(first):<26}{said(last):<26}{last['label'] if last else '':<10}{why}")
    print(f"\n{decided} of {total} rows as registered, {before} on the baseline")
    print(both(runs))
    print(held(args.runs))
    for line in compared(args.runs):
        print(line)


if __name__ == "__main__":
    main()
