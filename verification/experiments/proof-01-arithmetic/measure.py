#!/usr/bin/env python3
"""Measure one registered case on both pins: the JVM first, then the checker, then every witness on the JVM again.

    python3 measure.py CASE LABEL [--part NAME --only ID,ID] [--no-table] [--seconds N] [--runs DIR] [--registration FILE]

A part is one independent share of a case with its own folder, so that several jobs can measure a case side by side.

It runs as a job's step on prepared inputs (`needs` the case's readiness receipt), or outside one as a probe, which
reads the same retained archives through the receipt. The verdict of a side needs that side's own evidence:

    established   a complete, non-vacuous, fresh strict proof with no assumed gap and no contract
    refuted       a violation whose input fails again on the JVM, on the original classes of that side
    undecided     anything else, with the first blocker in the checker's own words

Results go to runs/LABEL/CASE[-PART]: summary.json, and the checker's raw output, one file an obligation and side.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "lib/python"), str(ROOT / "lib/tools"), str(ROOT / "jobs")]
import classpath as launch          # noqa: E402
import jvmcontract_io as wire       # noqa: E402
from process_usage import wait as wait_measured  # noqa: E402

SIDES = ("parent", "fix")
EXPECT = {"establish": "established", "refute": "refuted", "undecided": "undecided",
          "equivalent": "established", "different": "refuted"}


class Stop(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n")


def prepared(case, work):
    """The ordered class path of each side, every file held to the receipt's digest."""
    receipt_file = ROOT / f"verification/readiness/receipts/{case['receipt']}.json"
    receipt = launch.expanded(json.loads(receipt_file.read_text()))
    require(receipt["state"] == "ready", "the receipt is not ready")
    document = work / "classpath.json"
    command = [sys.executable, str(ROOT / "jobs/classpath.py")]
    subprocess.run([*command, "write", str(receipt_file), "--module", case["module"], "--side", "fix", "--side", "parent",
                    "--out", str(document)], check=True, capture_output=True, text=True, cwd=ROOT)
    tree = next(o["tree"] for o in receipt["offline"]["outputs"] if o["path"] == "artifacts")
    if "VERIFY_JOB_ID" in os.environ:
        require(os.environ.get("ITL_RETAINED_JARS_DIGEST") == tree["sha256"], "the retained archives are not mounted")
        jars, m2 = os.environ["ITL_RETAINED_JARS"], os.environ["ITL_READINESS_M2"]
    else:
        jars, m2 = tree["kept"], str(Path(receipt["bundle"]["path"]) / "m2")
    laid = work / "deployment"
    done = subprocess.run([*command, "lay", str(document), "--jars", jars, "--m2", m2, "--to", str(laid), "--json"],
                          check=True, capture_output=True, text=True, cwd=ROOT)
    paths = json.loads(done.stdout)["classPath"]
    order = json.loads(document.read_text())
    return {side: {"classPath": paths[side],
                   "files": [{"file": f, "sha256": order["sha256"][f]} for f in order["classpath"][side]]} for side in SIDES}


def jvm(env, main, lines=None, limit=300):
    command = [str(env["java"]), "-Xmx512m", "-Dfile.encoding=UTF-8", "-Duser.timezone=UTC", "-cp", env["launch"], main]
    done = subprocess.run(command, input=None if lines is None else "".join(x + "\n" for x in lines), cwd=env["cwd"],
                          check=True, timeout=limit, text=True, capture_output=True)
    return done.stdout.splitlines()


def replay(env, entry, values):
    method, _, types = entry.partition("(")
    words = [method.replace("#", " "), *([types.rstrip(")").replace(" ", "")] if env["typed"] else []), *map(str, values)]
    answer, = jvm(env, "TypedReplay" if env["typed"] else "Replay", [" ".join(words)])
    return answer


def classes_of(archive, into):
    with zipfile.ZipFile(archive) as jar:
        jar.extractall(into)
    return into


