"""Every schedule of a scenario's actors on the original classes, run on the JVM itself.

A scenario is a small Java class beside the project's own, with `actor0()` … `actorN-1()` (one call an actor makes),
`observe()` (the terminal observation, as a string) and an optional `setup()`. The route launches the pinned JVM
under its debugger interface (`java/schedules/ScheduleController.java`), holds each actor at the first instruction
of its call, and runs one instruction of one actor at a time. No class is rewritten and no method of the project or
the JDK is replaced by a summary: what an instruction does is what the JVM does with it.

The order is chosen here. One run follows a schedule prefix and then lets the first enabled actor go on. From each
finished run the explorer reads which transitions of different actors touched the same memory, monitor or park
permit with nothing ordering them, and asks for the run that takes them the other way round (dynamic partial-order
reduction, Flanagan and Godefroid 2005, with backtrack sets and no sleep sets). When no such request is left, every
order of dependent transitions has been run, and the observations seen are all there are under sequential
consistency for this initial state. The result says which observations were reached, with a schedule for each that
was run a second time, or the first operation the controller refused.

What it rests on, and what a reader checks (`lib/python/schedule_cover.py` does, from the run records alone):

- every field access, array access, monitor instruction, call, return and throw heads a transition of its own, and
  the instructions logged after it are none of those;
- a transition's footprint is the object and field the JVM reported for a field access, the array or the object of
  an unsafe access where the frame's instructions tell it (else any), the monitor taken or left, the permit parked
  on or given;
- a call that ran no Java frame is one of the native methods with a registered effect, or the run is refused;
- class loading, initialization, linkage and the JVM's own exceptions run whole and are listed;
- two runs that share a schedule prefix executed the same instructions along it.

    python3 examples/tools/targets/schedule_explorer.py explore --jdk HOME --classpath CP --scenario NAME --actors N --out DIR
    python3 examples/tools/targets/schedule_explorer.py check DIR [--allowed OBSERVATION ...]
    python3 examples/tools/targets/schedule_explorer.py witness DIR --terminal OBSERVATION [--only CLASS-PREFIX ...]
"""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "java/schedules"
SCHEMA = "schedule-cover/v1"
sys.path.insert(0, str(HERE.parents[2] / "lib/python"))


class Stop(Exception):
    """The exploration cannot go on: a build that failed, a run that did not repeat itself."""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(jdk, into):
    """Compile the controller and the launcher with the JDK they will run on. Returns (controller, launcher) folders."""
    into = Path(into)
    controller, launcher = into / "controller", into / "launcher"
    stamp = into / "sources.json"
    sources = {name: sha256(SOURCES / name) for name in ("ScheduleController.java", "ScheduleMain.java")}
    wanted = {"jdk": str(jdk), "sources": sources}
    if stamp.is_file() and json.loads(stamp.read_text()) == wanted:
        return controller, launcher
    for folder, name in ((controller, "ScheduleController.java"), (launcher, "ScheduleMain.java")):
        folder.mkdir(parents=True, exist_ok=True)
        done = subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(folder), str(SOURCES / name)],
                              capture_output=True, text=True)
        if done.returncode:
            raise Stop(f"javac failed on {name}: {done.stderr.strip()[-2000:]}")
    stamp.write_text(json.dumps(wanted))
    return controller, launcher


# ---------------------------------------------------------------- which transitions depend on each other

def writes(entry):
    return "w" in entry[-2] if entry[0] == "u" else "w" in (entry[3] if entry[0] == "f" else entry[2])


