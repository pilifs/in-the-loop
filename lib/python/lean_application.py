"""Join a collected model to an original deployment through its registered correspondence procedure."""
from __future__ import annotations

import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from lean_kernel import ROOT, checked, inside, key, load, locked_paths, sha
sys.path.insert(0, str(ROOT / "examples/tools"))
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from targets import runtime_jar
from project_evidence import JobOutput, digest

FVO = Path("verification/experiments/formal-verification-opportunities")
FLOOR = Path("verification/organic-composition/threeten/all-long-remainder.json")
WIRE_CALCULUS = Path("verification/beyond-jbmc/assurance/wire-calculus.json")
WIRE_SEQUENCE = Path("verification/beyond-jbmc/assurance/wire-sequence/receipt.json")
WIRE_PHYSICAL = Path("verification/beyond-jbmc/physical/wire/receipt.json")
SEED_SEQUENCE = Path("verification/beyond-jbmc/assurance/seed-sequence/receipt.json")
BEYOND_JBMC = Path("lib/benchmark/beyond-jbmc")
STRIPE = Path("verification/experiments/proof-follow-ups")
# The model's statement of each read a released receiver can be related to, with the form the checker compares.
STRIPE_READS = {
    "laneValue": ["StripeStream.lane_digest", "StripeWords.lane_read"],
    "totalValue": ["StripeStream.total_digest", "StripeWords.total_read"],
    "lengthValue": ["StripeStream.length_test_digest", "StripeStream.boundary_vector", "StripeWords.length_read"],
}


def require(test, reason):
    if not test:
        raise ValueError(reason)


def archive(root, ref):
    """Read each retained member against the original collector, including stdout and empty streams."""
    job = ref["job"]
    folder = root / FVO / "receipts" / job
    reader = JobOutput(root, job)
    require(sha(checked(folder / "result.json", ref["receiptSha256"])) == digest(reader.raw)
            and reader.receipt["status"] == "passed", f"{job}: recover the passed original collector")
    data = {}
    with tarfile.open(checked(folder / "evidence.tar.gz", ref["archiveSha256"])) as ar:
        for member in ar:
            require(member.isfile() and Path(member.name).name == member.name and member.name not in data,
                    f"{job}: invalid retained member")
            original, = [r for n, r in reader.outputs.items() if n.endswith("/" + member.name)]
            data[member.name] = ar.extractfile(member).read()
            require(digest(data[member.name]) == original["sha256"], f"{job}: changed {member.name}")
    return json.loads(data["attempt.json"]), data


def resolve_jar(raw_path, digest_hex):
    """Locate a registered original JAR by exact SHA-256 across $HOME, real home cache, and readiness env dirs."""
    candidates = list(locked_paths(raw_path))
    text = str(raw_path)
    if "/.cache/" in text:
        suffix = text.split("/.cache/", 1)[1]
        for base in filter(None, [os.environ.get("XDG_CACHE_HOME"),
                                  str(Path.home() / ".cache")]):
            candidates.append(Path(base) / suffix)
        try:
            candidates.append(Path(pwd.getpwuid(os.getuid()).pw_dir) / ".cache" / suffix)
        except KeyError:
            pass
    for env_name in ("ITL_READINESS_CACHE", "ITL_READINESS_VIEW", "ITL_READINESS_M2"):
        if base := os.environ.get(env_name):
            root_dir = Path(base)
            candidates.append(root_dir / Path(text).name)
            if root_dir.is_dir():
                candidates.extend(sorted(root_dir.rglob(Path(text).name)))
    for candidate in dict.fromkeys(candidates):
        if candidate.is_file() and sha(candidate) == digest_hex:
            return candidate
    return checked(Path(text).expanduser(), digest_hex)


