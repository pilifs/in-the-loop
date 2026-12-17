"""Check which resolution produced each readiness bundle laid for a worker at one commit."""
import json
import re
import shlex

from . import bundle, digest, encode
from .capture import date
import readiness


def _operation(key):
    return f"verification/readiness/{key}.json"


def _output(key):
    return f"verification/readiness/receipts/{key}.json"


def _resolution(spec, result, key, op, path):
    """Read only a literal argument vector. The live runner owns execution privileges."""
    steps, labels, links = spec.get("steps"), spec.get("labels"), spec.get("links")
    if (spec.get("workload") != "resolution" or not isinstance(labels, dict) or labels.get("readiness") != [key]
            or not isinstance(links, dict) or links.get("paths") != [op]
            or not isinstance(steps, list) or len(steps) != 1 or not isinstance(steps[0], dict)):
        return False
    step = steps[0]
    command = step.get("run")
    if (step.get("phase") != "resolve" or step.get("cwd", ".") != "." or not isinstance(command, str)
            or not re.fullmatch(r"""[a-zA-Z0-9_./='" \t-]+""", command)):
        return False
    actual = result.get("steps")
    if (not isinstance(actual, list) or len(actual) != 1 or not isinstance(actual[0], dict)
            or type(actual[0].get("index")) is not int or actual[0]["index"] != 1
            or actual[0].get("run") != command or actual[0].get("cwd", ".") != "."
            or actual[0].get("phase") != "resolve" or actual[0].get("status") != "passed"):
        return False
    try:
        argv = shlex.split(command) if "'" in command or '"' in command else command.split()
    except ValueError:
        return False
    if argv[:3] != ["python3", "jobs/readiness.py", "resolve"]:
        return False
    # Both argument orders and both argparse spellings name the same operation.
    return any(argv[3:] in ([op, *option], [*option, op])
               for option in (["--receipt", path], ["--receipt=" + path]))


def _read(tree, paths):
    # Some readiness receipts are large. Only read receipts that replace a missing conclusion.
    paths = sorted(set(paths))
    for start in range(0, len(paths), 16):
        for path, raw in tree.read_many(paths[start:start + 16]).items():
            yield path, digest(raw), json.loads(raw)


def _gap(key, reason):
    return dict(key=key, resolver=None, bundleSha256=None, receiptAt=None,
                outputSha256=None, basis=None, gap=reason)


