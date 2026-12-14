"""Run one registered arm on one release binding and keep what it found, whatever that is.

    python3 verification/experiments/proof-follow-ups/stripe_arm.py BINDING ARM

The arms are `transition` (the receiver relation, the warm premise where the binding has one, and the
selector cover of the caller), `monolith` (the pinned baseline checker on the same caller and guard),
`controls` (changed copies of the release through the same checks and the original JVM) and `prologue`
(the factory's first call on the original JVM, then every history). `register` writes the registration.
"""
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "examples/tools"))
import inputs
import history_cover
import stripe_controls
import warm_premise
from stream_machine import Deployment, Machine, Refuse, Thrown, Words
from stripe_relation import CodecStream, Lz4Stream, check_scalar

REGISTRATION = HERE / "stripe.json"
SECONDS = 600
SOURCES = ["stream_machine.py", "stripe_relation.py", "history_cover.py", "warm_premise.py", "stripe_controls.py",
           "stripe_lean.py", "stripe_arm.py", "inputs.py", "registration.json"]
ENTRY = "streams.Partitions#history(I)I"
CALLER = {"streams/Partitions.class": None, "streams/Scalar32.class":
          "9c774b5024d723111b4ed4eb04dda36e249a82ad4ad378cd0cf70b1e1e636f1a"}
DOMAIN = ("every selector 0 <= code < 262144 of streams.Partitions#history(int): seed 0 or -1, a payload of 0 "
          "through 17 bytes, every ordered partition of it into non-empty chunks, after a 15-byte update, a read, "
          "a reset and an empty update on the same receiver")
WARM = DOMAIN + ", in a JVM where an earlier XXHashFactory.safeInstance() has returned"
CLAIMS = {
    "stripe-boundary-equivalence":
        "Each read returns the one-shot XXH32 of the bytes consumed since the last reset, whatever the partition: "
        "after the prefix, after the reset and after the partitioned payload, where two consecutive reads agree. "
        "The caller's arrays are unchanged, and history returns 1.",
    "signed-length-read":
        "The read starts from the folded lanes only when the signed 32-bit total is greater than 16, where the "
        "model asks whether a stripe was folded. history returns 1 on the 196,608 selectors whose payload is not "
        "16 bytes and -3 on the 65,536 whose payload is 16 bytes, first at selector 32768, where the one-shot "
        "value is 0xf4379fd5 and the read returns 0x7e130e81.",
}
_CODEC_MEMBER = "org/apache/commons/codec/digest/XXHash32#<init>(I)V, update([BII)V, getValue()J, reset()V"
_LZ4_MEMBER = ("net/jpountz/xxhash/StreamingXXHash32JavaSafe#update([BII)V, getValue()I, reset()V, from "
               "XXHashFactory#safeInstance().newStreamingHash32(I)")