def resolve_jdk(lock, tool_id, modules_sha):
    """Locate a locked JDK by exact lib/modules SHA-256 even under a private job $HOME."""
    supplied = os.environ.get("ITL_JDK_ROOT")
    if supplied:
        candidates = locked_paths(supplied)
    else:
        entry, = [e for e in lock["entries"] if e["id"] == tool_id]
        candidates = list(locked_paths(entry["path"]))
        if java_home := os.environ.get("JAVA_HOME"):
            candidates.extend(locked_paths(java_home))
        if javac := shutil.which("javac"):
            candidates.append(Path(javac).resolve().parents[1])
    for candidate in dict.fromkeys(candidates):
        modules = candidate / "lib/modules"
        if modules.is_file() and sha(modules) == modules_sha:
            return candidate
    fallback = candidates[0] if candidates else Path(tool_id)
    checked(fallback / "lib/modules", modules_sha)
    return fallback


def floor_binding(root, side, recipe):
    prior = load(checked(root / FLOOR, side["archiveSha256"]))
    historical = prior["sides"][side["original"]]
    manifest = load(inside(root, side["prepared"]))
    original = manifest["classpath"][0]
    require(manifest["commit"] == side["revision"] == historical["commit"] and
            original["sha256"] == side["jarSha256"] == historical["jar"], "original revision or JAR binding differs")
    jar = resolve_jar(original["file"], original["sha256"])
    require(side["member"] == "org/threeten/bp/jdk8/Jdk8Methods#floorMod(JI)I", "original member binding differs")
    body = runtime_jar.read_class(jar, "org/threeten/bp/jdk8/Jdk8Methods")
    flags, code, handlers = runtime_jar._declarations(body, with_code=True)[1]["floorMod", "(JI)I"]
    if "classSha256" in side:
        require(digest(body) == side["classSha256"],
                f"stale member digest: expected {side['classSha256']}, observed {digest(body)}")
    require(digest(body) == historical["class"] and flags == 9 and handlers == 0
            and code.hex() == historical["bytecode"] == "1e1c85711c85611c857188ac",
            "original helper does not implement the registered signed remainder expression")
    require(side["divisor"] == recipe["parameters"]["divisor"] == 86400, "the member call requires divisor 86400")
    return {"archive": side["archiveSha256"], "member": side["member"], "jarSha256": original["sha256"],
            "classSha256": digest(body), "methodSha256": digest(code), "flags": flags, "handlers": handlers,
            "divisor": side["divisor"], "domain": prior["domain"], "frame": prior["frame"],
            "semantics": prior["oracle"], "original": historical}


