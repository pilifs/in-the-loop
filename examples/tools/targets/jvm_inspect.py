"""Live bytecode consumers. Historical receipts continue to import runtime_jar directly."""
from functools import lru_cache
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import subprocess

from targets import runtime_jar as legacy

SCHEMA = "jvmcontract-class-inspect/v1"
DIFF = "jvmcontract-deploy-diff/v1"


def __getattr__(name):
    # Name spelling, receipt-only readers and bootstrap consumers on older trees.
    return getattr(legacy, name)


@lru_cache(maxsize=12)
def _supports_inspection(binary, identity):
    # Before a proof launch, invoking an arbitrary older driver to discover
    # capabilities can itself record a launch. Look for the compiled schema
    # literal first. Every actual response must still carry the exact version.
    try:
        with binary.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as contents:
            return contents.find(SCHEMA.encode()) >= 0
    except (OSError, ValueError):
        return False


def checker():
    binary = Path(os.environ.get("JVMCONTRACT") or Path(__file__).resolve().parents[3] / "lib/target/release/jvmcontract")
    if not binary.is_file() or not os.access(binary, os.X_OK):
        return None
    binary = binary.resolve()
    stat = binary.stat()
    identity = stat.st_dev, stat.st_ino, stat.st_ctime_ns, stat.st_size
    return str(binary) if _supports_inspection(binary, identity) else None


def _request(exe, command, schema, payload=None, env=None):
    if not exe:
        return None
    run = subprocess.run([exe, *command], input=json.dumps(payload).encode() if payload is not None else None,
                         env=env, capture_output=True, timeout=120)
    if run.returncode:
        if any(s in run.stderr for s in (b"unrecognized subcommand", b"unexpected argument '--batch'")):
            return None
        raise ValueError(f"{command[0]} failed: {run.stderr.decode(errors='replace')[:300]}")
    row = json.loads(run.stdout)
    if not isinstance(row, dict) or row.get("schema") != schema:
        raise ValueError(f"expected {schema}")
    return row


def inspect(*, exe=None, java_home=None, **request):
    env = dict(os.environ, JAVA_HOME=str(java_home)) if java_home else None
    return _request(exe or checker(), ["inspect", "--batch", "--json"], SCHEMA, dict(schema=SCHEMA, **request), env)


def deployment(before, after, release, *, exe=None, summary=False, calls_only=False):
    args = ["deploy-diff", "--json", "--release", str(release)]
    if summary:
        args.append("--summary")
    if calls_only:
        args.append("--calls-only")
    for flag, paths in (("--before", before), ("--after", after)):
        for path in paths:
            args.extend([flag, str(path)])
    return _request(exe or checker(), args, DIFF)


