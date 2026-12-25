"""Measure the registered questions of proof-03-stateful-io: every point on a JVM, and the strict claim in the checker.

    python3 measure.py LABEL [--case I1 ...] [--only ID ...] [--no-strict | --no-jvm] [--workers N] [--seconds N]

Both sides run on the archives their readiness receipt names, in its order, each held to its digest. A finite domain is
asked point by point in a fresh JVM. A refutation counts only when that JVM repeats it. A claim has the time it was
registered with, or --seconds where that is more. Writes runs/LABEL/CASE/result.json, with the checker's own output beside it in raw.tar.gz.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import gzip
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

import registry
from registry import HERE, ROOT, line, points, sha
from sweep_results import complete, repeats

sys.path[:0] = [str(ROOT / "lib/python")]
import jvmcontract_io as wire

SIDES = ("parent", "fix")
RECEIPTS = ROOT / "verification/readiness/receipts"


def receipt(prefix):
    path, = RECEIPTS.glob(prefix + "*.json")
    return path, json.loads(path.read_text())


def kept(document):
    """The one tree of archives a readiness task produced."""
    tree, = [o["tree"] for o in document["offline"]["outputs"] if "tree" in o]
    return tree["kept"]


def class_path(case, side, work):
    """The ordered class path of one side, laid and checked by the receipt's own tool."""
    path, document = receipt(case["readiness"])
    if "reads" in case:
        # The receipt names archives that an earlier campaign built, one a side, each held to its digest.
        read, = [r for r in document["operation"]["reads"] if isinstance(r, dict) and case["reads"][side] in r["path"]]
        archive = Path(read["path"]).expanduser()
        if sha(archive) != read["sha256"]:
            sys.exit(f"{archive} is not the archive its receipt names")
        return str(archive)
    written = work / f"{side}.classpath.json"
    tool = [sys.executable, str(ROOT / "jobs/classpath.py")]
    subprocess.run([*tool, "write", str(path), "--module", case["module"], "--side", side, "--out", str(written)], cwd=ROOT, check=True, capture_output=True)
    held = ["--held", kept(receipt(case["held"])[1])] if "held" in case else []
    laid = subprocess.run([*tool, "lay", str(written), "--jars", kept(document), "--m2", document["bundle"]["path"] + "/m2", *held,
                           "--to", str(work / side), "--json"], cwd=ROOT, check=True, capture_output=True, text=True)
    return json.loads(laid.stdout)["classPath"][side]


def compile_side(name, case, side, cp, work):
    folder = HERE / "cases" / name
    other = folder / ("fix" if side == "parent" else "parent")
    files = [p for p in folder.rglob("*.java") if other not in p.parents]
    files += [HERE / f"shared/{n}.java" for n in ("Sweep", *case["shared"])]
    out = work / side / "classes"
    out.mkdir(parents=True)
    javac = Path.home() / ".sdkman/candidates/java" / case["jdk"] / "bin/javac"
    subprocess.run([javac, "-proc:none", "-parameters", "-g", "-nowarn", "-encoding", "UTF-8", "-cp", cp, "-d", out, *files], check=True, capture_output=True, text=True)
    return out


class Side:
    def __init__(self, name, case, side, work):
        self.cp = class_path(case, side, work)
        self.classes = compile_side(name, case, side, self.cp, work)
        self.home = Path.home() / ".sdkman/candidates/java" / case["jdk"]
        self.work = work
        self.env = {"PATH": f"{self.home}/bin:/usr/local/bin:/usr/bin:/bin", "HOME": os.environ["HOME"], "JAVA_HOME": str(self.home),
                    "LANG": "C.UTF-8", "TZ": "UTC", "TMPDIR": str(work)}

    def archives(self):
        return [dict(file=Path(p).name, sha256=sha(p)) for p in self.cp.split(os.pathsep)]

    def java(self, *args, stdin=""):
        return subprocess.run([self.home / "bin/java", "-Xmx512m", "-Dfile.encoding=UTF-8", "-Djava.io.tmpdir=" + str(self.work), "-cp",
                               f"{self.classes}{os.pathsep}{self.cp}", *args], cwd=self.work, env=self.env, input=stdin, text=True, capture_output=True, timeout=300)

    def sweep(self, row, asked):
        run = self.java("Sweep", row["cls"], row["method"], stdin="".join(line(p) + "\n" for p in asked))
        if run.returncode:
            return dict(problem=run.stderr[-600:])
        count, no, threw, first = run.stdout.rstrip("\n").split("\t")
        return dict(points=int(count), false=int(no), threw=int(threw), first=first.split(" | ") if first else [])

    def origin(self, case, row):
        """Which archive the class under test was really defined from."""
        run = self.java("-Xlog:class+load:stdout", "Sweep", row["cls"], row["method"], stdin=line(points(row)[0]) + "\n")
        found = re.search(rf"\] {re.escape(case['subject'])} source: (\S+)", run.stdout)
        return Path(found[1]).name if found else None