BINDINGS = {
    "codec-1.13": {
        "claim": "signed-length-read", "domain": DOMAIN, "member": _CODEC_MEMBER,
        "family": "codec", "example": "652-codec-streaming-xxh32", "release": "1.13", "file": "codec-1.13",
        "revision": "beafa49f88be397f89b78d125d2c7c52b0114006",
        "caller": "cb0fa3ae94caa3c0ef3066bc3e0a0df11a599a0aa1f089ecef48b6f9c8dbc2b4",
        "premise": "a receiver the caller constructs on classes in their initial state",
        "read": "lengthValue",
        "prediction": {"relation": "established", "results": {"1": 196608, "-3": 65536}, "firstRefutation": 32768},
    },
    "codec-1.14": {
        "claim": "stripe-boundary-equivalence", "domain": DOMAIN, "member": _CODEC_MEMBER,
        "family": "codec", "example": "652-codec-streaming-xxh32", "release": "1.14", "file": "codec-1.14",
        "revision": "af7b94750e2178b8437d9812b28e36ac87a455f2",
        "caller": "cb0fa3ae94caa3c0ef3066bc3e0a0df11a599a0aa1f089ecef48b6f9c8dbc2b4",
        "premise": "a receiver the caller constructs on classes in their initial state",
        "read": "laneValue",
        "prediction": {"relation": "established", "results": {"1": 262144}, "firstRefutation": None},
    },
    "lz4-1.7.1": {
        "claim": "stripe-boundary-equivalence", "domain": WARM, "member": _LZ4_MEMBER,
        "family": "lz4", "example": "653-lz4-warm-streaming-xxh32", "release": "1.7.1", "file": "lz4-1.7.1",
        "revision": "45639f68a3c46df4ddb17ec28ce05738272e3349",
        "caller": "c0492871824ce1219467da92b85a119e2c5763109f34920a87a147b913109677",
        "premise": "warm: an earlier XXHashFactory.safeInstance() returned in this JVM",
        "read": "totalValue",
        "prediction": {"relation": "established", "results": {"1": 262144}, "firstRefutation": None,
                       "premisePaths": ["returns"], "coldUnderEnvironment": {"1": 262144}},
    },
    "lz4-1.8.0": {
        "claim": "stripe-boundary-equivalence", "domain": WARM, "member": _LZ4_MEMBER,
        "family": "lz4", "example": "653-lz4-warm-streaming-xxh32", "release": "1.8.0", "file": "lz4-1.8.0",
        "revision": "78eae489e8163e4df56735a79dd8ef9c4f4ec056",
        "caller": "c0492871824ce1219467da92b85a119e2c5763109f34920a87a147b913109677",
        "premise": "warm: an earlier XXHashFactory.safeInstance() returned in this JVM",
        "read": "totalValue",
        "prediction": {"relation": "established", "results": {"1": 262144}, "firstRefutation": None,
                       "premisePaths": ["returns"], "coldUnderEnvironment": {"1": 262144}},
    },
}
# What each changed copy must show. `relation` names the first transition the model does not match, and
# `replay` a selector the released archive answers otherwise. Codec 1.13 already misses every 16-byte
# history, so its crossing control is read at 17 bytes and its read is the signed length test.
_CODEC = {
    "stale-reset": {"relation": "reset(live 1)", "results": {"-2": 262144}, "replay": {"0": -2}},
    "missing-crossing-byte": {"relation": "update(live 1, length 15, offset 0)", "cover": "read of a dead cell",
                              "replay": {"32768": 1, "49152": -3}},
    "signed-widening": {"relation": "read(live 0, no stripe folded)", "results": {"-1": 262144},
                        "replay": {"0": -1}},
    "swapped-helper": {"relation": "update(live 0, length 16, offset 0)", "results": {"-1": 262144},
                       "replay": {"0": -1}},
}
_LZ4 = {
    "stale-reset": {"relation": "reset(live 1)", "results": {"-2": 262144}, "replay": {"0": -2}},
    "missing-crossing-byte": {"relation": "update(live 1, length 15, offset 0)", "cover": "read of a dead cell",
                              "replay": {"32768": 1, "49152": -3}},
    "throwing-self-check": {"relation": "established", "premise": "unavailable"},
    "swapped-helper": {"relation": "update(live 0, length 16, offset 0)", "results": {"-1": 262144},
                       "replay": {"0": -1}},
}
EXPECTED = {
    "codec-1.13": {**_CODEC,
                   "missing-crossing-byte": {**_CODEC["missing-crossing-byte"], "replay": {"65536": 1, "65537": -3}},
                   "signed-widening": {**_CODEC["signed-widening"], "relation": "read(live 0, total at most 16)"}},
    "codec-1.14": _CODEC, "lz4-1.7.1": _LZ4, "lz4-1.8.0": _LZ4,
}


