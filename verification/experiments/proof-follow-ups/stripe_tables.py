"""Print the tables of the results page from the collected arm records, so no number is copied by hand.

    python3 verification/experiments/proof-follow-ups/stripe_tables.py [ATTEMPTS]

ATTEMPTS is the folder the jobs wrote (`attempts` beside this file by default). A row whose record is
not there says so.
"""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
NAMES = {"codec-1.13": "Commons Codec 1.13", "codec-1.14": "Commons Codec 1.14",
         "lz4-1.7.1": "lz4-java 1.7.1", "lz4-1.8.0": "lz4-java 1.8.0"}


def load(root, binding, arm):
    path = root / binding / arm / "attempt.json"
    return json.loads(path.read_bytes()) if path.is_file() else None


def cost(record):
    """CPU seconds of the process tree with the elapsed time, and the peak resident memory."""
    c = record["cost"]
    return f"{c['cpuSeconds']:.1f} s ({c['elapsedSeconds']:.1f} s elapsed)", f"{c['peakRssBytes'] / 2 ** 20:.0f} MiB"


def baseline(observation):
    """The checker's own verdict. A record of 2026-12-14 files a counterexample under `open`: see the worker."""
    if observation.get("verdict") == "violation":
        found = observation["counterexample"]
        return f"refuted: `{found['input']}` returns {found['outcome']}"
    return outcome(observation)


def counts(results):
    return ", ".join(f"{int(n):,} return {k}" for k, n in sorted(results.items(), key=lambda kv: -int(kv[1])))


def outcome(observation):
    if observation["status"] != "open":
        return observation["status"]
    reason = " ".join((observation.get("firstBlocker") or "no reason recorded").split())
    return "open: " + reason.split(". With --gaps assume")[0][:420]


def claims(root):
    yield "| Release | Revision | Claim | Start | Outcome | Selectors | CPU time | Peak memory |"
    yield "|---|---|---|---|---|---|---|---|"
    for binding, name in NAMES.items():
        record = load(root, binding, "transition")
        if not record:
            yield f"| {name} | | | | no record | | | |"
            continue
        bound, cover = record["bound"], record["cover"]
        first = (cover.get("firstRefutation") or {}).get("selector")
        status = "established" if record["matchesPrediction"] and record["relation"]["status"] == "established" else "open"
        yield (f"| {name} | `{bound['revision'][:12]}` | {bound['claim']} | {bound['premise']} | {status} | "
               f"{counts(cover.get('results') or {})}" + (f", first at {first}" if first is not None else "") +
               f" | {cost(record)[0]} | {cost(record)[1]} |")


def comparison(root):
    yield "| Release | Arm | Start of the caller | Outcome | CPU time | Peak memory |"
    yield "|---|---|---|---|---|---|"
    for binding, name in NAMES.items():
        lz4 = binding.startswith("lz4")
        mono, trans = load(root, binding, "monolith"), load(root, binding, "transition")
        if mono:
            search = (mono["observation"].get("search") or {}).get("native") or {}
            size = f" ({search['variables']:,} variables, {search['clauses']:,} clauses)" if search.get("clauses") else ""
            yield (f"| {name} | baseline checker, one run | classes in their initial state | "
                   f"{baseline(mono['observation'])}{size} | {cost(mono)[0]} | {cost(mono)[1]} |")
        else:
            yield f"| {name} | baseline checker, one run | classes in their initial state | no record | | |"
        if not trans:
            yield f"| {name} | transitions | | no record | | |"
            continue
        if lz4:
            cold = trans["coldUnderEnvironment"]
            yield (f"| {name} | transitions | classes in their initial state, under the stated environment | "
                   f"{cold['status']}: {counts(cold.get('results') or {})} | within the row below | |")
        start = "after the factory's first call returned" if lz4 else "classes in their initial state"
        yield (f"| {name} | transitions | {start} | {outcome(trans['observation'])}: "
               f"{counts(trans['observation'].get('results') or {})} | {cost(trans)[0]} | {cost(trans)[1]} |")