def codec_binding(root, side, recipe):
    reg = load(checked(root / FVO / "registration.json", side["registrationSha256"]))
    source = load(checked(root / FVO / "setup-caller.json", side["callerLockSha256"]))
    setup = JobOutput(root, source["setupJob"])
    release = side["release"]
    report_name = "side-" + release + ".json"
    name, = [n for n in setup.outputs if n.endswith("/" + report_name)]
    raw = setup.output(name)
    require(setup.receipt["status"] == "passed" and digest(raw) == source["sideReports"][report_name],
            "original caller setup report differs")
    prepared = json.loads(raw)
    require(all(c["passed"] for c in prepared["checks"]) and prepared["commit"] == side["revision"]
            and prepared["jar"]["sha256"] == side["jarSha256"], "original release setup does not cover this JAR")
    transition, files = archive(root, side["transition"])
    observed, jvm = archive(root, side["jvm"])
    binding = transition["binding"]
    original, = [r for r in binding["classpath"] if r["role"] == "original"]
    entry = binding["entry"]
    require(binding == observed["binding"] and binding["inputLock"] == reg["inputLock"]["sha256"]
            and binding["revision"] == side["revision"] and binding["checkedEntry"] == side["caller"]
            and entry["subject"] == side["member"] and entry["classSha256"] == source["classSha256"]
            and original["sha256"] == side["jarSha256"] and transition["side"] == observed["side"] == release,
            "release, original member, caller or deployment differs from the transition and JVM receipts")
    require(transition["observation"]["status"] == "established" and binding["bounds"] == side["bounds"]
            and binding["guard"] == side["guard"] and transition["modelSha256"] == recipe["modules"][0]["sha256"],
            "transition domain or executable model differs")
    require(observed["execution"]["exit"] == 0 and observed["observation"]["failures"] == 0
            and jvm["jvm.stdout"].strip() == b"histories 990 failures 0", "original JVM controls did not agree")
    import case_helpers
    experiment = root / FVO
    sys.path.insert(0, str(experiment))
    review = case_helpers.load(experiment / "review.py")
    row, = [r for r in reg["claims"] if r["id"] == binding["task"]]
    review.verify_transition(row, reg, transition, files)
    require(row["domain"] == side["domain"], "registered application domain differs")
    receipt = load(root / "verification/readiness/receipts" / (row["readiness"] + ".json"))
    require(receipt["state"] == "ready" and receipt["offline"]["network"]["enforced"], "release readiness was withheld")
    jar_ref, = [f for f in receipt["bundle"]["files"] if f["sha256"] == original["sha256"]]
    view = Path(os.environ.get("ITL_READINESS_M2") or Path(receipt["bundle"]["path"]) / "m2")
    jar = checked(view / Path(jar_ref["path"]).relative_to("m2"), original["sha256"])
    with zipfile.ZipFile(jar) as z:
        for name, expected in transition["classes"].items():
            if name.startswith("org/apache/commons/codec/"):
                require(digest(z.read(name + ".class")) == expected, f"{release}: changed original class {name}")
    lock = load(checked(root / reg["inputLock"]["path"], reg["inputLock"]["sha256"]))
    jdk = resolve_jdk(lock, "tool:jdk-21.0.13-9", binding["jdkModulesSha256"])
    caller_src = checked(inside(root, source["callerSource"]), source["sourceSha256"])
    with tempfile.TemporaryDirectory(prefix="lean-caller-") as tmp:
        subprocess.run([jdk / "bin/javac", *source["compile"], "-cp", jar, "-d", tmp, caller_src],
                       check=True, capture_output=True, timeout=45)
        checked(Path(tmp) / "Incremental.class", source["classSha256"])
    return {"release": release, "jarSha256": original["sha256"], "domain": row["domain"],
            "member": side["member"], "caller": side["caller"], "callerSourceSha256": source["sourceSha256"],
            "classes": transition["classes"], "methods": transition["methods"], "classpath": binding["classpath"],
            "jdkModulesSha256": binding["jdkModulesSha256"], "guard": binding["guard"], "bounds": binding["bounds"],
            "assumptions": transition["trusted"], "formulaSha256": transition["formulaSha256"],
            "symbolicEqualities": transition["distinctUniversalEqualities"], "counts": transition["counts"],
            "originalJvm": observed["observation"], "setupReceipt": digest(setup.raw),
            "transition": side["transition"], "jvm": side["jvm"]}


def _verify_lucene_release(root, side, seq):
    release = side["release"]
    require(side["member"] == "org/apache/lucene/store/DataOutput#writeInt(I)V + DataInput#readInt()I",
            f"{release}: original Lucene wire member binding differs")
    artifact = f"lucene-core-{release}.jar"
    entry, = [row for row in seq["originalClasses"] if row["artifact"] == artifact]
    require(entry["sha256"] == side["jarSha256"], f"{release}: registered JAR digest differs from historical wire receipt")
    jar_raw = side.get("jarPath") or f"~/.cache/in-the-loop/beyond-jbmc/releases/lucene-core-{release}/lib/{artifact}"
    jar = resolve_jar(jar_raw, entry["sha256"])
    observed_members = {}
    with zipfile.ZipFile(jar) as z:
        for cls, expected in sorted(entry["members"].items()):
            got = digest(z.read(cls + ".class"))
            require(got == expected, f"{release}: original Lucene class {cls} digest differs")
            observed_members[cls] = got
    return artifact, observed_members


def wire_records_binding(root, side, recipe):
    calc_path = inside(root, side["calculusPath"]) if "calculusPath" in side else root / WIRE_CALCULUS
    calc = load(checked(calc_path, side["archiveSha256"]))
    seq = load(checked(root / WIRE_SEQUENCE, side["sequenceArchiveSha256"]))
    modules = {m["name"]: m["sha256"] for m in recipe["modules"]}
    require("WireRecords" in modules and calc["sourceSha256"] == modules["WireRecords"],
            "WireRecords source digest differs from archive")
    require(calc.get("wordLemmasSha256") == modules.get("WordLemmas"),
            "WordLemmas source digest differs from archive")
    artifact, members = _verify_lucene_release(root, side, seq)
    return {
        "release": side["release"],
        "artifact": artifact,
        "jarSha256": side["jarSha256"],
        "member": side["member"],
        "domain": side["domain"],
        "members": members,
        "archive": side["archiveSha256"],
        "sequenceArchive": side["sequenceArchiveSha256"],
        "scope": calc["scope"],
        "bindingVerified": True,
        "correspondenceBlocker": (
            "single-record suffix premise and arbitrary-sequence Java correspondence remain open "
            "beyond separately measured finite caller evidence"
        ),
    }