def argv(check, options, side, env, before=None):
    seconds = str(options["seconds"])
    common = ["--engine", "native", "--gaps", "strict", "--unwind", str(options["unwind"]), "--max-array-length",
              str(options["array"]), "--timeout", seconds, "--json"]
    if check["kind"] == "prove":
        entry = check["entry"]
        extra = ["--allow-non-public"] if check.get("nonPublic") else []
        # A method of the project itself is proved from its own archive, a study's from the compiled study.
        own = check.get("nonPublic")
        first, rest = env["classPath"].split(os.pathsep, 1) if os.pathsep in env["classPath"] else (env["classPath"], "")
        where = ["--classes", first, *(["--classpath", rest] if rest else [])] if own else \
            ["--classes", str(env["classes"]), "--classpath", env["classPath"]]
        return ["prove", entry, *where, "--assume", check["guard"], "--assert", check["post"], *extra, *common]
    old, new = before
    guard = ["--assume", check["assume"]] + (["--unchanged-unless", check["unless"]] if check.get("unless") else [])
    return ["equivalence", "--before", str(old), "--after", str(new), "--target", check["entry"], *guard, *common]


def call(exe, args, env, out, limit):
    """One checker process, with its CPU time and peak memory."""
    err = out.with_suffix(".err")
    clean = {"HOME": str(env["home"]), "JAVA_HOME": str(env["jdk"]), "PATH": f"{env['jdk']}/bin:/usr/bin:/bin",
             "TMPDIR": str(env["tmp"]), "LANG": "C.UTF-8", **{k: v for k, v in os.environ.items() if k.startswith("JVMCONTRACT_") and k != "JVMCONTRACT_LIB_TREE"}}
    started = time.monotonic()
    with open(out, "w") as o, open(err, "w") as e:
        process = subprocess.Popen([exe, *args], cwd=env["cwd"], env=clean, stdin=subprocess.DEVNULL, stdout=o, stderr=e,
                                   start_new_session=True)
        late, used = wait_measured(process, limit, process_group=True)
    measured = {"seconds": round(time.monotonic() - started, 3), "cpuSeconds": round(used.ru_utime + used.ru_stime, 3),
                "peakBytes": used.ru_maxrss * 1024}
    note = err.read_text(errors="replace").strip()
    err.unlink()
    return ("timed-out" if late else process.returncode), measured, note


def statistics(row):
    """What the checker says of its own work: the native run's counters, and how each run ended."""
    native = wire.at(row, "search", "native")
    runs = wire.at(row, "search", "runs")
    return {**(native if isinstance(native, dict) else {}),
            "runs": [{k: r.get(k) for k in ("checker", "purpose", "ended", "ending", "seconds")} for r in runs or []]}


def integers(row):
    """The witness, or None where the answer names no input or one that is not an integer."""
    values = []
    for item in wire.at(row, "counterexample", "inputs") or [{}]:
        value = item.get("value")
        if isinstance(value, str) and value.lstrip("-").isdigit():
            value = int(value)
        if type(value) is not int:
            return None
        values.append(value)
    return values


def expected_return(check, values):
    """The JVM answer required by a study or by one of the direct divBy1000 claims."""
    if check["post"] == "result":
        return "return true"
    if check["entry"] != "com.fasterxml.jackson.core.io.NumberOutput#divBy1000" or len(values) != 1:
        return None
    number, = values
    guards = {"true": True, "number >= 0": number >= 0, "number == -1": number == -1}
    if not -(1 << 31) <= number < 1 << 31 or not guards.get(check["guard"]):
        return None
    if check["post"] == "result == number / 1000":
        quotient = abs(number) // 1000
        return f"return {-quotient if number < 0 else quotient}"
    literal = re.fullmatch(r"result == (-?\d+)", check["post"])
    return f"return {literal[1]}" if literal else None


