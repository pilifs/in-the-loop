"""Matched offline ThreeTen (example 310) strategy evaluation and 36,864-pair JVM oracle check.

Successor to verification/experiments/jvmcontract-18/measure.py for Priority 3 of
briefs/accepted/finite-words-and-schedule-checks.md: preserves and records the selected
JVMCONTRACT_SOLVER strategy instead of clearing it, verifies all 36,864 ordered clock pairs
against the direct JVM oracle on both revisions (including the wrong-unit negative control),
exercises all five observed ThreeTen obligations plus forced input/node exhaustion controls,
and keeps the observed org.threeten.bp.chrono.Chronology premise visible in every recorded run.
"""

import argparse
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FOLDER = ROOT / "examples/310-threeten-complete-hours"
sys.path[:0] = [str(FOLDER / "controls"), str(ROOT / "examples/tools")]

import checker_output
from oracle import totals
from targets import route, runtime, runtime_jar, runtime_jdk, sidecar

HOST_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)
JDK_ROOT = HOST_HOME / ".sdkman/candidates/java"
CACHE = HOST_HOME / ".cache/in-the-loop"
BUILD_JDK = JDK_ROOT / "25.0.5.0+8-tem"
TARGET_JDK = JDK_ROOT / "21.0.13.0+9-tem"
BITWUZLA_DIR = HOST_HOME / "tools/bitwuzla/bitwuzla-0.8.2"

RECEIPTS = {
    "clock-fix-observed": (
        "receipts/clock-fix-observed/20261120T215155Z-bf2c3ceb/records/execution.json",
        "ac9c54e8bdcb45e3bdfa07a7fb63af389cfd3691b97c51462882fde903b60424",
    ),
    "clock-parent-observed": (
        "receipts/clock-parent-observed/20261120T215140Z-0e511497/records/execution.json",
        "8e76e565035a53047cbbaedbead77409dae94ebdc51ef7e4df9e422aa9069b20",
    ),
    "reversal-fix-observed": (
        "receipts/reversal-fix-observed/20261120T215237Z-03210604/records/execution.json",
        "07c18a6f9c2c452701dfc86380c8b05b8ec12be8621c755b671a86537587b7e4",
    ),
    "reversal-parent-observed": (
        "receipts/reversal-parent-observed/20261120T215215Z-3b0014cb/records/execution.json",
        "53b3683a9ba4673d5f6594f1492263c0c18cc57a5c871eda559c69fccc68e480",
    ),
    "same-day-observed": (
        "receipts/same-day-observed/20261120T215307Z-e4c9c400/records/execution.json",
        "6897c22dfdf0d6c62ad5071054b648f404631fd1bcf8d482d3c7d5d2ff3bdad0",
    ),
    "clock-fix-short-crossings": (
        "receipts/clock-fix-short-crossings/20261120T001851Z-e0f10b94/records/execution.json",
        "42a127d09023d1c09bcc28883e3317ea080edcd05f4f2036f15515cbd8805a33",
    ),
}

MAIN_TASKS = (
    "clock-fix-observed",
    "clock-parent-observed",
    "reversal-fix-observed",
    "reversal-parent-observed",
    "same-day-observed",
)


def read_json(path: Path):
    return json.loads(path.read_bytes())


def check_digest(path: Path, expected: str):
    if not path.is_file() or runtime.sha256(path) != expected:
        raise ValueError(f"absent or unexpected digest at {path} (expected {expected})")


def trunc_div_60(minutes: int) -> int:
    q = abs(minutes) // 60
    return -q if minutes < 0 else q


def prepare_threeten(work: Path):
    """Prepare both parent and fix slices offline from the pinned local git mirror."""
    example = read_json(FOLDER / "example.json")
    target = sidecar.load(FOLDER, example)
    plan = route.resolve(FOLDER, example, target, "replay")
    local_mirrors = work / "mirrors"
    local_mirrors.mkdir()
    shutil.copytree(CACHE / "git-mirrors/threetenbp.git", local_mirrors / "threetenbp")
    os.environ["TARGETS_LOCAL_GIT_ROOT"] = str(local_mirrors)
    prepared = {}
    for rev in plan.revisions:
        where = work / "prepare" / rev
        where.mkdir(parents=True)
        locked = runtime.lock(plan, rev)
        locked = replace(locked, source={**locked.source, "repository": "local-git:threetenbp"})
        made = runtime.PREPARES[locked.source["route"]](plan, rev, locked, where)
        if getattr(made, "stage", None) != "artifacts-ready":
            raise ValueError(f"{rev} preparation failed: {getattr(made, 'diagnostic', made)}")
        made = replace(made, workdir=str(where))
        (where / runtime.RECORD).write_text(json.dumps(made.as_dict(), indent=2, ensure_ascii=False) + "\n")
        prepared[rev] = made
    return plan, prepared