def registration():
    """The claims, arms, envelope and predictions, with the digest of every file an arm runs."""
    recipe = "lib/benchmark/stripe-stream/xxh32-stripe-stream.lean-recipe.json"
    files = {str((HERE / n).relative_to(ROOT)): inputs.sha(HERE / n) for n in SOURCES if n != "stripe_arm.py"}
    files.update({p: inputs.sha(ROOT / p) for p in (recipe, "lib/benchmark/stripe-stream/StripeStream.lean")})
    for binding in BINDINGS.values():
        folder = ROOT / "examples" / binding["example"]
        for path in sorted(folder.glob("adapter/streams/*.java")) + sorted(folder.glob("controls/*.java")) + \
                sorted(folder.glob("replay/streams/*.java")) + sorted(folder.glob("driver/streams/*.java")):
            files[str(path.relative_to(ROOT))] = inputs.sha(path)
    # The warm entry's controls reuse the cold entry's history driver and its false statement after a return.
    for path in (inputs.LZ4 / "driver/streams/HistoryCases.java", inputs.LZ4 / "controls/FalseAfterReturn.java"):
        files[str(path.relative_to(ROOT))] = inputs.sha(path)
    return {
        "schema": "stripe-relation-registration/v1",
        "claim": {"entry": ENTRY, "guard": inputs.REG["guard"], "assertion": inputs.REG["assertion"],
                  "selectors": history_cover.SELECTORS, "payload": inputs.REG["payload"], "seeds": inputs.REG["seeds"]},
        "claims": CLAIMS,
        "relation": {"model": "xxh32-stripe-stream/v1", "recipe": recipe, "longestChunk": 33, "offsets": [0, 1],
                     "liveLengths": 16,
                     "statement": "Every constructor, update, read and reset of the receiver takes a state related "
                                  "to a model state to the state related to the model's next one, with unknown "
                                  "seed, lanes, total, tail bytes and input bytes, a buffer that is not replaced, "
                                  "an input that is not written and no read of a buffer cell past the live tail."},
        "envelope": {"cpus": 1, "memoryLimit": "4G", "seconds": SECONDS},
        "arms": {
            "transition": "the receiver relation by term identity, then the caller's bytecode over 36 leaves "
                          "with free cut bits, merged where the state is the same",
            "monolith": "the pinned baseline checker on the same caller, guard, assertion and bounds, strict",
            "controls": "one-instruction changes of the release through both checks and the original JVM",
            "prologue": "the factory's first call on the original JVM, the classes it leaves, then every history",
        },
        "monolith": {"checkerSha256": inputs.REG["files"]["checker"]["sha256"], "bounds": inputs.REG["bounds"],
                     "prediction": None},
        "bindings": BINDINGS,
        "controls": EXPECTED,
        "environment": warm_premise.ENVIRONMENT,
        "landed": {
            "registration": {"path": str((HERE / "registration.json").relative_to(ROOT)),
                             "sha256": inputs.sha(HERE / "registration.json")},
            "codecCensus": {"commit": "e6f6587239b1e84e0d237a592104dda271040d3a",
                            "path": "examples/652-codec-streaming-xxh32/receipts/replay/20261213T125948Z-50bf2757"},
            "codecWitness": {"commit": "ac6936321a9a",
                             "path": "verification/experiments/proof-follow-ups/stripe/witness.json"},
            "lz4Census": {"commit": "0cb3185e4055247dd46136d197529f514179d17a",
                          "path": "verification/experiments/formal-verification-opportunities/comparison.json"},
        },
        "developmentRuns": "The transition checker and its controls were written against these releases, so "
                           "their author saw each of their results before this file was committed. The "
                           "predictions are what the landed JVM censuses gave. The baseline arm has no "
                           "prediction; one probe of it, on Codec 1.14 with 240 s, returned verified in 31 s "
                           "before registration, and its other three bindings were first run by the jobs. "
                           "The cold start under the stated environment was tried once on each lz4 release "
                           "before it was registered as a row.",
        "files": files,
    }


def check_sources(reg):
    for name, wanted in reg["files"].items():
        inputs.checked(ROOT / name, wanted)