def judge(check, side, status, row, pair, base):
    """The disposition of one outcome, by the registration's rules."""
    facts = wire.facts(row)
    stated = {"mode": wire.at(row, "stated", "gap_mode"), "engine": wire.at(row, "stated", "checker", "engine")}
    base.update(facts={k: facts[k] for k in ("verdict", "complete", "vacuity", "fresh", "reproduced", "replayedBy")},
                gaps=facts["assumedGaps"] + facts["contractGaps"], stated=stated, statistics=statistics(row))
    if facts["verdict"] == "verified":
        ok = facts["complete"] and facts["proof"] and facts["vacuity"] == "non-vacuous" and facts["fresh"] and not base["gaps"]
        if ok and stated == {"mode": "strict", "engine": "native"}:
            return dict(base, outcome="established")
        return dict(base, outcome="undecided", blocker="the proof does not qualify")
    if facts["verdict"] == "violation":
        values = integers(row)
        if values is None:
            return dict(base, outcome="undecided", blocker="the answer names no input made of integers")
        base["witness"] = values
        if check["kind"] == "equivalence":
            got = {s: replay(pair[s], check["entry"], values) for s in SIDES}
            base["replay"] = got
            if got["parent"] != got["fix"]:
                return dict(base, outcome="refuted")
            return dict(base, outcome="undecided", blocker="both versions agree on the JVM at the witness")
        expected = expected_return(check, values)
        if expected is None:
            return dict(base, outcome="undecided", blocker="no replay oracle for this input and claim")
        got = {s: replay(pair[s], check["entry"], values) for s in SIDES if s in check["predict"]}
        base["replay"] = got
        fails = got[side] != expected
        return dict(base, outcome="refuted") if fails else dict(base, outcome="undecided", blocker="the JVM does not reproduce the witness")
    return dict(base, outcome="undecided", blocker=(row.get("problem") or "no verdict"))


