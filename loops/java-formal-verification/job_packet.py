"""Capture a small, explicitly disclosed job. Replay requires Python alone."""
from argparse import ArgumentParser
from hashlib import sha1, sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def relative(path):
    p = PurePosixPath(path)
    if not p.parts or p.is_absolute() or ".." in p.parts or str(p) != path:
        raise ValueError("expected a canonical relative path")
    return path


def submission(result, raw):
    job = json.loads(raw)
    record = result["job"]
    if (result["schema"] != "itl-job-result/v2" or result["status"] != "passed"
            or result["fulfillment"]["state"] != "fulfilled" or job["id"] != result["id"]
            or canonical(job) != canonical(record["spec"]) or digest(canonical(job)) != record["sha256"]):
        raise ValueError("unbound or unsuccessful submission")
    turn = job["submitted"].get("turn")
    if turn is not None and (set(turn) != {"leg", "cycle"} or
                             any(type(t) is not int or t <= 0 for t in turn.values())):
        raise ValueError("invalid submitting turn")
    return dict(run=job["submitted"].get("run"), turn=turn if turn is not None else "unknown")


def verify_source(commit, path, data, read):
    """Check one regular file's inclusion, with no Git refs or checkout at the recipient."""
    def checked(kind, key):
        raw = read(kind, key)
        if object_id(kind, raw) != key:
            raise ValueError("wrong Git object")
        return raw

    def object_id(kind, raw):
        # These repositories use the 20-byte Git object format.
        return sha1(f"{kind} {len(raw)}\0".encode() + raw).hexdigest()

    def child(tree, part):
        pos = 0
        while pos < len(tree):
            end = tree.index(b"\0", pos)
            mode, name = tree[pos:end].split(b" ", 1)
            if name == part.encode():
                return mode, tree[end+1:end+21].hex()
            pos = end + 21
        raise ValueError("missing path in Git tree")

    root = checked("commit", commit).split(b"\n", 1)[0]
    if not re.fullmatch(b"tree [0-9a-f]{40}", root):
        raise ValueError("expected the original root tree")
    mode, oid = b"40000", root[5:].decode()
    for part in relative(path).split("/"):
        if mode != b"40000":
            raise ValueError("expected a Git tree")
        mode, oid = child(checked("tree", oid), part)
    if mode not in (b"100644", b"100755") or object_id("blob", data) != oid:
        raise ValueError("different source input")


def capture(root, receipt, destination, questions):
    """The operator attests to completeness and permission to share the listed inputs.

    Each question declares ordered source paths and one collected evidence file.
    Read original bytes at the job revision even if the checkout has moved on.
    """
    raw = receipt.read_bytes()
    result = json.loads(raw)
    commit = result["sourceCommit"]
    if not re.fullmatch("[a-f0-9]{40}", commit) or not questions:
        raise ValueError("expected an original revision and named questions")

    proof = {}

    def read(kind, oid):
        if (kind, oid) not in proof:
            proof[kind, oid] = subprocess.check_output(["git", "--no-replace-objects", "cat-file", kind, oid],
                                                      cwd=root)
        return proof[kind, oid]

    def original(path):
        data = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "blob",
                                        commit + ":" + relative(path)], cwd=root)
        verify_source(commit, path, data, read)
        return data

    spec = result["job"]["path"]
    job = original(spec)
    author = submission(result, job)
    materials = [("receipt", receipt.name, raw), ("job", spec, job)]
    inputs, outputs = {}, {}
    for key, (paths, output) in questions.items():
        if not key or not paths or len(set(paths)) != len(paths):
            raise ValueError("expected named questions with distinct required inputs")
        for path in paths:
            if path not in inputs:
                inputs[path] = original(path)
        item, = [r for r in result["outputs"] if r["path"] == relative(output)]
        file = root / output
        if not file.resolve().is_relative_to(root.resolve()):
            raise ValueError("output outside workspace")
        data = file.read_bytes()
        if (len(data), digest(data)) != (item["bytes"], item["sha256"]):
            raise ValueError("different collected output")
        outputs[output] = data
    materials.extend(("input", p, data) for p, data in inputs.items())
    materials.extend(("output", p, data) for p, data in outputs.items())
    materials.extend((kind, oid, data) for (kind, oid), data in proof.items())
    manifest = dict(schema="java-job-packet/v1", job=result["id"], sourceCommit=commit,
                    attribution=author, questions=questions, files=[
                        dict(role=role, path=path, bytes=len(data), sha256=digest(data))
                        for role, path, data in materials])
    body = canonical(manifest)
    destination.mkdir(mode=0o700)
    try:
        for i, (_, _, data) in enumerate(materials):
            (destination / str(i)).write_bytes(data)
        (destination / "manifest.json").write_bytes(body)
    except BaseException:
        shutil.rmtree(destination)
        raise
    return digest(body)


