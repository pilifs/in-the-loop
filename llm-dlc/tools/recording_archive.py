"""Private controller cuts. No provider history, queue changes or publication."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import managed_recording as managed
sys.path[:0] = [str(managed.ROOT / "jobs"), str(managed.ROOT / "engine/python")]
import attempt_roster
from itl_events import Events

ERRORS = (OSError, ValueError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError, managed.Problem)


def now():
    return datetime.now(timezone.utc).isoformat()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def records(root):
    folder = managed.home(root) / "legs"
    if folder.exists():
        for path in sorted(managed.private(folder).glob("*.json")):
            doc = managed.read(path)
            require(doc["schema"] == "managed-leg/v1" and path.stem == doc["binding"]
                    and re.fullmatch("[a-f0-9]{32}", path.stem)
                    and re.fullmatch("[a-f0-9]{64}", doc["stream"]), "invalid recording registry")
            yield path, doc


def begin(run, history, binding, before, selection):
    data = history.inspect(binding)["data"]
    state = run.read()
    queue = state.get("queue") or {}
    require(data["run"] == run.name and data["session"] == state["session"]
            and re.fullmatch("[0-9a-f]{32}", binding), "different controller")
    path = managed.home(run.root) / "legs" / (binding + ".json")
    binary = history.executable
    sha = managed.pin(binary)
    require(not selection.digest or sha == selection.digest, "changed recording binary")
    row = dict(schema="managed-leg/v1", stream=attempt_roster.stream_id(run.folder), folder=str(run.folder.resolve()),
               binding=binding, controller=data, workspace=state.get("workspace"),
               generation=(queue.get("earlySetup") or {}).get("generation"), policy=selection.describe(),
               binary=binary, sha256=sha, utc=now(), after=before, started=history.changes()["head"])
    if path.exists():
        old = managed.read(path)
        require(all(old[k] == row[k] for k in ("stream", "controller", "generation", "sha256")),
                "different registered leg")
    else:
        managed.write(path, row)
    return path


def _verify(cli, folder, head):
    from evidence_coverage import checked_head
    managed.private(folder)
    checked_head(Path(cli), folder, head, replay=True)


def _capture(root, folder, cli, sha, stream, *, destination=None):
    require(managed.pin(cli) == sha, "ITL executable changed")
    require(attempt_roster.stream_id(folder) == stream, "worker identity changed")
    if destination is None:
        base = managed.private(managed.home(root) / "snapshots", create=True)
        destination = Path(tempfile.mkdtemp(dir=base))
    result = subprocess.run([cli, "snapshot", destination], cwd=folder, text=True, capture_output=True,
                            stdin=subprocess.DEVNULL, check=True, timeout=45)
    copy = Path(result.stdout.strip())
    require(copy == destination / stream and copy.resolve() == copy, "snapshot belongs to another workspace")
    head = Events(folder, cli, timeout=15).changes(offline=copy)["head"]
    _verify(cli, copy, head)
    return dict(copy=str(copy), head=head, throughUTC=now())


def _stored(root, row, cli):
    path = Path(row["copy"])
    require(path.parent.parent == managed.home(root) / "snapshots" and path.name == row["stream"]
            and path.resolve() == path, "invalid snapshot location")
    _verify(cli, path, row["head"])
    return path


def seal(root, path, *, retiring=False, ended=None):
    row = managed.read(path)
    if ended is not None:
        row["ended"] = ended
    folder, cli, stream = Path(row["folder"]), row["binary"], row["stream"]
    require(attempt_roster.stream_id(folder) == stream, "the recorded workspace has been replaced")
    require(managed.pin(cli) == row["sha256"], "the recorded ITL binary changed")
    history = Events(folder, cli, timeout=15)
    saved = {**row, **row.get("retirement", {})}
    if "head" in saved and saved["head"] == history.changes()["head"]:
        _stored(root, saved, cli)
        if ended is not None:
            managed.write(path, row)
        return row
    cut = _capture(root, folder, cli, row["sha256"], stream)
    copy = Path(cut["copy"])
    require(history.inspect(row["binding"], offline=copy)["data"] == row["controller"],
            "controller no longer present at this cut")
    history.changes(after=row["started"], offline=copy, groups=1)
    if retiring:
        require(history.changes()["head"] == cut["head"], "journal moved during retirement")
    if row.get("head") and ended is None:
        # Preserve the original end of the leg if the worker later did more work.
        row["retirement"] = cut
    else:
        row.pop("retirement", None)
        row.update(cut)
        turns = history.read(kinds="ContextSelected", offline=copy)
        row["selections"] = sum(t["data"].get("legBinding") == row["binding"] and
                                row["binding"] in t["inputs"] for t in turns)
    managed.write(path, row)
    return row


def preserve(root, folder):
    """Before forgetting a worktree, require an up-to-date verified copy if registered."""
    selected = [(p, r) for p, r in records(root) if r["folder"] == str(folder.resolve())]
    if not selected:
        return
    stream = attempt_roster.stream_id(folder)
    matching = [(p, r) for p, r in selected if r["stream"] == stream]
    if matching:
        path, _ = max(matching, key=lambda pair: pair[1]["utc"])
        seal(root, path, retiring=True)


def preserve_run(root, name):
    for _, row in records(root):
        if row["controller"]["run"] == name:
            preserve(root, Path(row["folder"]))
            return


def export(root, brief, cli, out, *, integration=False, java=False):
    """Build a reader manifest from archived legs even after the workspace has gone."""
    import evidence_coverage
    require(not java or integration, "--java requires --integration")
    evidence_coverage.external(out)
    sha = managed.pin(cli)
    legs = sorted((row for _, row in records(root) if row["controller"].get("entry") == brief),
                  key=lambda row: row["utc"])
    require(legs, "no registered legs for that entry")
    native = dict(sources=[dict(ref="managed leg registry", status="controller observations")],
                  legs=[], calls=[], exhaustive=False)
    scopes = ("briefId", "revision", "definitionSha256")
    scope = {k: legs[0]["controller"]["brief"][k] for k in scopes}
    sources = {}
    for row in legs:
        data = row["controller"]
        require(all(data["brief"].get(k) == v for k, v in scope.items()),
                "select one brief definition before combining generations")
        require("head" in row, "a registered leg has no verified snapshot")
        stream = row["stream"]
        copy = _stored(root, row, cli)
        native["legs"].append(dict(**data, stream=stream, ref=row["binding"], ended=row.get("ended")))
        previous = sources.get(stream)
        if previous:
            Events(root, cli, timeout=30).changes(after=previous["head"], offline=copy, groups=1)
        sources[stream] = dict(row, after=previous["after"] if previous else row["after"])
    collector = attempt_roster.stream_id(root) if integration else None
    require(collector not in sources, "integration stream already selected")
    out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if out.exists():
        raise ValueError("select a fresh output folder")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        streams = []
        for stream, row in sources.items():
            dest = work / stream
            shutil.copytree(_stored(root, row, cli), dest, symlinks=True)
            _verify(cli, dest, row["head"])
            streams.append(dict(stream=stream, role="worker" if row.get("controller") else "integration",
                                status="verified", copy=stream, priorImports="indeterminate",
                                **{k: row[k] for k in ("head", "utc", "throughUTC", "after")}))
            roster = managed.home(root) / "attempts"
            if roster.exists() and row.get("controller"):
                # Select independent calls by owner and wall interval. A
                # missing journal start is exactly what this roster detects.
                import observation_roster
                observation_roster.include(native, roster, stream, legs)
                ranges = [(datetime.fromisoformat(r["utc"]), datetime.fromisoformat(r["throughUTC"]))
                          for r in legs if r["stream"] == stream]
                for call in attempt_roster.calls(roster, stream):
                    if call.get("utc") and any(lo <= datetime.fromisoformat(call["utc"]) <= hi for lo, hi in ranges):
                        native["calls"].append(call)
        if collector:
            # The integration copy belongs to this export only. Do not leave
            # another full journal in the private leg registry on each report.
            started = now()
            snapshot = _capture(root, root, cli, sha, collector, destination=work)
            streams.append(dict(stream=collector, role="integration", status="verified", copy=collector,
                                priorImports="indeterminate", utc=started, after=None,
                                head=snapshot["head"], throughUTC=snapshot["throughUTC"]))

        def save():
            managed.write(work / "native.json", native)
            managed.write(work / "manifest.json", dict(schema="itl-evidence/v1", scope=scope, binary=sha, utc=now(),
                          streams=streams, native="native.json", nativeSha256=hashlib.sha256((work / "native.json").read_bytes()).hexdigest()))

        save()
        _, _, histories, _ = evidence_coverage.load(work / "manifest.json", cli)
        if collector:
            import brief_evidence
            brief_evidence.enrich(root, collector, native, histories, scratch=out.parent, java=java)
            evidence_coverage.validate_native(native, scope)
            save()
        work.rename(out)
    return out / "manifest.json"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd())
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    sub.add_parser("seal").add_argument("binding")
    make = sub.add_parser("export")
    make.add_argument("--brief", required=True)
    make.add_argument("--itl", required=True, type=Path)
    make.add_argument("--out", required=True, type=Path)
    make.add_argument("--integration", action="store_true")
    make.add_argument("--java", action="store_true", help="reconstruct Java judgments for matched integration receipts")
    args = p.parse_args()
    root = args.root.resolve()
    try:
        if args.action == "list":
            for _, row in records(root):
                print(json.dumps({k: row.get(k) for k in ("binding", "controller", "stream", "generation",
                                                          "head", "selections", "throughUTC", "policy")}))
        elif args.action == "seal":
            path, = [p for p, r in records(root) if r["binding"] == args.binding]
            print(seal(root, path)["head"])
        else:
            print(export(root, args.brief, args.itl, args.out.absolute(), integration=args.integration, java=args.java))
    except ERRORS as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