def verify_oracle(work: Path, plan, prepared) -> dict:
    """Check all 36,864 ordered pairs on both revisions against the direct JVM oracle + wrong-unit mutant."""
    records = runtime.run_controls(plan, prepared, work / "controls")
    source = (FOLDER / "adapter/civil/Hours.java").read_text()
    if source.count("ChronoUnit.HOURS") != 1:
        raise ValueError("expected exactly one ChronoUnit.HOURS occurrence in adapter/civil/Hours.java")
    mutant = work / "wrong-unit/Hours.java"
    mutant.parent.mkdir()
    mutant.write_text(source.replace("ChronoUnit.HOURS", "ChronoUnit.MINUTES"))
    report = {
        "grid": {"ticks": [0, 191], "orderedPairs": 36864, "minutesPerTick": 15, "start": "2012-06-15T00:00", "unit": "HOURS"},
        "checkedEntry": "civil.Hours#completeHours(II)J",
        "subject": plan.target,
        "revisions": {},
    }
    for record in records:
        rev = record.revision
        p = prepared[rev]
        if record.status != "exited" or record.exitCode or not record.observations:
            raise ValueError(f"{rev} JVM correspondence control failed")
        where = Path(p.workdir)
        cp = runtime._checked(where, p)
        original = where / p.source["target"]["loadedFrom"]
        adapter = next(a for a in cp if a.role == "adapter")
        classes = work / "wrong-unit" / rev
        jdk = Path(record.identities["jdkHome"])
        subprocess.run(
            [jdk / "bin/javac", "-proc:none", "-parameters", "-g", "-cp", original, "-d", classes, mutant],
            check=True,
        )
        changed_cp = [str(classes) if a.path == adapter.path else str(where / a.path) for a in cp]
        negative = subprocess.run(
            [jdk / "bin/java", "-cp", os.pathsep.join(changed_cp), "civil.ClockCases"],
            check=True,
            text=True,
            capture_output=True,
        )
        observed = totals([json.dumps(row) for row in record.observations])
        wrong = totals(negative.stdout.splitlines())
        if observed["cases"] != 36864 or observed["correspondence"] != 0 or wrong["correspondence"] == 0:
            raise ValueError(f"{rev} oracle check failed: observed={observed} wrong={wrong}")
        if rev == "fix" and (observed["clock"] != 0 or observed["reverse"] != 0 or observed["sameDay"] != 0):
            raise ValueError(f"fix revision failed oracle obligation: {observed}")
        if rev == "parent" and (observed["clock"] != 6912 or observed["reverse"] != 0 or observed["sameDay"] != 0):
            raise ValueError(f"parent revision unexpected oracle counts: {observed}")
        report["revisions"][rev] = {
            "commit": p.commit,
            "subjectClassSha256": p.source["target"]["classSha256"],
            "jdkRelease": record.identities["jdkRelease"],
            "adapterClassSha256": hashlib.sha256(runtime_jar.read_class(where / adapter.path, "civil/Hours")).hexdigest(),
            "classpath": record.identities["classpath"],
            "actual": observed,
            "wrongUnit": {"classSha256": runtime.sha256(classes / "civil/Hours.class"), **wrong},
        }
    return report


def extract_jar(jar_path: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(jar_path) as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            target = dest / member.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(member))


def resolve_bitwuzla(solver: str) -> tuple[str | None, str | None]:
    if not solver.startswith("bitwuzla"):
        return None, None
    chosen = Path(os.environ.get("JVMCONTRACT_BITWUZLA") or BITWUZLA_DIR)
    candidates = (
        [chosen]
        if chosen.is_file()
        else [
            chosen / "lib/libbitwuzla.so.0",
            chosen / "lib/x86_64-linux-gnu/libbitwuzla.so.0",
            chosen / "lib64/libbitwuzla.so.0",
        ]
    )
    so = next((p for p in candidates if p.is_file()), None)
    if so is None:
        raise ValueError(f"Bitwuzla shared library not found under {chosen}")
    # The checker's directory lookup may choose a different unversioned library.
    return str(so.resolve()), runtime.sha256(so)


