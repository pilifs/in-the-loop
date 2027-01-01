"""Opt-in cold restore of one small disposable campaign. No writer or service entry point."""
from __future__ import annotations

from base64 import b64decode, b64encode
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
from types import SimpleNamespace

from factory.base.places import scratch
from factory.base.problem import Problem
from factory.base.refs import encoded, full_sha, key
from factory.landing.campaign_line import ref, seats
from factory.rules.campaigns import digest, require
from factory.rules.pair_dispatch import decode
from factory.services import campaign_fixture, campaign_integration, campaign_restore_read as reader, pairs
from factory.services.dispatch_files import read_file
from factory.services.session_journal import _environment

FORM = "campaign-cold-rehearsal/v1"
LIMIT = 2 * 1024 * 1024
MAX_COPY = 4 * LIMIT


def _hash(data):
    return sha256(data).hexdigest()


def _git(repo, *args, data=b""):
    """Never inherit object directories, credential settings, alternate indexes or remotes."""
    env = _environment(repo.parent)
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=repo, env=env,
                            input=data, capture_output=True, timeout=5)
    require(result.returncode == 0, "missing or inconsistent campaign Git objects at " + args[0])
    return result.stdout


def _refs(repo, name):
    prefix = ref(name, "")
    found = {}
    for row in _git(repo, "for-each-ref", "--format=%(refname)%00%(objecttype)%00%(objectname)%00%(symref)",
                    prefix).decode().splitlines():
        path, kind, oid, link = row.split("\0")
        require(not link and kind == ("blob" if path == prefix + "seats" else "commit"),
                "invalid campaign ref")
        found[path] = full_sha(oid)
    require(ref(name) in found, "missing private head")
    return found


def _roots(refs):
    return "".join(full_sha(oid) + "\n" for oid in sorted(set(refs.values()))).encode()


def _objects(repo, refs):
    objects = _git(repo, "rev-list", "--objects", "--no-object-names", "--stdin", data=_roots(refs))
    require(len(objects.splitlines()) <= 512, "too many objects for the rehearsal")
    rows = _git(repo, "cat-file", "--batch-check", data=objects)
    sizes = {}
    for row in rows.decode().splitlines():
        parts = row.split()
        require(len(parts) == 3, "missing private object")
        oid, kind, size = parts
        sizes[oid] = [kind, int(size)]
    require(sum(size for _, size in sizes.values()) <= LIMIT, "campaign objects exceed rehearsal budget")
    return sizes


def _check_repo(repo, name, refs, view):
    """A source must meet the same reservation and ancestry checks as a cold destination."""
    history = _git(repo, "rev-list", "--parents", "--stdin", data=_roots(refs))
    parents = {line.split()[0]: line.split()[1:] for line in history.decode().splitlines()}
    for trial in view["trials"]:
        if "candidate" in trial:
            require(parents.get(trial["candidate"]) == [trial["before"], trial["source"]],
                    "trial has different parents")
    reader = SimpleNamespace(call=lambda *args: _git(repo, *args))
    held = seats(reader, refs[ref(name, "seats")])
    roster = view["membership"]
    require(held["campaign"] == name and all(held["workspaces"].get(m["workspace"])
            for m in roster["members"] if m["team"] in roster["retained"]),
            "workspace reservation evidence missing")


def _needed(cut):
    needed = {}
    for row in cut["rows"]:
        e = row["event"]
        data = e["data"]
        if e["kind"] == campaign_integration.KIND:
            needed[digest(data["document"])] = "integration"
        elif e["kind"] == "PairHandoff" and "report" in data:
            identity = digest(data["digest"])
            require(data["report"] == {"in": "pairs", "id": identity}, "unavailable report reference")
            needed[identity] = "reports"
    return needed


def _cut(work, name):
    top = work.root.parent
    items = reader.streams(name)
    reply = work.ask({"list": {"limit": 500}}, {"status": {}}, {"value": "dispatch/stopped"},
                     *({"value": item} for item in items))
    page, status, stopped, *tips = reply["answers"]
    require(page["after"] is None and 0 < reply["seq"] == len(page["events"]) <= 500, "incomplete journal")
    cut = dict(campaign=name, head=reply["head"], seq=reply["seq"], rows=page["events"], tips=tips,
               status=status, stopped=stopped, pending=decode(read_file(top / "pending.json", 16384)))
    # These synthetic workspaces start empty. Any content outside the two metadata
    # directories is coverage we cannot claim, even if the outbox forgot to mention it.
    files = sorted(p.name for p in work.homes.iterdir() if not p.is_dir() or p.is_symlink()
                   or any(f.name not in (".git", ".jj") for f in p.iterdir()))
    require(cut["pending"]["edits"] == files, "unaccounted workspace contents")
    require(len(encoded(cut)) <= LIMIT, "journal exceeds rehearsal budget")
    return cut


