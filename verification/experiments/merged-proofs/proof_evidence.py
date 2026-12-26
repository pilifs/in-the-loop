"""Read committed measurements offline. Never execute a job, registry, checker or JVM."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "lib/python"), str(ROOT / "jobs")]
import batch as batches  # noqa: E402
import jvmcontract_io as wire  # noqa: E402

AR = "verification/experiments/proof-01-arithmetic"
IO = "verification/experiments/proof-03-stateful-io"
PARTS = {"tables": 24, "random": 22, "months": 1, "io": 28, "programs": 1}
SIDES = ("parent", "fix")
HEX = re.compile("[0-9a-f]{40}")
ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, tarfile.TarError, EOFError)


class Alarm(ValueError):
    """Evidence contradicts a check. No further portion may start."""


class MissingReceipt(ValueError):
    """The current receipt itself is absent. Missing outputs are separate errors."""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


class Git:
    """One batch reader. Only exact commits and relative paths are accepted."""
    def __enter__(self):
        self.process = subprocess.Popen(["git", "--no-replace-objects", "cat-file", "--batch"], cwd=ROOT,
                                        env={"PATH": "/usr/bin:/bin", "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
                                             "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"},
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.wait()

    def read(self, rev, path, *, tree=False):
        require(HEX.fullmatch(rev) and not re.search(r"[\r\n\0]", path)
                and all(p not in ("", ".", "..") for p in path.split("/")), "invalid Git input")
        self.process.stdin.write(f"{rev}:{path}\n".encode())
        self.process.stdin.flush()
        stream = self.process.stdout
        head = stream.readline().split()
        if head[-1:] == [b"missing"]:
            raise FileNotFoundError("missing committed input")
        require(len(head) == 3, "unexpected Git response")
        data = stream.read(int(head[2]))
        require(len(data) == int(head[2]) and stream.read(1) == b"\n", "truncated Git object")
        require(head[1] == (b"tree" if tree else b"blob"), "unexpected Git object")
        return head[0].decode() if tree else data


def registry(read, rev):
    """The schedules partition the registrations. Never infer expected sides from completed work."""
    entries, aliases, tables = {}, [], {}
    for suffix in ("", ".overloads", ".calendar", ".divisors", ".every", ".leaps", ".periods", ".months"):
        name = f"registration{suffix}.json"
        raw = read(rev, f"{AR}/{name}")
        reg = decode(raw)
        for case, info in reg["cases"].items():
            options = {**reg["options"], **{k: info[k] for k in ("unwind", "array", "seconds") if k in info}}
            for c in info["checks"]:
                key = (case, c["id"])
                if key in entries:
                    previous = entries[key]
                    require(previous["check"] == c and name == "registration.overloads.json"
                            and previous["file"] == "registration.json", "conflicting arithmetic registration")
                    aliases.append({"case": case, "id": c["id"], "from": previous["file"], "to": name})
                entries[key] = dict(check=c, file=name, sha=digest(raw), options=options)
    require((len(entries), len(aliases)) == (127, 5), "expected 132 entries including five restatements")
    scheduled = set()
    for label, part in (("checked", "tables"), ("months", "months")):
        for row in decode(read(rev, f"{AR}/{label}.manifest.json"))["rows"]:
            if row["row"].startswith("random-"):
                continue
            args = shlex.split(row["override"]["steps"][0]["run"])
            case = args[2]
            name = Path(args[args.index("--registration") + 1]).name if "--registration" in args else "registration.json"
            only = args[args.index("--only") + 1].split(",") if "--only" in args else None
            require(row["row"] == case + "-" + args[args.index("--part") + 1], "wrong table name")
            subset = {i: info for (owner, i), info in entries.items()
                      if owner == case and info["file"] == name and (only is None or i in only)}
            require(subset and (only is None or sorted(only) == sorted(subset)), "table selection differs")
            sides = {}
            for i, info in subset.items():
                require((case, i) not in scheduled, "check scheduled more than once")
                scheduled.add((case, i))
                for side in info["check"]["predict"]:
                    require(side in (*SIDES, "pair"), "unexpected arithmetic side")
                    sides["01", case, i, side] = info
            tables[part, row["row"]] = sides
    require(scheduled == entries.keys(), "unscheduled arithmetic check")
    frozen = decode(read(rev, IO + "/registration.json"))
    count = 0
    for case, info in frozen["cases"].items():
        sides = {}
        for c in info["checks"]:
            count += 1
            for side in SIDES:
                if side not in info.get("absent", []):
                    key = ("03", case, c["id"], side)
                    require(key not in sides, "duplicate stateful check")
                    sides[key] = {"check": c}
        tables["io", case] = sides
    totals = {part: sum(len(v) for (p, _), v in tables.items() if p == part) for part in ("tables", "months", "io")}
    require(count == 501 and totals == {"tables": 192, "months": 12, "io": 574}, "registration coverage changed")
    require(sum(not x["check"].get("strict", True) for v in tables.values() for x in v.values()) == 2,
            "JVM-only coverage changed")
    return tables, frozen, aliases


def current_job(document, name, key, binding):
    """An operator can retry a job with different resources, keeping the same work identity."""
    require(document["batch"] == name and key not in document.get("withdrawn", []), "withdrawn or wrong batch")
    row = document["rows"][key]
    history = row["history"]
    require(row["work"] == binding["work"] and history[-1]["job"] == row["current"]
            and history[-1]["work"] == binding["work"]
            and any(t["job"] == binding["job"] and t["work"] == binding["work"] for t in history),
            "batch no longer carries the planned work")
    return row["current"]


class Job:
    """A result receipt binds the run, revision and output digests. Failed jobs can retain outputs under the receipt."""
    def __init__(self, read, rev, job, *, expected=None, source=None, batch=None, row=None):
        require(re.fullmatch(r"[0-9]{8}-[a-zA-Z0-9_.-]+", job), "invalid job identifier")
        self.read, self.rev, self.job = read, rev, job
        self.folder = f"verification/results/{job[:4]}/{job[4:6]}/{job[6:8]}/{job}"
        try:
            data = read(rev, self.folder + "/result.json")
        except FileNotFoundError as exc:
            raise MissingReceipt("no collected receipt") from exc
        receipt = self.receipt = decode(data)
        spec = receipt["job"]["spec"]
        self.source = receipt["sourceCommit"]
        require(receipt["id"] == spec["id"] == job and HEX.fullmatch(self.source), "wrong result receipt")
        if expected is not None:
            require(self.source == source == spec["source"]["revision"], "wrong checker revision")
            require(spec["batch"] == {"id": batch, "row": row, "work": expected["work"]}, "wrong batch work")
            require(batches.work_identity(spec) == expected["work"], "job no longer matches the planned work")
        if "jvmcontract" in spec["requires"]:
            require(receipt["jvmcontract"]["libTree"] == read(self.source, "lib", tree=True), "wrong checker tree")
        self.outputs = unique((o["path"], o.get("sha256")) for o in receipt["outputs"])

    def output(self, path):
        expected = self.outputs.get(path)
        require(expected, "output absent from receipt")
        for root in ("", self.folder + "/outputs/"):
            try:
                content = self.read(self.rev, root + path)
            except FileNotFoundError:
                continue
            if digest(content) == expected:
                return content
        raise ValueError("output missing or changed since collection")


def unpack(data):
    """No extraction. Reject competing names even when the first member is readable."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        result = {}
        for member in tar:
            require(member.isfile() and "/" not in member.name and member.name not in result, "invalid raw archive")
            result[member.name] = tar.extractfile(member).read()
        return result