class Bound:
    """The JDK, the release archive and the caller compiled as registered, in a directory of this attempt."""

    def __init__(self, name, work):
        self.name, self.spec, self.work = name, BINDINGS[name], work
        self.home = inputs.jdk()
        self.jar = inputs.original(self.spec["file"])
        self.folder = ROOT / "examples" / self.spec["example"]
        self.classes = work / "caller"
        sources = sorted((self.folder / "adapter/streams").glob("*.java"))
        self.caller = inputs.compile_at(self.home, self.classes, [self.jar], *sources)
        expected = {**CALLER, "streams/Partitions.class": self.spec["caller"]}
        if self.caller != expected:
            raise ValueError(f"the compiled caller differs from the registered class: {self.caller}")
        self.kind = CodecStream if self.spec["family"] == "codec" else Lz4Stream

    def deployment(self, jar=None, classes=None):
        return Deployment([classes or self.classes, jar or self.jar], self.home)

    def record(self):
        return {"binding": self.name, "claim": self.spec["claim"], "domain": self.spec["domain"],
                "member": self.spec["member"], "release": self.spec["release"], "revision": self.spec["revision"],
                "jarSha256": inputs.sha(self.jar), "caller": self.caller, "entry": ENTRY,
                "jdkModulesSha256": inputs.REG["modules"], "premise": self.spec["premise"],
                "classpath": [{"role": "caller", "classes": self.caller},
                              {"role": "original", "name": self.jar.name, "sha256": inputs.sha(self.jar)}]}

    def java(self, label, paths, main, *args, dest, seconds=120):
        out, err = dest / (label + ".stdout"), dest / (label + ".stderr")
        with out.open("w") as o, err.open("w") as e:
            ran = subprocess.run([self.home / "bin/java", "-Xmx256m", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=1",
                                  "-cp", os.pathsep.join(map(str, paths)), main, *args],
                                 stdout=o, stderr=e, stdin=subprocess.DEVNULL, timeout=seconds)
        return {"exit": ran.returncode, "stdout": out.name, "stdoutSha256": inputs.sha(out), "stderr": err.name,
                "stderrSha256": inputs.sha(err)}, out.read_text().splitlines(), err.read_text()


def graph(machine):
    """The classes the run read, the methods it executed and the JDK operations it took by their specification."""
    return {"classes": {name: {"sha256": cls.sha256, "origin": cls.origin}
                        for name, cls in sorted(machine.deployment.loaded.items())},
            "methods": dict(sorted(machine.methods.items())), "visitedInstructions": len(machine.sites),
            "executedInstructions": machine.steps, "trustedOperations": dict(sorted(machine.calls.items())),
            "rewrites": dict(sorted(machine.words.applied.items()))}


def relation(bound, jar=None):
    machine = Machine(bound.deployment(jar))
    receiver = bound.kind(machine)
    try:
        counts = receiver.relation()
        counts["scalar"] = check_scalar(machine)
        return {"status": "established", "read": bound.spec["read"], "counts": counts, **graph(machine)}
    except Refuse as stop:
        return {"status": "open", "firstBlocker": str(stop)[:400], **graph(machine)}


def premise(bound, jar=None, words=None):
    """For a warm binding: the factory's returning states. (record, machine to clone) or (record, None)."""
    if bound.spec["family"] != "lz4":
        return None, None
    record, warm = warm_premise.derive(bound.deployment(jar), words)
    record["status"] = "available" if warm else "unavailable"
    return record, (warm[0] if warm else None)


def cover(bound, jar=None, assertion=1, rows=None):
    try:
        record, warm = premise(bound, jar)
        if record and warm is None:
            return {"status": "premise unavailable", "premise": record}
        make = (lambda: warm.clone()) if warm else (lambda: Machine(bound.deployment(jar)))
        found = history_cover.cover(make, lambda m: bound.kind(m).dead, assertion, rows)
        machine = found.pop("machine")
        status = "established" if found["results"] == {str(assertion): found["selectors"]} else "refuted"
        return {"status": status, **found, **({"premise": record} if record else {}), **graph(machine)}
    except Refuse as stop:
        return {"status": "open", "firstBlocker": str(stop)[:400]}


def replay(bound, selectors, jar=None):
    """The caller on single selectors with nothing merged, from the binding's premise."""
    out = {}
    for code in selectors:
        try:
            _, warm = premise(bound, jar)
            machine = warm.clone() if warm else Machine(bound.deployment(jar))
            out[str(code)] = machine.call(*history_cover.ENTRY, [code])
        except Thrown as thrown:
            out[str(code)] = "throws " + thrown.cls
        except Refuse as stop:
            out[str(code)] = "stops: " + str(stop)[:200]
    return out


def cold(bound):
    """The caller from classes in their initial state: its lookup is then the factory's first call."""
    try:
        found = history_cover.cover(lambda: warm_premise.machine_for(bound.deployment()),
                                    lambda m: bound.kind(m).dead)
        machine = found.pop("machine")
        status = "established" if found["results"] == {"1": found["selectors"]} else "refuted"
        return {"status": status, "environment": warm_premise.ENVIRONMENT, "lookups": machine.lookups,
                **{k: found[k] for k in ("selectors", "results", "firstRefutation")},
                "states": sum(leaf["states"] for leaf in found["leaves"]),
                "trustedOperations": dict(sorted(machine.calls.items()))}
    except Refuse as stop:
        return {"status": "open", "firstBlocker": str(stop)[:400]}