def profile_outcome(row: dict) -> dict:
    search = row.get("search") or {}
    pair_search = checker_output.wire.at(row, "pair", "search") or {}
    native = search.get("native") or pair_search.get("native") or {}
    runs = search.get("runs") or pair_search.get("runs") or []
    clocks = [r.get("phases") for r in runs]
    fields = ("symbolic", "encoding", "solving")
    times = {key: round(sum(c[key] for c in clocks), 6) if clocks and all(clocks) else None for key in fields}
    assumptions = checker_output.wire.at(row, "stated", "assumptions") or []
    chronology = [
        a for a in assumptions
        if isinstance(a, dict) and str(a.get("id") or "").startswith("observed-initializer:")
        and "org.threeten.bp.chrono.Chronology" in str(a.get("id") or "")
    ]
    endings = [r.get("ending") for r in runs if isinstance(r, dict) and r.get("ending")]
    return {
        "verdict": row["verdict"],
        "target": row.get("target"),
        "problem": row.get("problem"),
        "ending": endings[-1] if endings else None,
        "proofEnding": next((r.get("ending") for r in runs if isinstance(r, dict) and r.get("purpose") == "proof"), endings[-1] if endings else None),
        "complete": checker_output.wire.at(row, "stated", "bounds", "complete"),
        "unwind": checker_output.wire.at(row, "stated", "bounds", "unwind"),
        "maxArrayLength": search.get("max_array_length") if "max_array_length" in search else pair_search.get("max_array_length"),
        "vacuity": checker_output.wire.at(row, "stated", "vacuity", "status"),
        "vacuityWitness": checker_output.wire.at(row, "stated", "vacuity", "witness"),
        "replay": checker_output.wire.at(row, "replay", "reproduced"),
        "replayBy": checker_output.wire.at(row, "replay", "by"),
        "counterexample": row.get("counterexample"),
        "checkerIdentity": checker_output.wire.at(row, "stated", "checker"),
        "observedChronologyPremises": chronology,
        "assumptions": assumptions,
        "paths": native.get("paths"),
        "merges": native.get("merges"),
        "solverCalls": native.get("solver_calls"),
        "wordOperations": native.get("word_operations"),
        "clauses": native.get("clauses"),
        "variables": native.get("variables"),
        "finiteQueries": native.get("finite_queries"),
        "driver": search.get("phases") or pair_search.get("phases"),
        "runs": len(runs),
        "runEndings": endings,
        **times,
    }


def verify_parent_witness_against_oracle(row: dict):
    if row["replay"] is not True or row["replayBy"] != "jvm":
        raise ValueError("clock-parent counterexample needs a successful original JVM replay")
    ce = row.get("counterexample") or {}
    inputs = {item["name"]: item["value"] for item in (ce.get("inputs") or []) if isinstance(item, dict)}
    if set(inputs) != {"startTick", "endTick"}:
        raise ValueError(f"unexpected clock-parent counterexample inputs: {ce}")
    start_tick, end_tick = inputs["startTick"], inputs["endTick"]
    if not (type(start_tick) is int and type(end_tick) is int and 0 <= start_tick <= 191 and 0 <= end_tick <= 191):
        raise ValueError(f"clock-parent witness outside [0, 191]^2 grid: {inputs}")
    expected_hours = trunc_div_60((end_tick - start_tick) * 15)
    observed_outcome = int(str(ce.get("outcome")).strip())
    if observed_outcome == expected_hours:
        raise ValueError(f"clock-parent witness ({start_tick}, {end_tick}) did not violate clock specification ({observed_outcome})")
    return {"startTick": start_tick, "endTick": end_tick, "parentOutcome": observed_outcome, "expectedHours": expected_hours}


