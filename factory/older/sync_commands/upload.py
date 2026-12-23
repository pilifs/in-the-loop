"""The `sync.py upload` command."""
from __future__ import annotations

from sync_interfaces import Services

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed
from measure import perf

import sys


def run(services: Services, include_at: bool=False, full: bool=False) -> int:
    from factory.landing.writer_workspace import configured
    if configured(services.repo.REPO):
        print("Public transfers on this line require a frozen promotion request. Use sync.py release --rev REV --queue.", file=sys.stderr)
        return 1
    try:
        services.traces.real_cdn("sync.py upload")  # a rehearsal publishes through its writer alone: an upload here would write URLs into manifests
    except RuntimeError as e:
        print(f"not uploaded: {e}", file=sys.stderr)
        return 1
    failed, redact = 0, services.state.Redactor()
    full = full or services.state.full_audit([])
    # @'s log can still be replaced; upload it only when @ is about to be frozen (include_at).
    at = services.repo.jj_commits("@")[0]["change_id"] if services.repo.has_jj() and not include_at else None
    manifests, todo = services.traces.all_manifests(), []
    for sid, m in manifests.items():
        if m.get("schema") != services.traces.SCHEMA:
            continue
        wanted = {sha for c in m.get("commits", []) if c["change_id"] != at for sha in services.traces.commit_logs(c)}
        wanted |= {s["log"]["sha256"] for s in m.get("subagents", [])}
        # A push also publishes each session's current log, which its committed manifest names: a session
        # that made no commit (one opened and left empty, say) would otherwise never be uploaded, and
        # check fails on every other machine, where the log is neither stored nor on the CDN.
        if include_at and m.get("log", {}).get("sha256"):
            wanted.add(m["log"]["sha256"])
        logs = m.setdefault("logs", {})
        todo += [(sid, sha) for sha in sorted(wanted)
                 if not logs.get(sha, {}).get("url") and not logs.get(sha, {}).get("withdrawn") and not services.traces.published_as(logs, sha)[1]]
    gone = services.traces.withdrawn_logs()
    # A withdrawal of the log a log was sealed again as stands for the log itself: sealed again it would be that log.
    again_gone = {(sid, sha) for sid, sha in todo if (new := services.traces.sealed_again(manifests[sid].get("logs"), sha))
                  and ((sid, new) in gone or (manifests[sid]["logs"].get(new) or {}).get("withdrawn"))}
    if kept_back := sorted((set(todo) & gone) | again_gone):
        # Withheld in another workspace of this machine, whose manifest is not this one's: the fact is what says so.
        print(f"{len(kept_back)} log(s) are on record as withdrawn on this machine and are not uploaded: "
              + ", ".join(f"{sid[:8]}/{sha[:12]}" for sid, sha in kept_back))
        todo = [pair for pair in todo if pair not in set(kept_back)]
    record = services.traces.UploadRecord()
    if interrupted := [f"{sid[:8]}/{sha[:12]}" for sid, sha in todo if record.state(sid, sha)]:
        print(f"{len(interrupted)} log(s) an earlier push started to upload are looked for on the CDN first: "
              + ", ".join(interrupted))
    jobs, puts = services.traces.upload_jobs()
    uploader = services.traces.Uploader(redact, services.state.ScanCache(redact, trusted=not full), services.state.CheckCache(redact, trusted=not full), record, puts)
    import promotion  # llm-dlc/tools/promotion.py: each publication is a fact, recorded when it is verified
    facts = []

    def served(sid: str, sha: str, url: str) -> None:
        if again := uploader.resealed.get((sid, sha)):
            # What went out is the log this one was sealed again as: the manifest names it beside the one the commits
            # name, which is never public, and both are facts (promotion.resealed).
            logs, named, sha = manifests[sid]["logs"], sha, again["sha256"]
            logs.setdefault(named, {})["resealed"] = sha
            logs[sha] = {**{k: again[k] for k in ("bytes", "lines", "gzip_bytes")}, "url": None, **(logs.get(sha) or {})}
            facts.append(services.traces.record_publication(sid, named, "resealed", **{"as": promotion.qualified(sha)},
                                                    restored=again["restored"], marked=again["marked"]))
        manifests[sid]["logs"].setdefault(sha, {})["url"] = url
        services.traces.save_manifest(sid, manifests[sid])
        facts.append(services.traces.record_publication(sid, sha, "public", url=url,
                                                verified_how="read back through the CDN and hashed"))
        perf.count("logs uploaded or found on the CDN")
        print(f"uploaded {url}")

    with perf.phase("upload"):
        pool = ThreadPoolExecutor(max_workers=jobs)
        running = {pool.submit(uploader, sid, sha): (sid, sha) for sid, sha in todo}
        try:
            for done in as_completed(running):
                sid, sha = running.pop(done)
                try:
                    url = done.result()
                except services.traces.UploadStopped:  # the interrupt that stopped it is raised by its own future
                    continue
                except (OSError, RuntimeError) as e:
                    print(f"ERROR {e}", file=sys.stderr)
                    failed += 1
                    continue
                served(sid, sha, url)
        finally:  # left early by an exception (Ctrl-C): start nothing new, keep what the CDN serves
            uploader.stopped.set()
            pool.shutdown(wait=True, cancel_futures=True)
            for done, (sid, sha) in running.items():
                if not done.cancelled() and done.exception() is None:
                    served(sid, sha, done.result())
    services.state.save_previewed(uploader.scans, uploader.checks)  # adds to what check keeps; drops nothing
    services.traces.seal_publications(facts)  # the copy of those facts that survives this machine
    for sid, m in manifests.items():
        if m.get("schema") == services.traces.SCHEMA:
            services.traces.save_manifest(sid, m)
    return 1 if failed else 0