def wire_frame_binding(root, side, recipe):
    seq = load(checked(root / WIRE_SEQUENCE, side["archiveSha256"]))
    phys = load(checked(root / WIRE_PHYSICAL, side["physicalArchiveSha256"]))
    require(seq["modelSha256"] == recipe["modules"][0]["sha256"], "FrameInduction source digest differs from archive")
    require(phys["jarSha256"][side["release"]] == side["jarSha256"], "physical wire receipt JAR digest differs")
    artifact, members = _verify_lucene_release(root, side, seq)
    callers = {}
    for rel, expected in sorted(seq["callersSha256"].items()):
        checked(inside(root, BEYOND_JBMC / rel), expected)
        callers[rel] = expected
    return {
        "release": side["release"],
        "artifact": artifact,
        "jarSha256": side["jarSha256"],
        "member": side["member"],
        "domain": side["domain"],
        "members": members,
        "callersSha256": callers,
        "archive": side["archiveSha256"],
        "physicalArchive": side["physicalArchiveSha256"],
        "physicalObservations": len(phys["originalJvm"]["observations"]),
        "scope": seq["scope"],
        "bindingVerified": True,
        "correspondenceBlocker": (
            "arbitrary-sequence Java loop correspondence remains open beyond separately measured "
            "finite caller evidence (physical/wire/receipt.json); single-record suffix premise retained"
        ),
    }


