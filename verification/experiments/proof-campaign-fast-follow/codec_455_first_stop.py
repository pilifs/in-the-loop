#!/usr/bin/env python3
"""Replay: where the strict checker first stops on Commons Codec #455 at the first attempt's bound.

On 2026-12-03 the first strict attempt of https://github.com/apache/commons-codec/pull/455 ran at `--unwind 32` and
named `java.lang.Character.toUpperCase(char)` at `org.apache.commons.codec.net.Utils.hexChar:62` as where it stopped.
The cause was the static initializer of `QuotedPrintableCodec`, whose loop of 65 iterations ran out at the bound; at
unwind 96 the registered retry closed the proof (`assessments/strict-hex-1`). This replay runs the same attempt
again, through the worker's own code (`project_worker.run_native_attempt`), on the original jars the setup task
rebuilds from its prepared inputs, and exits 0 only when:

- on the landed side, the row's first stop is the exhausted unwinding of `QuotedPrintableCodec.<clinit>`, before
  any gap, with its line, its trip count of 65 and the offer of a covering bound;
- on both sides the row names that loop with the same trip count and offers bounds a retry can take;
- at the offered bound (taken again from a retry that offers a larger one, three times at most) no unwinding runs
  out on either side, and the landed side is verified.

It writes what it saw to OUT (`first/` and `offered-N/` hold the worker's receipts, `summary.json` the checks), and
nothing into the published review's folder. It runs as a job that needs the setup task's readiness
(`--needs-readiness verification/readiness/588d6661…json`), with `java`, `javac` and `jvmcontract`.

Run: python3 verification/experiments/proof-campaign-fast-follow/codec_455_first_stop.py OUT
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for folder in ("examples/tools", "jobs", "llm-dlc/tools"):
    sys.path.insert(0, str(ROOT / folder))
import project_worker  # noqa: E402
from project_evidence import digest, load, original_jars  # noqa: E402

REVIEW = ("verification/projects/apache/commons-codec/455/"
          "7ab7a26bde60a0de8ab8b67a51844247ad321fed-1b087286f8b755a8c9776670d424f693b2e21e4e")
LOOP = ("org.apache.commons.codec.net.QuotedPrintableCodec", "<clinit>")
TRIPS = 65


def attempt(spec, asset, jdk, cache, pins, work, out, bounds=None):
    """One strict attempt on both sides: the worker's rows by side, and its receipts in OUT."""
    work.mkdir()
    out.mkdir(parents=True)
    result = {"job": os.environ.get("VERIFY_JOB_ID", "replay"), "rows": []}
    project_worker.run_native_attempt(spec, asset, jdk, cache, pins, work, out, result, bounds)
    rows = {row["side"]: row for row in result["rows"]}
    verdicts = {side: next(iter(load(out / f"native-{side}.json")["verdicts"]), {}) for side in rows}
    return rows, verdicts


