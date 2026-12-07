"""The `sync.py review` command."""
from __future__ import annotations

import sys
import time


def run(sync, args: list[str]) -> int:
    """List open findings, masked, or record some as false positives. Listing is open to anyone.
    Accepting is a person's decision, so it shows the real value and asks for it to be confirmed
    at a terminal; an agent is sent back to ask. With `--checkpoint REV` the findings are those a checkpoint of REV
    is refused for (checkpoint.reviewable): only values new to the remote's develop and main, worked out again for
    an acceptance, never one of a kind that is never waived, and never a refusal of another sort."""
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
        import checkpoint  # llm-dlc/tools/checkpoint.py
        try:
            rows, other = checkpoint.reviewable(sync, None, rev)  # under the decisions REV itself holds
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
        found = sync.open_findings(sync.Redactor(), full=bool(args))
        proposed = sync.load_allowlist()
        for fid, f in sorted(found.items(), key=lambda kv: (kv[1]["level"], kv[1]["kind"])):
            print(f"{fid[:8]}  {f['level']:5}  {f['kind']}  ×{f['count']}  {sync.shown_mask(f)}  in {', '.join(sorted(f['where']))}"
                  + ("  (proposed for the allow list)" if fid in proposed else ""))
        print(f"{len(found)} open finding(s)")
        return 0
    if args[0] == "show" and len(args) == 2:
        return sync.show_finding(args[1])
    import delegation  # withhold, mask, escalate, close (delegation.py)
    if (status := delegation.cmd_review(sync, args)) is not None:
        return status
    ids = args[1:args.index("--reason")] if "--reason" in args else []
    reason = " ".join(args[args.index("--reason") + 1:]).strip() if "--reason" in args else ""
    if args[0] != "accept" or not ids or not reason:
        print("usage: sync.py review [show ID | accept ID... [--checkpoint REV] --reason TEXT | --checkpoint REV | "
              "withhold SESSION SHA256 --reason TEXT | mask ID... --reason TEXT | escalate ID... --reason TEXT | "
              "close ESCALATION --reason TEXT]", file=sys.stderr)
        return 2
    if not sync.person_at_terminal():
        print("refused: a person must accept findings, from their own terminal. Ask them to run this command.",
              file=sys.stderr)
        return 1
    if rev is not None:
        import checkpoint  # llm-dlc/tools/checkpoint.py: the findings are worked out again for REV as it is now
        try:
            found = checkpoint.reviewable(sync, None, rev)[0]
        except (ValueError, RuntimeError) as e:
            print(f"cannot review a checkpoint of {rev}: {e}", file=sys.stderr)
            return 1
    else:
        found = sync.open_findings(sync.Redactor(), values=True)
    chosen = {}
    for prefix in ids:
        matches = [fid for fid in found if fid.startswith(prefix)]
        if len(matches) != 1 or found[matches[0]]["kind"] in sync.NEVER_REVIEWED:
            print(f"cannot accept {prefix}: it matches {len(matches)} open finding(s), or its kind can never be waived",
                  file=sys.stderr)
            return 1
        chosen[matches[0]] = found[matches[0]]
    for fid, f in chosen.items():
        print(f"{fid[:8]}  {f['kind']}  ×{f['count']}  in {', '.join(sorted(f['where']))}\n    {f['value']}")
    if input(f"Reason: {reason}\nType \"{sync.CONFIRMATION}\" to record {len(chosen)} finding(s): ").strip() != sync.CONFIRMATION:
        print("nothing recorded")
        return 1
    reviewed = sync.load_reviewed()
    who = sync._cmd("git", "config", "--get", "user.name") or "maintainer"
    for fid, f in chosen.items():
        reviewed[fid] = {"kind": f["kind"], "masked": sync._mask(f["value"]), "reason": reason, "authorized_by": who,
                         "date": time.strftime("%Y-%m-%d")}
    sync.save_reviewed(reviewed)
    sync.record_decisions(sync.REVIEWED.name, {fid: reviewed[fid] for fid in chosen})
    print(f"recorded {len(chosen)} finding(s) in {sync.REVIEWED.relative_to(sync.REPO)}; commit it to publish the decision"
          + ("" if rev is None else f". A checkpoint applies the decisions of the commit it pushes: commit this on the line of {rev} "
                                    "and checkpoint that commit"))
    return 0