def codec_seed_binding(root, side, recipe):
    from jvm_disassembly import methods
    require(side["member"] == "org/apache/commons/codec/digest/MurmurHash3#hash128([BIII)[J",
            "original Codec seed wrapper member binding differs")
    seq = load(checked(root / SEED_SEQUENCE, side["archiveSha256"]))
    require(seq["modelSha256"] == recipe["modules"][0]["sha256"], "Seed128 source digest differs from archive")
    release = side["release"]
    expected_kind = side["wrapperKind"]
    artifact = f"commons-codec-{release}.jar"
    entry, = [row for row in seq["originalClasses"] if row["artifact"] == artifact]
    expected_jar_sha = entry["sha256"]
    expected_class_sha = entry["members"]["org/apache/commons/codec/digest/MurmurHash3"]
    require(side["jarSha256"] == expected_jar_sha, f"{release}: plan JAR digest disagrees with seed-sequence receipt")

    callers = {}
    for rel, expected in sorted(seq["callersSha256"].items()):
        checked(inside(root, BEYOND_JBMC / rel), expected)
        callers[rel] = expected

    observed_release = side.get("observedRelease") or release
    observed_artifact = f"commons-codec-{observed_release}.jar"
    observed_jar_sha = side.get("observedJarSha256") or side["jarSha256"]
    jar_raw = side.get("observedJarPath") or side.get("jarPath") or f"~/.cache/in-the-loop/beyond-jbmc/releases/commons-codec-{observed_release}/lib/{observed_artifact}"
    jar = resolve_jar(jar_raw, observed_jar_sha)

    lock = load(checked(inside(root, side["jdkLockPath"]), side["jdkLockSha256"]))
    jdk = resolve_jdk(lock, "tool:jdk-21.0.13-9", side["jdkModulesSha256"])

    with tempfile.TemporaryDirectory(prefix="lean-seed-javap-") as tmp:
        target = Path(tmp) / "MurmurHash3.class"
        with zipfile.ZipFile(jar) as z:
            class_bytes = z.read("org/apache/commons/codec/digest/MurmurHash3.class")
        target.write_bytes(class_bytes)
        observed_class_sha = digest(class_bytes)
        listing, _ = methods(jdk / "bin/javap", target)

        def body(method, desc):
            return [[i.pc, i.op, re.sub(r"#\d+", "#", i.arg), i.member] for i in listing[method, desc]["code"]]

        head = body("hash128", "([BIII)[J")
        # Classify the observed wrapper bytecode independently before checking against locked release/kind
        if [i[1] for i in head[:6]] == ["iload_3", "i2l", "lstore", "iload_3", "i2l", "lstore"]:
            observed_kind = "1.13-direct-sign-extend"
        elif len(head) == 6 and head[-2][3] == "Method hash128x64:([BIII)[J":
            observed_kind = "1.14-unsigned-delegate"
        elif len(head) == 7 and head[4][1] == "i2l" and head[-2][3] == "Method hash128x64Internal:([BIIJ)[J":
            observed_kind = "1.15-signed-wrapper"
        else:
            observed_kind = f"unknown-wrapper({len(head)} insns)"

        require(
            observed_kind == expected_kind,
            f"substituted wrapper mismatch: release {release} requires {expected_kind}, "
            f"observed {observed_kind} (wrapper instructions={len(head)}, jar={observed_jar_sha[:12]})",
        )
        require(
            observed_jar_sha == expected_jar_sha and observed_class_sha == expected_class_sha,
            f"substituted artifact mismatch for release {release}: expected jar {expected_jar_sha[:12]} / class {expected_class_sha[:12]}, "
            f"observed jar {observed_jar_sha[:12]} / class {observed_class_sha[:12]}",
        )

        common_checked = {}
        unsigned_wrapper = None
        if release in ("1.14", "1.15"):
            unsigned = body("hash128x64", "([BIII)[J")
            require(
                [i[1] for i in unsigned[4:7]] == ["i2l", "ldc2_w", "land"] and unsigned[5][3] == "long 4294967295l",
                f"{release}: canonical 32-bit seed is no longer zero-extended in hash128x64",
            )
            unsigned_wrapper = unsigned
            named = "hash128x64" if release == "1.14" else "hash128x64Internal"
            expected_common = seq["bytecode"]["common14And15"]
            for role_name, m_name, desc in (("body", named, "([BIIJ)[J"), ("avalanche", "fmix64", "(J)J"), ("readWord", "getLittleEndianLong", "([BI)J")):
                insns = body(m_name, desc)
                enc = (json.dumps(insns, indent=1, ensure_ascii=False) + "\n").encode()
                ins_sha = digest(enc)
                require(
                    len(insns) == expected_common[role_name]["instructions"] and ins_sha == expected_common[role_name]["sha256"],
                    f"{release}: normalized bytecode for {role_name} ({m_name}{desc}) differs from seed-sequence receipt",
                )
                common_checked[role_name] = {"instructions": len(insns), "sha256": ins_sha}

    return {
        "release": release,
        "artifact": artifact,
        "jarSha256": observed_jar_sha,
        "classSha256": observed_class_sha,
        "member": side["member"],
        "domain": side["domain"],
        "wrapperKind": observed_kind,
        "wrapperInstructions": len(head),
        "wrapperHead": head[:9],
        **({"unsignedWrapper": unsigned_wrapper, "common14And15": common_checked} if release in ("1.14", "1.15") else {}),
        "callersSha256": callers,
        "jdkModulesSha256": side["jdkModulesSha256"],
        "archive": side["archiveSha256"],
        "scope": seq["scope"],
        "bindingVerified": True,
        "correspondenceBlocker": (
            f"release {release} wrapper bytecode ({observed_kind}) and archive bindings verified; "
            "arbitrary-length Java loop correspondence to Seed128.output remains open"
        ),
    }