def replay(directory, pin):
    """Trust only a separately received manifest pin. Never execute the submitted job."""
    body = (directory / "manifest.json").read_bytes()
    if digest(body) != pin:
        raise ValueError("different packet manifest")
    m = json.loads(body)
    if m["schema"] != "java-job-packet/v1" or canonical(m) != body:
        raise ValueError("invalid packet format")
    files, gaps = {}, {}
    for i, item in enumerate(m["files"]):
        key = item["role"], item["path"]
        if key in files or key in gaps:
            raise ValueError("duplicate material")
        path = directory / str(i)
        if path.is_symlink() or not path.is_file():
            gaps[key] = "missing"
            continue
        data = path.read_bytes()
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            gaps[key] = "damaged"
        else:
            files[key] = data
    for key in list(files):
        role, path = key
        if role in ("job", "input"):
            try:
                verify_source(m["sourceCommit"], path, files[key], lambda kind, oid: files[kind, oid])
            except (KeyError, ValueError):
                gaps[key] = "unverified Git origin for"
                del files[key]
    receipt, job = m["files"][:2]
    common = [("receipt", receipt["path"]), ("job", job["path"])]
    if all(k in files for k in common):
        result = json.loads(files[common[0]])
        if (result["id"] != m["job"] or result["sourceCommit"] != m["sourceCommit"]
                or result["job"]["path"] != job["path"]
                or canonical(submission(result, files[common[1]])) != canonical(m["attribution"])):
            raise ValueError("submission differs from receipt")
        for (role, name), data in files.items():
            if role == "output" and [(r["bytes"], r["sha256"]) for r in result["outputs"]
                                     if r["path"] == name] != [(len(data), digest(data))]:
                raise ValueError("unbound evidence")
    answers = {}
    for name, (inputs, output) in m["questions"].items():
        needs = common + [("input", p) for p in inputs] + [("output", output)]
        reasons = [f"{gaps.get(k, 'absent')} {k[0]} {k[1]}" for k in needs if k not in files]
        answers[name] = dict(supported=not reasons, gaps=reasons,
                             evidence=None if reasons else digest(files["output", output]))
    return dict(job=m["job"], sourceCommit=m["sourceCommit"], attribution=m["attribution"],
                source="original inputs verified" if not any(k[0] in ("input", "job") for k in gaps)
                else "unavailable", answers=answers)


def reconstruct(result, spec, assumption):
    """A matching description can never establish an absent Git source or a submitting turn."""
    if not assumption.strip():
        raise ValueError("name the reconstruction assumption")
    try:
        attribution = submission(result, spec)
    except ValueError:
        return dict(source="unavailable", supported=False)
    return dict(source="checked reconstruction", supported=False, sourceCommit=result["sourceCommit"],
                assumption=assumption, attribution=attribution)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    answer = replay(args.packet, args.sha256)
    print(json.dumps(answer, indent=2))
    raise SystemExit(0 if all(row["supported"] for row in answer["answers"].values()) else 1)