def transition(bound, dest, deadline):
    found = {"relation": relation(bound), "cover": cover(bound)}
    if bound.spec["family"] == "lz4":
        found["coldUnderEnvironment"] = cold(bound)
    # The caller's own guard: a selector outside it never reaches the receiver.
    found["outsideGuard"] = replay(bound, [-1, history_cover.SELECTORS])
    # A false statement about the same normal returns must be refuted, with a selector.
    false = cover(bound, assertion=0, rows=history_cover.leaves()[:1])
    found["falseAssertion"] = {k: false.get(k) for k in ("status", "results", "firstRefutation", "firstBlocker")}
    covered = found["cover"]
    prediction = bound.spec["prediction"]
    first = (covered.get("firstRefutation") or {}).get("selector")
    found["matchesPrediction"] = (found["relation"]["status"] == prediction["relation"]
                                  and covered.get("results") == prediction["results"]
                                  and first == prediction["firstRefutation"])
    status = covered["status"] if found["relation"]["status"] == "established" else "open"
    found["observation"] = {"status": status, "firstBlocker": found["relation"].get("firstBlocker")
                            or covered.get("firstBlocker"), "selectors": covered.get("selectors"),
                            "results": covered.get("results"), "firstRefutation": covered.get("firstRefutation")}
    return found


def monolith(bound, dest, deadline):
    from targets import runtime
    import checker_output
    reg = inputs.REG
    executable = bound.work / "jvmcontract"
    shutil.copyfile(inputs.original("checker"), executable)
    executable.chmod(0o700)
    left = max(1, int(deadline - time.monotonic()) - 5)
    argv = [executable, "prove", "streams.Partitions#history(int)", "--classes", bound.classes,
            "--classpath", bound.jar, "--assume", reg["guard"], "--assert", reg["assertion"], "--engine", "native",
            "--gaps", "strict", "--unwind", str(reg["bounds"]["unwind"]), "--max-array-length",
            str(reg["bounds"]["maxArrayLength"]), "--timeout", str(left), "--work", bound.work / "native",
            "--report", bound.work / "report", "--json"]
    usage, out, err = {}, dest / "checker.stdout", dest / "checker.stderr"
    status, code, wall = runtime._run_one([str(a) for a in argv], bound.work, out, err, left + 3,
                                          env=runtime._verifier_env({"home": str(bound.home)}), usage=usage)
    ran = {"status": status, "exit": code, "wallSeconds": wall, **usage, "stdout": out.name,
           "stdoutSha256": inputs.sha(out), "stderr": err.name, "stderrSha256": inputs.sha(err)}
    shown = ["jvmcontract", *[str(a).replace(str(bound.work) + "/", "") if isinstance(a, Path) else a for a in argv[1:]]]
    if status != "exited":
        observation = {"status": "open", "firstBlocker": status}
    else:
        decoded, completion = checker_output.wire.read(out.read_text(errors="replace"), "prove", code, rows=1)
        if not completion.ok:
            observation = {"status": "open", "firstBlocker": completion.reason}
        else:
            answer, = decoded.outcomes
            facts = checker_output.wire.facts(answer)
            reason = checker_output.wire.text(answer.get("problem")) or checker_output.wire.text(answer.get("output"))
            # The records of 2026-12-14 were written when this read `violated`, a word the checker does not
            # use: their status says open beside `verdict: violation` and the counterexample.
            decided = {"verified": "established", "violation": "refuted"}
            observation = {"status": decided.get(facts["verdict"], "open"),
                           "verdict": facts["verdict"], "complete": facts["complete"],
                           "firstBlocker": None if facts["verdict"] in decided else (reason or "")[:600],
                           "search": answer.get("search"), "counterexample": answer.get("counterexample")}
    return {"argv": shown, "execution": ran, "observation": observation,
            "premiseNote": None if bound.spec["family"] == "codec" else
            "The baseline checker has no option for a heap an earlier call left. It starts the caller on classes in "
            "their initial state, which is where the transition arm's own derivation of the premise starts too."}