def main(out):
    directory = ROOT / REVIEW
    plan, handoff = load(directory / "plan.json"), load(directory / "handoff.json")
    task = next(row for row in handoff["tasks"] if row["task"] == plan["route"]["setupTask"])
    asset, spec = ROOT / plan["route"]["asset"], plan["route"]["formalAttempt"]
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    checks = []
    summary = {"review": REVIEW, "entry": spec["entry"], "assume": spec["assume"], "checks": checks}

    def check(what, holds, saw=None):
        checks.append({"check": what, "holds": bool(holds), **({"saw": saw} if saw is not None else {})})
        print(("ok    " if holds else "FAILED") + " " + what + (f": {saw}" if saw is not None and not holds else ""))

    with tempfile.TemporaryDirectory(prefix="first-stop-") as tmp:
        work = Path(tmp)
        # The original jars, as the worker gets them: the setup task's build on its prepared inputs, held to the
        # digests the setup receipt records (or bound to it by their entries).
        kept, jars, changes = project_worker.rebuilt(handoff, task, work, plan["route"].get("attestFreshBuild", False))
        cache, pins = work / "classpath", {}
        for side, rows in jars.items():
            pins[side] = []
            for row in rows:
                dest = cache / side / row["name"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(kept / side / row["name"], dest)
                pins[side].append({"file": f"{side}/{row['name']}", "sha256": digest(dest.read_bytes())})
        summary["classpath"], summary["rebuilt"] = pins, changes

        rows, verdicts = attempt(spec, asset, jdk, cache, pins, work / "first", out / "first")
        summary["first"] = {side: {"verdict": verdicts[side].get("verdict"), "blocker": row["blocker"],
                                   "exhaustedUnwinding": row.get("exhaustedUnwinding"), "offeredBounds": row.get("offeredBounds")}
                            for side, row in rows.items()}
        offers = set()
        for side in ("parent", "fix"):
            row = rows[side]
            loop = next((e for e in row.get("exhaustedUnwinding") or [] if (e["class"], e["method"]) == LOOP), None)
            check(f"{side}: the row names the exhausted unwinding of {'.'.join(LOOP)} at --unwind {project_worker.NATIVE_BOUNDS['unwind']}",
                  loop and loop["unwind"] == project_worker.NATIVE_BOUNDS["unwind"], row.get("exhaustedUnwinding"))
            check(f"{side}: with its line and its trip count of {TRIPS}", loop and loop.get("line") and loop.get("trips") == TRIPS, loop)
            check(f"{side}: and offers bounds that cover it", (row.get("offeredBounds") or {}).get("unwind", 0) >= (loop or {}).get("covering_unwind", 1 << 31),
                  row.get("offeredBounds"))
            check(f"{side}: the reason names the loop", ".".join(LOOP) in row["blocker"], row["blocker"][:300])
            if row.get("offeredBounds"):
                offers.add(row["offeredBounds"]["unwind"])
        first = rows["fix"]["blocker"]
        check("fix: the first stop is the exhausted unwinding, before any gap",
              first.startswith("the unwinding of ") and ", and that is the first stop: " in first
              and (" met " not in first or first.index(".".join(LOOP)) < first.index(" met ")), first[:400])
        check("fix: the reason says which bound to run again with", f"Run it again with --unwind {max(offers, default='?')}" in first, first[-200:])

        # A retry takes the offered bound. Unwinding one loop in full can bring a path to another that the first
        # attempt never reached, so the retry is repeated at what it offers in turn, three times at most.
        summary["offered"], bound, clear = [], max(offers, default=None), False
        check("a bound is offered to run again with", bound is not None, "no side offered one")
        for round_ in range(3):
            if bound is None or clear:
                break
            bounds = {"unwind": bound, "maxArrayLength": project_worker.NATIVE_BOUNDS["maxArrayLength"], "seconds": 300}
            rows, verdicts = attempt(spec, asset, jdk, cache, pins, work / f"offered-{round_}", out / f"offered-{bound}", bounds)
            summary["offered"].append({"bounds": bounds, **{side: {"verdict": verdicts[side].get("verdict"), "blocker": rows[side]["blocker"][:600],
                                                                  "exhaustedUnwinding": rows[side].get("exhaustedUnwinding"),
                                                                  "offeredBounds": rows[side].get("offeredBounds")} for side in rows}})
            for side in ("parent", "fix"):
                print(f"{side} at --unwind {bound}: {verdicts[side].get('verdict')}"
                      + (f" ({(verdicts[side].get('problem') or '')[:300]})" if verdicts[side].get("problem") else ""))
            clear = not any(rows[side].get("exhaustedUnwinding") for side in rows)
            further = [rows[side]["offeredBounds"]["unwind"] for side in rows if rows[side].get("offeredBounds")]
            if not clear:
                bound = max(further) if further and max(further) > bound else None
        if summary["offered"]:
            last = summary["offered"][-1]
            check(f"at the offered --unwind {last['bounds']['unwind']} no unwinding runs out on either side", clear,
                  {side: last[side]["exhaustedUnwinding"] for side in ("parent", "fix")})
            check(f"fix: at the offered --unwind {last['bounds']['unwind']} the strict checker verifies the claim", last["fix"]["verdict"] == "verified",
                  {"verdict": last["fix"]["verdict"], "blocker": last["fix"]["blocker"][:400]})
    summary["passed"] = all(c["holds"] for c in checks)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    print(f"{sum(c['holds'] for c in checks)} of {len(checks)} checks hold; {out / 'summary.json'}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip().splitlines()[-1])
    sys.exit(main(Path(sys.argv[1]).resolve()))