def stripe_arm(root, reg, side, arm):
    """One registered arm's record, from the original collector of the job the side names."""
    ref = side["receipts"][arm]
    reader = JobOutput(root, ref["job"])
    name = str(STRIPE / "attempts" / side["binding"] / arm / "attempt.json")
    raw = reader.output(name)
    require(digest(reader.raw) == ref["receiptSha256"] and digest(raw) == ref["attemptSha256"]
            and reader.receipt["status"] == "passed"
            and all(step["network"]["enforced"] for step in reader.receipt["steps"]),
            f"{ref['job']}: recover the passed offline collector and its {arm} record")
    record = json.loads(raw)
    cost, envelope = record["cost"], reg["envelope"]
    require(record["binding"] == side["binding"] and record["arm"] == arm and record["job"] == ref["job"]
            and "error" not in record and record["registrationSha256"] == side["registrationSha256"]
            and record["armSha256"] == side["workerSha256"],
            f"{arm}: the record is of another registration, worker or job")
    require(record["envelope"] == {**envelope, "pinnedCpus": 1} and cost["elapsedSeconds"] <= envelope["seconds"]
            and cost["peakRssBytes"] <= 4 * 2 ** 30 and envelope["memoryLimit"] == "4G",
            f"{arm}: the run left the registered envelope")
    return record


def stripe_classes(jar, bound, records):
    """Hold each class a record read to the registered caller or to the bytes of the original archive."""
    classes = {}
    with zipfile.ZipFile(jar) as z:
        for record in records:
            for cls, row in record["classes"].items():
                if row["origin"] == "caller":
                    require(row["sha256"] == bound["caller"][cls + ".class"], f"{cls}: another caller class")
                elif row["origin"] != "jdk:java.base":
                    require(row["origin"] == jar.name and digest(z.read(cls + ".class")) == row["sha256"],
                            f"{bound['binding']}: changed original class {cls}")
                    classes[cls] = row["sha256"]
    return classes