def observed(row, side, found):
    """What a finite run says of the registered prediction. Too few points answered is no answer."""
    if not complete(found, row["points"]):
        return dict(found, answer="none")
    broken = found["false"] + found["threw"]
    want = row["prediction"][side]
    if row["role"] == "negative":
        # The point itself: what the side does, before the statement is turned round.
        return dict(found, answer="holds" if not broken else "broken", match=(broken == 0) == row["expected"][side])
    return dict(found, answer="holds" if not broken else "broken", match=(broken == 0) == (want == "establish"))


def argument(slot, value):
    """A model's value as a point's cell, or None where it is no plain number or array of numbers."""
    if slot[0].endswith("[]"):
        cells = value if isinstance(value, list) else None
        return tuple(int(c) for c in cells) if cells is not None else None
    return int(value)


def model(outcome, row):
    inputs = wire.at(outcome, "counterexample", "inputs")
    if not isinstance(inputs, list) or [i.get("name") for i in inputs] != [p[1] for p in row["params"]]:
        return None
    try:
        cells = tuple(argument(slot, given.get("elements", given.get("value"))) for slot, given in zip(row["params"], inputs))
    except (TypeError, ValueError):
        return None
    return None if None in cells else cells


def strict(name, case, row, side, sides, out, checker, seconds):
    here = sides[side]
    descriptor = ", ".join(p[0] for p in row["params"])
    target = f"{row['cls']}#{row['method']}({descriptor})"
    o = dict(registry.OPTIONS, **row.get("options", {}))
    o["seconds"] = max(o["seconds"], seconds)
    args = [checker, "prove", target, "--classes", str(here.classes), "--classpath", here.cp, "--engine", o["engine"], "--gaps", o["gaps"],
            "--assume", row["guard"], "--assert", row["post"][side], "--unwind", str(o["unwind"]), "--max-array-length", str(o["array"]),
            "--timeout", str(o["seconds"]), "--json", *(a for c in o.get("observed", []) for a in ("--observed-initializer", c)),
            *(("--observed-runtime", json.dumps(o["runtime"])) if "runtime" in o else ())]
    began, raw = time.monotonic(), out / f"{row['id']}.{side}.json"
    with tempfile.TemporaryDirectory(dir=here.work) as cwd:
        try:
            run = subprocess.run(args, cwd=cwd, env=here.env, capture_output=True, text=True, timeout=o["seconds"] + 60)
        except subprocess.TimeoutExpired:
            return dict(verdict="open", blocker="the checker did not stop at its own limit", seconds=round(time.monotonic() - began, 3))
    seconds = round(time.monotonic() - began, 3)
    raw.write_text(run.stdout)
    decoded, end = wire.read(run.stdout, "prove", run.returncode, rows=1)
    result = dict(seconds=seconds, output=raw.name, sha256=sha(raw))
    if not end.ok:
        return dict(result, verdict="open", blocker=f"{end.reason}: {run.stderr[-300:]}")
    outcome, = decoded.outcomes
    facts = wire.facts(outcome)
    native = wire.at(outcome, "search", "native") or {}
    result.update({k: native[k] for k in ("paths", "merges", "loops", "relations", "exhausted_unwinding", "solver_calls", "arithmetic_answers") if native.get(k)})
    statement = outcome.get("target"), outcome.get("assume"), outcome.get("assert")
    if facts["verdict"] in ("verified", "violation") and statement != (target, row["guard"], row["post"][side]):
        return dict(result, verdict="open", blocker="the checker answered a different target, guard or assertion")
    if facts["verdict"] == "verified":
        sound = (facts["complete"] and facts["proof"] and facts["vacuity"] == "non-vacuous"
                 and wire.at(outcome, "search", "gap_mode") == wire.at(outcome, "stated", "gap_mode") == "strict"
                 and not facts["assumedGaps"] and not facts["contractGaps"])
        if sound:
            return dict(result, verdict="established", assumed=wire.at(outcome, "stated", "assumptions"))
        return dict(result, verdict="open", blocker="verified, but not a complete, non-vacuous proof of the registered statement")
    if facts["verdict"] == "violation":
        point = model(outcome, row)
        if point is None:
            return dict(result, verdict="open", blocker="a violation whose inputs could not be read", inputs=wire.at(outcome, "counterexample", "inputs"))
        again = {s: at.sweep(row, [point]) for s, at in sides.items()}
        repeated = repeats(again[side], row["post"][side] != "result")
        return dict(result, verdict="refuted" if repeated else "open", witness=line(point), replayed=again,
                    **({} if repeated else dict(blocker="the JVM does not repeat the violation")))
    return dict(result, verdict="open", blocker=(outcome.get("problem") or "no verdict")[:900])