def controls(bound, dest, deadline):
    family = bound.spec["family"]
    driver = bound.work / "driver"
    folder = bound.folder
    lz4 = family == "lz4"
    sources = sorted((folder / "adapter/streams").glob("*.java")) + (
        [inputs.LZ4 / "driver/streams/HistoryCases.java", inputs.LZ4 / "controls/FalseAfterReturn.java"] if lz4
        else [folder / "replay/streams/ReleaseReplay.java"])
    inputs.compile_at(bound.home, driver, [bound.jar], *sources)
    observations = {}

    def jvm(label, jar):
        if lz4:
            ran, lines, err = bound.java(label, [driver, jar], "streams.HistoryCases", dest=dest)
            if ran["exit"] != 0:
                return {"execution": ran, "threw": next((w for w in ("AssertionError", "Exception") if w in err), "exit")}
            failures = int(lines[-1].split()[-1])
            first = next((line.split()[2:] for line in lines if line.startswith("first failure")), None)
            return {"execution": ran, "selection": lines[0], "failures": failures,
                    "first": [int(x) for x in first] if first else None}
        ran, lines, err = bound.java(label, [driver, jar], "streams.ReleaseReplay", "--partitions", dest=dest)
        if ran["exit"] != 0:
            return {"execution": ran, "threw": err.strip().splitlines()[0][:200] if err.strip() else "exit"}
        rows = [json.loads(line) for line in lines]
        return {"execution": ran, "failures": sum(r["wrong"] for r in rows),
                "disagreements": sum(r["disagreements"] for r in rows),
                "wrongByLeaf": {f"{r['seed']}:{r['length']}": r["wrong"] for r in rows if r["wrong"]}}

    def agree(checked, observed):
        """The checker's count of selectors that miss the assertion against the JVM's count of failed histories."""
        if "results" not in checked or "failures" not in observed:
            return None
        return sum(v for k, v in checked["results"].items() if k != "1") == observed["failures"]

    released = cover(bound)
    observations["released"] = {"cover": {k: released.get(k) for k in ("status", "results", "firstRefutation")},
                                "jvm": jvm("released", bound.jar)}
    observations["released"]["countsAgree"] = agree(released, observations["released"]["jvm"])
    for name, expected in EXPECTED[bound.name].items():
        changed = bound.work / f"{name}.jar"
        site = stripe_controls.changed(bound.jar, changed, family, name)
        related = relation(bound, changed)
        covered = cover(bound, changed)
        row = {"site": site, "expected": expected,
               "relation": {"status": related["status"], "firstBlocker": related.get("firstBlocker")},
               "cover": {k: covered.get(k) for k in ("status", "results", "firstRefutation", "firstBlocker")},
               "replay": replay(bound, [int(k) for k in expected.get("replay", {})], changed),
               "releasedReplay": replay(bound, [int(k) for k in expected.get("replay", {})]),
               "jvm": jvm(name, changed)}
        if covered.get("premise"):
            row["premise"] = {"status": covered["premise"]["status"], "paths": covered["premise"]["paths"]}
        row["countsAgree"] = agree(covered, row["jvm"])
        row["noticed"] = (
            (expected["relation"] == "established") == (related["status"] == "established")
            and (expected["relation"] == "established" or expected["relation"] in (related.get("firstBlocker") or ""))
            and ("results" not in expected or covered.get("results") == expected["results"])
            and ("cover" not in expected or expected["cover"] in (covered.get("firstBlocker") or ""))
            and ("premise" not in expected or covered["status"] == "premise unavailable")
            and row["replay"] == expected.get("replay", {})
            and ("replay" not in expected or row["replay"] != row["releasedReplay"])
            and row["countsAgree"] is not False
            and (row["jvm"].get("failures", 1) > 0 or "threw" in row["jvm"]))
        # A receipt names the classes it read: the changed copy is another class under the same name.
        row["bindingRefused"] = site["changedClassSha256"] != site["originalClassSha256"]
        observations[name] = row
    # The compiled caller and its scalar under their own names, from other bytes.
    other = bound.work / "other-caller"
    text = (folder / "adapter/streams/Scalar32.java").read_text()
    if text.count("0x165667b1") != 1:
        raise ValueError("the scalar's fifth prime is not where the control expects it")
    changed_source = bound.work / "changed/streams/Scalar32.java"
    changed_source.parent.mkdir(parents=True)
    changed_source.write_text(text.replace("0x165667b1", "0x165667b3"))
    other.mkdir()
    subprocess.run([bound.home / "bin/javac", "-J-XX:-UsePerfData", *inputs.REG["compile"], "-g", "-proc:none", "-d",
                    other, "-cp", bound.jar, folder / "adapter/streams/Partitions.java", changed_source],
                   check=True, timeout=60)
    digests = {str(p.relative_to(other)): inputs.sha(p) for p in sorted(other.rglob("*.class"))}
    swapped = history_cover.cover(
        (lambda: premise_machine(bound, other)), lambda m: bound.kind(m).dead, rows=history_cover.leaves()[:2])
    swapped.pop("machine")
    observations["replaced-caller-and-scalar"] = {
        "classes": digests, "registered": bound.caller,
        "bindingRefused": all(digests[k] != bound.caller[k] for k in bound.caller),
        "cover": {"results": swapped["results"], "firstRefutation": swapped["firstRefutation"]},
        "noticed": all(digests[k] != bound.caller[k] for k in bound.caller) and swapped["results"].get("1", 0) == 0}
    if lz4:
        ran, _, err = bound.java("false-after-return", [driver, bound.jar], "FalseAfterReturn", dest=dest)
        observations["false-after-return"] = {
            "execution": ran, "noticed": ran["exit"] != 0 and "post-call false after return 1" in err}
    return {"controls": observations,
            "observation": {"status": "established" if all(
                row.get("noticed", True) for row in observations.values()) and observations["released"]["countsAgree"]
                else "open", "firstBlocker": next((name for name, row in observations.items()
                                                   if row.get("noticed") is False), None)}}


