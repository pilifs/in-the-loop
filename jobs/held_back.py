"""Which finished jobs a held result keeps back, and how their results leave the checkout again.

A held result (llm-dlc/tools/held_results.py) stays on this machine until a person has looked at it, and the writer refuses each
commit that has a file of it. So that the other jobs' results go on, a collect leaves out a job that brings such a file. Often a
result is held only once a collect has written it into the checkout, because agents see it there. Then it comes out again, and only
its staged copy stays, which nothing releases before the person has decided.

Nothing here says which job is held: what an agent reads ends up in its log.
"""
from __future__ import annotations

import contextlib
import functools
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zlib

from factory.base.problem import Problem
import records

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/

layout = records.layout
TOOLS = CHECKOUT / "llm-dlc/tools"
MARKS = (".collected", ".awaiting-admission")    # the pipeline's own, in a staged copy
# In the state while results are on their way out of the checkout: `jobs`, what they had `applied`, and `back`: for each output to put
# back the job, the commit that has the version before it, and which file it is (`_which`).
UNFINISHED = "taking-out.json"


def _holds():
    """The module that keeps the holds, or None in a checkout without it, such as a test's: nobody can hold anything there."""
    if not (TOOLS / "held_results.py").is_file():
        return None
    if str(TOOLS) not in sys.path:
        sys.path.append(str(TOOLS))
    import held_results
    return held_results


def sha256(data: bytes | None) -> str | None:
    return None if data is None else hashlib.sha256(data).hexdigest()


