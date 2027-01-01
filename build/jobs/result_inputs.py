"""Make a collector's immutable result tree available only inside a second job's export."""

import json
from pathlib import Path
import re
import sys

import immutable
import result_diff

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/

sys.path.append(str(CHECKOUT / "llm-dlc/tools"))
from factory.landing.commit_writer import Authority
from factory.base.places import scratch
from factory.base.refs import LINE, full_sha, path_scope
from records import layout
from factory.landing.writer_outputs import materialize


def canonical(authority, commit):
    """A private merge parent is an ancestor too. It has no admission receipt of its own."""
    tip = authority.ref(LINE)
    full_sha(commit)
    if not tip or not authority.ancestor(commit, tip):
        raise ValueError("result input is outside the canonical writer line")
    if commit != tip and commit != authority.baseline()["after"]:
        if not authority.checked_parent(commit):
            raise ValueError("result input lacks a canonical admission receipt")


def receipt(authority, commit, job):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", job):
        raise ValueError("invalid result input job")
    matches = []
    for shape in ("flat", "shards"):
        directory = layout.result_rel(job, shape)
        path = f"{directory}/result.json"
        if authority.call("--literal-pathspecs", "ls-tree", commit, "--", path):
            raw = authority.call("cat-file", "blob", f"{commit}:{path}")
            matches.append((directory, raw))
    if not matches:
        raise ValueError(f"{job} has no collected result at {commit}")
    directory, raw = matches[0]
    if any(data != raw for _, data in matches) or json.loads(raw).get("id") != job:
        raise ValueError(f"{job} has inconsistent collector identities")
    return directory, raw


def pins(root, jobs):
    authority = Authority(root)
    tip = authority.ref(LINE)
    if not tip:
        raise ValueError("--use-result needs the canonical writer line")
    selected = []
    for job in dict.fromkeys(jobs):
        directory, raw = receipt(authority, tip, job)
        # Keep a repeated batch submission stable while unrelated projections advance the line.
        origin = authority.call("log", "-1", "--first-parent", "--format=%H", tip, "--",
                                directory + "/result.json").decode().strip()
        if origin and authority.ancestor(origin, authority.baseline()["after"]):
            origin = authority.baseline()["after"]
        canonical(authority, origin)
        if receipt(authority, origin, job)[1] != raw:
            raise ValueError(f"{job} has no unambiguous canonical receipt")
        selected.append({"job": job, "canonicalCommit": origin, "receiptSha256": immutable.digest(raw)})
    return selected


def verified(authority, pin):
    job, commit = pin["job"], pin["canonicalCommit"]
    commit = authority.replacements().get(commit, commit)
    canonical(authority, commit)
    directory, raw = receipt(authority, commit, job)
    if immutable.digest(raw) != pin["receiptSha256"]:
        raise ValueError(f"{job} collector digest differs from the requested result")
    return commit, directory, raw


def admission(root, inputs):
    """A missing or contradictory collector blocks before consuming an attempt."""
    try:
        authority = Authority(root)
        seen = set()
        for pin in inputs:
            verified(authority, pin)
            if pin["job"] in seen:
                return ["each result input needs one unambiguous collector"]
            seen.add(pin["job"])
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as exc:
        return [f"invalid result input: {exc}"]
    return []


def destination(work, name):
    """An export can already contain links and files. Do not write through one or replace other bytes."""
    path_scope([str(name)])
    target = work / name
    if target.resolve() != work.resolve() / name:
        raise ValueError(f"linked result input destination {name}")
    return target


def install(work, name, data):
    target = destination(work, name)
    if target.exists():
        if not target.is_file() or target.read_bytes() != data:
            raise ValueError(f"result input differs from the job's source at {name}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)


def recover_outputs(stage, directory, raw, applied, original):
    """Rebuild missing outputs in the staged receipt folder before installing anything.

    APPLIED reads a file at the collector commit, or returns None. ORIGINAL reads
    a required patch base at the recorded source commit. Neither supplies a verdict.
    """
    result = json.loads(raw)
    job = result["id"]
    kept = stage / directory
    where = {}
    delta = kept / "changes.diff.gz"
    if not delta.is_file():
        delta = kept / "changes.diff"
    change = delta.read_bytes() if delta.is_file() else None
    for item in result.get("outputs", []):
        name = item["path"]
        path_scope([name])
        if item.get("change") == "deleted":
            continue
        target = Path(directory) / "outputs" / name
        if (stage / target).is_file():
            data, origin = (stage / target).read_bytes(), "retained"
        elif item["bytes"] == 0:
            data, origin = b"", "empty"
        else:
            blob = applied(name)
            if blob is not None and immutable.digest(blob) == item["sha256"]:
                data, origin = blob, "applied"
            else:
                base = None
                if item.get("sourceSha256"):
                    base = original(full_sha(result["sourceCommit"]), name)
                    if immutable.digest(base) != item["sourceSha256"]:
                        raise ValueError(f"{job} has a different collector patch base at {name}")
                data, origin = result_diff.from_diff(change, name, raw, base=base), "patch"
        if data is None or immutable.digest(data) != item["sha256"] or len(data) != item["bytes"]:
            raise ValueError(f"{job} lacks verified output bytes for {name}")
        install(stage, target, data)
        where[name] = origin
    return where


def export(root, source, work, inputs):
    """Keep applied, retained and reconstructed bytes under the receipt. Never patch the consumer's sources."""
    authority = Authority(root)
    for pin in inputs:
        job = pin["job"]
        commit, directory, raw = verified(authority, pin)
        for shape in ("flat", "shards"):
            other = layout.result_rel(job, shape)
            if other != directory and destination(work, other).exists():
                raise ValueError(f"{job} already has a result at a different source path")
        with scratch("result-input-") as tmp:
            stage = Path(tmp)
            materialize(authority, commit, [directory], stage)
            kept = stage / directory

            def applied(name):
                response = authority.command("cat-file", "blob", f"{commit}:{name}")
                return response.stdout if not response.returncode else None

            def original(revision, name):
                return authority.call("cat-file", "blob", f"{revision}:{name}")

            where = recover_outputs(stage, directory, raw, applied, original)
            for existing in destination(work, directory).rglob("*"):
                if existing.is_symlink() or not (stage / existing.relative_to(work)).exists():
                    raise ValueError(f"{job} has an unrelated source member at {existing.relative_to(work)}")
            for member in sorted(kept.rglob("*")):
                if member.is_file():
                    install(work, member.relative_to(stage), member.read_bytes())
        if pin.get("review"):
            import writer_staging
            writer_staging.export(authority, source, pin, work)
        install(work, f"verification/.state/result-inputs/{job}.json",
                immutable.encoded({**pin, "directory": directory, "outputs": where}))