def run_task(exe: str, work: Path, label: str, task: str, solver: str, require_no_bitwuzla: bool) -> dict:
    rel_receipt, expected_sha = RECEIPTS[task]
    receipt_path = FOLDER / rel_receipt
    check_digest(receipt_path, expected_sha)
    record = read_json(receipt_path)["records"][-1]
    identity = record["identities"]
    home = Path(identity["jdkHome"])
    if runtime_jdk.identity(home)["release"] != identity["jdkRelease"]:
        raise ValueError(f"JDK release changed at {home}")

    for rev, ordered in identity["classpath"].items():
        where = work / "prepare" / rev
        for jar in ordered:
            check_digest(where / jar["path"], jar["sha256"])

    argv = [exe, *record["argv"][1:]]
    command = argv[1]
    if command not in ("prove", "equivalence"):
        raise ValueError(f"unexpected command {command!r} in {rel_receipt}")

    cwd = work / "runs" / label
    cwd.mkdir(parents=True)
    (cwd / "verifier").mkdir()
    (cwd / "prepare").symlink_to(work / "prepare")
    if command == "equivalence":
        for rev in ("parent", "fix"):
            extract_jar(work / "prepare" / rev / f"adapter-{rev}.jar", cwd / "verifier/classes" / rev)

    env = runtime._verifier_env({"home": str(home)})
    env.update(
        JVMCONTRACT_JAR_RELEASE=runtime_jdk.feature(runtime_jdk.release(home)["JAVA_VERSION"]),
        XDG_CACHE_HOME=str(cwd / "cache"),
        HOME=str(cwd),
        JVMCONTRACT_SOLVER=solver,
    )
    bitwuzla_path, bitwuzla_sha = resolve_bitwuzla(solver)
    if bitwuzla_path is not None:
        env["JVMCONTRACT_BITWUZLA"] = bitwuzla_path
    else:
        env.pop("JVMCONTRACT_BITWUZLA", None)
        if require_no_bitwuzla and (cwd / "tools/bitwuzla").exists():
            raise ValueError("unexpected Bitwuzla directory inside isolated HOME")

    limit = int(argv[argv.index("--timeout") + 1])
    out, err = cwd / "stdout", cwd / "stderr"
    usage = {}
    status, code, wall = runtime._run_one(argv, cwd, out, err, limit + 45, env, usage=usage)
    decoded, ended = checker_output.wire.read(out.read_text(), command, code, rows=1)
    if status != "exited" or not ended.ok:
        raise ValueError(f"{label} ({task} on {solver}) failed: {status} ({code}): {ended.reason} {err.read_text()[-400:]}")
    prof = profile_outcome(decoded.outcomes[0])
    result = {
        "label": label,
        "task": task,
        "requestedSolver": solver,
        "bitwuzlaLibrarySha256": bitwuzla_sha,
        "receipt": str(receipt_path.relative_to(ROOT)),
        "receiptSha256": expected_sha,
        "jdk": home.name,
        "command": command,
        "argv": argv[1:],
        **prof,
        "wall": wall,
        "exit": code,
        "stdoutSha256": runtime.sha256(out),
        **usage,
    }
    check_strategy(result)
    if task == "clock-parent-observed" and result["verdict"] == "violation":
        result["oracleWitnessCheck"] = verify_parent_witness_against_oracle(result)
    return result


def check_strategy(row: dict):
    base = row["requestedSolver"].split(":", 1)[0]
    sat = (row.get("checkerIdentity") or {}).get("sat") or {}
    expected = "Bitwuzla" if base.startswith("bitwuzla") else "CaDiCaL" if base == "cadical" else base
    if sat.get("solver") != expected:
        raise ValueError(f"{row['label']}: checker solver differs from {base}")
    if base.startswith("bitwuzla"):
        sha = row.get("bitwuzlaLibrarySha256")
        if not sha or f"sha256:{sha}" not in sat.get("source", ""):
            raise ValueError(f"{row['label']}: checker loaded a different Bitwuzla library")
    finite = base if base in ("finite-words", "cadical-finite", "bitwuzla-finite") else None
    if (row.get("finiteQueries") or {}).get("strategy") != finite:
        raise ValueError(f"{row['label']}: finite query strategy differs from {base}")


def assert_chronology_visible(row: dict):
    if not row.get("observedChronologyPremises"):
        raise ValueError(f"{row['label']}: missing observed org.threeten.bp.chrono.Chronology premise in statement assumptions")


