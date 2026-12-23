"""Bring a stopped private preparation forward without rewriting its controller or job ownership."""
from __future__ import annotations

import re
import subprocess

from factory.landing.commit_writer import LINE, full_sha
from factory.briefs import early_setup as early
import managed_recording
from factory.briefs import queue_state
from factory.briefs.queue_settings import Problem
import run_common
from factory.briefs import run_record
from factory.landing import writer_ledger
from factory.landing import writer_workspace


def require(ok, why):
    if not ok:
        raise Problem(why)


def receipt(root, p):
    require(re.fullmatch("[0-9a-f]{32}", p["generation"]), "invalid preparation generation")
    return managed_recording.home(root) / "upgrades" / (p["generation"] + ".json")


def evidence_base(root, p, head):
    """Only setup records contributed by the worker belong in its ready receipt."""
    path = receipt(root, p)
    if not path.exists():
        return p["base"]
    doc = managed_recording.read(path)
    require(doc["run"] == p["run"] and doc["base"] == p["base"], "upgrade receipt mismatch")
    host = writer_workspace.configured(root)
    require(host, "cannot verify the preparation upgrade")
    if host.ancestor(doc["candidate"], head):
        require(host.ancestor(doc["line"], doc["candidate"]), "unverified preparation baseline")
        return doc["line"]
    require(host.ancestor(doc["previous"], head) and host.ancestor(doc["previousBase"], head),
            "the worker no longer descends from its recovery head")
    return doc["previousBase"]


def paths(host, before, after):
    raw = host.call("diff", "--name-only", "--no-renames", "-z", before, after)
    return set(filter(None, raw.decode().split("\0")))


def check_files(host, base, private, line, page):
    require(host.ancestor(base, private) and host.ancestor(base, line), "the preparation lost its parent")
    changed = paths(host, base, private)
    allowed = ("verification/jobs/", "verification/batches/", "verification/readiness/",
               "verification/setups/", "llm-dlc/traces/")
    other = sorted(name for name in changed if name != page and not name.startswith(allowed))
    require(not other, f"review non-setup changes first: {other[:5]}")
    # Never resolve competing setup changes, even when a textual merge might succeed.
    conflicts = changed & paths(host, base, line) & paths(host, private, line)
    require(not conflicts, f"competing setup inputs: {sorted(conflicts)[:5]}")
    # A symlink's blob is its target name, not the worker code.
    raw = host.call("--literal-pathspecs", "ls-tree", "-z", line, "--", *managed_recording.WORKER_SOURCES)
    blobs = {}
    for row in filter(None, raw.split(b"\0")):
        meta, path = row.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if kind == "blob" and mode in ("100644", "100755"):
            blobs[path] = oid
    missing = managed_recording.missing_tools(
        lambda rel: host.call("cat-file", "blob", blobs[rel]) if rel in blobs else b"")
    require(not missing, "integration revision does not carry the managed recording protocol: " + ", ".join(missing))
    return changed


def check_candidate(host, private, line, candidate, owned):
    require(host.ancestor(private, candidate) and host.ancestor(line, candidate),
            "the candidate does not retain both histories")
    require(not (owned & paths(host, private, candidate)), "a private setup file changed in the candidate")
    require(not (paths(host, line, candidate) - owned), "the merge introduced unreviewed changes")


def clean_head(folder, *, snapshot):
    # At preview also inspect unsnapshotted Git worktree changes without
    # asking jj to update the workspace. Selection takes a fresh jj snapshot.
    if not snapshot:
        check = subprocess.run(["git", "--no-optional-locks", "status", "--porcelain", "--untracked-files=normal"],
                               cwd=folder, capture_output=True, timeout=45)
        require(not check.returncode and not check.stdout, "the setup worktree is dirty or unreadable")
    row = writer_workspace.jj(folder, "log", "--no-graph", "-r", "@", "-T",
                              'if(empty && !conflict, commit_id ++ " " ++ parents.map(|p| p.commit_id()).join(" "))',
                              snapshot=snapshot)
    require(len(row.split()) == 2, "expected a clean, single-parent private head")
    return tuple(map(full_sha, row.split()))


