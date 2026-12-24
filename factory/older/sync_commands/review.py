"""The `sync.py review` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys
import time


def run(services: Services, args: list[str]) -> int:
    rev = None
    head = args[:args.index("--reason")] if "--reason" in args else args
    if "--checkpoint" in head:
        at = args.index("--checkpoint")
        if at + 1 >= len(head) or args[at + 1].startswith("--"):
            print("usage: sync.py review --checkpoint REV | sync.py review accept ID... --checkpoint REV --reason TEXT",
                  file=sys.stderr)
            return 2
        rev, args = args[at + 1], args[:at] + args[at + 2:]
    if rev is not None and args == []:
        try:
            rows, other = services.decisions.checkpoint_review(None, rev)  # under the decisions REV itself holds
        except (ValueError, RuntimeError) as e:
            print(f"cannot review a checkpoint of {rev}: {e}", file=sys.stderr)
            return 1
        for fid, f in sorted(rows.items(), key=lambda kv: (kv[1]["kind"], kv[0])):
            print(f"{fid[:8]}  {f['kind']}  ×{f['count']}  {f['masked']}  in {', '.join(sorted(f['where']))}")
        print(f"{len(rows)} value(s) new to the remote that a person may accept for a checkpoint of {rev}"
              + (f"; {len(other)} refusal(s) no acceptance clears:" if other else ""))
        for p in other:
            print(f"  {p}")
        return 0
    if args in ([], ["--full"]):
        found = services.decisions.open_findings(services.state.Redactor(), full=bool(args))
        proposed = services.decisions.load_allowlist()
        for fid, f in sorted(found.items(), key=lambda kv: (kv[1]["level"], kv[1]["kind"])):
            print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {services.decisions.shown_mask(f)}  in {', '.join(sorted(f['where']))}"
                  + ("  (proposed for the allow list)" if fid in proposed else ""))
        print(f"{len(found)} open finding(s)")
        return 0
    if args[0] == "show" and len(args) == 2:
        return services.decisions.show_finding(args[1])
    if (status := services.decisions.delegated_review(args)) is not None:
        return status
    # Split again after removing --checkpoint. A flag in the reason is
    # literal text and cannot authorize printing a value (VF-077).
    options, reason = services.decisions.split_reason(args)
    show = "--show-values" in options
    words = [a for a in options if a != "--show-values"]
    ids = words[1:]
    if words[:1] != ["accept"] or not ids or not reason:
        print("usage: sync.py review [show ID | accept ID... [--checkpoint REV] [--show-values] --reason TEXT | --checkpoint REV | "
              "withhold SESSION SHA256 --reason TEXT | mask ID... --reason TEXT | escalate ID... --reason TEXT | "
              "close ESCALATION --reason TEXT]", file=sys.stderr)
        return 2
    if not services.state.person_at_terminal():
        print("refused: a person must accept findings, from their own terminal. Ask them to run this command.",
              file=sys.stderr)
        return 1
    if rev is not None:
        try:
            found = services.decisions.checkpoint_review(None, rev)[0]
        except (ValueError, RuntimeError) as e:
            print(f"cannot review a checkpoint of {rev}: {e}", file=sys.stderr)
            return 1
    else:
        found = services.decisions.open_findings(services.state.Redactor(), values=True)
    chosen = {}
    for prefix in ids:
        matches = [fid for fid in found if fid.startswith(prefix)]
        if len(matches) != 1 or found[matches[0]]["kind"] in services.decisions.NEVER_REVIEWED:
            print(f"cannot accept {prefix}: it matches {len(matches)} open finding(s), or its kind can never be waived",
                  file=sys.stderr)
            return 1
        if found[matches[0]].get("level") == "redacted":  # accepted, it would stay in later logs with nobody having approved it
            print(f"cannot accept {prefix}: the logs hold a marker in its place, so nothing waits for a decision. To have the value "
                  "itself in later logs, use `sync.py allow propose` and `allow approve`", file=sys.stderr)
            return 1
        chosen[matches[0]] = found[matches[0]]
    for fid, f in chosen.items():
        print(f"{fid[:8]}  {f['kind']}  ×{f['count']}  in {', '.join(sorted(f['where']))}\n    "
              + (f["value"] if show else services.state.mask(f["value"])))
    if not show:
        print("The values are masked. --show-values prints them, for a terminal that no agent reads.")
    if input(f"Reason: {reason}\nType \"{services.state.CONFIRMATION}\" to record {len(chosen)} finding(s): ").strip() != services.state.CONFIRMATION:
        print("nothing recorded")
        return 1
    reviewed = services.decisions.load_reviewed()
    who = services.state.run_command("git", "config", "--get", "user.name") or "maintainer"
    for fid, f in chosen.items():
        reviewed[fid] = {"kind": f["kind"], "masked": services.state.mask(f["value"]), "reason": reason, "authorized_by": who,
                         "date": time.strftime("%Y-%m-%d")}
    names = services.decisions.save_reviewed(reviewed)
    services.decisions.record_decisions(services.decisions.REVIEWED.name, {fid: reviewed[fid] for fid in chosen})
    print(f"recorded {len(chosen)} finding(s) in {services.decisions.REVIEWED.relative_to(services.repo.REPO)}")
    if rev is not None or not services.repo.has_jj():
        print("commit it to publish the decision" + ("" if rev is None else f". A checkpoint applies the decisions of the commit it pushes: "
                                                     f"commit this on the line of {rev} and checkpoint that commit"))
        return 0
    # The message is published, so it names each finding by its id and kind, never by its value.
    ids = [names[fid][:8] for fid in chosen]  # as the file names them, which is published too
    return services.decisions.commit_decision(
        f"Reviewed findings: {who} accepted {', '.join(ids[:8])}" + (f" and {len(ids) - 8} more" if len(ids) > 8 else ""),
        f"{who} accepted {len(chosen)} finding(s) as harmless at their terminal with sync.py review accept; the command committed the decision "
        f"itself. Reason: {reason}\n\n" + "\n".join(f"{name}  {f['kind']}" for name, f in list(zip(ids, chosen.values()))[:50]),
        services.decisions.REVIEWED)