def pack(folder):
    """One archive of the checker's outputs, the same bytes for the same files."""
    files = sorted(folder.iterdir())
    if files:
        with open(folder.with_name("raw.tar.gz"), "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as zipped, \
                tarfile.open(fileobj=zipped, mode="w") as tar:
            for f in files:
                info = tar.gettarinfo(f, f.name)
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                with open(f, "rb") as content:
                    tar.addfile(info, content)
    shutil.rmtree(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("label")
    parser.add_argument("--case", nargs="*", default=list(registry.CASES))
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--no-strict", action="store_true")
    parser.add_argument("--no-jvm", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seconds", type=int, default=0)
    parser.add_argument("--checker", default=os.environ.get("JVMCONTRACT", str(ROOT / "lib/target/release/jvmcontract")))
    parser.add_argument("--held", help="the SHA-256 that the checker must have")
    parser.add_argument("--out", type=Path, default=HERE / "runs")
    a = parser.parse_args()
    frozen = json.loads((HERE / "registration.json").read_text())
    if registry.freeze() != frozen:
        sys.exit("the registration does not match registry.py and the sources: freeze and commit it before measuring")
    checker = shutil.which(a.checker) or str(Path(a.checker).expanduser())
    if a.held and sha(checker) != a.held:
        sys.exit(f"{checker} is not the checker {a.held[:12]}")
    out = a.out / a.label
    for name in a.case:
        shutil.rmtree(out / name, ignore_errors=True)
        (out / name / "raw").mkdir(parents=True)
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="proof-03-") as tmp, ThreadPoolExecutor(a.workers) as pool:
        tmp = Path(tmp)
        prepared = {}
        for name in a.case:
            case = frozen["cases"][name]
            for side in SIDES:
                if side not in case.get("absent", []):
                    (tmp / name / side).mkdir(parents=True)
                    prepared[name, side] = pool.submit(Side, name, case, side, tmp / name / side)
        sides = {name: {s: prepared[name, s].result() for s in SIDES if (name, s) in prepared} for name in a.case}
        asked, answers = [], {}
        for name in a.case:
            for row in frozen["cases"][name]["checks"]:
                if a.only and row["id"] not in a.only:
                    continue
                for side, at in sides[name].items():
                    if not a.no_jvm:
                        asked.append((name, row["id"], side, "jvm", pool.submit(lambda r=row, s=side, t=at: observed(r, s, t.sweep(r, points(r))))))
                    if row["strict"] and not a.no_strict:
                        asked.append((name, row["id"], side, "strict", pool.submit(strict, name, frozen["cases"][name], row, side, sides[name], out / name / "raw", checker, a.seconds)))
        for name, id, side, kind, future in asked:
            answers.setdefault(name, {}).setdefault(id, {}).setdefault(side, {})[kind] = future.result()
        digest = sha(checker) if not a.no_strict else None
        for name in a.case:
            case = frozen["cases"][name]
            positive = next((r for r in case["checks"] if r["role"] == "positive"), case["checks"][0])
            document = dict(schema="stateful-io-run/v1", label=a.label, case=name, registrationSha256=sha(HERE / "registration.json"),
                            checkerSha256=digest, leastSeconds=a.seconds, job=os.environ.get("VERIFY_JOB_ID"), source=os.environ.get("VERIFY_SOURCE_COMMIT"),
                            deployments={s: dict(archives=at.archives(), subjectFrom=at.origin(case, positive)) for s, at in sides[name].items()},
                            answers=answers.get(name, {}))
            (out / name / "result.json").write_text(json.dumps(document, indent=1) + "\n")
            pack(out / name / "raw")
    for name in a.case:
        for id, by_side in answers.get(name, {}).items():
            row = next(r for r in frozen["cases"][name]["checks"] if r["id"] == id)
            for side in by_side:
                jvm, got = by_side[side].get("jvm"), by_side[side].get("strict")
                text = f"{id:18}{side:7}want {row['prediction'][side]:10}"
                if jvm:
                    text += f" jvm {jvm['answer']:7}{'ok ' if jvm.get('match') else 'NO '}{jvm.get('false', 0) + jvm.get('threw', 0)}/{jvm.get('points', 0)}"
                if got:
                    text += f" | strict {got['verdict']:11} {got['seconds']}s {got.get('witness', '') or got.get('blocker', '')[:150]}"
                print(text)
    print(f"{time.monotonic() - began:.0f} s in all, {out}")


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    main()