def assert_four_main(by_label: dict, expect_backing_zero: bool):
    for task in ("clock-fix-observed", "reversal-fix-observed", "reversal-parent-observed"):
        row = by_label[task]
        if row["verdict"] != "verified" or row["complete"] is not True or row["vacuity"] != "non-vacuous":
            raise ValueError(f"{task}: expected complete non-vacuous proof, got {row['verdict']} complete={row['complete']} vacuity={row['vacuity']} problem={row['problem']}")
        assert_chronology_visible(row)
        if expect_backing_zero and (row.get("finiteQueries") or {}).get("backing") != 0:
            raise ValueError(f"{task}: expected 0 backing queries, got {row.get('finiteQueries')}")
    parent = by_label["clock-parent-observed"]
    if parent["verdict"] != "violation" or parent["replay"] is not True or "oracleWitnessCheck" not in parent:
        raise ValueError(f"clock-parent-observed: expected replayed violation confirmed by oracle, got {parent['verdict']} replay={parent['replay']}")
    assert_chronology_visible(parent)
    if expect_backing_zero and (parent.get("finiteQueries") or {}).get("backing") != 0:
        raise ValueError(f"clock-parent-observed: expected 0 backing queries, got {parent.get('finiteQueries')}")


def validate_mode(mode: str, rows: list[dict]):
    by_label = {r["label"]: r for r in rows}
    if mode == "finite-words":
        assert_four_main(by_label, expect_backing_zero=True)
        for label, expected_kind in (
            ("same-day-observed", None),
            ("exhaustion-inputs-12", "inputs"),
            ("exhaustion-nodes-500", "nodes"),
        ):
            row = by_label[label]
            fq = row.get("finiteQueries") or {}
            if (
                row["verdict"] != "unverifiable"
                or row["ending"] != "no-verdict"
                or "limit without a fallback solver" not in str(row.get("problem") or "")
                or fq.get("fallback") is not None
                or fq.get("fallbackUsed") is not False
            ):
                raise ValueError(f"{label}: expected honest diagram-limit refusal (no-verdict), got {row}")
            if expected_kind and fq.get("limitReached") != expected_kind:
                raise ValueError(f"{label}: expected limitReached={expected_kind!r}, got {fq}")
    elif mode == "cadical-finite":
        assert_four_main(by_label, expect_backing_zero=True)
        for label, expected_verdict, expected_kind in (
            ("exhaustion-parent-inputs-8", "violation", "inputs"),
            ("exhaustion-parent-nodes-64", "violation", "nodes"),
            ("exhaustion-short-fix-inputs-8", "verified", "inputs"),
            ("exhaustion-short-fix-nodes-64", "verified", "nodes"),
        ):
            row = by_label[label]
            fq = row.get("finiteQueries") or {}
            if (
                row["verdict"] != expected_verdict
                or fq.get("strategy") != "cadical-finite"
                or fq.get("fallback") != "cadical"
                or fq.get("fallbackUsed") is not True
                or fq.get("limitReached") != expected_kind
                or (fq.get("backing") or 0) < 1
            ):
                raise ValueError(f"{label}: expected reconstructed CaDiCaL fallback {expected_verdict} on {expected_kind}, got {row}")
            assert_chronology_visible(row)
            if expected_verdict == "verified" and (row["complete"] is not True or row["vacuity"] != "non-vacuous"):
                raise ValueError(f"{label}: reconstructed proof incomplete or vacuous: {row}")
            if expected_verdict == "violation" and row["replay"] is not True:
                raise ValueError(f"{label}: reconstructed violation not replayed: {row}")
        sameday = by_label["same-day-observed"]
        sfq = sameday.get("finiteQueries") or {}
        if sfq.get("fallback") != "cadical" or sfq.get("fallbackUsed") is not True or (sfq.get("backing") or 0) < 1:
            raise ValueError(f"same-day-observed on cadical-finite did not exercise reconstructed fallback: {sameday}")
        if sameday["verdict"] == "verified":
            if sameday["complete"] is not True or sameday["vacuity"] != "non-vacuous":
                raise ValueError(f"same-day-observed verified but incomplete/vacuous: {sameday}")
            assert_chronology_visible(sameday)
        elif sameday["verdict"] != "unverifiable" or sameday["complete"] is not False or not sameday.get("problem"):
            raise ValueError(f"same-day-observed contradicts the JVM oracle or lacks an explicit refusal: {sameday}")
    elif mode == "bitwuzla-finite":
        assert_four_main(by_label, expect_backing_zero=True)
        sameday = by_label["same-day-observed"]
        sfq = sameday.get("finiteQueries") or {}
        if (
            sameday["verdict"] != "verified"
            or sameday["complete"] is not True
            or sameday["vacuity"] != "non-vacuous"
            or sfq.get("fallback") != "bitwuzla"
            or sfq.get("fallbackUsed") is not True
            or (sfq.get("backing") or 0) < 1
        ):
            raise ValueError(f"same-day-observed on bitwuzla-finite unexpected result: {sameday}")
        assert_chronology_visible(sameday)


