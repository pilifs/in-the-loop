"""The `sync.py sync` command."""
from __future__ import annotations

import time


def run(sync, args: list[str], publishing: bool = False, redact=None, render: bool = True):
    """Sync the sessions named, or else every session whose state (session_state) differs from the
    one recorded after it was last synced: one whose transcript grew, whose commits were described,
    rewritten or became immutable, whose note or generated files changed, or that went from open to
    ended. --all and --full sync every session, and so does a publish. With `render` off, as a commit
    calls it, only the manifests are written (see RENDERING); a session synced that way is rendered by
    the next sync that renders, whether or not it changed since."""
    src, full = sync.claude_project_dir(), sync.full_audit(args)
    named = [a for a in args if a not in ("--full", "--all")]
    every = full or publishing or "--all" in args
    paths = [sync.transcript_of(a) for a in named] if named else sync.session_transcripts()
    me = sync.running_session()
    if not named and (mine := sync.running_transcript(me, paths)) is not None:
        paths.append(mine)
    redact = redact or sync.Redactor()
    cache, states = sync.transcript_cache(redact, full), sync.sync_cache(redact, trusted=not every)
    if said := sync.literals_note(redact, states):
        print(said, flush=True)
    index, unchanged, synced = sync.commit_index(), 0, []
    with sync.journaled("sync", render=render):
        sync.publish_runs(redact)  # before the sessions: their summaries list the copies
        for p in paths:
            live = time.time() - p.stat().st_mtime < sync.LIVE_SECONDS
            sid = sync.sid_of(p)
            status, current = "open" if live else "ended", sync.current_here(sid, live, p, me)
            was = states.entries.get(sid) or {}
            if not named and not every and (was.get("rendered", True) or not render) and \
                    {k: v for k, v in was.items() if k != "rendered"} == sync.session_state(p, status, current, index):
                unchanged += 1
                sync.perf.count("sessions unchanged, not synced")
                continue
            state = sync.session_state(p, status, current, None)  # its sources, before they are read
            synced.append(p)
            described = sync._describes
            with sync.perf.phase("process"):
                m = sync.process(p, redact, status, live, current=current, publishing=publishing, cache=cache, render=render)
            if sync._describes != described:
                index = sync.commit_index()  # process described changes: their descriptions and ids are new
            else:
                sync.perf.count("commit index reused (nothing described)")
            if publishing:  # its manifest records git SHAs that a sync outside a publish leaves out
                states.entries.pop(sid, None)
            else:
                states.entries[sid] = {**sync.session_state(p, status, current, index), "sources": state["sources"],
                                       "rendered": render}
            s = m["stats"]
            print(f"{m['session_id']}  {s['turns']} turns  {s['tool_calls']} tools  log sha256:{m['log']['sha256'][:12]}… "
                  f"{m['log']['bytes']:,} B  commits: {len(m['commits'])}{'  (live)' if live else ''}")
        if unchanged:
            print(f"{unchanged} sessions unchanged since their last sync (--all syncs them anyway)")
        with sync.perf.phase("seal transcripts"):
            sync.seal_transcripts(synced)
            sync.seal_run_records()
        if render:
            with sync.perf.phase("metrics elsewhere"):
                here = {sync.sid_of(p) for p in sync.session_transcripts()}
                for sid in sync.end_idle_elsewhere(here):
                    print(f"{sid}  ended: idle for {sync.LIVE_SECONDS // 60} minutes, in another workspace's folder or none")
                sync.refresh_metrics(here, redact, states)
                sync.bound_metrics()
                sync.render_elsewhere(here, redact, states)
        sync.publish_runs(redact)  # again, for a session whose trace the loop above started
        if render:
            for sid in sorted({p.parent.parent.name for p in sync.TRACES.glob("*/runs/*.md")}):
                sync.splice_runs(sid)  # a session rendered above already lists its runs; one traced elsewhere does not
        cache.save()
        states.save()
        if render:
            with sync.perf.phase("index"):
                sync.write_index()  # once, after every session: it reads all their manifests
    return redact
