"""The `sync.py sync` command."""
from __future__ import annotations

from sync_interfaces import Services

from measure import perf

import time


def run(services: Services, args: list[str], publishing: bool=False, redact=None, render: bool=True) -> None:
    src, full = services.traces.claude_project_dir(), services.state.full_audit(args)
    named = [a for a in args if a not in ("--full", "--all")]
    every = full or publishing or "--all" in args
    paths = [services.traces.transcript_of(a) for a in named] if named else services.traces.session_transcripts()
    me = services.state.running_session()
    if not named and (mine := services.traces.running_transcript(me, paths)) is not None:
        paths.append(mine)
    redact = redact or services.state.Redactor()
    cache, states = services.state.transcript_cache(redact, full), services.state.sync_cache(redact, trusted=not every)
    if said := services.state.literals_note(redact, states):
        print(said, flush=True)
    index, unchanged, synced = services.repo.commit_index(), 0, []
    with services.state.journaled("sync", render=render):
        services.traces.publish_runs(redact)  # before the sessions: their summaries list the copies
        for p in paths:
            live = time.time() - p.stat().st_mtime < services.state.LIVE_SECONDS
            sid = services.traces.sid_of(p)
            status, current = "open" if live else "ended", services.state.current_here(sid, live, p, me)
            was = states.entries.get(sid) or {}
            if not named and not every and (was.get("rendered", True) or not render) and \
                    {k: v for k, v in was.items() if k != "rendered"} == services.traces.session_state(p, status, current, index):
                unchanged += 1
                perf.count("sessions unchanged, not synced")
                continue
            state = services.traces.session_state(p, status, current, None)  # its sources, before they are read
            synced.append(p)
            described = services.repo.describe_count()
            with perf.phase("process"):
                m = services.traces.process(p, redact, status, live, current=current, publishing=publishing, cache=cache, render=render)
            if services.repo.describe_count() != described:
                index = services.repo.commit_index()  # process described changes: their descriptions and ids are new
            else:
                perf.count("commit index reused (nothing described)")
            if publishing:  # its manifest records git SHAs that a sync outside a publish leaves out
                states.entries.pop(sid, None)
            else:
                states.entries[sid] = {**services.traces.session_state(p, status, current, index), "sources": state["sources"],
                                       "rendered": render}
            s = m["stats"]
            print(f"{m['session_id']}  {s['turns']} turns  {s['tool_calls']} tools  log sha256:{m['log']['sha256'][:12]}… "
                  f"{m['log']['bytes']:,} B  commits: {len(m['commits'])}{'  (live)' if live else ''}")
        if unchanged:
            print(f"{unchanged} sessions unchanged since their last sync (--all syncs them anyway)")
        with perf.phase("seal transcripts"):
            services.traces.seal_transcripts(synced)
            services.traces.seal_run_records()
        if render:
            with perf.phase("metrics elsewhere"):
                here = {services.traces.sid_of(p) for p in services.traces.session_transcripts()}
                for sid in services.traces.end_idle_elsewhere(here):
                    print(f"{sid}  ended: idle for {services.state.LIVE_SECONDS // 60} minutes, in another workspace's folder or none")
                services.traces.refresh_metrics(here, redact, states)
                services.traces.bound_metrics()
                services.traces.render_elsewhere(here, redact, states)
        services.traces.publish_runs(redact)  # again, for a session whose trace the loop above started
        if render:
            for sid in sorted({p.parent.parent.name for p in services.traces.TRACES.glob("*/runs/*.md")}):
                services.traces.splice_runs(sid)  # a session rendered above already lists its runs; one traced elsewhere does not
        cache.save()
        states.save()
        if render:
            with perf.phase("index"):
                services.traces.write_index()  # once, after every session: it reads all their manifests
    return redact