class Supply:
    """Observe reconciled job batches. Bind references only after seeing the entire history."""

    def __init__(self):
        self.consumers = {}
        self.resolvers = {}

    def observe(self, job, result):
        name = job["id"]
        declared = job.get("needs", [])
        laid = (result or {}).get("readiness", [])
        if declared is None:
            declared = []
        if laid is None:
            laid = []
        if (not isinstance(declared, list) or any(not isinstance(n, dict) for n in declared)
                or not isinstance(laid, list) or any(not isinstance(r, dict) for r in laid)):
            raise ValueError(f"invalid readiness inventory for {name}")
        needs = [n["readiness"] for n in declared if "readiness" in n]
        for key in needs:
            bundle._hex(key)
        for layout in laid:
            bundle._hex(layout.get("key"))
        layouts = {r["key"]: r for r in laid}
        if len(needs) != len(set(needs)) or len(layouts) != len(laid) or layouts.keys() - set(needs):
            raise ValueError(f"ambiguous or undeclared readiness input for {name}")
        if needs:
            if name in self.consumers:
                raise ValueError(f"repeated readiness consumer {name}")
            self.consumers[name] = {key: layouts.get(key) for key in sorted(needs)}
        if job.get("purpose") == "resolve" and result:
            if name in self.resolvers:
                raise ValueError(f"repeated resolver {name}")
            self.resolvers[name] = (job, result)

    def _link(self, job, key, layout, operations, facts):
        if not layout:
            return _gap(key, "missing consumer receipt" if facts[job].get("gap") else "missing readiness layout")
        by = layout.get("resolvedBy")
        if by is not None and (not isinstance(by, dict) or by.get("job") is not None and not isinstance(by["job"], str)):
            raise ValueError(f"invalid resolver for {job}")
        name = (by or {}).get("job")
        if not name or name not in facts or facts[name].get("gap"):
            return _gap(key, "missing resolver receipt")
        if name == job or name not in self.resolvers:
            raise ValueError(f"invalid resolver for {job}")
        spec, result = self.resolvers[name]
        op, path = _operation(key), _output(key)
        if op not in operations:
            return _gap(key, "missing readiness operation")
        fulfillment = result.get("fulfillment")
        if (not _resolution(spec, result, key, op, path) or result.get("status") != "passed"
                or not isinstance(fulfillment, dict) or fulfillment.get("state") != "fulfilled"
                or operations[op] != layout.get("level")):
            raise ValueError(f"consumer {job} cites a different operation or unsuccessful resolver {name}")
        sha, at = layout.get("bundleDigest"), date(layout.get("receiptAt"))
        bundle._hex(sha)
        if not at:
            return _gap(key, "missing readiness receipt time")
        outputs = result.get("outputs", [])
        if not isinstance(outputs, list) or any(not isinstance(o, dict) for o in outputs):
            raise ValueError(f"invalid readiness output for {name}")
        outputs = [o.get("sha256") for o in outputs if o.get("path") == path]
        if len(outputs) > 1:
            raise ValueError(f"repeated readiness output for {name}")
        if outputs:
            bundle._hex(outputs[0])
        conclusion = result.get("conclusion")
        if conclusion is None:
            return _gap(key, "missing resolver conclusion")
        if not isinstance(conclusion, dict):
            raise ValueError(f"invalid resolver conclusion for {name}")
        claims = conclusion.get("readiness")
        if claims is None or claims == []:
            return _gap(key, "missing resolver conclusion")
        if (not isinstance(claims, list) or len(claims) != 1 or not isinstance(claims[0], dict)
                or claims[0].get("key") != key or claims[0].get("verdict") != conclusion.get("verdict")
                or claims[0].get("verdict") not in ("ready", "none")):
            raise ValueError(f"conflicting resolver conclusion for {name}")
        if claims[0]["verdict"] == "ready":
            if claims[0].get("bundleDigest") != sha or claims[0].get("level") != layout["level"]:
                raise ValueError(f"readiness bundle differs from {name}")
            basis = "conclusion"
        else:
            if not outputs:
                return _gap(key, "missing resolver output")
            basis = "output"
        return dict(key=key, resolver=name, bundleSha256=sha, receiptAt=at,
                    outputSha256=outputs[0] if outputs else None, basis=basis, gap=None)

    def collect(self, tree, history):
        if history["revision"] != tree.sha:
            raise ValueError("readiness and jobs require the same commit")
        facts = {r["id"]: r for r in history["jobs"]}
        operations = {}
        paths = [_operation(k) for layouts in self.consumers.values() for k, r in layouts.items() if r]
        for path, _, op in _read(tree, paths):
            if (not isinstance(op, dict) or op.get("schema") != readiness.OPERATION
                    or not isinstance(op.get("level"), str) or _operation(readiness.key(op)) != path):
                raise ValueError(f"readiness operation differs from key at {path}")
            operations[path] = op["level"]
        consumers = []
        pending = {}
        for job, layouts in sorted(self.consumers.items()):
            inputs = [self._link(job, key, layout, operations, facts) for key, layout in layouts.items()]
            consumers.append(dict(job=job, inputs=inputs))
            for row in inputs:
                if row["basis"] == "output":
                    pending.setdefault(_output(row["key"]), []).append(row)

        # The path can be republished. The collector's conclusion takes precedence when present.
        for path, sha, receipt in _read(tree, pending):
            for row in pending.pop(path):
                if (sha != row["outputSha256"] or not isinstance(receipt, dict)
                        or receipt.get("schema") != readiness.RECEIPT
                        or receipt.get("key") != row["key"] or receipt.get("state") != "ready"
                        or not isinstance(receipt.get("bundle"), dict)
                        or receipt["bundle"].get("digest") != row["bundleSha256"]
                        or receipt.get("at") != row["receiptAt"]
                        or receipt.get("level") != operations[_operation(row["key"])]
                        or not isinstance(receipt.get("resolvedBy") or {}, dict)
                        or (receipt.get("resolvedBy") or {}).get("job", row["resolver"]) != row["resolver"]):
                    raise ValueError(f"readiness receipt differs from resolver output at {path}")
        for missing in pending.values():
            for row in missing:
                row.update(_gap(row["key"], "missing resolver output"))
        return dict(schema="factory-readiness-links/v1", revision=tree.sha,
                    historySha256=digest(encode(history)), consumers=consumers)