def stripe_stream_binding(root, side, recipe):
    """Bind one release to the stream model through its transition, control and premise records."""
    reg = load(checked(root / STRIPE / "stripe.json", side["registrationSha256"]))
    for path, wanted in reg["files"].items():
        checked(inside(root, path), wanted)
    require(load(inside(root, reg["relation"]["recipe"])) == recipe and reg["relation"]["model"] == recipe["id"],
            "the registration names another model")
    name = side["binding"]
    spec = reg["bindings"][name]
    require(all(spec[k] == side[k] for k in ("revision", "claim", "domain", "member", "release", "read", "premise")),
            "the side differs from its registered binding")
    lz4 = spec["family"] == "lz4"
    require(set(side["receipts"]) == {"transition", "controls"} | ({"prologue"} if lz4 else set()),
            "name the collected record of each registered arm")
    transition, controls = (stripe_arm(root, reg, side, arm) for arm in ("transition", "controls"))
    bound, relation, cover = transition["bound"], transition["relation"], transition["cover"]
    require(bound == controls["bound"] and bound["revision"] == side["revision"]
            and bound["jarSha256"] == side["jarSha256"] and bound["entry"] == reg["claim"]["entry"]
            and bound["caller"]["streams/Partitions.class"] == spec["caller"],
            "release, archive or caller differs from the registered binding")
    # What the checker read is what the release holds: each class of the archive again, by its digest.
    landed = load(checked(root / reg["landed"]["registration"]["path"], reg["landed"]["registration"]["sha256"]))
    entry = landed["files"][spec["file"]]
    require(entry["sha256"] == side["jarSha256"] and bound["jdkModulesSha256"] == landed["modules"],
            "the prepared archive or runtime is not the registered one")
    jar = resolve_jar(entry["path"], entry["sha256"])
    classes = stripe_classes(jar, bound, [relation, cover])
    require(spec["member"].split("#")[0] in classes, "the registered receiver class was not read")
    # The relation, with the read the registration names, and the whole guard of the caller.
    prediction, selectors = spec["prediction"], reg["claim"]["selectors"]
    first = (cover.get("firstRefutation") or {}).get("selector")
    require(relation["status"] == "established" and relation["read"] == spec["read"],
            relation.get("firstBlocker") or "the receiver relation was established with another read")
    require(transition["matchesPrediction"] and cover.get("results") == prediction["results"]
            and cover.get("selectors") == selectors == sum(cover["results"].values())
            and first == prediction["firstRefutation"],
            cover.get("firstBlocker") or "the selector cover differs from the registered prediction")
    require(set(transition["outsideGuard"].values()) == {"throws java/lang/IllegalArgumentException"}
            and transition["falseAssertion"]["status"] == "refuted",
            "the guard or the false statement about the same returns was not told apart")
    declared = {row["name"] for row in recipe["declarations"]}
    rewrites = sorted(set(relation["rewrites"]) | set(cover["rewrites"]))
    require({"StripeWords." + rule for rule in rewrites} | set(STRIPE_READS[spec["read"]]) <= declared,
            "a rewrite or the read of the receipts is not a proposition of the model")
    # Every registered change of the release was noticed, and the original JVM counts what the cover counts.
    rows = controls["controls"]
    wanted = set(reg["controls"][name]) | {"replaced-caller-and-scalar"} | ({"false-after-return"} if lz4 else set())
    missed = sorted(c for c in wanted if not (rows.get(c) or {}).get("noticed"))
    require(controls["observation"]["status"] == "established" and not missed
            and all(rows[c]["bindingRefused"] for c in reg["controls"][name])
            and rows["released"]["countsAgree"] is True
            and rows["released"]["jvm"]["failures"] == selectors - cover["results"].get("1", 0),
            "control not noticed: " + (", ".join(missed) or "the released archive on the original JVM"))
    jvm = {"histories": selectors, "failures": rows["released"]["jvm"]["failures"]}
    premise = None
    if lz4:
        prologue = stripe_arm(root, reg, side, "prologue")
        derived = cover["premise"]
        require(prologue["bound"] == bound and derived["status"] == "available"
                and [p["outcome"] for p in derived["paths"]] == prediction["premisePaths"]
                and derived["environment"] == reg["environment"] and prologue["derived"] == derived,
                "the warm premise was not derived as registered")
        require(prologue["observation"] == {"status": "established", "firstBlocker": None,
                                            "histories": [str(selectors), "failures", "0"]}
                and prologue["applicationLoader"]["mismatch"] is None and prologue["otherLoader"]["mismatch"]
                and prologue["staleRecord"]["mismatch"],
                "the original JVM after the factory's first call differs from the derived premise")
        cold = transition["coldUnderEnvironment"]
        # The caller's own first call of the factory is a row of its own, and no premise of this one.
        premise = {"entry": derived["entry"], "paths": derived["paths"], "environment": derived["environment"],
                   "lookups": derived["lookups"], "singleton": derived["states"][0]["singleton"]["class"],
                   "coldUnderEnvironment": {k: cold.get(k) for k in ("status", "results", "firstBlocker")}}
    else:
        witness = load(checked(inside(root, side["witness"]["path"]), side["witness"]["sha256"]))
        seen = witness["results"][jar.name]
        require(seen["sha256"] == side["jarSha256"] and witness["caller"]["streams/Partitions.class"] == spec["caller"],
                "the landed JVM witness is of another archive or caller")
        at = {row["selector"]: row for row in seen["rows"]}
        for selector in (32768, 49152, 16384, 65536):
            code = 1 if str(selector) not in side.get("boundary", {}) else -3
            require(at[selector]["result"] == code and at[selector]["observed"] == at[selector]["again"],
                    f"the landed JVM witness at selector {selector} differs")
        for selector, (expected, observed) in side.get("boundary", {}).items():
            row = at[int(selector)]
            require((row["expected"], row["observed"]) == (expected, observed)
                    and all("0x" + value in reg["claims"][spec["claim"]] for value in (expected, observed)),
                    f"the boundary values at selector {selector} differ from the claim")
        jvm["witness"] = side["witness"]
    return {"release": spec["release"], "jarSha256": bound["jarSha256"], "member": side["member"],
            "domain": side["domain"], "claim": side["claim"], "statement": reg["claims"][side["claim"]],
            "premise": spec["premise"], "warmPremise": premise, "read": spec["read"],
            "readPropositions": STRIPE_READS[spec["read"]], "entry": bound["entry"], "caller": bound["caller"],
            "jdkModulesSha256": bound["jdkModulesSha256"], "classes": classes,
            "selectors": selectors, "results": cover["results"], "firstRefutation": cover.get("firstRefutation"),
            "relation": relation["counts"], "rewrites": rewrites,
            "assumptions": {"jdkOperations": sorted(set(relation["trustedOperations"]) | set(cover["trustedOperations"])),
                            "relation": reg["relation"]["statement"]},
            "controls": {c: rows[c]["site"]["meaning"] for c in reg["controls"][name]},
            "originalJvm": jvm, "cost": transition["cost"], "registrationSha256": side["registrationSha256"],
            "receipts": side["receipts"]}


