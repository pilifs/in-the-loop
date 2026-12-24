"""Keep an unpublished job source locally and in restricted archive custody.

Only receipt metadata is needed here. A restore normally uses the local pin.
Recovery after losing the repository belongs to the archive operator.
"""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import re
import tempfile

import immutable
import job_copies_until_itl as copies
import pipeline
import storage

PREFIX = "refs/itl/pins/job-source/"
PUBLISHED = "refs/remotes/origin/develop"
KIND = "job-repository-source"
SCHEMA = "job-repository-source/v1"
OID = re.compile("[0-9a-f]{40}")


def pin(source, create):
    if not OID.fullmatch(source) or copies.git("cat-file", "-t", source) != b"commit\n":
        raise storage.Held("source commit unavailable")
    ref = PREFIX + source
    # Never update the target of a symbolic ref, or replace a competing pin.
    def current():
        return copies.git("for-each-ref", "--format=%(objectname) %(refname) %(symref)", ref).decode()
    value = current()
    if not value and create:
        copies.git("update-ref", "--no-deref", ref, source, "0" * 40)
        value = current()
    if value != f"{source} {ref} \n":
        raise storage.Held("source pin missing or inconsistent")
    return ref


def ancestor(older, newer):
    if not OID.fullmatch(older):
        raise storage.Held("invalid prerequisite")
    copies.git("merge-base", "--is-ancestor", older, newer)


def seal(archive, source, ref, logical):
    base = copies.git("merge-base", source, PUBLISHED).decode().strip()
    if base == source:
        raise storage.Held("source reached published history during backup")
    ancestor(base, PUBLISHED)
    tree = copies.git("rev-parse", source + "^{tree}").decode().strip()
    root = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="job-source-", dir=root) as tmp:
        bundle = Path(tmp) / "source.bundle"
        copies.git("-c", "pack.threads=1", "-c", "pack.windowMemory=32m",
                   "bundle", "create", "--quiet", "--version=2", str(bundle), ref, "^" + base)
        copies.git("bundle", "verify", "--quiet", str(bundle))
        if copies.git("bundle", "list-heads", str(bundle)) != f"{source} {ref}\n".encode():
            raise storage.Held("bundle head differs from the selected source")
        prerequisites = []
        with bundle.open("rb") as stream:
            if stream.readline() != b"# v2 git bundle\n":
                raise storage.Held("unexpected bundle format")
            for line in stream:
                if not line.startswith(b"-"):
                    break
                commit = line[1:41].decode("ascii")
                ancestor(commit, base)
                prerequisites.append(commit)
        if not prerequisites:
            raise storage.Held("expected an incremental source backup")
        descriptor = {"schema": SCHEMA, "commit": source, "tree": tree, "ref": ref, "base": base,
                      "prerequisites": prerequisites, "sha256": storage.digest_file(bundle)}
        if pipeline.repository_copy_mode() != "protected":
            raise storage.Held("protected cleanup disabled before sealing")
        record = archive.capture(bundle, KIND, logical, source=descriptor, access="restricted")
        if not record or record.get("source") != descriptor or record.get("raw", {}).get("sha256") != descriptor["sha256"]:
            raise storage.Held("archive did not seal the selected source bytes")
    return record


def proof(record, source, ref, logical):
    """Validate the archive's own file digest, inventory and identity, independently of the local note."""
    data = record.get("source") or {}
    inventory = record.get("inventory") or {}
    if (record.get("kind") != KIND or record.get("access") != "restricted" or record.get("status") != "complete"
            or record.get("logical") != logical or record.get("root") != "blob"
            or inventory.get("files") != 1 or not storage.HEX.fullmatch(inventory.get("sha256", ""))
            or data.get("schema") != SCHEMA or data.get("commit") != source or data.get("ref") != ref
            or data.get("tree") != copies.git("rev-parse", source + "^{tree}").decode().strip()
            or not storage.HEX.fullmatch(data.get("sha256", "")) or data["sha256"] != record["raw"]["sha256"]
            or not data.get("prerequisites") or data.get("base") == source):
        raise storage.Held("inconsistent source backup receipt")
    ancestor(data["base"], PUBLISHED)
    ancestor(data["base"], source)
    for required in data["prerequisites"]:
        ancestor(required, data["base"])
    return {**data, "occurrence": record["id"], "manifest": inventory["sha256"]}


def protect(router, source, *, create=False):
    """Return a verified binding or None while a transfer is pending. Caller owns the volume's work lock."""
    if create and pipeline.repository_copy_mode() != "protected":
        raise storage.Held("protected cleanup disabled")
    ref = pin(source, create)
    path = router.control / "repository-sources" / (source + ".json")
    logical = "job-sources/" + source + ".bundle"
    archive = pipeline.open_archive()
    if archive is None:
        raise storage.Held("source archive unavailable")
    with contextlib.closing(archive):
        # A crash between capture and the local acknowledgement must reuse that occurrence.
        rows = archive.rows(kind=KIND, logical=logical, access="restricted")
        if len(rows) > 1 or not rows and path.exists():
            raise storage.Held("source backup identity is ambiguous or lost")
        if not rows:
            if not create:
                raise storage.Held("no private source backup")
            record = seal(archive, source, ref, logical)
        else:
            record, = rows
        binding = proof(record, source, ref, logical)
        if create and not path.exists():
            immutable.publish(path, immutable.encoded(binding))
        if path.is_symlink() or json.loads(path.read_bytes()) != binding:
            raise storage.Held("source backup binding changed")
        if archive.releasable(binding["occurrence"]):
            return binding
        state = (record.get("custody") or {}).get("state", "pending")
        if state not in ("pending", "transferring", "retryable_error"):
            raise storage.Held("source backup unavailable: " + state)
        if create:
            pipeline.originals().tool(pipeline.ROOT).kick()
        return None


def retire(router, source):
    """Only a published source can release this tool's own pin. Keep all notes and the private backup."""
    with copies.exclusive(router.root / "work"):
        ref = pin(source, False)
        binding = json.loads((router.control / "repository-sources" / (source + ".json")).read_bytes())
        if (binding.get("schema"), binding.get("commit"), binding.get("ref")) != (SCHEMA, source, ref):
            raise storage.Held("pin lacks a matching private backup record")
        published = copies.git("rev-parse", "--verify", PUBLISHED).decode().strip()
        ancestor(source, published)
        copies.git("update-ref", "--no-deref", "--stdin",
                   input=f"verify {PUBLISHED} {published}\ndelete {ref} {source}\n".encode())