def conflict(x, y):
    """Whether two footprint entries of different actors may not be reordered."""
    a, b = x[0], y[0]
    if a == "m" or b == "m":
        return a == b and x[1] == y[1] and x[1] != -1
    if a == "p" or b == "p":
        return a == b and x[1] == y[1]
    if not (writes(x) or writes(y)):
        return False
    if a > b:
        x, y, a, b = y, x, b, a
    if a == "F":                                    # a field of an object that was not told: F, a, f, s, u come after
        return (b in ("F", "f", "s") and _name(x) == _name(y)) or (b == "u" and y[4] != "array")
    if a == "a":
        if b == "a":
            return (x[1] == y[1] or "*" in (x[1], y[1])) and (x[3] == y[3] or -1 in (x[3], y[3]))
        return b == "u" and (y[1] == -1 or (y[4] == "array" and x[3] in (-1, y[1])))
    if a == "f":
        if b == "f":
            return x[1] == y[1] and x[2] == y[2]
        return b == "u" and y[1] in (-1, x[1])
    if a == "s":
        if b == "s":
            return x[1] == y[1]
        return b == "u" and (y[1] == -1 or y[4] == "class:" + x[1].rsplit(".", 1)[0])
    return x[1] == y[1] or -1 in (x[1], y[1])       # two unsafe accesses


def _name(entry):
    """A field by its own name alone: where the object was not told, the class the instruction names may be a subclass."""
    return (entry[2] if entry[0] == "f" else entry[1]).rsplit(".", 1)[-1]


def dependent(first, second):
    return any(conflict(x, y) for x in first for y in second)


def requests(events, actors):
    """For each race this run shows, a position and actors: one of them must also be tried there, or (third
    member true) every one of them.

    Vector clocks give the order the run's dependent transitions impose. A transition j of actor p races with an
    earlier transition i of another actor when the two depend on each other and i is not ordered before what p had
    done when it reached j. The other order is then asked for at i: by p itself when it was enabled there, else by an
    actor that was and that p's transition waits for, else by every actor that was enabled."""
    clocks, last, asked = [], [None] * actors, []
    for j, event in enumerate(events):
        p = event["a"]
        before = list(clocks[last[p]]) if last[p] is not None else [0] * actors
        clock = list(before)
        if event["fp"]:
            for i in range(j):
                other = events[i]
                if other["a"] == p or not other["fp"] or not dependent(other["fp"], event["fp"]):
                    continue
                if clocks[i][other["a"]] > before[other["a"]]:
                    enabled = other["en"]
                    if p in enabled:
                        wanted = (p,)
                    else:
                        wanted = tuple(sorted({events[k]["a"] for k in range(i + 1, j) if events[k]["a"] in enabled
                                               and clocks[k][events[k]["a"]] <= before[events[k]["a"]]}))
                    asked.append((i, wanted, False) if wanted else (i, tuple(enabled), True))
                clock = [max(a, b) for a, b in zip(clock, clocks[i])]
        clock[p] += 1
        clocks.append(clock)
        last[p] = j
    return asked


# ---------------------------------------------------------------- the exploration