def application_key(fact):
    """Address the claim and correspondence evidence. The collector separately seals provenance."""
    binding = {k: v for k, v in fact["binding"].items() if k not in ("jarPath", "observedJarPath")}
    evidence = dict(fact.get("evidence") or {})
    for role in ("transition", "jvm"):
        for section in (binding, evidence):
            if role in section:
                section[role] = {"archiveSha256": section[role]["archiveSha256"]}
    # Ordered archive contents, caller and runtime identities survive a relocation.
    if "classpath" in evidence:
        evidence["classpath"] = [{k:a[k] for k in ("role","sha256")} for a in evidence["classpath"]]
    evidence.pop("setupReceipt",None)
    return key({"schema":"lean-java-binding/v2","modelId":fact["modelId"],"side":fact["side"],
                "revision":fact["revision"],"claim":fact["claim"],"domain":fact["domain"],
                "correspondence":fact["correspondence"],"binderSha256":fact["binderSha256"],
                "binding":binding,"evidence":evidence})


def checksum_binding(root, side, recipe):
    # Only this application needs the historical stripe machine. Its refusals
    # leave this side open so the worker can still qualify the other side.
    import checksum_view
    try:
        return checksum_view.checksum_view_binding(root, side, recipe)
    except (checksum_view.Refuse, zipfile.BadZipFile) as exc:
        raise ValueError(str(exc)) from exc


def apply(root, recipe, model, side):
    fact = {"schema": "lean-java-application/v2", "modelId": model.get("modelId"), "side": side["side"],
            "revision": side["revision"], "claim": side["claim"], "domain": side["domain"],
            "binding": {k: v for k, v in side.items() if k != "prepared"}, "correspondence": recipe.get("application"),
            "binderSha256": sha(Path(__file__)), "status": "open", "firstBlocker": None}
    try:
        if side["algorithm"] != recipe["algorithm"]:
            fact.update(
                status="inapplicable",
                firstBlocker=(
                    f"inapplicable: side requests algorithm {side['algorithm']!r} "
                    f"({side.get('member') or 'unknown member'}) against registered recipe "
                    f"{recipe['id']} ({recipe['algorithm']}); typed proposition, algorithm, "
                    "implementation and transition bridge do not match"
                ),
            )
        else:
            binder = {
                "threeten-floor-mod/v1": floor_binding,
                "codec-transitions/v1": codec_binding,
                "lucene-wire-records/v1": wire_records_binding,
                "lucene-wire-frame/v1": wire_frame_binding,
                "codec-seed-128/v1": codec_seed_binding,
                "stripe-stream-transitions/v1": stripe_stream_binding,
                "xxh32-checksum-view/v1": checksum_binding,
            }.get(recipe.get("application"))
            require(binder is not None, "a registered Java correspondence procedure is required")
            fact["evidence"] = binder(root, side, recipe)
            require(model["run"] == "completed" and model["control"]["status"] == "false proposition rejected",
                    model.get("firstBlocker") or "kernel or independent control unresolved")
            deps = {r["name"]: r for r in model["declarations"]}
            needed = side["required"]
            require(len(needed) == len(set(needed)) and set(needed) == {r["name"] for r in recipe["declarations"]},
                    "application's required export set differs from the correspondence registration")
            for n in needed:
                decl = deps[n]
                additional = [a for a, kind in (decl["dependencies"] or {}).items() if kind != "foundational"]
                require(decl["status"] == "checked", f"{n}: {decl['status']}" + (" (" + ", ".join(additional) + ")" if additional else ""))
            if fact["evidence"].get("correspondenceBlocker"):
                fact["firstBlocker"] = fact["evidence"]["correspondenceBlocker"]
            else:
                fact["status"] = "qualified"
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        fact["firstBlocker"] = str(exc)
    fact["applicationId"] = application_key(fact)
    return fact
