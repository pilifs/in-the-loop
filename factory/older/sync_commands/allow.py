"""The `sync.py allow` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys
import time


def run(services: Services, args: list[str]) -> int:
    entries = services.decisions.load_allowlist()
    if not args:
        for fid, e in sorted(entries.items(), key=lambda kv: (kv[1]["status"], kv[1]["kind"])):
            shown = e["value"] if e["status"] == "approved" else e.get("masked", "")
            print(f"{fid[:8]}  {e['status']:8}  {e['kind']}  {shown}  ({e['reason']}; {e['proposed_by']}"
                  + (f", approved by {e['authorized_by']}" if e["status"] == "approved" else "") + ")")
        waiting = sum(e["status"] == "proposed" for e in entries.values())
        print(f"{len(entries) - waiting} approved, {waiting} proposed"
              + ("; a person approves with: python3 llm-dlc/tools/sync.py allow approve" if waiting else ""))
        return 0
    cmd, rest = args[0], args[1:]
    if cmd == "propose":
        # A proposal is committed by the command that makes it, as an approval is (commit_allowlist). On 2026-11-27 a
        # setup agent's separate `sync.py commit --only llm-dlc/allowlist.json` of its proposal was denied by its
        # client's permission check, and the uncommitted file kept its run from landing until the user committed it.
        # --no-commit leaves it in @, for a caller that commits it with other work.
        commit = "--no-commit" not in rest
        rest = [a for a in rest if a != "--no-commit"]
        ids, reason = services.decisions.split_reason(rest)
        if not ids or not reason:
            print("usage: sync.py allow propose ID... --reason TEXT [--no-commit]", file=sys.stderr)
            return 2
        cache = services.decisions.load_findings_cache()
        done, missing = services.decisions.resolve(ids, cache)
        if missing:  # not seen by the last scan: scan once
            cache = {fid: {**f, "where": sorted(f["where"])} for fid, f in services.decisions.open_findings(services.state.Redactor(), values=True).items()}
            done, missing = services.decisions.resolve(ids, cache)
        if missing:
            print(f"cannot propose {', '.join(missing)}: no single finding has that id", file=sys.stderr)
            return 1
        redact = services.state.Redactor()
        if not services.state.finding_key_kept():
            print("cannot propose: this machine's key of the finding ids could not be read or made (the hook log says why), and a "
                  "proposal named under a key that ends with this command would name nothing", file=sys.stderr)
            return 1
        for prefix, fid in done.items():
            f = cache[fid]
            if problem := services.decisions.value_problem(f["kind"], f["value"], redact):
                print(f"cannot propose {prefix}: {problem}", file=sys.stderr)
                return 1
        for fid in done.values():
            # A proposal names its finding by the keyed id and says its kind: no value, and since policy 10 no masked
            # value either. The list is published, and the first and last characters with the length narrow what an
            # address or a name can be.
            if entries.get(fid, {}).get("status") != "approved":
                entries[fid] = {"kind": cache[fid]["kind"], "status": "proposed",
                                "reason": reason, "proposed_by": services.state.who(), "proposed_on": time.strftime("%Y-%m-%d")}
        services.decisions.save_allowlist(entries)
        print(f"proposed {len(done)} entr{'y' if len(done) == 1 else 'ies'} in {services.decisions.ALLOWLIST.relative_to(services.repo.REPO)}. Nothing waits "
              f"for them: each value stays redacted until a person runs: python3 llm-dlc/tools/sync.py allow approve")
        if commit and services.repo.has_jj():
            return services.decisions.commit_allowlist({fid: entries[fid] for fid in done.values()}, services.state.who(), "with sync.py allow propose",
                                    verb="proposed")
        return 0
    if cmd == "drop":
        done, missing = services.decisions.resolve(rest, entries)
        if not rest or missing:
            print(f"usage: sync.py allow drop ID...; no single entry for {', '.join(missing)}", file=sys.stderr)
            return 1
        for fid in done.values():
            del entries[fid]
        services.decisions.save_allowlist(entries)
        print(f"dropped {len(done)} entr{'y' if len(done) == 1 else 'ies'}")
        return 0
    if cmd == "rekey":
        return services.decisions.rekey_allowlist(rest) or services.decisions.rekey_reviewed(rest)
    if cmd not in ("approve", "add", "vouch"):
        print(services.operations.usage_text)
        return 2
    no_commit, show = "--no-commit" in rest, "--show-values" in rest
    rest = [a for a in rest if a not in ("--no-commit", "--show-values")]
    if not services.state.person_at_terminal():
        print("refused: a person must approve the allow list, from their own terminal. Ask them to run this command "
              "(where they delegated it, the run's watcher has `sync.py delegate approve`).", file=sys.stderr)
        return 1
    if cmd == "vouch":
        # A decision that is in a file with no record of who took it (see unrecorded_decisions): a person who did
        # take it says so here, and nothing in the files changes.
        missing = services.decisions.unrecorded_decisions()
        if not missing:
            print("every decision in the allow list and the reviewed findings is published or recorded as a person's")
            return 0
        for name, found in missing.items():
            for fid, e in sorted(found.items()):
                print(f"{name}  {fid[:8]}  {e.get('kind')}  {e.get('masked') or ''}  ({e.get('reason')}; {e.get('authorized_by')})")
        count = sum(len(found) for found in missing.values())
        if input(f"Type \"{services.state.CONFIRMATION}\" to say that a person took these {count} decision(s): ").strip() != services.state.CONFIRMATION:
            print("nothing recorded")
            return 1
        for name, found in missing.items():
            services.decisions.record_decisions(name, found)
        print(f"recorded {count} decision(s) as a person's, on this machine")
        return 0
    redact, today, who = services.state.Redactor(), time.strftime("%Y-%m-%d"), services.state.run_command("git", "config", "--get", "user.name") or "maintainer"
    renamed: dict[str, str] = {}
    if not services.state.finding_key_kept():
        print("refused: this machine's key of the finding ids could not be read or made (the hook log says why), and an entry "
              "named under a key that ends with this command would be named wrongly: nothing was recorded", file=sys.stderr)
        return 1
    if cmd == "add":
        values, reason = services.decisions.split_reason(rest)
        kind = values[values.index("--kind") + 1] if "--kind" in values[:-1] else ""
        values = [v for i, v in enumerate(values) if v != "--kind" and (i == 0 or values[i - 1] != "--kind")]
        if len(values) != 1 or not kind or not reason:
            print("usage: sync.py allow add VALUE --kind KIND --reason TEXT", file=sys.stderr)
            return 2
        if problem := services.decisions.value_problem(kind, values[0], redact):
            print(f"cannot allow it: {problem}", file=sys.stderr)
            return 1
        fid = services.state.finding_id(kind, values[0])
        chosen = {fid: {"kind": kind, "masked": services.state.mask(values[0]), "reason": reason, "proposed_by": who,
                        "proposed_on": today, "value": values[0]}}
        print(f"{fid[:8]}  {kind}\n    {values[0]}")
    else:
        proposed = {fid: e for fid, e in entries.items() if e["status"] == "proposed"}
        done, missing = services.decisions.resolve(rest, proposed) if rest else ({fid: fid for fid in proposed}, [])
        if missing:
            print(f"no single proposal for {', '.join(missing)}", file=sys.stderr)
            return 1
        if not done:
            print("nothing proposed")
            return 0
        cache = services.decisions.load_findings_cache()
        if any(fid not in cache for fid in done.values()):
            print("some values are not known from the last scan; scanning…")
            cache |= {fid: {**f, "where": sorted(f["where"])} for fid, f in services.decisions.open_findings(redact, values=True).items()}
        chosen = {}
        # A proposal made before policy 10 is named by the plain hash of its kind and value, and this machine's record
        # may hold the value under that name or under the keyed one a later scan gave it.
        by_plain = {services.state.unkeyed_id(f["kind"], f["value"]): f for f in cache.values() if isinstance(f.get("value"), str) and f.get("kind")}
        for fid in done.values():
            e = proposed[fid]
            f = cache.get(fid) or by_plain.get(fid)
            if f is None:
                print(f"{fid[:8]}  {e['kind']}  no longer found anywhere; left as proposed (drop it with `allow drop`)")
                continue
            keyed = services.state.finding_id(e["kind"], f["value"])
            problem = ("the cached value does not match the id" if fid not in (keyed, services.state.unkeyed_id(e["kind"], f["value"]))
                       else services.decisions.value_problem(e["kind"], f["value"], redact))
            if problem:
                print(f"{fid[:8]}  {e['kind']}  cannot be approved: {problem}")
                continue
            print(f"{fid[:8]}  {e['kind']}  ×{f['count']}  in {', '.join(f['where'])}  ({e['reason']}; {e['proposed_by']})"
                  f"\n    {f['value'] if show else services.state.mask(f['value'])}")
            renamed[keyed] = fid  # the approved entry is named under this machine's key, whatever named the proposal
            chosen[keyed] = {**{k: v for k, v in e.items() if k != "masked"}, "value": f["value"]}
        if not chosen:
            return 1
        if not show:  # a real value belongs in a terminal that no agent reads (VF-077; the user, 2026-11-27)
            print("The values are masked. --show-values prints them, for a terminal that no agent reads.")
    if input(f"Type \"{services.state.CONFIRMATION}\" to allow {len(chosen)} value(s): ").strip() != services.state.CONFIRMATION:
        print("nothing recorded")
        return 1
    for fid, e in chosen.items():
        if renamed.get(fid, fid) != fid:
            entries.pop(renamed[fid], None)
        entries[fid] = {**e, "status": "approved", "authorized_by": who, "approved_on": today}
    services.decisions.save_allowlist(entries)
    services.decisions.record_decisions(services.decisions.ALLOWLIST.name, {fid: entries[fid] for fid in chosen})
    print(f"allowed {len(chosen)} value(s) in {services.decisions.ALLOWLIST.relative_to(services.repo.REPO)}. Nothing needs rescanning: a log made from now "
          "on keeps these values as found, a log not uploaded yet is sealed again with them put back before its upload, "
          "and a log already published stays as it is.")
    if no_commit or not services.repo.has_jj():
        print("commit it to publish the decision")
        return 0
    return services.decisions.commit_allowlist(chosen, who)