def premise_machine(bound, classes):
    """A machine at the binding's premise over another caller directory."""
    if bound.spec["family"] == "lz4":
        _, warm = warm_premise.derive(bound.deployment(classes=classes))
        return warm[0]
    return Machine(bound.deployment(classes=classes))


def prologue(bound, dest, deadline):
    """The original JVM after the factory's first call, beside the premise the machine derived."""
    folder = bound.folder
    classes = bound.work / "prologue"
    inputs.compile_at(bound.home, classes, [bound.jar], *sorted((folder / "adapter/streams").glob("*.java")),
                      folder / "controls/WarmPrologue.java", folder / "controls/IsolatedLoader.java")
    derived, _ = premise(bound)

    def read(lines):
        facts = {"fields": {}, "receiver": []}
        for line in lines:
            key, *rest = line.split()
            if key == "field":
                facts["fields"][rest[0]] = rest[1:]
            elif key == "receiver":
                facts["receiver"].append(rest)
            else:
                facts[key] = rest
        return facts

    def matches(facts):
        """Each class the machine's premise names is the class the JVM holds, from the archive, by the application loader."""
        if not derived or derived["status"] != "available":
            return "the machine derived no premise"
        singleton = derived["states"][0]["singleton"]
        jar = "file:" + str(bound.jar)
        wanted = [("singleton", facts.get("singleton", [None] * 4)[1:], singleton["class"])]
        for name, held in singleton["fields"].items():
            if "class" in held:
                wanted.append(("field " + name, facts["fields"].get(name, []), held["class"]))
            elif facts["fields"].get(name) != ["string", held["string"]]:
                return f"field {name} is not the string {held['string']}"
        wanted.append(("receiver", facts["receiver"][0] if facts["receiver"] else [], Lz4Stream.cls))
        for what, seen, cls in wanted:
            if list(seen) != [cls.replace("/", "."), jar, "application"]:
                return f"{what}: the JVM holds {' '.join(seen)}"
        for flag in ("singleton", "factory-instance", "second"):
            if facts.get(flag, ["false"])[0] != "true":
                return flag + " is not the one stored object"
        return None

    out = {"derived": derived}
    ran, lines, err = bound.java("prologue", [classes, bound.jar], "WarmPrologue", dest=dest)
    facts = read(lines) if ran["exit"] == 0 else {}
    out["applicationLoader"] = {"execution": ran, "facts": facts, "mismatch": matches(facts) if facts else err[-300:]}
    ran, lines, err = bound.java("isolated", [classes], "IsolatedLoader", str(classes), str(bound.jar), dest=dest)
    facts = read(lines) if ran["exit"] == 0 else {}
    out["otherLoader"] = {"execution": ran, "facts": facts, "mismatch": matches(facts) if facts else err[-300:]}
    # A record of the other release is not this release's premise.
    other = "lz4-1.7.1" if bound.name == "lz4-1.8.0" else "lz4-1.8.0"
    stale = dict(out["applicationLoader"]["facts"])
    if stale:
        stale["receiver"] = [[r[0], "file:" + str(inputs.original(other)), r[2]] for r in stale["receiver"]]
    out["staleRecord"] = {"from": other, "mismatch": matches(stale) if stale else "no record to change"}
    # A record whose receiver is the library's other pure-Java stream is not the related class.
    unsafe = dict(out["applicationLoader"]["facts"])
    if unsafe:
        unsafe["receiver"] = [[r[0].replace("JavaSafe", "JavaUnsafe"), *r[1:]] for r in unsafe["receiver"]]
    out["otherReceiver"] = {"mismatch": matches(unsafe) if unsafe else "no record to change"}
    histories = out["applicationLoader"]["facts"].get("histories")
    good = bool(out["applicationLoader"]["mismatch"] is None and histories == ["262144", "failures", "0"]
                and (out["otherLoader"]["mismatch"] or "").endswith(" java.net.URLClassLoader")
                and (out["staleRecord"]["mismatch"] or "").startswith("receiver: the JVM holds")
                and "JavaUnsafe" in (out["otherReceiver"]["mismatch"] or ""))
    out["observation"] = {"status": "established" if good else "open",
                          "firstBlocker": None if good else out["applicationLoader"]["mismatch"] or "a control was not refused",
                          "histories": histories}
    return out


