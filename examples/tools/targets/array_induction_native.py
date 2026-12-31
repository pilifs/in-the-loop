"""Bind a declared target to the native all-length array rules. Frozen receipts use array_induction."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from targets import array_induction as historical, interfaces, route, runtime, runtime_jdk, sidecar, workflow


def run(folder, target, spec, seconds, *, compare=False, measurement=None, emit_only=False):
    if emit_only and not compare:
        raise ValueError("formula comparison must not publish a verdict")
    plan, source_key = historical.record_key(folder, target, spec)
    feature, = next(a for a in plan.artifacts if a["revision"] == spec["revision"])["jdks"]
    home = Path(runtime_jdk.home(feature))
    checker = runtime.jvmcontract()
    if not checker:
        raise ValueError("jvmcontract is not built")
    with tempfile.TemporaryDirectory(prefix="array-induction-") as scratch:
        work = Path(scratch)
        prepared = route.prepare_revision(plan, spec["revision"], work / "prepare", {})
        if isinstance(prepared, interfaces.Unsupported) or prepared.stage != "artifacts-ready":
            raise ValueError("artifact preparation failed: " + str(prepared))
        entries = [a for a in runtime._checked(work / "prepare", prepared) if a.role in ("original","dependency")]
        args = [checker,"induce",spec["entry"],"--json","--work",work,"--rule",spec["rule"],"--timeout",str(seconds)]
        if emit_only:
            args.append("--emit-only")
        for item in entries:
            args.extend(["--classes",work / "prepare" / item.path])
        if spec.get("caller"):
            args.extend(["--caller",spec["caller"]])
        proc = subprocess.run(args, env=dict(os.environ, JAVA_HOME=str(home), JVMCONTRACT_JAR_RELEASE=str(feature)),
                              capture_output=True, timeout=seconds+30)
        if proc.returncode not in (0,1):
            raise ValueError(proc.stderr.decode(errors="replace")[-450:])
        record = json.loads(proc.stdout)
        certificate = work / "obligations.smt2"
        if (record.get("schema") != "jvmcontract-array-induction/v1" or record["entry"] != spec["entry"]
                or record["entryCaller"] != spec.get("caller") or record["rule"] != spec["rule"]
                or record["certificateSha256"] != runtime.sha256(certificate)):
            raise ValueError("induction record differs from the requested contract or formula")
        rows = record["obligations"]
        if emit_only:
            if (not rows or record["status"] != "generated" or proc.returncode or record["solver"] is not None
                    or any("obtained" in row for row in rows)):
                raise ValueError("expected generated obligations alone")
        else:
            passed = bool(rows) and all(r["expected"] == r["obtained"] for r in rows)
            if record["status"] != ("established" if passed else "unresolved") or passed != (proc.returncode == 0):
                raise ValueError("induction result and solver answers disagree")
        record.update(sourceKey=source_key, revision=spec["revision"], preparation=prepared.commit,
                      checkerSha256=runtime.sha256(checker), jdk=runtime_jdk.identity(home),
                      classpath=[dict(path=a.path,role=a.role,sha256=a.sha256) for a in entries])
        if compare:
            if measurement is not None:
                measurement.update(status=record["status"], certificateSha256=record["certificateSha256"],
                                   classes={k:v["sha256"] for k,v in record["classes"].items()},
                                   obligations=record["obligations"], solver=record["solver"], matched=[])
            matches = []
            for root in ("array-induction-native","array-induction"):
                for file in sorted((folder / "records" / root / spec["id"]).glob("*/result.json")):
                    old = json.loads(file.read_bytes())
                    # Early v1 results have the same source key but lack widths.
                    # They stay readable as history. Only full records qualify.
                    if not equivalent(record, old, formula_only=emit_only):
                        continue
                    retained = file.parent / "obligations.smt2"
                    if not retained.is_file() or retained.read_bytes() != certificate.read_bytes():
                        continue
                    matches.append(str(file.relative_to(folder)))
            print(f"{spec['id']} matched {len(matches)} saved records")
            if measurement is not None:
                measurement["matched"] = matches
            return bool(matches)
        dest = folder / "records/array-induction-native" / spec["id"] / workflow.canonical_digest(record)[:20]
        dest.mkdir(parents=True,exist_ok=True)
        (dest / "obligations.smt2").write_bytes(certificate.read_bytes())
        (dest / "result.json").write_text(json.dumps(record,indent=2)+"\n")
        print(f"{spec['id']} {record['status']} with {len(rows)} solver checks in {dest.relative_to(folder)}")
        return passed


def equivalent(record, old, *, formula_only=False):
    """Same bound obligations. A formula match alone never asserts new solver answers."""
    fields = ("sourceKey", "revision", "rule", "entry", "indexBits", "heapCellBits", "certificateSha256")
    if not all(k in record and k in old and record[k] == old[k] for k in fields):
        return False
    if not formula_only and record["status"] != old["status"]:
        return False

    def answers(r):
        return [(o["expected"], None if formula_only else o["obtained"]) for o in r["obligations"]]

    def hashes(r):
        return {k:v["sha256"] for k,v in r["classes"].items()}

    return (bool(record["obligations"]) and answers(record) == answers(old) and hashes(record) == hashes(old)
            and all((record.get("caller") or {}).get(k) == (old.get("caller") or {}).get(k)
                    for k in ("invocationPc", "observationPc")))


def evidence(folder,target,task):
    previous = historical.evidence(folder,target,task)
    for section in previous:
        for path in sorted((folder/"records/array-induction-native"/section["id"]).glob("*/result.json")):
            row = json.loads(path.read_bytes())
            if (row.get("schema") != "jvmcontract-array-induction/v1" or row.get("sourceKey") != section["sourceKey"]
                    or not row.get("obligations") or workflow.canonical_digest(row)[:20] != path.parent.name):
                continue
            matches = all(o.get("obtained") == o["expected"] for o in row["obligations"])
            certificate = path.parent/"obligations.smt2"
            if (row["status"]==("established" if matches else "unresolved") and certificate.is_file()
                    and runtime.sha256(certificate)==row["certificateSha256"]):
                section["records"].append(dict(status=row["status"],record=str(path.relative_to(folder))))
    return previous


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example")
    parser.add_argument("contract")
    parser.add_argument("--checker-seconds",type=int,default=60)
    parser.add_argument("--compare",action="store_true")
    args = parser.parse_args(argv)
    import example_build as build
    folder, = build.EXAMPLES.glob(args.example + "-*")
    target = sidecar.load(folder,build.load_example(folder))
    contracts = [spec for spec in target.get("arrayContracts",[]) if spec["id"]==args.contract]
    if len(contracts)!=1 or args.checker_seconds<=0:
        parser.error("expected one declared array contract and a positive solver deadline")
    try:
        return 0 if run(folder,target,contracts[0],args.checker_seconds,compare=args.compare) else 1
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        print(f"{args.contract} unresolved because {error}")
        return 1