def plan_runs(mode: str, solver_override: str | None, tasks_csv: str | None) -> list[tuple[str, str, str]]:
    if tasks_csv:
        chosen = [t.strip() for t in tasks_csv.split(",") if t.strip()]
        solver = solver_override or mode
        return [(t, t, solver) for t in chosen]
    if mode == "finite-words":
        solver = solver_override or "finite-words"
        return [
            *[(t, t, solver) for t in MAIN_TASKS],
            ("exhaustion-inputs-12", "clock-fix-observed", "finite-words:inputs=12"),
            ("exhaustion-nodes-500", "clock-fix-observed", "finite-words:nodes=500"),
        ]
    if mode == "cadical-finite":
        solver = solver_override or "cadical-finite"
        return [
            *[(t, t, solver) for t in MAIN_TASKS],
            ("exhaustion-parent-inputs-8", "clock-parent-observed", "cadical-finite:inputs=8"),
            ("exhaustion-parent-nodes-64", "clock-parent-observed", "cadical-finite:nodes=64"),
            ("exhaustion-short-fix-inputs-8", "clock-fix-short-crossings", "cadical-finite:inputs=8"),
            ("exhaustion-short-fix-nodes-64", "clock-fix-short-crossings", "cadical-finite:nodes=64"),
        ]
    if mode == "bitwuzla-finite":
        solver = solver_override or "bitwuzla-finite"
        return [(t, t, solver) for t in MAIN_TASKS]
    if mode == "cadical":
        solver = solver_override or "cadical"
        return [(t, t, solver) for t in MAIN_TASKS]
    raise ValueError(f"unknown mode {mode!r}")


def temp_parent() -> Path | None:
    if os.environ.get("TMPDIR"):
        return None
    scratch = CACHE / "tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    return scratch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=["finite-words", "cadical-finite", "bitwuzla-finite", "cadical"])
    parser.add_argument("--solver", help="explicit JVMCONTRACT_SOLVER override")
    parser.add_argument("--tasks", help="comma-separated subset of ThreeTen tasks")
    parser.add_argument("--skip-oracle", action="store_true", help="skip the 36,864-pair direct JVM oracle check")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()

    exe = os.environ["JVMCONTRACT"]
    os.environ["JAVA_HOME"] = str(BUILD_JDK)
    require_no_bitwuzla = args.mode != "bitwuzla-finite" and not (args.solver or "").startswith("bitwuzla")
    if require_no_bitwuzla:
        os.environ.pop("JVMCONTRACT_BITWUZLA", None)

    data = {
        "schema": "jvmcontract-threeten-strategy-eval/v1",
        "case": "310-threeten-complete-hours",
        "mode": args.mode,
        "requestedSolver": args.solver or args.mode,
        "portableNoBitwuzla": require_no_bitwuzla,
        "job": os.environ.get("VERIFY_JOB_ID"),
        "commit": os.environ.get("VERIFY_SOURCE_COMMIT"),
        "tree": os.environ.get("JVMCONTRACT_LIB_TREE"),
        "checkerSha256": runtime.sha256(exe),
    }

    with tempfile.TemporaryDirectory(dir=temp_parent()) as tmp:
        work = Path(tmp)
        try:
            plan, prepared = prepare_threeten(work)
            if not args.skip_oracle:
                data["oracle"] = verify_oracle(work, plan, prepared)
            schedule = plan_runs(args.mode, args.solver, args.tasks)
            rows = []
            for label, task, solver in schedule:
                rows.append(run_task(exe, work, label, task, solver, require_no_bitwuzla))
            data["measurements"] = rows
            if not args.tasks:
                validate_mode(args.mode, rows)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, runtime.Refused) as error:
            data["firstBlocker"] = str(error)[:900]
            raise
        finally:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