def stopped(api, root, data, name, *, preview):
    entry = next((e for e in data["entries"] if e["name"] == name), None)
    p = (entry or {}).get("preparation") or {}
    require(p.get("state") in ("stopped", "waiting", "blocked") and not p.get("draining")
            and entry["state"] == "queued" and not entry["runs"] and not entry["done"]
            and early.enabled(entry) and not entry.get("deadLetter"), "expected a stopped, unadopted early setup")
    require(early.permit(p) not in sum(early.permits(data), []), "pause or revoke the preparation permit first")
    require(early.inputs(root, data, entry) == p["input"], "the registered setup inputs changed")
    run = run_record.Run(root, p["run"])
    info, folder = run.read(), run.folder.resolve()
    require(api.run_state(root, p["run"]) == "stopped" and info.get("session") and not info.get("landed")
            and info.get("workspace") == p["workspace"] and early.owns(info.get("queue", {}).get("earlySetup"), p)
            and info["queue"].get("entry") == name and info["queue"].get("phase") == "setup"
            and info.get("startRevision") == p["base"] and (info.get("loop") or {}).get("ended")
            and run_common.workspaces(root).get(p["workspace"]) == folder,
            "controller, stopped leg or private workspace identity changed")
    require(early.inputs(folder, data, entry) == p["input"], "private setup inputs changed")
    host = writer_workspace.configured(root)
    require(host and host.mode()["mode"] == "active", "expected an active integration writer")
    with (writer_ledger.snapshot(host) if preview else host.ledger()) as ledger:
        command = ledger.selected("run/" + run.name)["command"]
        require(command and command == info.get("launchIntent") and ledger.command(command)["state"] == "completed",
                "confirm the exact completed controller launch before upgrading")
    if preview:
        status = run_common.view(root)
        require(status and status.get("idle") is not None, "verify outstanding jobs before upgrading")
        active = [j["id"] for j in status["jobs"] if (j.get("labels") or {}).get("proof-producer") == [run.name]
                  and j["state"] in ("running", "finished")]
        require(not active, f"wait for running or uncollected jobs: {active[:3]}")
    return entry, p, run, info, host


def plan(api, root, name, *, rollback=False, preview=True):
    data = api.read(root)
    entry, p, run, info, host = stopped(api, root, data, name, preview=preview)
    folder = run.folder
    wc, head = clean_head(folder, snapshot=not preview)
    line = full_sha(host.ref(LINE))
    require(api.line(root) == line, "integration checkout has not reached the writer line")
    base = evidence_base(root, p, head)
    page = api.single_run.setup_record(entry["copy"])
    require((info.get("setup") or {}).get("record") == page, "different registered setup page")
    prior = receipt(root, p)
    identity = dict(name=name, run=p["run"], workspace=p["workspace"], generation=p["generation"],
                    base=p["base"], input=p["input"], launch=info["launchIntent"], legs=len(info["legs"]),
                    session=queue_state.digest(info["session"]))
    if rollback:
        require(prior.is_file(), "no private upgrade to restore")
        old = managed_recording.read(prior)
        require(all(old[k] == v for k, v in identity.items()) and old["candidate"] == head,
                "the upgraded head or leg has changed. Preserve the newer work")
        target = old["previous"]
        require(host.ancestor(target, head), "recovery revision does not belong to this head")
        owned = paths(host, old["previousBase"], target)
    else:
        require(not host.ancestor(line, head), "the preparation already contains this integration revision")
        owned = check_files(host, base, head, line, page)
        target = line
    details = dict(**identity, line=line, previousBase=base, previous=head, workingCopy=wc, target=target,
                   files=len(owned), jobs=sum(n.startswith("verification/jobs/") for n in owned),
                   missing=managed_recording.capabilities(folder), action="rollback" if rollback else "upgrade")
    return dict(**details, confirm=queue_state.digest(details)), host, run, owned


def switch(folder, wc, target, *, rollback=False):
    # The revset ceases to identify a destination if jj snapshots any
    # concurrent edit. Never rewrite the producer or use update-stale.
    relation = "parents" if rollback else "children"
    writer_workspace.jj(folder, "new", f"{target} & {relation}(parents(@ & {wc}))", snapshot=True)
    require(clean_head(folder, snapshot=True)[1] == target, "check the interrupted selection before continuing")


def command(api, root, args):
    name = args.upgrade or args.rollback_upgrade
    rollback = bool(args.rollback_upgrade)
    if not args.preview:
        api.person_or_watcher("upgrading a private preparation")
        require(root.resolve() == api.watcher_root(root), "use the integration checkout for an upgrade")
    home = api.watcher_root(root)
    details, host, run, owned = plan(api, home, name, rollback=rollback)
    if args.preview:
        return details
    require(args.confirm == details["confirm"], "preview the current upgrade and supply its exact --confirm digest")
    target = details["target"]
    if not rollback:
        # Retain the last verified cut even for an interrupted continuation.
        import recording_archive
        recording_archive.preserve(home, run.folder)
        target = writer_workspace.merge_candidate(home, details["previous"], details["line"],
                         [f"Continue private setup of {name} with the current factory"])
        check_candidate(host, details["previous"], details["line"], target, owned)
    with api.handover_lock(home), api.queue_lock(home, "checking a stopped private preparation"), host.lock():
        current, _, active, _ = plan(api, home, name, rollback=rollback, preview=False)
        require(details == current and active.folder == run.folder, "setup changed after preview")
        path = receipt(home, details)
        if not rollback:
            managed_recording.write(path, dict(**details, candidate=target))
        switch(run.folder, details["workingCopy"], target, rollback=rollback)
        require(rollback or not managed_recording.capabilities(run.folder), "worker protocol check failed after selection")
    return dict(**details, selected=target, recovery=str(path))
