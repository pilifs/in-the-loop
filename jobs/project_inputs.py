"""The ordered input identity shared by project generation, admission and the proof worker."""
import hashlib
import json
from pathlib import Path
import shlex


def relative(value):
    path = Path(value)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\n" in str(path):
        raise ValueError(f"project input must be a repository path: {value}")
    return path


def inputs(directory, read, inventory):
    directory = relative(directory)
    plan_path = directory / "plan.json"
    plan = json.loads(read([plan_path])[plan_path])
    asset = relative(plan["route"]["asset"])
    tools = Path("llm-dlc/tools")
    consumed = [directory / n for n in ("comparison.json", "plan.json", "handoff.json")]
    caller = directory / "caller-target.json"
    optional = [asset / n for n in ("comparison.json", "runtime.json", "target.json", "example.json")]
    folders = [asset / n for n in ("caller", "claims", "controls", "driver", "adapter", "adapters", "fixtures")]
    shared = Path("jobs/project_inputs.py")
    present = {relative(p) for p in inventory([caller, shared, *optional], folders)}
    if caller in present:
        consumed.append(caller)
    consumed.extend(tools / n for n in ("project_worker.py", "project_evidence.py", "project_reuse.py", "case_helpers.py"))
    if shared in present:
        consumed.append(shared)
    if plan["route"]["kind"] == "public-comparison" and any("deployment" in q for q in plan.get("claims", [])):
        consumed.extend(Path("examples/tools/targets") / n for n in ("public_comparison.py", "java/UpgradeObservation.java"))
    if plan.get("routingSha256"):
        consumed.extend(tools / n for n in ("project_environment.py", "project_routing.py"))
    if selected := plan.get("callPath"):
        consumed.extend((relative(selected["path"]), tools/"project_call_path.py"))
    consumed.extend(p for p in optional if p in present)
    for folder in folders:
        consumed.extend(sorted(p for p in present if p.is_relative_to(folder) and "__pycache__" not in p.parts))
    data = read(consumed)
    return [(str(p), hashlib.sha256(data[p]).hexdigest()) for p in consumed]


def checkout(root, directory):
    root = root.resolve()

    def read(paths):
        out = {}
        for path in paths:
            full = root / path
            if not full.resolve().is_relative_to(root):
                raise ValueError(f"project input leaves its checkout: {path}")
            out[path] = full.read_bytes()
        return out

    def inventory(optional, folders):
        return {p for p in optional if (root / p).is_file()} | {
            p.relative_to(root) for folder in folders for p in (root / folder).rglob("*") if p.is_file()}

    return inputs(directory.relative_to(root), read, inventory)


def work_key(rows):
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def admission(job, source, show_many, list_files):
    """Read data from the commit the runner will export. Never execute that commit's Python at admission."""
    declared = job.get("projectWork")
    if not declared:
        return []
    try:
        directory = relative(declared["directory"])
        wanted = declared["key"]
        command = ["python3", "llm-dlc/tools/project_worker.py", str(directory), wanted]
        if [shlex.split(s["run"]) for s in job["steps"]] != [command]:
            return ["the project worker command differs from its registered directory or work key"]

        def read(paths):
            blobs = show_many(source, [str(p) for p in paths])
            for path in paths:
                if blobs.get(str(path)) is None:
                    raise ValueError(f"missing registered project input: {path}")
            return {p: blobs[str(p)] for p in paths}

        def inventory(optional, folders):
            return {Path(p) for p in list_files(source, [str(p) for p in [*optional, *folders]])}

        actual = inputs(directory, read, inventory)
        recorded = declared["inputs"]
        have = dict(actual)
        for path, expected in recorded.items():
            if path not in have:
                return [f"missing registered project input: {path}"]
            if have[path] != expected:
                return [f"changed registered project input: {path}"]
        if added := sorted(have.keys() - recorded.keys()):
            return [f"new unregistered project input: {added[0]}"]
        if work_key(actual) != wanted:
            return ["the ordered project inputs differ from the registered work key"]
    except (ValueError, KeyError, OSError, TypeError) as exc:
        return [f"project admission cannot reopen the registration: {exc}"]
    return []
