"""The `sync.py sync` command."""
from __future__ import annotations

from measure import perf

import time


def run(args: list[str], publishing: bool = False, redact=None, render: bool = True, *, LIVE_SECONDS, Redactor,
        TRACES, bound_metrics, claude_project_dir, commit_index, current_here, describe_count, end_idle_elsewhere,
        full_audit, journaled, literals_note, process, publish_runs, refresh_metrics, render_elsewhere,
        running_session, running_transcript, seal_run_records, seal_transcripts, session_state, session_transcripts,
        sid_of, splice_runs, sync_cache, transcript_cache, transcript_of, write_index):
    src, full = claude_project_dir(), full_audit(args)
    named = [a for a in args if a not in ("--full", "--all")]
    every = full or publishing or "--all" in args
    paths = [transcript_of(a) for a in named] if named else session_transcripts()
    me = running_session()
    if not named and (mine := running_transcript(me, paths)) is not None:
        paths.append(mine)
    redact = redact or Redactor()
    cache, states = transcript_cache(redact, full), sync_cache(redact, trusted=not every)
    if said := literals_note(redact, states):
        print(said, flush=True)
    index, unchanged, synced = commit_index(), 0, []
    with journaled("sync", render=render):
        publish_runs(redact)  # before the sessions: their summaries list the copies
        for p in paths:
            live = time.time() - p.stat().st_mtime < LIVE_SECONDS
            sid = sid_of(p)
            status, current = "open" if live else "ended", current_here(sid, live, p, me)
            was = states.entries.get(sid) or {}
            if not named and not every and (was.get("rendered", True) or not render) and \
                    {k: v for k, v in was.items() if k != "rendered"} == session_state(p, status, current, index):
                unchanged += 1
                perf.count("sessions unchanged, not synced")
                continue
            state = session_state(p, status, current, None)  # its sources, before they are read
            synced.append(p)
            described = describe_count()
            with perf.phase("process"):
                m = process(p, redact, status, live, current=current, publishing=publishing, cache=cache, render=render)
            if describe_count() != described:
                index = commit_index()  # process described changes: their descriptions and ids are new
            else:
                perf.count("commit index reused (nothing described)")
            if publishing:  # its manifest records git SHAs that a sync outside a publish leaves out
                states.entries.pop(sid, None)
            else:
                states.entries[sid] = {**session_state(p, status, current, index), "sources": state["sources"],
                                       "rendered": render}
            s = m["stats"]
            print(f"{m['session_id']}  {s['turns']} turns  {s['tool_calls']} tools  log sha256:{m['log']['sha256'][:12]}… "
                  f"{m['log']['bytes']:,} B  commits: {len(m['commits'])}{'  (live)' if live else ''}")
        if unchanged:
            print(f"{unchanged} sessions unchanged since their last sync (--all syncs them anyway)")
        with perf.phase("seal transcripts"):
            seal_transcripts(synced)
            seal_run_records()
        if render:
            with perf.phase("metrics elsewhere"):
                here = {sid_of(p) for p in session_transcripts()}
                for sid in end_idle_elsewhere(here):
                    print(f"{sid}  ended: idle for {LIVE_SECONDS // 60} minutes, in another workspace's folder or none")
                refresh_metrics(here, redact, states)
                bound_metrics()
                render_elsewhere(here, redact, states)
        publish_runs(redact)  # again, for a session whose trace the loop above started
        if render:
            for sid in sorted({p.parent.parent.name for p in TRACES.glob("*/runs/*.md")}):
                splice_runs(sid)  # a session rendered above already lists its runs; one traced elsewhere does not
        cache.save()
        states.save()
        if render:
            with perf.phase("index"):
                write_index()  # once, after every session: it reads all their manifests
    return redact