def _bodies(work, cut):
    top = work.root.parent
    folders = dict(integration=top / "integration-evidence",
                   reports=top / "state/in-the-loop/pairs" / key(str((work.root / ".git").resolve())))
    bodies, size = {}, 0
    for identity, kind in _needed(cut).items():
        folder = folders[kind]
        require(folder.resolve() == folder, "external evidence folder")
        limit = LIMIT if kind == "integration" else pairs.MAX_NOTE
        try:
            body = read_file(folder / identity, min(limit, LIMIT - size), private=kind == "integration")
        except Problem as exc:
            raise Problem("missing or over-budget " + kind + " evidence") from exc
        require(_hash(body) == identity, "changed evidence")
        bodies[identity] = body
        size += len(body)
    return bodies


def _verify(cut, refs, objects, bodies):
    require(bodies.keys() == _needed(cut).keys() and sum(map(len, bodies.values())) <= LIMIT
            and all(_hash(raw) == identity for identity, raw in bodies.items()), "missing or changed evidence")
    try:
        view = reader.inventory(cut, refs, bodies)
    except (KeyError, ValueError, IndexError, TypeError) as exc:
        raise Problem("incomplete campaign inventory") from exc
    require(all(objects.get(oid, [None])[0] == "commit" for oid in view["requiredObjects"]),
            "unretained child revision")
    return view


@dataclass(frozen=True)
class Backup:
    data: bytes
    pin: str  # Hold this witness separately. Never take it from the copy being restored.


def capture(work, name):
    """A checked cut of a single-purpose fixture. A changed journal or ref requires a fresh capture."""
    require(type(work) is campaign_fixture.Journal and work.real
            and work.root.resolve() == Path(work._temp.name).resolve() / "repository",
            "expected a disposable campaign workshop")
    cut = _cut(work, name)
    refs = _refs(work.root, name)
    bodies = _bodies(work, cut)
    objects = _objects(work.root, refs)
    view = _verify(cut, refs, objects, bodies)
    _check_repo(work.root, name, refs, view)
    original = campaign_integration.Integration(work, name)
    require(list(view["documents"].values()) == original.history(), "integration documents differ from CAM-05")
    queue, roster, _, _ = original.queue._read(name)
    require(roster["snapshot"] == cut["head"] and view["queue"] == queue
            and view["branch"] == original.branch._fold(name)[0]
            and all(roster[k] == v for k, v in view["membership"].items()),
            "changed membership, branch or queue")
    pack = _git(work.root, "pack-objects", "--revs", "--stdout", "--threads=1", "--window=0",
                "--no-reuse-object", data=_roots(refs))
    require(len(pack) <= 2 * LIMIT, "pack exceeds rehearsal budget")
    require(refs == _refs(work.root, name) and bodies == _bodies(work, cut) and cut == _cut(work, name),
            "campaign changed during capture")
    data = encoded(dict(form=FORM, cut=cut, refs=refs, objects=objects, pack=b64encode(pack).decode(),
                        evidence={k: b64encode(v).decode() for k, v in bodies.items()})).encode()
    require(len(data) <= MAX_COPY, "copy exceeds rehearsal budget")
    return Backup(data, _hash(data))


def verify(data, pin):
    """The caller supplies the independently retained pin of the latest checked cut."""
    require(type(data) is bytes and len(data) <= MAX_COPY and _hash(data) == digest(pin),
            "copy is damaged or older than the selected cut")
    try:
        doc = decode(data)
        require(doc["form"] == FORM, "wrong campaign backup")
        bodies = {k: b64decode(v, validate=True) for k, v in doc["evidence"].items()}
        view = _verify(doc["cut"], doc["refs"], doc["objects"], bodies)
        require(len(doc["objects"]) <= 512 and len(b64decode(doc["pack"], validate=True)) <= 2 * LIMIT,
                "campaign pack exceeds budget")
        return doc, bodies, view
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise Problem("incomplete campaign copy") from exc


@contextmanager
def restore(data, pin):
    """Always create an empty private store. Only inert evidence and private Git refs survive."""
    doc, bodies, view = verify(data, pin)
    cut, refs = doc["cut"], doc["refs"]
    name = cut["campaign"]
    with scratch("cold-campaign-") as folder:
        top = Path(folder)
        repo = top / "repository"
        repo.mkdir()
        _git(repo, "init", "--bare", "--quiet", "--template=")
        _git(repo, "index-pack", "--strict", "--stdin", f"--max-input-size={2 * LIMIT}",
             data=b64decode(doc["pack"], validate=True))
        require(_objects(repo, refs) == doc["objects"], "restored reachability differs")
        actual = _git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)")
        require(set(actual.decode().split()) == set(doc["objects"]), "unexpected objects in the pack")
        _check_repo(repo, name, refs, view)
        batch = "".join(f"create {path} {oid}\n" for path, oid in refs.items())
        _git(repo, "update-ref", "--stdin", data=batch.encode())
        require(_refs(repo, name) == refs, "private refs changed during restore")
        _git(repo, "fsck", "--full", "--strict", "--no-dangling")
        (top / "journal.json").write_text(encoded(cut))
        (top / "evidence").mkdir()
        for identity, body in bodies.items():
            (top / "evidence" / identity).write_bytes(body)
        (top / "inventory.json").write_text(encoded(view))
        size = sum(path.stat().st_size for path in top.rglob("*") if path.is_file())
        require(size <= MAX_COPY, "restored store exceeds rehearsal budget")
        yield top, view, size