def content(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


def _outputs(result: dict) -> dict[str, str]:
    return {out["path"]: out.get("sha256") for out in result.get("outputs") or [] if out.get("change") != "deleted"}


def brings(root: Path, spool: Path, job: str) -> list[str]:
    """The paths that JOB's result has in a checkout, or would have: its own folder, and the outputs of a job that passed."""
    folder, staged = layout.new_result(root, job), spool / "results" / job
    own = folder.relative_to(root).as_posix()
    paths = {f"{own}/result.json"}
    for place in (staged, folder):
        paths |= {f"{own}/{path.relative_to(place).as_posix()}" for path in place.rglob("*") if path.is_file() and path.name not in MARKS}
        with contextlib.suppress(OSError, ValueError):
            result = json.loads((place / "result.json").read_bytes())
            paths |= set(_outputs(result)) if result.get("status") == "passed" else set()
    return sorted(paths)


def jobs(root: Path, spool: Path, ids) -> set[str]:
    """Which of these jobs can't land now. The writer's own check decides. Holds that nobody can read are an error."""
    held = _holds()
    if not held:
        return set()
    from factory.landing import held_line, writer_workspace
    authority = writer_workspace.configured(root)
    private = {data[1] for _, data in held_line.inventories(authority, authority.mode())} if authority else set()
    if not private and not any(row["state"] != held.CLEARED for row in held.holds(root)):
        return set()
    return {job for job in ids if job in private or held.before_landing(root, brings(root, spool, job))}


def numbers(root: Path) -> str:
    held = _holds()
    return " and ".join(row["id"] for row in held.holds(root) if row["state"] != held.CLEARED) if held else ""


def _spool(root: Path, view: dict) -> Path:
    return Path((view.get("snapshot") or {}).get("stateDir") or root / "verification/.state")


def _cut_off(spool: Path) -> dict | None:
    """How far a way out had come that nobody has finished yet. Another process can finish it at any time."""
    try:
        return json.loads((spool / UNFINISHED).read_bytes())
    except FileNotFoundError:
        return None


def resting(root: Path, view: dict) -> set[str]:
    """The finished jobs of a queue VIEW that nobody collects now. Such a job is no work, and nobody waits for it. One that lies in the
    checkout has to come out first, so it isn't among them, not even if somebody deleted its folder by hand."""
    spool = _spool(root, view)
    back = {row["id"] for row in view["jobs"] if row["state"] == "finished" and (row.get("result") or {}).get("where") != "staged-elsewhere"}
    try:
        held = jobs(root, spool, back.union(view.get("stagedForRelease") or []).difference(view.get("collectedNotCommitted") or []))
    except (Problem, OSError):    # the collect stops and says it. Everything else goes on
        return set()
    return {job for job in held if not (spool / "results" / job / MARKS[0]).is_file() or layout.new_result(root, job).exists()}


def mark(root: Path, view: dict) -> dict:
    """The queue VIEW as its keeper needs it, with `heldBack` on each `resting` job. Never print the mark."""
    held, release, owed = resting(root, view), view.get("stagedForRelease") or [], view.get("collectedNotCommitted") or []
    if record := _cut_off(_spool(root, view)):    # only a collect finishes it, so one has to come
        begun = {row["id"] for row in view["jobs"]}.intersection(record["jobs"]).difference(owed)
        view = {**view, "collectedNotCommitted": [*owed, *sorted(begun)]}
    if not held:
        return view
    view = {**view, "jobs": [{**row, "heldBack": True} if row["id"] in held else row for row in view["jobs"]]}
    if held.intersection(release):
        view["stagedForRelease"] = [job for job in release if job not in held]
    return view


def generated(p, report, prior, owed):
    """Remember the checkout bytes a staged copy alone cannot verify. The next collect may have to undo these writes."""
    names = set()
    # A partial collect can leave earlier jobs pending. Never take a fresh fingerprint of an earlier receipt.
    known = {}
    if owed:
        pending = set(owed)
        for name, digest in prior.get("generated", {}).items():
            inside = layout.result_id_of(name)
            if not inside or inside[0] in pending:
                known[name] = digest
    for row in report["collected"]:
        folder = layout.new_result(p.ROOT, row["id"]).relative_to(p.ROOT)
        names.update((f"{layout.RESULTS}/index.json", f"{folder.parent}/index.json"))
        names.add(f"{folder}/result.json")
    for name in names:
        if (p.ROOT / name).is_file():
            known[name] = sha256((p.ROOT / name).read_bytes())
    return known


def _unwritten(receipt: dict) -> dict:
    """A receipt without the fields that the collector writes. The runner leaves `collected` empty for it."""
    return {key: value for key, value in receipt.items() if key not in ("$schema", "attention", "changesDiff", "collected")}


def _complete(p, staged: Path, folder: Path, job: str, known: dict) -> bool:
    """Whether the staged copy has all that the checkout has of this result, so that nothing is lost with the checkout's."""
    def same(path: Path) -> bool:
        name, data = path.relative_to(folder).as_posix(), path.read_bytes()
        if name == "result.json":
            receipt = json.loads(data)
            if (receipt.get("collected") or {}).get("staged") != sha256(raw):
                return False
            saved = known.get(path.relative_to(p.ROOT).as_posix())
            if saved and sha256(data) != saved:
                return False
            # A collect interrupted before its last step has no fingerprint yet.
            return _unwritten(receipt) == _unwritten(result)
        if name == "pipeline-error.json":
            return bool(result.get("pipelineError")) and data == p.json_bytes(result["pipelineError"])
        if name == "changes.stat":
            with tempfile.TemporaryDirectory() as again:
                p.keep_diff(staged / "changes.diff", Path(again), {})
                return content(Path(again) / name) == data
        if name == "changes.diff.gz":
            return gzip.decompress(data) == (staged / "changes.diff").read_bytes()
        return (staged / name).read_bytes() == data
    try:
        raw = (staged / "result.json").read_bytes()
        result = json.loads(raw)
        return (folder.resolve() == folder.absolute() and result.get("id") == job
                and all(sha256((staged / "outputs" / name).read_bytes()) == digest for name, digest in _outputs(result).items())
                and all(not path.is_symlink() and (path.is_dir() or path.is_file() and same(path)) for path in folder.rglob("*")))
    except (OSError, ValueError, AttributeError, TypeError, KeyError, EOFError, zlib.error):
        return False


def _direct(root: Path, path: Path) -> bool:
    """Only undo regular files of this checkout. A link could change somebody else's bytes."""
    return (path.is_relative_to(root) and path.resolve() == path.absolute()
            and (not path.exists() or path.is_file() and path.stat().st_nlink == 1))


def _which(path: Path) -> list[int] | None:
    """Tells this file from any that is written later in its place, even with the same bytes."""
    if not path.exists():
        return None
    found = path.stat()
    return [found.st_ino, found.st_mtime_ns, found.st_ctime_ns]


def _versions(p):
    """Read a file at a commit, each once. None is a file that isn't there. A read that fails is an error, because `None` here can mean
    that a file has to go."""
    @functools.cache
    def version(commit: str, name: str) -> bytes | None:
        try:
            entry = p.git("--literal-pathspecs", "ls-tree", "-z", commit, "--", name).stdout.split()
            return p.git("cat-file", "blob", entry[2], binary=True).stdout if entry else None
        except RuntimeError:    # its text names the file
            raise ValueError("Git can't read a version that has to be put back. Nothing is collected until it can") from None
    return version


def _put(p, path: Path, data: bytes | None) -> None:
    if data is None:
        path.unlink(missing_ok=True)
    else:
        p.replace_file(path, data, path.stat().st_mode if path.exists() else None)


def take_out(p, config: dict, *, everything: bool = False) -> set[str]:
    """Take each held result that no commit has yet out of the checkout, and return all the jobs that are held. P is the pipeline, and
    the caller has its locks.

    Another result can rest on what a held one wrote: an output that both change is a conflict in the second. So whatever else no
    commit has comes out as well, and the collect that follows writes it anew, as if the held job had never been there. What was made
    from the outputs is made again too. If something can't be put back exactly, nothing is changed and the collect stops.

    With EVERYTHING, all that no commit has comes out, held or not: the line has changed a file that one of them changes too."""
    root, spool = p.ROOT, config["runner"]["state_dir"]
    results, unfinished = spool / "results", spool / UNFINISHED
    noted = p.collected_not_committed(spool)    # in the order in which they were collected
    staged = {path.parent.name for path in results.glob("*/result.json")}
    held = jobs(root, spool, staged.union(noted))
    record = _cut_off(spool)
    if not held and not (everything and noted) and not record:
        return held
    resumed, record = bool(record), record or {"jobs": [], "applied": [], "back": {}}
    folders = {job: layout.new_result(root, job) for job in held.union(noted, record["jobs"])}
    # Anybody can have worked here since the list was read or a way out was cut off. What has landed by now stays, with the marks that
    # its release needs.
    landed = p.admitted_receipts({job: folder / "result.json" for job, folder in folders.items() if (folder / "result.json").is_file()})
    noted = [job for job in noted if job not in landed]
    # Somebody may have deleted its folder by hand. Then the pipeline's mark still tells that its outputs and its row in the index are here.
    here = {job for job in held.difference(landed) if folders[job].exists() or (results / job / p.COLLECTED_MARK).is_file()}
    # What is left of a way out that was cut off. A part of the folder can be gone, or only a mark is there.
    begun = {job for job in set(record["jobs"]).difference(landed)
             if folders[job].exists() or any((results / job / name).exists() for name in MARKS[:2 if job in held else 1])}
    parent = p.default_rev() if here or noted or resumed else None
    version = _versions(p)
    earlier = {job for job in here.union(begun, noted) if version(parent, (folders[job] / "result.json").relative_to(root).as_posix()) is not None}
    here, begun = ({job for job in some if job not in earlier or folders[job].exists()} for some in (here, begun))
    leaving = here.union(begun, noted if everything else ())
    if not leaving and not resumed:
        return held

    def stop(why):
        raise ValueError(f"{f'a held result ({numbers(root)})' if here else 'a result'} can't be taken out of the checkout: {why}. Nothing was changed. "
                         "Nothing is collected until a person has looked at it")
    last = spool / "last-collect.json"
    previous = json.loads(last.read_bytes()) if last.exists() else {}
    known, matched = previous.get("generated", {}), set(previous.get("matchedLocal", ()))
    out = [job for job in [*noted, *sorted((here | begun).difference(noted))] if _complete(p, results / job, folders[job], job, known)]
    if (leaving | staged.intersection(noted)).difference(out):
        stop("its staged copy isn't complete")
    if earlier.intersection(out):
        stop("a commit has an earlier result of the same job")
    wrote, stays = {}, set()
    for job in noted:
        if job not in out:
            stays.update((json.loads((folders[job] / "result.json").read_bytes()).get("collected") or {}).get("applied") or [])
    for job in out:
        result = json.loads((results / job / "result.json").read_bytes())
        new, done = _outputs(result), content(folders[job] / "result.json")
        if job in record["jobs"]:    # the record has its outputs
            continue
        if not done and new and result["status"] == "passed":
            finished = (results / job / p.COLLECTED_MARK).is_file()
            tracked = (folders[job] / "result.json").relative_to(root).as_posix() in known and "matchedLocal" in previous
            if job in matched or (finished and not tracked):
                stop("its missing receipt is needed to distinguish pre-existing outputs")
        collected = json.loads(done)["collected"] if done else {}
        # Without its record a collect was cut off, or somebody deleted it. What had been applied by then has the output's bytes.
        applied = collected["applied"] if done else [name for name in new if result["status"] == "passed" and sha256(content(root / name)) == new[name]]
        for name in applied:
            wrote.setdefault(name, {"job": job, "source": result["sourceCommit"], "before": collected.get("before", {}).get(name, ""), "new": set()})["new"].add(new[name])
    # Of what the record has, only a file that is still the same one is put back. Any other is back already, or somebody else's.
    back = {}
    for name, one in record["back"].items():
        path = root / name
        if one["job"] in landed:
            continue
        if content(path) in (version(parent, name), version(one["from"], name)):
            continue
        if not _direct(root, path) or not path.exists() or _which(path) != one["file"]:
            stop("one of its outputs has changed since it was put back")
        back[name] = one
    for name in wrote.keys() - stays:
        path = root / name
        if not _direct(root, path):
            stop("one of its outputs is no longer a regular file of its own")
        one, which, now = wrote[name], _which(path), content(path)
        versions = version(one["source"], name), version(parent, name)
        # A job can match an uncommitted file that was there already. Its output digest alone proves no write.
        if one["before"] != "" and all(sha256(data) != one["before"] for data in versions):
            stop("an output's previous contents are unavailable")
        old = 0 if sha256(versions[0]) == one["before"] else 1
        if now not in (versions[old], versions[1]):
            if sha256(now) not in one["new"]:
                stop("one of its outputs has changed since")
            back[name] = {"job": one["job"], "from": (one["source"], parent)[old], "file": which}
    removed, again = sorted({*out, *record["jobs"]}), sorted({*wrote, *record["applied"]})
    # Everything below is checked before anything is written. First where it goes: the hooks write in place, so a link would change
    # another file. What they made may differ, because they make it again from the checkout with everybody's changes, as after each collect.
    indexes = set(p.uncommitted_indexes())
    if not all(_direct(root, root / name) for name in {*indexes, *(p.hook_outputs(p.collect_hooks(config, again)) if again else ())}):
        stop("an index or a generated file is no longer a regular file of its own")
    # An index is as the collector left it if its checksum is the saved one. After a collect that was cut off the saved one is older or
    # missing, so what the receipts give counts as well. A row of a receipt that somebody deleted has only the checksum.
    found = {name: content(root / name) for name in indexes}
    before = {name: version(parent, name) for name in indexes}
    unsaved = {name: data for name, data in found.items() if data is None or sha256(data) != known.get(name)}
    expected = p.result_indexes() if unsaved else {}
    for name, data in unsaved.items():
        written = name in expected and data == p.json_bytes(expected[name])
        if data is None or not written and data != before[name]:
            stop("an index has changed since collection")

    def still(unchanged):
        """Looks once more right before a change, because all of the above took a while."""
        if not unchanged:
            raise ValueError("somebody changed a file while results were taken out of the checkout. That file was left alone, and the "
                             "rest isn't finished")
    # If this is cut off anywhere, the next collect goes on from here.
    p.write_json(unfinished, {"jobs": removed, "applied": again, "back": back})
    for name in indexes:
        still(content(root / name) == found[name])
        _put(p, root / name, before[name])
    for name, one in back.items():
        still(_which(root / name) == one["file"])
        _put(p, root / name, version(one["from"], name))
    for job in out:
        if folders[job].exists():
            still(_complete(p, results / job, folders[job], job, known))
            shutil.rmtree(folders[job])
        (results / job / p.COLLECTED_MARK).unlink(missing_ok=True)
        if job in held:
            (results / job / p.AWAITING_ADMISSION).unlink(missing_ok=True)
    left = p.collected_not_committed(spool, forget=True)
    if left:
        p.write_index()
    if again and any(row["exitCode"] for row in p.regenerate(config, again)):
        raise ValueError("what was made from the outputs of a result that came out of the checkout can't be made again. Nothing is collected until it can")
    if known:    # the next collect writes other receipts
        p.write_json(last, {**previous, "matchedLocal": sorted(matched.difference(removed)), "generated": {
            name: digest for name, digest in known.items() if (layout.result_id_of(name) or [None])[0] not in removed}})
    unfinished.unlink()
    return held