def sweep(data, n):
    require(isinstance(data, dict) and "problem" not in data and data.get("answer") != "none", "JVM observation missing")
    total, false, threw = (data[k] for k in ("points", "false", "threw"))
    require(all(type(x) is int and x >= 0 for x in (total, false, threw)) and total == n and false + threw <= n,
            "incomplete JVM observation")
    errors = ("NoClassDefFoundError", "NoSuchMethodError", "NoSuchFieldError", "ExceptionInInitializerError")
    require(not any(x.endswith(tuple(" -> throws java.lang." + e for e in errors)) for x in data.get("first", [])),
            "JVM dependency unavailable")
    return total, false, threw


def repeated(question, side, measurement, raw):
    """Check the witness against the right JVM replay, including inverted controls and equivalence."""
    args = raw["counterexample"]["inputs"]
    if "params" in question:
        require([i["name"] for i in args] == [p[1] for p in question["params"]], "wrong witness argument names")
        cells = []
        for item in args:
            v = item.get("elements", item.get("value"))
            cells.append(".".join(str(int(c)) for c in v) if isinstance(v, list) else str(int(v)))
        require(",".join(cells) == measurement["witness"], "different JVM replay point")
        _, false, threw = sweep(measurement["replayed"][side], 1)
        return false + threw == int(question["post"][side] == "result")
    values = [int(arg["value"]) for arg in args]
    require(values == measurement["witness"], "different JVM replay input")
    got = measurement["replay"]
    def answer(s):
        require(isinstance(got[s], str) and got[s].startswith(("return ", "throws ")), "missing JVM replay")
        return got[s]
    if side == "pair":
        return answer("parent") != answer("fix")
    post = question["post"]
    if post == "result":
        return answer(side) == "return false" or answer(side).startswith("throws ")
    require(question["entry"].endswith("#divBy1000") and len(values) == 1, "unknown arithmetic replay oracle")
    x, = values
    require(-(1 << 31) <= x < 1 << 31 and {"true": True, "number >= 0": x >= 0, "number == -1": x == -1}.get(question["guard"]),
            "witness outside guard")
    if post == "result == number / 1000":
        want = (abs(x) // 1000) * (-1 if x < 0 else 1)
    else:
        want = int(re.fullmatch(r"result == (-?\d+)", post)[1])
    return answer(side) != f"return {want}"


def qualify(key, question, measurement, content, jvm=None):
    """A summary's verdict is usable only with the corresponding raw observation and replay."""
    brief, _, _, side = key
    arithmetic = brief == "01"
    verdict = measurement["outcome" if arithmetic else "verdict"]
    state = {"established": "proof", "refuted": "refuted", "undecided": "open", "open": "open"}[verdict]
    result = {"state": state}
    if state == "open":
        result["reason"] = measurement.get("blocker") or "no reason given"
    if measurement.get("crashed"):
        return dict(result, stop="checker stopped during measurement")
    if content is None:
        require(state == "open" and "blocker" in measurement, "no raw observation")
        return result
    require(digest(content) == measurement["rawSha256" if arithmetic else "sha256"], "raw digest mismatch")
    try:
        raw = decode(content)
    except ValueError:
        if state == "open" and measurement.get("blocker"):
            return dict(result, issue="raw observation could not be decoded")
        raise
    if isinstance(raw, list):
        raw, = raw
    facts = wire.facts(raw)
    result["rawVerdict"] = facts["verdict"]
    if facts["verdict"] == "verified":
        native = wire.at(raw, "search", "native")
        if isinstance(native, dict) and native:
            result["native"] = native
    if state == "open":
        if facts["verdict"] in ("verified", "violation"):
            result["issue"] = "unqualified proof or unreproduced violation"
        return result
    if arithmetic:
        require(raw["target"] == question["entry"], "different arithmetic target")
        if side == "pair":
            require(raw["pair"]["assume"] == question["assume"], "different equivalence guard")
        else:
            require((raw.get("assume"), raw.get("assert")) == (question["guard"], question["post"]), "different claim")
    else:
        desc = ", ".join(p[0] for p in question["params"])
        target = f"{question['cls']}#{question['method']}({desc})"
        require((raw["target"], raw["assume"], raw["assert"]) == (target, question["guard"], question["post"][side]),
                "different stateful claim")
    if state == "proof":
        require(facts["verdict"] == "verified" and facts["complete"] and facts["fresh"] and facts["proof"]
                and facts["vacuity"] == "non-vacuous" and not facts["assumedGaps"] and not facts["contractGaps"]
                and wire.at(raw, "stated", "gap_mode") == wire.at(raw, "search", "gap_mode") == "strict"
                and wire.at(raw, "stated", "checker", "engine") == "native", "proof does not qualify")
        if jvm:
            total, false, threw = jvm
            if (false + threw if question["post"][side] == "result" else total - false):
                result["stop"] = "a JVM point contradicts this proof"
    else:
        require(facts["verdict"] == "violation" and repeated(question, side, measurement, raw), "JVM did not repeat this witness")
        result["reproduced"] = True
        result["witness"] = measurement["witness"]
    return result


def observations(job, part, table, label, expected, frozen, *, errors=None):
    """Yield keyed measurements. A table's own registration determines its check/side set."""
    if part in ("tables", "months"):
        folder = f"{AR}/runs/{label}/{table}"
        doc = decode(job.output(folder + "/summary.json"))
        info = next(iter(expected.values()))
        case = next(iter(expected))[1]
        require(doc["case"] == case and doc["case"] + "-" + doc["part"] == table and doc["options"] == info["options"],
                "table or options changed")
        require(doc["registration"] == {"file": info["file"], "sha256": info["sha"]}, "different arithmetic registration")
        step = (doc["checker"].get("settings") or {}).get("JVMCONTRACT_CHECK_STEPS")
        require((step == "1") == label.endswith("-steps"), "wrong step-check setting")
        require(doc["checker"]["libTree"] == job.receipt["jvmcontract"]["libTree"], "different checker tree")
        checker = doc["checker"]["sha256"]
        deployments = {s: doc["sides"][s]["classPath"] for s in SIDES}
        def rows():
            for pos, row in enumerate(doc["checks"]):
                try:
                    yield arithmetic(row)
                except ERRORS as exc:
                    if errors is None:
                        raise
                    errors.append({"at": [label, table, pos], "reason": str(exc)})

        def arithmetic(row):
            key = ("01", case, row["id"], row["side"])
            require(key in expected and row["raw"] == f"{key[2]}-{key[3]}.json", "unexpected arithmetic row")
            content = job.output(folder + "/raw/" + row["raw"])
            return key, qualify(key, expected[key]["check"], row, content)
    else:
        folder = f"{IO}/runs/{label}/{table}"
        doc = decode(job.output(folder + "/result.json"))
        raw = job.read(job.source, IO + "/registration.json")
        original = decode(raw)
        require(doc["case"] == table and doc["registrationSha256"] == digest(raw)
                and original["options"] == frozen["options"] and original["cases"][table] == frozen["cases"][table],
                "different stateful registration")
        checker = doc["checkerSha256"]
        deployments = doc["deployments"]
        archive = unpack(job.output(folder + "/raw.tar.gz"))
        def rows():
            for name, by_side in doc["answers"].items():
                if not isinstance(by_side, dict):
                    if errors is None:
                        raise ValueError("no side record")
                    errors.append({"at": [label, table, name], "reason": "no side record"})
                    continue
                for side, value in by_side.items():
                    try:
                        yield stateful(name, side, value)
                    except ERRORS as exc:
                        if errors is None:
                            raise
                        errors.append({"at": [label, table, name, side], "reason": str(exc)})

        def stateful(name, side, value):
            key = ("03", table, name, side)
            require(key in expected, "unexpected stateful row")
            check = expected[key]["check"]
            jvm = sweep(value["jvm"], check["points"])
            if not check["strict"]:
                require("strict" not in value, "unexpected checker answer")
                return key, dict(state="jvm-only", sweep=jvm)
            row = value["strict"]
            filename = row.get("output")
            if filename:
                require(filename == f"{name}.{side}.json" and filename in archive, "wrong raw archive member")
            return key, dict(qualify(key, check, row, archive.get(filename), jvm), sweep=jvm)
    require(doc["job"] == job.job and doc["source"] == job.source and doc["label"] == label,
            "measurement belongs to another job, source or label")
    if doc.get("stopped"):
        if errors is None:
            raise ValueError("measurement did not finish")
        errors.append({"at": [label, table], "reason": "measurement did not finish"})
    require(re.fullmatch("[0-9a-f]{64}", checker), "checker identity absent")
    for key, answer in rows():
        yield key, dict(answer, job=job.job, source=job.source, at=job.rev, label=label, checker=checker,
                        deployment=digest(json.dumps(deployments, sort_keys=True).encode()))


def random_set(job, label, table):
    data = decode(job.output(f"{AR}/runs/{label}/{table}/summary.json"))
    if data["wrong"]:
        raise Alarm("generated arithmetic disagrees with the JVM")
    require(re.fullmatch("[0-9a-f]{64}", data["checker"]), "random checker identity absent")
    require(data["settings"].get("JVMCONTRACT_CHECK_STEPS") == "1", "no random step checks")
    runs = {}
    for row in data["rows"]:
        key = (row["profile"], row["seed"])
        require(key not in runs and row["methods"] > 0 and row["questions"] > 0
                and sum(row["answers"].values()) == row["questions"], "invalid or duplicate random sample")
        runs[key] = {k: row[k] for k in ("methods", "questions", "leftOut", "answers")}
    return runs, data["checker"]


def program_tests(job):
    steps = job.receipt["steps"]
    if any(t.get("failed") for step in steps for t in step.get("evidence", []) if t.get("type") == "tests"):
        raise Alarm("interpreter or random program test failed")
    asked = job.receipt["job"]["spec"]["steps"]
    require(len(steps) == len(asked) == 11, "missing program controls")
    counts = []
    for step, spec in zip(steps, asked):
        tests, = [e for e in step["evidence"] if e.get("type") == "tests"]
        require(step["status"] == "passed" and step["run"] == spec["run"] and spec["promises"]["tests"]["min"] > 0
                and tests["executed"] >= spec["promises"]["tests"]["min"]
                and not any(tests[k] for k in ("failed", "errors", "unmet", "unreadable")), "missing test evidence")
        counts.append(tests["executed"])
    return counts