@lru_cache(maxsize=96)
def _class(exe, data):
    row = inspect(exe=exe, classBytes=[data.hex()])
    if row is None:
        return None
    result, = row["classes"]
    if result["sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError("inspection returned a different class")
    return result


def decoded(data):
    exe = checker()
    return _class(exe, bytes(data)) if exe else None


@lru_cache(maxsize=256)
def _descriptor(exe, desc):
    result = inspect(exe=exe, descriptors=[desc])
    return result["descriptors"][0] if result else None


def descriptor(desc):
    if exe := checker():
        return _descriptor(exe, desc)
    return None


def _inventory(path):
    if checker():
        answer = inspect(classpath=[str(path)], inventory=True)
        return answer["inventory"]["entries"][0] if answer else None
    return None


def classes(jar):
    record = _inventory(jar)
    return record["physical"] if record else legacy.classes(jar)


def feature_needed(jar):
    record = _inventory(jar)
    return record["featureNeeded"] if record else legacy.feature_needed(jar)


def methods(data):
    row = decoded(data)
    return {(m["name"], m["descriptor"]) for m in row["methods"]} if row else legacy.methods(data)


def method_flags(data, method, descriptor):
    row = decoded(data)
    if not row:
        return legacy.method_flags(data, method, descriptor)
    return next((m["access"] for m in row["methods"] if (m["name"], m["descriptor"]) == (method, descriptor)), None)


def interfaces(data):
    row = decoded(data)
    return row["interfaces"] if row else legacy.interfaces(data)


def class_flags(data):
    row = decoded(data)
    return row["access"] if row else legacy.class_flags(data)


def this_class(data):
    row = decoded(data)
    return row["class"] if row else legacy.this_class(data)


def super_class(data):
    row = decoded(data)
    return row["super"] if row else legacy.super_class(data)


def references(data):
    row = decoded(data)
    return {(r["owner"], r["name"], r["descriptor"]) for r in row["references"] if r["tag"] in (10,11)} if row else legacy.references(data)


def source_file(data):
    row = decoded(data)
    return row["sourceFile"] if row else legacy.source_file(data)


def member_at_code_index(data, name, descriptor, index, *, code_sha256, pool_sha256):
    row = decoded(data)
    if not row:
        return legacy.member_at_code_index(data, name, descriptor, index, code_sha256=code_sha256, pool_sha256=pool_sha256)
    if row["poolSha256"] != pool_sha256:
        return None
    for method in row["methods"]:
        if (method["name"], method["descriptor"], method.get("codeSha256")) == (name, descriptor, code_sha256):
            for item in method["instructions"]:
                if item["pc"] == index and (ref := item["member"]):
                    return dict(opcode=item["op"], owner=ref["owner"].replace("/", "."), name=ref["name"],
                                descriptor=ref["descriptor"], referenceKind={9:"field",10:"method",11:"interface method"}[item["poolTag"]])
    return None


def _declarations(data, with_code=False, *, field_declarations=None):
    row = decoded(data)
    if not row:
        return legacy._declarations(data, with_code, field_declarations=field_declarations)
    pool, found = {}, {}
    for item in row["constantPool"]:
        tag, value = item["tag"], item["value"]
        if tag == 1 and isinstance(value, dict):
            value = b"".join(x.to_bytes(2, "big") for x in value["units"]).decode("utf-16-be", "surrogatepass")
        elif tag in (3,4,5,6,15):
            value = bytes.fromhex(value)
        elif isinstance(value, list):
            value = tuple(value)
        pool[item["index"]] = tag, value
    for m in row["methods"]:
        body = bytes.fromhex(m["bytecode"]) if "bytecode" in m else None
        found[m["name"],m["descriptor"]] = ((m["access"], body, len(m["exceptionTable"]) if body is not None else None)
                                           if with_code else m["access"])
    if field_declarations is not None:
        field_declarations.update((f["name"], f["descriptor"]) for f in row["fields"])
    return pool, found, row["attributesOffset"]


def type_references(data, target):
    row = decoded(data)
    if not row:
        return legacy.type_references(data, target)
    def names(kind, sep):
        return sorted(m["name"]+sep+m["descriptor"] for m in row[kind] if target in re.findall(r"L([^;]+);", m["descriptor"]))
    return dict(kinds=row["typeReferences"].get(target, []), methods=names("methods",""), fields=names("fields",":"))


def declared_calls(data):
    row = decoded(data)
    if not row:
        return None
    return {(m["name"],m["descriptor"]): (m["access"],tuple(sorted({
        (r["owner"],r["name"],r["descriptor"]) for i in m["instructions"]
        if 0xb6 <= i["opcode"] <= 0xb9 and (r := i["member"])}))) for m in row["methods"]}



@lru_cache(maxsize=256)
def _boundaries(exe, body):
    row = inspect(exe=exe, code=[body.hex()])
    return tuple(map(tuple, row["boundaries"][0])) if row else None


def boundaries(body):
    if body and (exe := checker()):
        return _boundaries(exe, bytes(body))
    return None


def parameter_names(data, method, descriptor):
    row = decoded(data)
    if not row:
        return legacy.parameter_names(data, method, descriptor)
    for m in row["methods"]:
        if (m["name"], m["descriptor"]) != (method, descriptor):
            continue
        types = m["signature"]["parameters"]
        if m["methodParameters"] is not None and len(m["methodParameters"]) == len(types):
            return m["methodParameters"], "MethodParameters"
        table = {v["index"]: v["name"] for v in m["localVariableTable"] if not v["startPc"]}
        slot = 0 if m["static"] else 1
        names = []
        for kind in types:
            names.append(table.get(slot))
            slot += 2 if kind in ("J", "D") else 1
        if "codeSha256" in m and all(names):
            return names, "LocalVariableTable"
        return [f"arg{i}" for i in range(len(types))], None
    return None
