"""Preregistered `(I)Z` Boolean predicate replay, independent controls and batch qualification for Proof Workflow plans."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

from project_evidence import ROOT, digest, job_setup, load, original_jars, route_task, within, write
import project_first_evidence
from project_pr import Problem

sys.path.insert(0, str(ROOT / "lib/python"))
import jvmcontract_io  # noqa: E402

sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import native_selectors, public_comparison, runtime_jar  # noqa: E402

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_IDENT = re.compile(r"^[A-Za-z_]\w*$")
_CLASS_NAME = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$")
_LOAD_LINE = re.compile(
    r"^(?:\[Loaded (\S+) from (file:[^\]]+)\]|.*?\[class,load[ \t]*\]\s+(\S+) source: (file:\S+))$"
)
_FORBIDDEN_CONTROL_TOKENS = (b"verificationselectors", b"WitnessRun")


def is_qualified_predicate(spec) -> bool:
    return isinstance(spec, dict) and ("selectors" in spec or "independentControl" in spec)


def _require(condition, message: str):
    if not condition:
        raise Problem(f"formalAttempt: {message}")


def validate_registration(root: Path, plan: dict, *, source_commit: str | None = None) -> dict | None:
    """Validate a `route.formalAttempt` registration with direct `(I)Z` selectors and an independent control."""
    route = plan.get("route") or {}
    spec = route.get("formalAttempt")
    if not is_qualified_predicate(spec):
        return None
    _require("replay" not in spec, "direct (I)Z predicate registration cannot also use a replay.main launcher")
    claim_id = spec.get("claim")
    claims = {c["id"]: c for c in plan.get("claims") or [] if isinstance(c, dict) and "id" in c}
    _require(isinstance(claim_id, str) and claim_id in claims, "claim must name a registered claim in plan.json")

    raw_entry = spec.get("entry")
    _require(isinstance(raw_entry, str) and "#" in raw_entry, "entry must have the form Class#method(int)")
    try:
        owner_dots, method_name, raw_desc = runtime_jar.parse_target(raw_entry)
    except ValueError as exc:
        raise Problem(f"formalAttempt: {exc}") from None
    _require(
        _CLASS_NAME.match(owner_dots) and _IDENT.match(method_name) and raw_desc in (None, "(int)", "(I)Z"),
        f"entry {raw_entry!r} must target a single-int Boolean predicate",
    )
    canonical_entry = f"{owner_dots}#{method_name}(int)"

    parameter = spec.get("parameter")
    _require(isinstance(parameter, str) and _IDENT.match(parameter), "parameter must be a valid Java identifier")
    assume = spec.get("assume")
    _require(isinstance(assume, str) and assume.strip(), "assume must be a non-empty Java guard")
    post = spec.get("assert", "result")
    _require(isinstance(post, str) and post.strip() == "result", "Boolean predicate formalAttempt requires assert 'result'")

    selectors = spec.get("selectors")
    _require(
        isinstance(selectors, list)
        and selectors
        and all(type(x) is int and -(1 << 31) <= x < (1 << 31) for x in selectors)
        and len(set(selectors)) == len(selectors),
        "selectors must be a non-empty list of distinct signed 32-bit integers",
    )
    try:
        lo, hi = native_selectors.selector_envelope(assume, parameter)
        admitted = native_selectors.expected_admitted(assume, parameter, lo, hi)
    except ValueError as exc:
        raise Problem(f"formalAttempt: guard {assume!r}: {exc}") from None
    _require(
        admitted and sorted(selectors) == admitted and len(selectors) == len(admitted),
        f"registered selectors {selectors!r} do not cover the exact admitted guard set {admitted!r}",
    )
    keys = [str(x) for x in selectors]

    expected = spec.get("expected")
    _require(
        isinstance(expected, dict)
        and set(expected) == {"parent", "fix"}
        and all(
            isinstance(expected[s], list)
            and len(expected[s]) == len(selectors)
            and all(type(v) is bool for v in expected[s])
            for s in ("parent", "fix")
        ),
        "expected must provide boolean predictions of matching length for 'parent' and 'fix'",
    )

    bounds_cfg = spec.get("bounds") or {}
    unwind = spec.get("unwind", bounds_cfg.get("unwind", 32))
    max_array = spec.get("maxArrayLength", bounds_cfg.get("maxArrayLength", 96))
    seconds = spec.get("seconds", 120)
    _require(
        all(type(v) is int and v > 0 for v in (unwind, max_array, seconds)),
        "unwind, maxArrayLength and seconds must be positive integers",
    )

    batch_mode = spec.get("batchMode", "claims")
    _require(batch_mode in ("claims", "selectors"), "batchMode must be 'claims' or 'selectors'")

    asset = within(root, route["asset"])
    caller_dir = asset / "caller"
    _require(caller_dir.is_dir(), "route.asset/caller directory is missing")
    caller_sources = sorted(caller_dir.rglob("*.java"))
    _require(caller_sources, "route.asset/caller contains no Java sources")
    caller_digests = {}
    for src in caller_sources:
        raw_bytes = src.read_bytes()
        if source_commit is not None:
            committed = job_setup.shown(source_commit, src.relative_to(root).as_posix())
            _require(committed == raw_bytes, f"caller source {src.name} differs from committed job source")
        caller_digests[src.relative_to(asset).as_posix()] = digest(raw_bytes)

    control = spec.get("independentControl")
    _require(isinstance(control, dict), "independentControl registration is required")
    ctrl_class = control.get("class")
    _require(
        isinstance(ctrl_class, str)
        and _CLASS_NAME.match(ctrl_class)
        and ctrl_class not in (owner_dots, "PublicCaller", "WitnessRun")
        and not ctrl_class.startswith(("verificationselectors.", "jvmcontract.")),
        "independentControl.class must be a distinct public control class, never the predicate or a generated wrapper",
    )
    ctrl_rel = control.get("source")
    _require(
        isinstance(ctrl_rel, str)
        and ctrl_rel.startswith("controls/")
        and ctrl_rel.endswith(".java")
        and ".." not in Path(ctrl_rel).parts,
        "independentControl.source must be a .java file under route.asset/controls/",
    )
    ctrl_path = within(asset, ctrl_rel)
    _require(ctrl_path.is_file(), f"missing independent control source {ctrl_rel}")
    ctrl_bytes = ctrl_path.read_bytes()
    ctrl_sha = control.get("sourceSha256")
    _require(
        isinstance(ctrl_sha, str) and _HEX64.match(ctrl_sha) and digest(ctrl_bytes) == ctrl_sha,
        f"independentControl.sourceSha256 does not match {ctrl_rel}",
    )
    if source_commit is not None:
        committed_ctrl = job_setup.shown(source_commit, ctrl_path.relative_to(root).as_posix())
        _require(committed_ctrl == ctrl_bytes, f"independent control {ctrl_rel} differs from committed job source")
    _require(
        ctrl_sha not in set(caller_digests.values()),
        "independentControl source cannot duplicate a caller source file",
    )
    for token in _FORBIDDEN_CONTROL_TOKENS:
        _require(
            token not in ctrl_bytes,
            "independentControl cannot invoke generated specialization or witness classes",
        )
    field_name = control.get("field", control.get("agreeField", "property"))
    _require(
        not ("field" in control and "agreeField" in control)
        and isinstance(field_name, str)
        and _IDENT.fullmatch(field_name)
        and field_name not in ("selector", "predicate", "control"),
        "independentControl.field / agreeField must be a distinct Java/output identifier (never selector, predicate or control)",
    )
    summary = control.get("summary")
    _require(isinstance(summary, str) and summary.strip(), "independentControl.summary must be non-empty")

    providers = spec.get("providers")
    _require(
        isinstance(providers, list)
        and providers
        and all(
            isinstance(p, dict)
            and p.get("role") in ("caller", "control", "module", "dependency")
            and isinstance(p.get("class"), str)
            and _CLASS_NAME.match(p["class"])
            for p in providers
        ),
        "providers must list role/class bindings for caller, control and module",
    )
    by_role = {}
    for p in providers:
        by_role.setdefault(p["role"], []).append(p["class"])
    _require(
        owner_dots in by_role.get("caller", [])
        and ctrl_class in by_role.get("control", [])
        and bool(by_role.get("module")),
        "providers must include the predicate caller class, independent control class and at least one module class",
    )

    return {
        "claim": claim_id,
        "entry": canonical_entry,
        "owner": owner_dots,
        "method": method_name,
        "parameter": parameter,
        "assume": assume,
        "assert": post.strip(),
        "envelope": [lo, hi],
        "selectors": list(selectors),
        "keys": keys,
        "expected": expected,
        "bounds": {"unwind": unwind, "maxArrayLength": max_array},
        "seconds": seconds,
        "batchMode": batch_mode,
        "independentControl": {
            "class": ctrl_class,
            "source": ctrl_rel,
            "sourceSha256": ctrl_sha,
            "field": field_name,
            "agreeField": control.get("agreeField"),
            "summary": summary.strip(),
        },
        "providers": providers,
    }


def _parse_class_loads(text: str) -> dict[str, list[str]]:
    loaded: dict[str, set[str]] = {}
    for line in text.splitlines():
        m = _LOAD_LINE.match(line)
        if not m:
            continue
        cls_name, url = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        resolved = str(Path(unquote(urlsplit(url).path)).resolve())
        loaded.setdefault(cls_name, set()).add(resolved)
    return {k: sorted(v) for k, v in sorted(loaded.items())}


def _provider_label(origin: str, control_dir: Path, caller_dir: Path, jar_map: dict[str, dict]) -> dict:
    if origin == str(control_dir.resolve()):
        return {"kind": "control-classes"}
    if origin == str(caller_dir.resolve()):
        return {"kind": "caller-classes"}
    if origin in jar_map:
        return {"kind": "archive", **jar_map[origin]}
    return {"kind": "other", "origin": origin}


def run_worker(plan: dict, asset: Path, jdk: Path, cache: Path, pins: dict, work: Path, out: Path, result: dict):
    """Execute direct `(I)Z` replay, independent control and checked native batch on parent and fix."""
    normalized = validate_registration(ROOT, plan)
    assert normalized is not None
    exe = os.environ["JVMCONTRACT"]
    exe_sha = digest(Path(exe).read_bytes())
    lib_tree = os.environ.get("JVMCONTRACT_LIB_TREE")

    compile_side = "parent"
    if (asset / "runtime.json").is_file():
        rt_doc = load(asset / "runtime.json")
        requested = ((rt_doc.get("deployments") or {}).get("pins") or {}).get("compileAgainst")
        if requested in pins:
            compile_side = requested

    classes = work / "checker-caller"
    classes.mkdir(parents=True, exist_ok=True)
    compile_cp = os.pathsep.join(str(cache / f["file"]) for f in pins[compile_side])
    subprocess.run(
        [
            str(jdk / "bin/javac"),
            "-J-XX:-UsePerfData",
            "-proc:none",
            "-g",
            "-parameters",
            "-cp",
            compile_cp,
            "-d",
            str(classes),
            *map(str, sorted((asset / "caller").rglob("*.java"))),
        ],
        check=True,
    )
    caller_classes = public_comparison.class_digests(classes)
    owner_rel = normalized["owner"].replace(".", "/") + ".class"
    _require(owner_rel in caller_classes, f"compiled caller classes lack {owner_rel}")
    owner_bytes = (classes / owner_rel).read_bytes()
    flags = runtime_jar.method_flags(owner_bytes, normalized["method"], "(I)Z")
    _require(bool(flags and (flags & 0x0009) == 0x0009), f"{normalized['entry']} must compile to public static (I)Z")
    is_iface = runtime_jar.is_interface(owner_bytes)

    control_dir = work / "independent-control"
    control_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(jdk / "bin/javac"),
            "-J-XX:-UsePerfData",
            "-proc:none",
            "-g",
            "-parameters",
            "-cp",
            str(classes) + os.pathsep + compile_cp,
            "-d",
            str(control_dir),
            str(asset / normalized["independentControl"]["source"]),
        ],
        check=True,
    )
    control_classes = public_comparison.class_digests(control_dir)
    _require(not control_classes.keys() & caller_classes.keys(), "control classes shadow the predicate caller")
    ctrl_class_rel = normalized["independentControl"]["class"].replace(".", "/") + ".class"
    _require(ctrl_class_rel in control_classes, f"compiled control classes lack {ctrl_class_rel}")
    ctrl_bytecode = (control_dir / ctrl_class_rel).read_bytes()
    ctrl_ref_owners = {owner.replace("/", ".") for owner, _, _ in runtime_jar.references(ctrl_bytecode)}
    module_classes = {p["class"] for p in normalized["providers"] if p["role"] == "module"}
    _require(
        bool(ctrl_ref_owners & module_classes),
        "independentControl bytecode lacks a method reference to a registered upstream module class",
    )

    jvm_env = {
        **os.environ,
        "JAVA_HOME": str(jdk),
        "PATH": str(jdk / "bin") + os.pathsep + os.environ.get("PATH", ""),
    }

    for side in ("parent", "fix"):
        cp = pins[side]
        jar_paths = [cache / a["file"] for a in cp]
        jar_map = {str(p.resolve()): {"file": a["file"], "sha256": a["sha256"]} for p, a in zip(jar_paths, cp)}

        # 1. Direct `(I)Z` typed replay in a fresh original JVM per input.
        replay_work = work / f"replay-{side}"
        replay_argv = [exe, "replay", normalized["entry"], "--classes", str(classes)]
        for jp in jar_paths:
            replay_argv += ["--classpath", str(jp)]
        for sel in normalized["selectors"]:
            replay_argv += ["--input", str(sel)]
        replay_argv += ["--work", str(replay_work), "--json"]
        t0 = time.monotonic()
        replay_proc = subprocess.run(
            replay_argv, env=jvm_env, capture_output=True, timeout=max(60, len(normalized["selectors"]) * 20)
        )
        replay_seconds = round(time.monotonic() - t0, 4)
        replay_file = f"replay-{side}.json"
        (out / replay_file).write_bytes(replay_proc.stdout)

        # 2. Independent public Java control with `-Xlog:class+load` origin capture.
        ctrl_work = work / f"control-{side}"
        ctrl_work.mkdir(parents=True, exist_ok=True)
        loads_path = ctrl_work / "class-loads.log"
        ctrl_cp = os.pathsep.join([str(control_dir), str(classes), *map(str, jar_paths)])
        ctrl_argv = [
            str(jdk / "bin/java"),
            "-XX:-UsePerfData",
            f"-Xlog:class+load=info:file={loads_path}",
            "-cp",
            ctrl_cp,
            normalized["independentControl"]["class"],
            *(str(s) for s in normalized["selectors"]),
        ]
        t1 = time.monotonic()
        ctrl_proc = subprocess.run(ctrl_argv, env=jvm_env, capture_output=True, text=True, timeout=60)
        ctrl_seconds = round(time.monotonic() - t1, 4)
        loads_map = _parse_class_loads(loads_path.read_text(errors="replace") if loads_path.is_file() else "")
        provider_origins = {}
        for prov in normalized["providers"]:
            pcls = prov["class"]
            origins = loads_map.get(pcls, [])
            provider_origins[pcls] = [_provider_label(o, control_dir, classes, jar_map) for o in origins]
        control_file = f"control-{side}.json"
        write(
            out / control_file,
            {
                "schema": "project-independent-control/v1",
                "side": side,
                "class": normalized["independentControl"]["class"],
                "source": normalized["independentControl"]["source"],
                "sourceSha256": normalized["independentControl"]["sourceSha256"],
                "field": normalized["independentControl"]["field"],
                "agreeField": normalized["independentControl"]["agreeField"],
                "referencedModuleClasses": sorted(ctrl_ref_owners & module_classes),
                "exitCode": ctrl_proc.returncode,
                "wallSeconds": ctrl_seconds,
                "stdout": ctrl_proc.stdout,
                "stderr": ctrl_proc.stderr[-1200:],
                "providerOrigins": provider_origins,
            },
        )

        # 3. Checked strict native batch (`claims` whole-guard + falseControl, or `selectors` + falseControl).
        native_file = f"native-{side}.json"
        selectors_meta = None
        t2 = time.monotonic()
        if normalized["batchMode"] == "claims":
            req_path = work / f"claims-{side}.json"
            write(
                req_path,
                {
                    "schema": "jvmcontract-batch/v1",
                    "kind": "claims",
                    "items": [
                        {
                            "id": "property",
                            "target": normalized["entry"],
                            "assume": normalized["assume"],
                            "assert": normalized["assert"],
                        },
                        {
                            "id": "falseControl",
                            "target": normalized["entry"],
                            "assume": normalized["assume"],
                            "assert": "false",
                        },
                    ],
                },
            )
            batch_argv = [exe, "prove", "--classes", str(classes)]
            for jp in jar_paths:
                batch_argv += ["--classpath", str(jp)]
            batch_argv += [
                "--engine",
                "native",
                "--gaps",
                "strict",
                "--unwind",
                str(normalized["bounds"]["unwind"]),
                "--max-array-length",
                str(normalized["bounds"]["maxArrayLength"]),
                "--timeout",
                str(normalized["seconds"]),
                "--batch-json",
                str(req_path),
                "--batch-jobs",
                "2",
                "--work",
                str(work / f"batch-{side}"),
                "--json",
            ]
            batch_proc = subprocess.run(
                batch_argv, env=jvm_env, capture_output=True, timeout=normalized["seconds"] * 2 + 45
            )
            (out / native_file).write_bytes(batch_proc.stdout)
            batch_exit = batch_proc.returncode
            batch_stderr = batch_proc.stderr.decode(errors="replace")[-1200:]
        else:
            sel_out = out / f"selectors-{side}"
            jdk_info = {"home": str(jdk), "release": result.get("jdk", "")}
            cases = {}
            lo, hi = normalized["envelope"]
            admitted, gate, calls_cls, cost = native_selectors.selector_batch(
                exe,
                jdk_info,
                [classes, *jar_paths],
                normalized["owner"],
                normalized["method"],
                normalized["parameter"],
                normalized["assume"],
                lo,
                hi,
                normalized["bounds"],
                normalized["seconds"],
                work / f"spec-{side}",
                sel_out / "task",
                sel_out / "shared",
                cases,
                min(4, max(1, len(normalized["selectors"]))),
                descriptor="(I)Z",
                interface=is_iface,
            )
            selectors_meta = {
                "admitted": admitted,
                "interface": is_iface,
                "admissionClass": f"selectors-{side}/task/Admission.jvm-bytecode",
                "admissionSha256": digest(gate.read_bytes()),
                "callsClass": f"selectors-{side}/shared/Calls.jvm-bytecode",
                "callsSha256": digest(calls_cls.read_bytes()),
                "cases": [
                    {
                        **cases[n],
                        "raw": f"selectors-{side}/shared/cases/{native_selectors.case_name(n)}/native.json",
                    }
                    for n in admitted
                ],
                "batch": cost,
            }
            req_path = work / f"false-control-{side}.json"
            write(
                req_path,
                {
                    "schema": "jvmcontract-batch/v1",
                    "kind": "claims",
                    "items": [
                        {
                            "id": "falseControl",
                            "target": normalized["entry"],
                            "assume": normalized["assume"],
                            "assert": "false",
                        }
                    ],
                },
            )
            batch_argv = [exe, "prove", "--classes", str(classes)]
            for jp in jar_paths:
                batch_argv += ["--classpath", str(jp)]
            batch_argv += [
                "--engine",
                "native",
                "--gaps",
                "strict",
                "--unwind",
                str(normalized["bounds"]["unwind"]),
                "--max-array-length",
                str(normalized["bounds"]["maxArrayLength"]),
                "--timeout",
                str(normalized["seconds"]),
                "--batch-json",
                str(req_path),
                "--batch-jobs",
                "1",
                "--work",
                str(work / f"false-batch-{side}"),
                "--json",
            ]
            batch_proc = subprocess.run(
                batch_argv, env=jvm_env, capture_output=True, timeout=normalized["seconds"] + 45
            )
            (out / native_file).write_bytes(batch_proc.stdout)
            batch_exit = batch_proc.returncode
            batch_stderr = batch_proc.stderr.decode(errors="replace")[-1200:]
        native_seconds = round(time.monotonic() - t2, 4)

        formal_file = f"formal-{side}.json"
        write(
            out / formal_file,
            {
                "schema": "project-formal-predicate/v1",
                "claim": normalized["claim"],
                "side": side,
                "entry": normalized["entry"],
                "interface": is_iface,
                "batchMode": normalized["batchMode"],
                "bounds": normalized["bounds"],
                "seconds": normalized["seconds"],
                "callerClasses": caller_classes,
                "controlClasses": control_classes,
                "classpath": cp,
                "checker": {
                    "path": exe,
                    "binarySha256": exe_sha,
                    "libTree": lib_tree,
                },
                "replay": {
                    "receipt": replay_file,
                    "sha256": digest((out / replay_file).read_bytes()),
                    "exitCode": replay_proc.returncode,
                    "wallSeconds": replay_seconds,
                    "stderr": replay_proc.stderr.decode(errors="replace")[-800:],
                },
                "independentControl": {
                    "receipt": control_file,
                    "sha256": digest((out / control_file).read_bytes()),
                    "exitCode": ctrl_proc.returncode,
                    "wallSeconds": ctrl_seconds,
                },
                "native": {
                    "receipt": native_file,
                    "sha256": digest((out / native_file).read_bytes()),
                    "argv": batch_argv,
                    "exitCode": batch_exit,
                    "wallSeconds": native_seconds,
                    "stderr": batch_stderr,
                    **({"selectors": selectors_meta} if selectors_meta is not None else {}),
                },
            },
        )
        result["rows"].append(
            {
                "claim": normalized["claim"],
                "side": side,
                "kind": "qualified-formal",
                "receipt": f"runs/{result['job']}/{formal_file}",
            }
        )


def _check_provider_origins(normalized, formal, ctrl_doc, replay, positions, original_names):
    """The native launch, replay and control must use the same ordered deployment."""
    side_jars = formal["classpath"]
    archives = replay["orderedArchives"]
    argv = formal["native"]["argv"]
    paths = [a["file"] for a in archives]
    _require(
        [a["sha256"] for a in archives] == [a["sha256"] for a in side_jars]
        and all(Path(path).is_absolute() and path.endswith("/" + pin["file"])
                for path, pin in zip(paths, side_jars))
        and [v for flag, v in zip(argv, argv[1:]) if flag == "--classpath"] == paths,
        "replay and native archives differ from the ordered deployment",
    )
    callers = [v for flag, v in zip(argv, argv[1:]) if flag == "--classes"]
    _require(len(callers) == 1 and all(c["loadedClassOrigin"] == callers[0] for c in replay["calls"]),
             "direct replay and native caller origins differ")

    prov_origins = ctrl_doc.get("providerOrigins") or {}
    reached_module = False
    for prov in normalized["providers"]:
        role, cls = prov["role"], prov["class"]
        entries = prov_origins.get(cls) or []
        if role == "caller":
            _require(entries == [{"kind": "caller-classes"}], f"control JVM did not load {cls} from caller classes")
        elif role == "control":
            _require(entries == [{"kind": "control-classes"}], f"control JVM did not load {cls} from control classes")
        else:
            index = positions.get(cls)
            _require(type(index) is int and 0 <= index < len(side_jars), f"missing runtime provider for {cls}")
            pin = side_jars[index]
            _require(role != "module" or Path(pin["file"]).name in original_names,
                     f"{cls} is not bound to an original module")
            _require(entries == [{"kind": "archive", **pin}], f"control JVM loaded {cls} from the wrong archive")
            for call in replay["calls"]:
                # Some paths do not reach every provider. Check the actual origin whenever they do.
                if cls in call["loadedOrigins"]:
                    _require(call["loadedOrigins"][cls] == [paths[index]], f"direct replay provider differs for {cls}")
                    reached_module |= role == "module"
    _require(reached_module, "direct replay never reached a registered upstream module")


def _witness_input(outcome: dict) -> str | None:
    args = (outcome.get("counterexample") or {}).get("inputs") or []
    return str(args[0]["value"]).lower() if len(args) == 1 and "value" in args[0] else None


def _strict_statement_ok(outcome, registration, post):
    wire = jvmcontract_io
    facts = wire.facts(outcome)
    bounds = registration["bounds"]
    parameter = registration["parameter"]
    if facts["verdict"] == "violation":
        inputs = wire.at(outcome, "counterexample", "inputs")
        if not (isinstance(inputs, list) and len(inputs) == 1
                and wire.at(inputs[0], "name") == parameter and wire.at(inputs[0], "type") == "int"
                and type(wire.at(inputs[0], "value")) is int and inputs[0]["value"] in registration["selectors"]):
            return False
    return (
        outcome.get("target") == registration["entry"]
        and outcome.get("assume") == registration["assume"]
        and outcome.get("assert") == post
        and wire.at(outcome, "stated", "gap_mode") == "strict"
        and wire.at(outcome, "stated", "checker", "engine") == "native"
        and wire.integer(wire.at(outcome, "stated", "bounds", "unwind")) == bounds["unwind"]
        and wire.integer(wire.at(outcome, "search", "max_array_length")) == bounds["maxArrayLength"]
        and wire.integer(wire.at(outcome, "search", "properties")) == 1
        and wire.at(outcome, "stated", "domain", "parameters") == [
            {"name": parameter, "type": "int", "kind": "primitive", "null": False}
        ]
        and wire.at(outcome, "stated", "observations", "exceptions") == "none may be thrown"
        and not facts["assumedGaps"] and not facts["contractGaps"]
        and (facts["verdict"] != "verified" or bool(facts["proof"]))
    )


def qualify_review(
    root: Path,
    directory: Path,
    row: dict,
    plan: dict,
    handoff: dict,
    raw: dict,
    receipt: dict,
    out: Path,
) -> dict:
    """Independently verify direct `(I)Z` replay, independent control and strict native batch at review publication."""
    normalized = validate_registration(root, plan, source_commit=receipt["sourceCommit"])
    _require(normalized is not None and row["claim"] == normalized["claim"], "unexpected qualified-formal row")
    side = row["side"]
    _require(side in ("parent", "fix"), f"invalid side {side!r}")

    formal_path = within(directory, row["receipt"])
    _require(formal_path.parent == out, "formal receipt lies outside this job's run directory")
    formal_doc = load(formal_path)
    _require(
        formal_doc.get("schema") == "project-formal-predicate/v1"
        and formal_doc.get("claim") == normalized["claim"]
        and formal_doc.get("side") == side
        and formal_doc.get("entry") == normalized["entry"]
        and formal_doc.get("batchMode") == normalized["batchMode"]
        and formal_doc.get("bounds") == normalized["bounds"]
        and formal_doc.get("seconds") == normalized["seconds"],
        "formal receipt metadata disagrees with plan.json",
    )

    pins_cp = raw["classpath"]["pins"][side]
    _require(formal_doc.get("classpath") == pins_cp, f"{side}: formal classpath differs from setup-verified pins")
    task = route_task(plan, handoff)
    original_names = {r["name"] for r in original_jars(handoff, task)[side]}

    lock = load(root / handoff["lock"])
    locked_jdk = next(e for e in lock["entries"] if e["id"] == handoff["jdk"]["id"])
    expected_jdk_version = locked_jdk["release"].get("JAVA_RUNTIME_VERSION") or locked_jdk["release"].get("JAVA_VERSION")
    allowed_jdk_versions = {
        v
        for v in (locked_jdk["release"].get("JAVA_VERSION"), locked_jdk["release"].get("JAVA_RUNTIME_VERSION"))
        if v
    }
    runtime_doc = load(out / "runtime.json")
    expected_release_sha = runtime_doc["jdkReleaseSha256"]

    # 1. Verify direct `(I)Z` replay receipt.
    replay_meta = formal_doc["replay"]
    replay_path = within(out, replay_meta["receipt"])
    replay_bytes = replay_path.read_bytes()
    _require(digest(replay_bytes) == replay_meta["sha256"], f"{side}: direct replay receipt digest mismatch")
    rdec, rcomp = jvmcontract_io.read_replay(
        replay_bytes.decode(errors="replace"),
        replay_meta["exitCode"],
        target=normalized["entry"],
        expected_inputs=normalized["selectors"],
    )
    _require(rcomp.ok, f"{side}: direct (I)Z replay failed: {rcomp.reason}")
    rdoc = rdec.replay
    _require(
        rdoc["callerClasses"] == formal_doc["callerClasses"]
        and rdoc["interfaceMethod"] is formal_doc.get("interface")
        and rdoc["jdk"].get("javaHomeReleaseSha256") == expected_release_sha,
        f"{side}: direct replay caller classes, interface flag or JDK release digest differed",
    )
    if allowed_jdk_versions and rdoc["jdk"].get("release"):
        _require(
            rdoc["jdk"]["release"] in allowed_jdk_versions,
            f"{side}: direct replay JDK release {rdoc['jdk'].get('release')!r} not in {sorted(allowed_jdk_versions)!r}",
        )

    replay_pairs = [(str(c["argument"]), c["returned"]) for c in rdec.calls]
    population = project_first_evidence.census(normalized["keys"], replay_pairs)
    observed_bools = [r["property"] for r in population]
    _require(
        observed_bools == normalized["expected"][side],
        f"{side}: direct (I)Z replay observed {observed_bools}, expected {normalized['expected'][side]}",
    )

    # 2. Verify independent public Java control receipt.
    ctrl_meta = formal_doc["independentControl"]
    ctrl_path = within(out, ctrl_meta["receipt"])
    ctrl_bytes = ctrl_path.read_bytes()
    _require(digest(ctrl_bytes) == ctrl_meta["sha256"], f"{side}: independent control receipt digest mismatch")
    ctrl_doc = json.loads(ctrl_bytes)
    module_classes = {p["class"] for p in normalized["providers"] if p["role"] == "module"}
    _require(
        ctrl_doc.get("schema") == "project-independent-control/v1"
        and ctrl_doc.get("side") == side
        and jvmcontract_io.integer(ctrl_doc.get("exitCode")) == jvmcontract_io.integer(ctrl_meta.get("exitCode")) == 0
        and ctrl_doc.get("class") == normalized["independentControl"]["class"]
        and ctrl_doc.get("source") == normalized["independentControl"]["source"]
        and ctrl_doc.get("sourceSha256") == normalized["independentControl"]["sourceSha256"]
        and ctrl_doc.get("field") == normalized["independentControl"]["field"]
        and ctrl_doc.get("agreeField") == normalized["independentControl"]["agreeField"]
        and bool(set(ctrl_doc.get("referencedModuleClasses") or []) & module_classes),
        f"{side}: independent control failed, lacked direct module bytecode calls or mismatched registration",
    )
    ctrl_lines = [
        ln
        for ln in (ctrl_doc.get("stdout") or "").splitlines()
        if ln.strip() and not re.fullmatch(r"\[[\d.]+s\]\[warning\]\[perf,memops\] .*", ln)
    ]
    agree_field = normalized["independentControl"]["agreeField"]
    field_name = normalized["independentControl"]["field"]
    if agree_field:
        _require(
            len(ctrl_lines) == len(normalized["selectors"]),
            f"{side}: independent control printed {len(ctrl_lines)} row(s), expected {len(normalized['selectors'])}",
        )
        for sel, expected_val, raw_line in zip(normalized["selectors"], observed_bools, ctrl_lines):
            parsed = json.loads(raw_line)
            _require(
                isinstance(parsed, dict)
                and jvmcontract_io.integer(parsed.get("selector")) == sel
                and parsed.get("control") is True
                and parsed.get("predicate") is expected_val
                and parsed.get(agree_field) is expected_val,
                f"{side}: independent control disagreed at selector {sel}: {raw_line}",
            )
    else:
        pattern = re.compile(rf"{re.escape(normalized['parameter'])}=(-?\d+) {re.escape(field_name)}=(true|false)")
        seen = []
        for raw_line in ctrl_lines:
            matched = pattern.fullmatch(raw_line.strip())
            _require(matched is not None, f"{side}: independent control line {raw_line!r} does not match {normalized['parameter']}=<int> {field_name}=<bool>")
            seen.append((matched.group(1), matched.group(2) == "true"))
        ctrl_census = project_first_evidence.census(normalized["keys"], seen)
        _require(
            ctrl_census == population,
            f"{side}: independent control census {ctrl_census} disagreed with direct replay {population}",
        )
    _check_provider_origins(normalized, formal_doc, ctrl_doc, rdoc,
                            runtime_doc["deployments"]["pins"]["providers"], original_names)

    # 3. Verify strict native batch & false-postcondition control.
    native_meta = formal_doc["native"]
    native_path = within(out, native_meta["receipt"])
    native_bytes = native_path.read_bytes()
    _require(digest(native_bytes) == native_meta["sha256"], f"{side}: native batch receipt digest mismatch")
    checker_info = formal_doc["checker"]

    grade = "open"
    blocker = None
    false_witness = None
    reported_witness = None

    if normalized["batchMode"] == "claims":
        expected_claims = [
            {
                "id": "property",
                "target": normalized["entry"],
                "assume": normalized["assume"],
                "assert": normalized["assert"],
            },
            {
                "id": "falseControl",
                "target": normalized["entry"],
                "assume": normalized["assume"],
                "assert": "false",
            },
        ]
        bdec, bcomp = jvmcontract_io.read_batch(
            native_bytes.decode(errors="replace"),
            native_meta["exitCode"],
            expected_count=2,
            expected_claims=expected_claims,
        )
        if not bcomp.ok:
            blocker = bcomp.reason
        else:
            prop_item, ctrl_item = bdec.items
            if not (
                _strict_statement_ok(prop_item.outcome, normalized, normalized["assert"])
                and _strict_statement_ok(ctrl_item.outcome, normalized, "false")
            ):
                blocker = "native batch statement, proof or witness does not match the registered strict claim"
            else:
                roles = {
                    "property": {
                        "argv": native_meta["argv"],
                        "libTree": checker_info.get("libTree"),
                        "binarySha256": checker_info.get("binarySha256"),
                        "killed": False,
                        "outcomes": [prop_item.outcome],
                    },
                    "falseControl": {
                        "argv": native_meta["argv"],
                        "libTree": checker_info.get("libTree"),
                        "binarySha256": checker_info.get("binarySha256"),
                        "killed": False,
                        "outcomes": [ctrl_item.outcome],
                    },
                }
                _, origin_reason = project_first_evidence.checker_origin(
                    root, receipt["sourceCommit"], receipt, roles
                )
                if origin_reason:
                    blocker = origin_reason
                else:
                    false_witness = _witness_input(ctrl_item.outcome)
                    reported_witness = _witness_input(prop_item.outcome)
                    grade = project_first_evidence.native_grade(roles, population)
                    if grade == "open":
                        blocker = (
                            jvmcontract_io.text(prop_item.outcome.get("problem"))
                            or "strict native batch or false-control check remained open"
                        )
    else:
        # Specialized `(I)Z` -> `()Z` selector batch + falseControl batch.
        sel_meta = native_meta.get("selectors") or {}
        lo, hi = normalized["envelope"]
        gate_path = within(out, sel_meta["admissionClass"])
        calls_path = within(out, sel_meta["callsClass"])
        _require(
            digest(gate_path.read_bytes()) == sel_meta.get("admissionSha256")
            and digest(calls_path.read_bytes()) == sel_meta.get("callsSha256"),
            f"{side}: specialized selector bytecode digest mismatch",
        )
        guard_sha = hashlib.sha256(f"{normalized['parameter']}\n{normalized['assume']}".encode()).hexdigest()
        _require(
            runtime_jar.source_file(gate_path.read_bytes()) == "guard-" + guard_sha,
            f"{side}: Admission SourceFile guard digest mismatch",
        )
        is_iface = formal_doc.get("interface")
        _require(sel_meta.get("interface") is is_iface, f"{side}: inconsistent interface flag on specialized receipt")
        native_selectors.bytecode_selectors(
            calls_path.read_bytes(),
            "Calls",
            lo,
            hi,
            (normalized["owner"], normalized["method"], "(I)Z"),
            interface=is_iface,
        )
        admitted = native_selectors.bytecode_selectors(gate_path.read_bytes(), "Admission", lo, hi)
        _require(
            admitted == sorted(normalized["selectors"]) == sel_meta.get("admitted")
            and all(type(n) is int for n in sel_meta["admitted"]),
            f"{side}: specialized Admission selectors differ from guard",
        )
        case_rows = sel_meta.get("cases") or []
        _require(
            [jvmcontract_io.integer(c.get("selector")) for c in case_rows] == admitted,
            f"{side}: specialized selector rows do not cover exact admitted selectors",
        )
        per_selector = {}
        for c in case_rows:
            sel = c["selector"]
            raw_case = within(out, c["raw"]).read_bytes()
            _require(digest(raw_case) == c.get("rawSha256"), f"{side}: raw selector proof digest mismatch at {sel}")
            cdec, ccomp = jvmcontract_io.read(raw_case.decode(errors="replace"), "prove", c["exit"], rows=1)
            _require(ccomp.ok, f"{side}: invalid selector outcome at {sel}: {ccomp.reason}")
            (cout,) = cdec.outcomes
            target_name = f"verificationselectors.Calls#{native_selectors.case_name(sel)}()"
            disp, reason = native_selectors.disposition(cout, target_name, normalized["bounds"], c["exit"], "result")
            per_selector[str(sel)] = (disp, reason, cout)

        bdec, bcomp = jvmcontract_io.read_batch(
            native_bytes.decode(errors="replace"),
            native_meta["exitCode"],
            expected_count=1,
            expected_claims=[
                {
                    "id": "falseControl",
                    "target": normalized["entry"],
                    "assume": normalized["assume"],
                    "assert": "false",
                }
            ],
        )
        if not bcomp.ok:
            blocker = bcomp.reason
        else:
            (ctrl_item,) = bdec.items
            if not _strict_statement_ok(ctrl_item.outcome, normalized, "false"):
                blocker = "false-control statement or witness does not match the registered strict claim"
            else:
                sample_out = next(iter(per_selector.values()))[2]
                roles = {
                    "property": {
                        "argv": native_meta["argv"],
                        "libTree": checker_info.get("libTree"),
                        "binarySha256": checker_info.get("binarySha256"),
                        "killed": False,
                        "outcomes": [sample_out],
                    },
                    "falseControl": {
                        "argv": native_meta["argv"],
                        "libTree": checker_info.get("libTree"),
                        "binarySha256": checker_info.get("binarySha256"),
                        "killed": False,
                        "outcomes": [ctrl_item.outcome],
                    },
                }
                _, origin_reason = project_first_evidence.checker_origin(
                    root, receipt["sourceCommit"], receipt, roles
                )
                false_witness = _witness_input(ctrl_item.outcome)
                actual_map = {r["selector"]: r["property"] for r in population}
                if origin_reason:
                    blocker = origin_reason
                elif ctrl_item.outcome.get("verdict") != "violation" or false_witness not in actual_map:
                    blocker = "false-control check did not produce an admitted witness"
                elif all(v[0] == "established" for v in per_selector.values()) and all(actual_map.values()):
                    grade = "qualified bounded proof"
                else:
                    refuted_keys = [
                        k for k, (disp, _, _) in per_selector.items() if disp in ("refuted", "needs-jvm-replay")
                    ]
                    if refuted_keys and all(actual_map.get(k) is False for k in refuted_keys):
                        reported_witness = refuted_keys[0]
                        grade = "original JVM refutation"
                    else:
                        blocker = next(
                            (r for _, r, _ in per_selector.values() if r),
                            "specialized selector proof remained open",
                        )

    rel = lambda p: os.path.relpath(p, directory).replace("\\", "/")  # noqa: E731
    false_at = [int(r["selector"]) for r in population if not r["property"]]
    summary_text = (
        f"All {len(population)} registered selector(s) observed on fresh original JVMs; property held at each selector."
        if not false_at
        else f"All {len(population)} registered selector(s) observed on fresh original JVMs; property false at {', '.join(map(str, false_at))}."
    )
    observations = [{"args": [r["selector"]], "value": r["property"]} for r in population]
    witnesses = [[str(s)] for s in false_at]
    qualification_block = {
        "qualifier": project_first_evidence.VERSION,
        "batchMode": normalized["batchMode"],
        "selectorCount": len(population),
        "census": population,
        "falseAt": false_at,
        "nativeGrade": grade,
        "falseControlWitness": false_witness,
        "reportedWitness": reported_witness,
        "summary": summary_text,
        "independentControl": {
            "class": normalized["independentControl"]["class"],
            "source": normalized["independentControl"]["source"],
            "field": normalized["independentControl"]["field"],
            **({"agreeField": normalized["independentControl"]["agreeField"]} if normalized["independentControl"]["agreeField"] else {}),
            "summary": normalized["independentControl"]["summary"],
        },
        "replayReceipt": rel(replay_path),
        "controlReceipt": rel(ctrl_path),
        "nativeReceipt": rel(native_path),
    }

    base = {
        "claim": normalized["claim"],
        "side": side,
        "receipt": rel(formal_path),
        "bytecode": [a["sha256"] for a in pins_cp if Path(a["file"]).name in original_names] or [pins_cp[0]["sha256"]],
        "checkedEntry": normalized["entry"],
        "bounds": normalized["bounds"],
        "assume": normalized["assume"],
        "assert": normalized["assert"],
        "jdk": expected_jdk_version,
        "engine": "native",
        "observations": observations,
        "witnesses": witnesses,
        "selectorQualification": qualification_block,
    }
    if grade == "qualified bounded proof":
        return {
            **base,
            "kind": "formal proof",
            "conclusion": "established",
            "formalConclusion": "established",
        }
    if grade == "original JVM refutation":
        return {
            **base,
            "kind": "qualified counterexample",
            "conclusion": "refuted",
            "formalConclusion": "refuted",
            "witness": [{"input": str(reported_witness), "actual": False}],
        }
    return {
        **base,
        "kind": "finite original JVM",
        "conclusion": "refuted by original JVM" if false_at else "matched on every replayed input",
        "formalConclusion": "open",
        "checkerBlocker": blocker or "qualify the strict native result independently",
    }