def one_run(jdk, controller, classpath, scenario, actors, schedule, out, *, vm_options=(), timed_waits=None, max_transitions=None,
            blind=(), timeout=600):
    command = [str(Path(jdk) / "bin/java"), "-cp", str(controller), "ScheduleController", "--classpath", classpath, "--scenario", scenario,
               "--actors", str(actors), "--schedule", ",".join(map(str, schedule)), "--out", str(out)]
    for option in vm_options:
        command += ["--vm-option", option]
    if timed_waits:
        command += ["--timed-waits", timed_waits]
    if max_transitions:
        command += ["--max-transitions", str(max_transitions)]
    for op in blind:
        command += ["--blind", str(op)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if done.returncode or not Path(out).is_file():
        raise Stop(f"the controller failed on schedule {schedule}: {(done.stderr or done.stdout).strip()[-2000:]}")
    return json.loads(Path(out).read_text())


def same_instructions(a, b):
    return (a["a"], a["at"], a["op"]) == (b["a"], b["at"], b["op"])


def same_execution(original, again):
    """Whether a replay from the initial state repeated every choice, instruction, local tail and terminal fact."""
    end_a, end_b = original["terminal"], again["terminal"]
    return (again.get("given") == original["choices"] == again["choices"]
            and all(type(actor) is int for key in ("given", "choices") for actor in again[key])
            and again["choices"] == [e["a"] for e in again["events"]]
            and len(original["events"]) == len(again["events"])
            and again.get("preludes") == original.get("preludes")
            and end_b.get("kind") in ("complete", "blocked")
            and isinstance(end_b.get("waiting"), list)
            and (end_b["kind"] == "complete") == (not end_b["waiting"])
            and end_b["kind"] == end_a.get("kind")
            and end_b.get("observation") == end_a.get("observation")
            and end_b.get("ends") == end_a.get("ends")
            and all(type(w.get("actor")) is int for w in end_b["waiting"])
            and [w["actor"] for w in end_b["waiting"]] == [w["actor"] for w in end_a["waiting"]]
            and all(same_instructions(a, b) and a["tail"] == b["tail"] and a["en"] == b.get("en")
                    and type(b["a"]) is int and all(type(actor) is int for actor in b["en"])
                    for a, b in zip(original["events"], again["events"])))


def search(run, actors, keep, *, max_runs=20000, stop_on_outside=None, progress=None, _early=None):
    """The exploration over any `run(schedule) -> record`: every order of dependent transitions, each run once.

    `keep(record)` is called for each run. Returns (runs, terminals, refusal, stopped): the number of transitions of
    each run, the terminal observations with the first schedule that reached each, the refusal that ended the search
    or None, and the reason it stopped short or None.

    When `stop_on_outside` is given (an explicit single-property allowed set), the search replays the first run whose
    terminal observation lies outside that set immediately from the initial state and stops as soon as that witness
    repeats (`complete=False`). Exhaustive exploration (`stop_on_outside=None`) remains the default.

    A request is run as soon as a run asks for it, shallowest first, and the search takes that run up when it
    reaches the request, deepest first as before. A complete search therefore makes the same runs as one that makes
    each on arrival, and an observation one request away from a run already made is reached before everything
    under a deeper request has been worked through."""
    allowed_list = None
    allowed_set = None
    if stop_on_outside is not None:
        allowed_list = list(stop_on_outside)
        if not allowed_list or not all(isinstance(item, str) for item in allowed_list):
            raise ValueError("stop_on_outside requires at least one allowed observation string")
        allowed_set = frozenset(allowed_list)
    runs, terminals, first_records, refusal, stopped = [], {}, {}, None, None
    ahead = {}                      # (position, actor) of an open request -> the run that takes it, packed

    def made(record):
        nonlocal refusal, stopped
        keep(record)
        index = len(runs)
        runs.append(len(record["events"]))
        end = record["terminal"]
        if end["kind"] == "refused":
            refusal = {**end, "run": index, "schedule": record["choices"]}
            return
        key = end["observation"] + " | " + end["ends"]
        if key not in terminals:
            terminals[key] = {
                "kind": end["kind"], "observation": end["observation"], "ends": end["ends"], "runs": 0, "first": index,
                "schedule": record["choices"], "waiting": end["waiting"]}
            first_records[key] = record
        terminals[key]["runs"] += 1
        if progress and len(runs) % 50 == 0:
            progress(len(runs), sum(runs))
        if allowed_set is not None and end["observation"] not in allowed_set:
            again = run(record["choices"])
            repeated = same_execution(record, again)
            keep({**again, "replayOf": index})
            stopped = (f"stopped after repeating outside witness {end['observation']!r} on run {index}"
                       if repeated else
                       f"stopped after outside witness {end['observation']!r} on run {index} did not repeat on replay")
            if _early is not None:
                _early["earlyStop"] = {"objective": "first-outside-witness", "allowed": allowed_list,
                                       "witnessRun": index, "terminal": key}
                _early["replays"] = [{"terminal": key, "schedule": record["choices"], "of": index, "repeated": repeated}]

    record = run([])
    made(record)
    nodes = []
    depth = 0
    while refusal is None and stopped is None:
        events = record["events"]
        nodes = nodes[:depth + 1 if nodes else 0]
        for event in events[len(nodes):]:
            nodes.append({"enabled": event["en"], "chosen": event["a"], "ask": {event["a"]}, "done": {event["a"]}})
        for position, wanted, every in requests(events, actors):
            node = nodes[position]
            if every:
                node["ask"].update(wanted)
            elif not node["ask"] & set(wanted):
                node["ask"].add(wanted[0])
        for position, node in enumerate(nodes):
            for actor in sorted(node["ask"] - node["done"]):
                if (position, actor) in ahead or refusal is not None or stopped is not None:
                    continue
                if len(runs) >= max_runs:
                    stopped = f"{max_runs} runs made and a further order still asked for"
                    continue
                other = run([earlier["chosen"] for earlier in nodes[:position]] + [actor])
                again = other["events"]
                if other["terminal"]["kind"] != "refused" or len(again) > position:
                    if any(not same_instructions(a, b) for a, b in zip(events[:position], again)) or len(again) <= position or again[position]["a"] != actor:
                        raise Stop(f"run {len(runs)} did not repeat the instructions of the run it continues: the scenario is not deterministic under a schedule")
                made(other)
                if refusal is None and stopped is None:
                    ahead[(position, actor)] = zlib.compress(json.dumps(other, separators=(",", ":")).encode())
        if refusal is not None or stopped is not None:
            break
        depth = next((d for d in range(len(nodes) - 1, -1, -1) if nodes[d]["ask"] - nodes[d]["done"]), None)
        if depth is None:
            break
        actor = min(nodes[depth]["ask"] - nodes[depth]["done"])
        nodes[depth]["done"].add(actor)
        nodes[depth]["chosen"] = actor
        record = json.loads(zlib.decompress(ahead.pop((depth, actor))))
    if _early is not None:
        _early["firstRecords"] = first_records
    return runs, terminals, refusal, stopped


def cover(run, actors, keep, *, max_runs=20000, stop_on_outside=None, progress=None):
    """Search, then run the first schedule of each terminal observation a second time. Returns the receipt's core.

    The second run is made whether or not the search went on to its end: a schedule that ended outside what a claim
    allows refutes the claim from a search that stopped at its run limit or at a refusal too, and is reported as run
    twice, so it is run twice."""
    whole = {}
    early_state = {}

    def kept(record):
        if "replayOf" not in record:
            for _, root, _ in record.get("bundles", ()):
                whole[root.rsplit(":", 1)[0]] = whole.get(root.rsplit(":", 1)[0], 0) + 1
        keep(record)

    runs, terminals, refusal, stopped = search(run, actors, kept, max_runs=max_runs, stop_on_outside=stop_on_outside,
                                               progress=progress, _early=early_state)
    if "earlyStop" in early_state:
        replays = early_state["replays"]
    else:
        replays = []
        first_records = early_state.get("firstRecords", {})
        for key, seen in terminals.items():
            again = run(seen["schedule"])
            original = first_records.get(key)
            repeated = (same_execution(original, again) if original is not None else
                        again["terminal"].get("observation", "") + " | " + again["terminal"].get("ends", "") == key
                        and again["choices"] == seen["schedule"])
            replays.append({"terminal": key, "schedule": seen["schedule"], "of": seen["first"], "repeated": repeated})
            keep({**again, "replayOf": seen["first"]})
    result = {"complete": refusal is None and stopped is None, "refusal": refusal, "stopped": stopped,
              "runs": len(runs), "transitions": sum(runs), "longestRun": max(runs),
              "terminals": sorted(terminals.values(), key=lambda t: t["first"]), "replays": replays, "ranWhole": whole}
    if stop_on_outside is not None:
        result["searchObjective"] = "first-outside-witness"
    if "earlyStop" in early_state:
        result["earlyStop"] = early_state["earlyStop"]
    return result


def explore(jdk, classpath, scenario, actors, out, *, max_runs=20000, stop_on_outside=None, vm_options=(), timed_waits=None,
            max_transitions=None, blind=(), progress=None):
    """Run every order of dependent transitions and write the record of it to `out`. Returns the receipt."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    controller, launcher = build(jdk, out / "build")
    whole = os.pathsep.join([str(launcher), classpath])
    options = dict(vm_options=vm_options, timed_waits=timed_waits, max_transitions=max_transitions, blind=blind)
    jvm = {}

    def run(schedule):
        record = one_run(jdk, controller, whole, scenario, actors, schedule, out / "run.json", **options)
        (out / "run.json").unlink()
        log = out / "run.json.jvm.txt"
        if log.is_file():
            text = log.read_text(errors="replace").strip()
            log.unlink()
            if text:
                record["jvmOutput"] = text[-2000:]
        jvm.setdefault("name", record["jvm"])
        return record

    with gzip.open(out / "runs.jsonl.gz", "wt") as lines:
        core = cover(run, actors, lambda record: lines.write(json.dumps(record, separators=(",", ":")) + "\n"),
                     max_runs=max_runs, stop_on_outside=stop_on_outside, progress=progress)
    receipt = {"schema": SCHEMA, "scenario": scenario, "actors": actors, "memoryModel": "sequential consistency",
               "jvm": jvm["name"], "jdk": jdk_release(jdk), "vmOptions": ["-Xint", *vm_options], "timedWaits": timed_waits,
               "sources": {name: sha256(SOURCES / name) for name in ("ScheduleController.java", "ScheduleMain.java")},
               "explorer": sha256(__file__), **core,
               "records": {"file": "runs.jsonl.gz", "sha256": sha256(out / "runs.jsonl.gz")},
               "seconds": round(time.monotonic() - started, 1)}
    if blind:
        receipt["blind"] = list(blind)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def explore_case(jdk, sources, scenario, actors, entries, out, **options):
    """Explore a scenario against a project's archives, for a case's job.

    `sources` are the scenario's Java files, the scenario class's own first. `entries` is the class path in order,
    each `{"file": PATH, "role": "original" | "dependency"}`: the archives under study are `original`. The scenario
    is compiled here against that class path, and `classpath.json` beside the receipt says what the explored JVM
    loaded from, by digest and role: the review holds the originals to the archives its job ran."""
    out = Path(out)
    classes = out / "build/scenario"
    classes.mkdir(parents=True, exist_ok=True)
    joined = os.pathsep.join(str(entry["file"]) for entry in entries)
    done = subprocess.run([str(Path(jdk) / "bin/javac"), "-nowarn", "-d", str(classes), "-cp", joined, *map(str, sources)], capture_output=True, text=True)
    if done.returncode:
        raise Stop(f"javac failed on the scenario: {done.stderr.strip()[-2000:]}")
    compiled = hashlib.sha256()
    compiled_classes = []
    for path in sorted(classes.rglob("*.class")):
        rel_class = path.relative_to(classes).as_posix()
        compiled_classes.append(rel_class)
        compiled.update(rel_class.encode() + b"\0" + path.read_bytes())
    if scenario.replace(".", "/") + ".class" not in compiled_classes:
        raise Stop(f"registered sources did not compile the scenario class {scenario}")
    archive_classes = {"ScheduleMain.class", "ScheduleMain$Call.class", "ScheduleMain$Observer.class"}
    for entry in entries:
        entry_path = Path(entry["file"])
        if entry_path.is_dir():
            archive_classes.update(p.relative_to(entry_path).as_posix() for p in entry_path.rglob("*.class"))
        else:
            with zipfile.ZipFile(entry_path) as jar:
                archive_classes.update(name for name in jar.namelist() if name.endswith(".class"))
    shadowed = sorted(set(compiled_classes) & archive_classes)
    if shadowed:
        raise Stop(f"scenario helper shadows classpath class {shadowed[0]}")
    listing = [{"file": str(entry["file"]), "sha256": sha256(entry["file"]), "role": entry["role"]} for entry in entries]
    listing.append({"file": "build/scenario", "sha256": compiled.hexdigest(), "role": "scenario", "class": scenario,
                    "classes": compiled_classes, "sourceSha256": sha256(sources[0]),
                    "sources": [{"file": Path(path).name, "sha256": sha256(path)} for path in sources]})
    (out / "classpath.json").write_text(json.dumps(listing, indent=2) + "\n")
    return explore(jdk, os.pathsep.join([str(classes), joined]), scenario, actors, out, **options)


MNEMONICS = {0xb2: "getstatic", 0xb3: "putstatic", 0xb4: "getfield", 0xb5: "putfield", 0xb6: "invokevirtual", 0xb7: "invokespecial",
             0xb8: "invokestatic", 0xb9: "invokeinterface", 0xba: "invokedynamic", 0xbf: "athrow", 0xc2: "monitorenter", 0xc3: "monitorexit",
             **{0x2e + i: name + "aload" for i, name in enumerate("ilfdabcs")}, **{0x4f + i: name + "astore" for i, name in enumerate("ilfdabcs")},
             **{0xac + i: name + "return" for i, name in enumerate(("i", "l", "f", "d", "a", ""))}}


def witness(folder, terminal, only=()):
    """The schedule that reached one observation, as lines: actor, instruction, what it touched. `only` keeps the
    transitions whose instruction is in a class with one of those name prefixes, and every one with a footprint."""
    folder = Path(folder)
    receipt = json.loads((folder / "receipt.json").read_text())
    seen = next(t for t in receipt["terminals"] if t["observation"] == terminal or t["observation"] + " | " + t["ends"] == terminal)
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        record = next(r for i, r in enumerate(map(json.loads, lines)) if i == seen["first"])
    rows = []
    for position, event in enumerate(record["events"]):
        if only and not event["at"].startswith(tuple(only)):
            continue
        rows.append(f"{position:5d}  actor {event['a']}  {event['at']}  {MNEMONICS.get(event['op'], hex(event['op']))}"
                    + (f"  {json.dumps(event['fp'])}" if event["fp"] else "") + (f"  ({event['note']})" if event.get("note") else ""))
    return rows


def jdk_release(jdk):
    release = Path(jdk) / "release"
    fields = dict(line.split("=", 1) for line in release.read_text().splitlines() if "=" in line) if release.is_file() else {}
    return {key: fields[key].strip('"') for key in ("JAVA_RUNTIME_VERSION", "JAVA_VERSION", "IMPLEMENTOR") if key in fields}


def check(folder, allowed=None):
    """Read a result folder again with the independent checker. Returns its summary; raises ValueError when it does not hold."""
    import schedule_cover
    folder = Path(folder)
    receipt = json.loads((folder / "receipt.json").read_text())
    if sha256(folder / receipt["records"]["file"]) != receipt["records"]["sha256"]:
        raise ValueError("the run records are not the ones the receipt names")
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        records = [json.loads(line) for line in lines]
    return schedule_cover.verify(receipt, records, allowed=allowed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("explore")
    one.add_argument("--jdk", required=True)
    one.add_argument("--classpath", required=True)
    one.add_argument("--scenario", required=True)
    one.add_argument("--actors", type=int, required=True)
    one.add_argument("--out", required=True)
    one.add_argument("--max-runs", type=int, default=20000)
    one.add_argument("--max-transitions", type=int)
    one.add_argument("--timed-waits", choices=["never-expire"])
    one.add_argument("--vm-option", action="append", default=[])
    one.add_argument("--stop-on-outside", action="append", metavar="OBSERVATION",
                     help="explicit single-property early stop: stop once a terminal outside these allowed observations repeats")
    two = commands.add_parser("check")
    two.add_argument("folder")
    two.add_argument("--allowed", action="append")
    three = commands.add_parser("witness")
    three.add_argument("folder")
    three.add_argument("--terminal", required=True)
    three.add_argument("--only", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "explore":
            receipt = explore(args.jdk, args.classpath, args.scenario, args.actors, args.out, max_runs=args.max_runs,
                              stop_on_outside=args.stop_on_outside, vm_options=args.vm_option,
                              timed_waits=args.timed_waits, max_transitions=args.max_transitions,
                              progress=lambda runs, steps: print(f"{runs} runs, {steps} transitions", file=sys.stderr))
            print(json.dumps({key: receipt[key] for key in ("complete", "runs", "transitions", "refusal", "stopped", "seconds")}))
            for terminal in receipt["terminals"]:
                print(f"{terminal['kind']}: {terminal['observation']} | {terminal['ends']} ({terminal['runs']} runs, first {terminal['first']})")
            return 0 if receipt["complete"] else 1
        if args.command == "witness":
            print("\n".join(witness(args.folder, args.terminal, args.only)))
            return 0
        summary = check(args.folder, allowed=args.allowed)
        print(json.dumps(summary, indent=2))
        return 0
    except (Stop, ValueError) as problem:
        print(problem, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