def relation(root):
    yield "| Release | Read related to | Update shapes | Reads | Resets | Scalar shapes | Rewrites used | JDK operations taken by specification | Instructions visited |"
    yield "|---|---|---|---|---|---|---|---|---|"
    for binding, name in NAMES.items():
        record = load(root, binding, "transition")
        if not record:
            continue
        r = record["relation"]
        c = r.get("counts") or {}
        yield (f"| {name} | `{r.get('read')}` | {c.get('update', 0):,} | {c.get('read', 0)} | {c.get('reset', 0)} | "
               f"{c.get('scalar', 0)} | {', '.join(sorted(r['rewrites']))} | "
               f"{', '.join(sorted(k.split('(')[0].split('/')[-1] for k in r['trustedOperations']))} | "
               f"{r['visitedInstructions']:,} |")


def controls(root):
    yield "| Release | Change | Where | The relation stops at | Selector cover | Original JVM | Noticed |"
    yield "|---|---|---|---|---|---|---|"
    for binding, name in NAMES.items():
        record = load(root, binding, "controls")
        if not record:
            yield f"| {name} | | | | | no record | |"
            continue
        for control, row in record["controls"].items():
            if control == "released":
                jvm = row["jvm"]
                yield (f"| {name} | none: the released archive | | | {counts(row['cover'].get('results') or {})} | "
                       f"{jvm['failures']:,} failed histories | counts agree: {row['countsAgree']} |")
                continue
            site = row.get("site")
            if not site:
                what = {"replaced-caller-and-scalar": "caller and scalar compiled from other source",
                        "false-after-return": "a false statement after the entry returned"}[control]
                seen = (counts(row["cover"]["results"]) if "cover" in row else "the JVM run fails with the statement's own message")
                yield f"| {name} | {what} | | | {seen if 'cover' in row else ''} | {'' if 'cover' in row else seen} | {row['noticed']} |"
                continue
            # The changed bytes stay in the record: the page names the method and the instruction's offset.
            where = f"`{site['class'].split('/')[-1]}.{site['method'].split('(')[0]}`, instruction at {site['pc']}"
            found = re.search(r"(constructor|update|read|reset)\([^)]*\)", row["relation"].get("firstBlocker") or "")
            stops = ("nowhere: the receiver is unchanged" if row["relation"]["status"] == "established"
                     else found[0] if found else "a transition it does not name")
            cover = row["cover"]
            covered = (counts(cover["results"]) if cover.get("results") else
                       "premise unavailable" if cover["status"] == "premise unavailable" else
                       "stops: " + (cover.get("firstBlocker") or "").split(": ", 1)[-1][:40])
            jvm = row["jvm"]
            observed = f"{jvm['failures']:,} failed histories" if "failures" in jvm else "throws " + str(jvm.get("threw"))
            yield f"| {name} | {site['meaning']} | {where} | {stops} | {covered} | {observed} | {row['noticed']} |"


def premise(root):
    yield "| Release | Paths of the first call | Classes looked up by name | Singleton fields | Original JVM, application loader | Other loader | Other release's record | Other receiver class |"
    yield "|---|---|---|---|---|---|---|---|"
    for binding, name in NAMES.items():
        if not binding.startswith("lz4"):
            continue
        record, trans = load(root, binding, "prologue"), load(root, binding, "transition")
        if not record or not trans:
            yield f"| {name} | no record | | | | | | |"
            continue
        derived = trans["cover"]["premise"]
        fields = derived["states"][0]["singleton"]["fields"]
        held = ", ".join(f"`{k}`: {v.get('class', v.get('string', '')).split('/')[-1]}" for k, v in fields.items())
        told = lambda row: "told apart" if row["mismatch"] else "not told apart"
        yield (f"| {name} | {', '.join(p['outcome'] for p in derived['paths'])} | "
               f"{', '.join(row['name'].split('.')[-1] for row in derived['lookups'])} | {held} | "
               f"{'agrees' if record['applicationLoader']['mismatch'] is None else 'differs'}, "
               f"{' '.join(record['observation']['histories'])} | {told(record['otherLoader'])} | "
               f"{told(record['staleRecord'])} | {told(record['otherReceiver'])} |")


def main(argv):
    root = Path(argv[0]) if argv else HERE / "attempts"
    for title, table in (("Claims", claims), ("Matched comparison", comparison), ("Receiver relation", relation),
                         ("Controls", controls), ("Warm premise", premise)):
        print(f"### {title}\n")
        print("\n".join(table(root)))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