ARMS = {"transition": transition, "monolith": monolith, "controls": controls, "prologue": prologue}


def main(argv):
    if argv == ["register"]:
        inputs.write(REGISTRATION, registration())
        return
    name, arm = argv
    try:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    except OSError:
        pass
    start = time.monotonic()
    reg = json.loads(REGISTRATION.read_bytes())
    dest = HERE / "attempts" / name / arm
    dest.mkdir(parents=True, exist_ok=True)
    record = {"schema": "stripe-arm/v1", "binding": name, "arm": arm, "registrationSha256": inputs.sha(REGISTRATION),
              "armSha256": inputs.sha(Path(__file__)), "job": os.environ.get("VERIFY_JOB_ID"),
              "attempt": os.environ.get("VERIFY_ATTEMPT_ID"),
              "envelope": {**reg["envelope"], "pinnedCpus": len(os.sched_getaffinity(0))}}
    cache = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    with tempfile.TemporaryDirectory(prefix="stripe-arm-", dir=cache) as temp:
        operation = "check the registered files and bind the release"
        try:
            if reg["bindings"][name] != BINDINGS[name] or reg["controls"][name] != EXPECTED[name]:
                raise ValueError("the registration differs from the arm's bindings or controls")
            check_sources(reg)
            bound = Bound(name, Path(temp))
            record["bound"] = bound.record()
            operation = arm
            record.update(ARMS[arm](bound, dest, start + SECONDS))
        except Exception as problem:
            record["firstFailedOperation"] = operation
            record["error"] = f"{type(problem).__name__}: {problem}"[:600]
            record.setdefault("observation", {"status": "open", "firstBlocker": record["error"]})
    usage = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    record["cost"] = {"elapsedSeconds": round(time.monotonic() - start, 3),
                      "cpuSeconds": round(sum(u.ru_utime + u.ru_stime for u in usage), 3),
                      "peakRssBytes": max(u.ru_maxrss for u in usage) * 1024,
                      "memoryMeasure": "getrusage ru_maxrss of the worker and of its waited-for children"}
    inputs.write(dest / "attempt.json", record)
    print(name, arm, record["observation"]["status"], record["observation"].get("firstBlocker") or "",
          record["cost"]["elapsedSeconds"])
    if "error" in record:
        raise SystemExit(record["error"])


if __name__ == "__main__":
    main(sys.argv[1:])
