"""One foreground review of a private packet. The signer receives only the bytes shown."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from functools import partial
import shutil
import unicodedata

from factory.base.problem import Problem
from factory.rules.pair_dispatch import MESSAGE, canonical, identity, mentions_direct_channel, require
from factory.services import dispatch_signing
from factory.services.dispatch_files import read_file

def quoted(text):
    """Indent every line, including a trailing blank one. Do not let the body impersonate the prompt."""
    budget = max(1, shutil.get_terminal_size().columns - 6)
    output = []
    for line in text.split("\n"):
        start = width = space = at_space = 0
        prefix = "  | "
        for i, char in enumerate(line):
            size = 2 if unicodedata.east_asian_width(char) in ("W", "F", "A") else 1
            if i > start and width + size > budget:
                end = space if space > start else i
                output.append(prefix + line[start:end])
                width = width - at_space if space > start else 0
                start, prefix = end, "  + "
            width += size
            if char == " ":
                space, at_space = i + 1, width
        output.append(prefix + line[start:])
    return "\n".join(output)


def audience(doc):
    groups = doc["packet"]["sections"]
    names = doc["packet"]["seats"]
    outside = sorted({n for group in groups for n in group["members"]} - set(names))
    rows = ["Proposed recipients by section"]
    for i, group in enumerate(groups, 1):
        selected = [n for n in group["members"] if n in names]
        if selected:
            rows.append(f"  {i:2}  " + "  ".join(selected))
    if outside:
        rows.append("Outside the proposed audience · " + ", ".join(outside))
    return rows


def preview(doc, manifest, sender, *, dispatch=None):
    from factory.services.pair_dispatch import intake
    gate = intake(dispatch)
    expires = datetime.fromtimestamp(manifest["expires"], timezone.utc).isoformat()
    keep = {s["name"] for s in manifest["recipients"]}
    removed = [s for s in doc["packet"]["seats"] if s not in keep]
    edited = " · edited by operator" if manifest["edited"] else ""
    lines = [f"Review · {len(keep)} selected · {len(removed)} excluded · expires {expires}",
             f"Drafted by {manifest['author']}{edited} · signer {sender}",
             "Message only · no landing, push, publication or permissions"]
    if removed:
        lines.append("Excluded · " + ", ".join(removed))
    for seat in manifest["recipients"]:
        lines.append(f"  {seat['name']}  {seat['role']}  {seat['team']}/{seat['round']}  "
                     f"{seat['client']} via {seat['route']}  session {seat['owner'][:12]}")
    lines.extend(["Message", quoted(manifest["message"]), "Everybody", quoted(manifest["everybody"])])
    for group in manifest["sections"]:
        members = group["members"]
        full = next(s["members"] for s in doc["packet"]["sections"] if members[0] in s["members"])
        suffix = " · partial group" if full != members else ""
        lines.append(" / ".join(members) + suffix)
        if "after" in group:
            from factory.services.dispatch_line import review as conditions
            require(dispatch is not None, "landing information unavailable")
            lines.extend(conditions(dispatch, group))
        lines.append(quoted(group["text"]))
        if gate:
            lines.extend(gate.contents(doc, members[0]))
    return lines


def choose(doc, words):
    groups = doc["packet"]["sections"]
    names = set(doc["packet"]["seats"])
    exclude = set()
    for word in words.split():
        if word.startswith("#") and word[1:].isascii() and word[1:].isdigit() and len(word) <= 4:
            position = int(word[1:])
            require(1 <= position <= len(groups), "unknown group")
            exclude.update(names.intersection(groups[position-1]["members"]))
        else:
            require(word in names, "unknown recipient")
            exclude.add(word)
    return exclude


def review(dispatch, draft, sign, *, ask=input, show=print):
    """Approve the final selection once. No answer, partial answer or stale answer releases it."""
    if not dispatch.verifier.rehearsal:
        dispatch_signing.terminal()
    doc = dispatch.proposal(identity(draft))
    from factory.services.pair_dispatch import intake
    if gate := intake(dispatch):
        gate.validate(doc, "draft")
    show("\n".join(audience(doc)))
    show("Proposed message\n" + quoted(doc["packet"]["message"]))
    omit = choose(doc, ask("Exclude #group or individual names, separated by spaces [none] > "))
    path = ask("Replacement message file [keep] > ")
    try:
        edit = read_file(path, MESSAGE).decode("utf-8") if path else None
    except UnicodeDecodeError:
        raise Problem("the replacement message must be UTF-8") from None
    minutes = ask("Minutes until expiry [480] > ") or "480"
    require(minutes.isascii() and minutes.isdigit() and len(minutes) <= 4 and 1 <= int(minutes) <= 1440,
            "enter 1 to 1440 minutes")
    expires = int(dispatch.clock()) + 60 * int(minutes)
    manifest = dispatch.review(draft, expires, exclude=omit, edit=edit)
    payload = canonical(manifest)
    lines = preview(doc, manifest, dispatch.verifier.sender, dispatch=dispatch)
    if mentions_direct_channel(manifest):
        lines.append("Check the wording. Landing, push and permission decisions require the direct channel.")
    show("\n".join([*lines, lines[0]]))
    phrase = f"approve {len(manifest['recipients'])}"
    if ask(f"Type {phrase} to confirm, anything else cancels > ") != phrase:
        raise Problem("cancelled before signing")
    dispatch.expiry(expires)
    if not dispatch.verifier.rehearsal:
        dispatch_signing.terminal()
    return dispatch.release(payload, sign(payload))


def operator_review(dispatch, draft, key_file):
    dispatch_signing.terminal()
    require(not dispatch.verifier.rehearsal, "never use an operator key for rehearsal")
    return review(dispatch, draft, partial(dispatch_signing.ssh_sign, key_file=key_file, verifier=dispatch.verifier))


def availability(reason):
    if reason == "moving":
        return "moving · delivery resumes automatically while the wait runs · no action needed"
    return reason


def progress(rows):
    counts = Counter(row["state"] for row in rows)
    lines = [" · ".join(f"{n} {state}" for state, n in sorted(counts.items()))]
    for row in rows:
        at = datetime.fromtimestamp(row["at"]/1000, timezone.utc).isoformat() if row["at"] else "unavailable"
        lines.append(f"{row['name']}  {row['route']}  {row['state']}  {availability(row['availability'])}  {at}")
        if row["availability"] == "open" and row["state"] not in ("read", "acknowledged"):
            lines.append("  Delivery " + row["delivery"])
    return lines


def main(argv=None):
    import argparse
    import sys
    from engine.python import itl_work as itl
    from factory.services.dispatch_lab import connect
    from factory.services.dispatch_walkthrough import walkthrough

    cli = argparse.ArgumentParser(description="Operator terminal. Live dispatch is off.")
    commands = cli.add_subparsers(dest="action", required=True)
    example = commands.add_parser("rehearse", help="review and sign a fictional packet with a temporary signer")
    example.add_argument("--packet", help="a synthetic packet using the fictional example names")
    example.add_argument("--test-key", help="absolute path to an operator-created disposable signing key")
    commands.add_parser("cancel", help="revoke outstanding deliveries").add_argument("batch")
    commands.add_parser("stop", help="pause this dispatcher only")
    commands.add_parser("restart", help="resume checks without retrying notices")
    args = cli.parse_args(argv)
    try:
        dispatch_signing.terminal()
        if args.action == "rehearse":
            walkthrough(interactive=True, test_key=args.test_key, packet_path=args.packet)
            return 0
        from factory.services.dispatch_delivery import Deliveries
        desk = Deliveries(connect())
        if args.action == "cancel":
            desk.d.close(desk.manifest(args.batch)["draft"])
            print("Outstanding deliveries cancelled.")
        else:
            desk.stop(stopped=args.action == "stop")
            print("Dispatch stopped." if args.action == "stop" else "Dispatch restarted. No retry.")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("Interrupted. Check any approved batch before taking another action.", file=sys.stderr)
        return 130
    except Problem as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (itl.WorkError, OSError, ValueError, KeyError, TypeError):
        print("Dispatch incomplete. Check status before continuing.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
