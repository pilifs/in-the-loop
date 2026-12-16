"""Check which resolution produced each readiness bundle laid for a worker at one commit."""
import json

from . import bundle, digest, encode
from .capture import date
import readiness


def _operation(key):
    return f"verification/readiness/{key}.json"


def _output(key):
    return f"verification/readiness/receipts/{key}.json"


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
        needs = [n["readiness"] for n in job.get("needs") or () if "readiness" in n]
        laid = (result or {}).get("readiness") or ()
        layouts = {r["key"]: r for r in laid}
        if len(needs) != len(set(needs)) or len(layouts) != len(laid) or layouts.keys() - set(needs):
            raise ValueError(f"ambiguous or undeclared readiness input for {name}")
        if needs:
            if name in self.consumers:
                raise ValueError(f"repeated readiness consumer {name}")
            for key in needs:
                bundle._hex(key)
            self.consumers[name] = {key: layouts.get(key) for key in sorted(needs)}
        if job.get("purpose") == "resolve" and result:
            if name in self.resolvers:
                raise ValueError(f"repeated resolver {name}")
            self.resolvers[name] = (job, result)

    def _link(self, job, key, layout, operations, facts):
        if not layout:
            return _gap(key, "missing consumer receipt" if facts[job].get("gap") else "missing readiness layout")
        name = (layout.get("resolvedBy") or {}).get("job")
        if not name or name not in facts or facts[name].get("gap"):
            return _gap(key, "missing resolver receipt")
        if name == job or name not in self.resolvers:
            raise ValueError(f"invalid resolver for {job}")
        spec, result = self.resolvers[name]
        op, path = _operation(key), _output(key)
        if op not in operations:
            return _gap(key, "missing readiness operation")
        steps = spec["steps"]
        if (spec.get("workload") != "resolution" or spec["labels"]["readiness"] != [key]
                or spec["links"]["paths"] != [op] or len(steps) != 1 or steps[0].get("phase") != "resolve"
                or steps[0]["run"] != f"python3 jobs/readiness.py resolve {op} --receipt {path}"
                or result["status"] != "passed" or (result.get("fulfillment") or {}).get("state") != "fulfilled"
                or operations[op] != layout.get("level")):
            raise ValueError(f"consumer {job} cites a different operation or unsuccessful resolver {name}")
        sha, at = layout["bundleDigest"], date(layout.get("receiptAt"))
        bundle._hex(sha)
        if not at:
            return _gap(key, "missing readiness receipt time")
        outputs = [o["sha256"] for o in result.get("outputs") or () if o["path"] == path]
        if len(outputs) > 1:
            raise ValueError(f"repeated readiness output for {name}")
        if outputs:
            bundle._hex(outputs[0])
        conclusion = result.get("conclusion") or {}
        claims = conclusion.get("readiness") or []
        if not claims:
            return _gap(key, "missing resolver conclusion")
        if (len(claims) != 1 or claims[0]["key"] != key or claims[0]["verdict"] != conclusion["verdict"]
                or claims[0]["verdict"] not in ("ready", "none")):
            raise ValueError(f"conflicting resolver conclusion for {name}")
        if claims[0]["verdict"] == "ready":
            if claims[0]["bundleDigest"] != sha or claims[0]["level"] != layout["level"]:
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
            if op["schema"] != readiness.OPERATION or _operation(readiness.key(op)) != path:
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
                if (sha != row["outputSha256"] or receipt["schema"] != readiness.RECEIPT
                        or receipt["key"] != row["key"] or receipt["state"] != "ready"
                        or receipt["bundle"]["digest"] != row["bundleSha256"] or receipt["at"] != row["receiptAt"]
                        or receipt["level"] != operations[_operation(row["key"])]
                        or (receipt.get("resolvedBy") or {}).get("job", row["resolver"]) != row["resolver"]):
                    raise ValueError(f"readiness receipt differs from resolver output at {path}")
        for missing in pending.values():
            for row in missing:
                row.update(_gap(row["key"], "missing resolver output"))
        return dict(schema="factory-readiness-links/v1", revision=tree.sha,
                    historySha256=digest(encode(history)), consumers=consumers)