def run(name, label, only, seconds, registration, part=None, tables=True, runs=HERE / "runs"):
    reg = json.loads(registration.read_text())
    case = reg["cases"][name]
    options = {**reg["options"], **{k: case[k] for k in ("unwind", "array", "seconds") if k in case}}
    if seconds:
        options["seconds"] = seconds
    unknown = (only or set()) - {c["id"] for c in case["checks"]}
    if unknown:
        raise SystemExit(f"{name} has no obligation {sorted(unknown)}")
    out = runs / label / (f"{name}-{part}" if part else name)
    if out.exists():
        shutil.rmtree(out)
    (out / "raw").mkdir(parents=True)
    exe = os.environ["JVMCONTRACT"]
    log = {"case": name, "part": part, "label": label, "registration": {"file": registration.name, "sha256": sha(registration)},
           "options": options, "checker": {"sha256": sha(exe), "libTree": os.environ.get("JVMCONTRACT_LIB_TREE"),
                                            "settings": {k: v for k, v in os.environ.items() if k.startswith("JVMCONTRACT_") and k != "JVMCONTRACT_LIB_TREE"}},
           "job": os.environ.get("VERIFY_JOB_ID"), "source": os.environ.get("VERIFY_SOURCE_COMMIT"), "sides": {}, "checks": []}
    try:
        for file, digest in case["files"].items():
            require(sha(HERE / "cases" / name / file) == digest, f"{file} differs from the registered study")
        replays = {"Replay.java": reg["replay"], **({"TypedReplay.java": reg["typedReplay"]} if "typedReplay" in reg else {})}
        for file, digest in replays.items():
            require(sha(HERE / file) == digest, f"{file} differs from the registration")
        jdk = Path(reg["jdk"]["path"]).expanduser()
        with tempfile.TemporaryDirectory(prefix="proof-01-") as scratch:
            work = Path(scratch)
            laid = prepared(case, work)
            pair = {}
            for side in SIDES:
                home = work / side
                classes, tools = home / "classes", home / "replay"
                for folder in (classes, tools, home / "home", home / "tmp"):
                    folder.mkdir(parents=True)
                path = laid[side]["classPath"]
                sources = [HERE / "cases" / name / f for f in (case.get("sources") or {}).get(side) or case["files"]]
                javac = [jdk / "bin/javac", "-proc:none", "-parameters", "-g", "-encoding", "UTF-8", "-nowarn"]
                subprocess.run([*javac, "-cp", path, "-d", classes, *sources], check=True, timeout=120, capture_output=True)
                subprocess.run([*javac, "-d", tools, *(HERE / file for file in replays)], check=True, timeout=120, capture_output=True)
                pair[side] = env = {"java": jdk / "bin/java", "jdk": jdk, "cwd": home, "home": home / "home", "tmp": home / "tmp",
                                    "classes": classes, "classPath": path, "typed": "typedReplay" in reg,
                                    "launch": os.pathsep.join([str(tools), str(classes), path])}
                subjects = case["subject"] + (case.get("subjectFix") or [] if side == "fix" else [])
                origins = jvm(env, "Replay", [f"origin {c}" for c in subjects])
                own = laid[side]["files"][0]["file"]
                require(all(o.split(" ")[1].endswith("/" + own) for o in origins), f"a subject is not loaded from {own}: {origins}")
                table = {}
                if tables and any(side in expected for expected in case["table"].values()):
                    for line in jvm(env, "Table", limit=case.get("tableSeconds", 300)):
                        key, calls, wrong, first, *rest = line.split(" ")
                        expected = case["table"][key][side]
                        table[key] = {"calls": int(calls), "mismatches": int(wrong), "first": first, "predicted": expected,
                                      "asPredicted": int(wrong) > 0 if expected == "some" else int(wrong) == expected,
                                      **({"exceptions": int(rest[0])} if rest else {})}
                log["sides"][side] = {"classPath": laid[side]["files"], "origins": origins, "table": table,
                                      "studies": {p.name: sha(p) for p in sorted(classes.glob("*.class"))}}
                write(out / "summary.json", log)
            unpacked = None
            for check in case["checks"]:
                if only and check["id"] not in only:
                    continue
                for side, predicted in check["predict"].items():
                    env = pair["fix" if side == "pair" else side]
                    before = None
                    if check["kind"] == "equivalence":
                        archives = [pair[s]["classPath"].split(os.pathsep)[0] for s in SIDES]
                        if not check.get("fromJar"):
                            unpacked = unpacked or [classes_of(a, work / f"unpacked-{i}") for i, a in enumerate(archives)]
                        before = archives if check.get("fromJar") else unpacked
                    args = argv(check, options, side, env, before)
                    raw = out / "raw" / f"{check['id']}-{side}.json"
                    status, measured, note = call(exe, args, env, raw, options["seconds"] + 60)
                    base = {"id": check["id"], "side": side, "role": check["role"], "predicted": EXPECT[predicted], **measured,
                            "exit": status, "raw": raw.name, "rawSha256": sha(raw)}
                    decoded, end = wire.read(raw.read_text(), check["kind"], status if type(status) is int else 2, rows=1)
                    if type(status) is int and status not in (0, 1, 2):
                        # The checker stops itself at a wrong step of its own (JVMCONTRACT_CHECK_STEPS=1).
                        row = dict(base, outcome="undecided", blocker=note[:1000] or f"the checker stopped ({status})", crashed=True)
                    elif status == "timed-out" or not end.ok:
                        row = dict(base, outcome="undecided", blocker=note.splitlines()[-1] if note else f"no outcome ({status})")
                    else:
                        row = judge(check, side, status, decoded.outcomes[0], pair, base)
                    row["asPredicted"] = row["outcome"] == row["predicted"]
                    log["checks"].append(row)
                    write(out / "summary.json", log)
                    print(f"{row['id']:22} {side:7} {row['outcome']:12} {'as predicted' if row['asPredicted'] else 'NOT as predicted':17}"
                          f"{row['seconds']:9.3f} s  {(row.get('blocker') or str(row.get('witness') or ''))[:230]}", flush=True)
    except (Stop, subprocess.SubprocessError, StopIteration, OSError) as problem:
        detail = getattr(problem, "stderr", None)
        log["stopped"] = f"{problem}{': ' + detail[-1500:] if isinstance(detail, str) and detail else ''}"
        raise
    finally:
        write(out / "summary.json", log)
    # An impossible verdict is a failure of the measurement, and so is a checker that stops itself. An open obligation is a result.
    wrong = [c for c in log["checks"] if c.get("crashed") or c["outcome"] != "undecided" and not c["asPredicted"] and c["role"] in ("negative", "must-stay-open", "positive")]
    return 1 if wrong else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("case")
    parser.add_argument("label")
    parser.add_argument("--only", default="")
    parser.add_argument("--part")
    parser.add_argument("--runs", type=Path, default=HERE / "runs", help="a folder outside the checkout, for a probe")
    parser.add_argument("--no-table", action="store_true")
    parser.add_argument("--seconds", type=int)
    parser.add_argument("--registration", type=Path, default=HERE / "registration.json")
    a = parser.parse_args()
    return run(a.case, a.label, set(filter(None, a.only.split(","))), a.seconds, a.registration.resolve(), a.part, not a.no_table, a.runs.expanduser().resolve())


if __name__ == "__main__":
    sys.exit(main())
