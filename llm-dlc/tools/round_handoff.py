"""The brief queue's steps for a round a brief delegates (rounds.py owns the records and their rules; this file is
what `brief_queue.py` does with them, and every function takes the queue's module as `q`, as proof_line.py does).

The path of one round, each step recorded so that a `next` cut off anywhere carries on where it stopped:

  delegate   the parent's run stages a declaration (`brief_queue.py delegate FILE`): validated, written into the
             parent's own workspace for it to commit, and noted on its entry (`staged`). Nothing is released.
  await      the watcher answers the cycle with `await-round` (single_run.py), the run ends and is landed, and the
             queue checks that the landed line holds the staged declaration, plan digest and all. Only then is the
             phase closed (`phases`), the round released (`rounds`), and the brief marked as waiting (`awaiting`):
             it holds no session, no slot and no place in the lane. A landing that failed, or a declaration that
             did not land, releases nothing.
  release    each membership gets its queue entry (the same `prove` as ever, bound to the member's view) and its
             immutable record. A member whose question is reported already is refused, never settled from that
             report; an `observe` member takes a landed review and starts nothing.
  settle     when every member has a landed report or a terminal disposition, the one results receipt is written,
             with its summary, and the brief's return is due. A receipt that is there is the round's: nothing
             recomputes it.
  resume     the brief is started again, once a seal: in its own saved session (a new leg of its run, compacted
             first where its handover setting says), or, when that session is gone, in a fresh one that is told
             what the landed checkpoint and the summary hold, with the change on record. Never in "the previous
             session" of its client.

Standard library only.
"""
from __future__ import annotations

import queue_state

import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import families
import proving
import rounds

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import immutable  # noqa: E402
import worker_view

PARENT_STEPS = ("domain-start", "domain-land")
STATE = "awaiting"   # a brief's state while its round is out


def everywhere(q, data: dict) -> list[dict]:
    return q.dead_letter.everywhere(data)


def named(q, data: dict, name: str) -> dict | None:
    return next((e for e in everywhere(q, data) if e["name"] == name), None)


def carriers(q, data: dict, parent: str, round_: str) -> dict[str, list[tuple[str, dict]]]:
    """The queue entries that carry each membership of a round, in the order they take it up, each with the list it is
    in: the entry the release bound, then the generated brief's entry that proves the case (`generatedBy`)."""
    out = {}
    for key in ("entries", "deadLetter"):
        for e in data.get(key) or []:
            member = e.get("member") or {}
            if (member.get("parent"), member.get("round")) == (parent, round_):
                out.setdefault(member["slot"], []).append((key, e))
    for chain in out.values():
        chain.sort(key=lambda row: bool(row[1].get("generatedBy")))
    return out


def parents(q, data: dict, settled: bool | None = None) -> list[dict]:
    """The briefs whose round is out; SETTLED narrows to those whose round has (True) or has not (False) settled."""
    return [e for e in data.get("entries") or [] if e.get("awaiting") and e.get("state") not in ("done", "removed")
            and (settled is None or bool(e["awaiting"].get("settled")) == settled)]


# -- delegate

def delegate(q, root: Path, source: Path) -> dict:
    """Stage the declaration in SOURCE for its parent. Called from the parent's own run (or by the watcher or a person
    on its behalf): the declaration is written, in its one form, into the checkout the command is run in, for the
    parent to commit with its phase."""
    try:
        document = json.loads(Path(source).expanduser().read_text())
    except (OSError, ValueError) as exc:
        raise q.Problem(f"{source} cannot be read as a round's declaration: {exc}") from None
    try:
        declaration = rounds.declared(document)   # a declaration made now: what a record may still name, it may not (the `fork` view mode)
    except rounds.Problem as exc:
        raise q.Problem(f"{source}: {exc}") from None
    import assembly_records   # jobs/: what a landing admits of a declared write (PHASE_RULES, `declared`)
    for position in declaration["positions"]:
        for scope in position["writes"]:
            if why := assembly_records.declarable(scope):
                raise q.Problem(f"{source}: position {position['position']} declares a write to {scope}: {why}")
    caller, home = root, q.watcher_root(root)
    submitter = q.enclosing_run(caller, home)
    name, round_ = declaration["parent"], declaration["round"]
    path = str(rounds.folder(name, round_) / "declaration.json")
    with q.locked(home) as data:
        entry = named(q, data, name)
        if entry is None:
            raise q.Problem(f"no queue entry {name}: a round's `parent` names the brief that declares it")
        if submitter and submitter["run"] not in (entry.get("runs") or {}).values():
            raise q.Problem(f"the run {submitter['run']} is not a run of {name}: a round is declared by its parent's own run")
        family = families.key_of(entry)
        if declaration.get("family") and declaration["family"] != family:
            raise q.Problem(f"the declaration names the family {declaration['family']}, and its parent {name} belongs to {family}: "
                            f"a delegated case inherits its parent's family. Name the parent's family for it first "
                            f"(`brief_queue.py set {name} family={declaration['family']}`, before it has begun), or leave "
                            f"`family` out")
        known = rounds.rounds_of(entry)
        prior = known.get(round_) or entry.get("staged") or {}
        repeated = prior.get("round", round_) == round_ and prior.get("planSha256") == declaration["planSha256"]
        if repeated:
            mode = prior.get("proofMode", "as-briefed")
        else:
            mode = q.effective(data, entry)["proofMode"]
            if submitter:
                run_record = q.single_run.Run(home, submitter["run"]).read()
                mode = ((run_record.get("queue") or {}).get("settings") or {}).get("proofMode", mode)
        if mode in ("single-parent", "whole-brief") and any(m["operation"] == "delegate" for m in rounds.memberships(declaration)):
            raise q.Problem(f"{name} uses proofMode={mode}: its domain session owns these proofs. "
                            "Select proofMode=two-pr-fork on the brief to delegate a new proof round.")
        unsealed = [need["round"] for need in declaration["requires"] if (known.get(need["round"]) or {}).get("state") != "sealed"]
        if unsealed:
            # A parent declares its next round when the last one is back, so what it requires is sealed by then. A
            # round that names one that is not (a mistyped id, an abandoned round) would wait for it for ever.
            raise q.Problem(f"round {round_} requires round {', '.join(unsealed)} of {name}, which "
                            f"{'is' if len(unsealed) == 1 else 'are'} not sealed ({', '.join(sorted(r for r, st in known.items() if st.get('state') == 'sealed')) or 'none is'}): "
                            f"`requires` names rounds of this brief whose results receipt is written")
        for member in rounds.memberships(declaration):
            if member["attempt"] != "reassessment":
                # A pull request an earlier round of this brief attempted is not attempted "first" again under another
                # key: after the seal a repeat is a reassessment, linked to the attempt it repeats and to its reason.
                # A member that was refused when its round was released (its view could not be given, its question was
                # reported already) attempted nothing: the attempt that follows it is still a first one.
                earlier = next(((r, slot) for r, st in known.items() if r != round_ and st.get("state") != "abandoned"
                                for slot, url_ in (st.get("urls") or {}).items()
                                if url_ == member["url"] and not _refused_at_release(home, name, r, slot)), None)
                if earlier and member["operation"] == "delegate":
                    raise q.Problem(f"{member['slot']} is declared as a first attempt of {member['url']}, which round {earlier[0]} of {name} "
                                    f"attempted already ({earlier[1]}): a repeat is a reassessment with a key of its own that names "
                                    f"it. The member says `\"attempt\": \"reassessment\", \"of\": {{\"round\": \"{earlier[0]}\", "
                                    f"\"slot\": \"{earlier[1]}\"}}, \"reason\": TEXT`")
                continue
            first = known.get(member["of"]["round"]) or {}
            if first.get("state") != "sealed" or member["of"]["slot"] not in (first.get("slots") or []):
                raise q.Problem(f"{member['slot']} repeats {member['of']['slot']} of round {member['of']['round']}, which is not a sealed "
                                f"slot of {name}: a repeat names a first attempt whose round is sealed")
            repeated = (first.get("urls") or {}).get(member["of"]["slot"])
            if repeated and repeated != member["url"]:
                raise q.Problem(f"{member['slot']} is of {member['url']} and repeats {member['of']['slot']} of round "
                                f"{member['of']['round']}, which was of {repeated}: a repeat names an attempt of its own pull request")
            if policy := _sealed_by_policy(home, first, member["of"]["slot"]):
                # The texts say it (rounds.POLICY_NOTE), and until 2026-12-06 nothing held a declaration to it: with a
                # member's own settings a reassessment on another client was the reroute the policy rules out.
                raise q.Problem(f"{member['slot']} repeats {member['of']['slot']} of round {member['of']['round']}, which is "
                                f"{rounds.POLICIES.get(policy.get('policy')) or 'held by policy'}: {rounds.POLICY_NOTE}. No "
                                f"reassessment of the same material is declared")
            if member["assessment"] == (first.get("assessments") or {}).get(member["of"]["slot"]):
                raise q.Problem(f"{member['slot']} repeats a sealed first attempt under the same assessment key: a repeat after the "
                                f"seal has a key of its own")
        try:
            out = rounds.stage(data, entry, declaration, by=q.who(), at=q.now(), run=(submitter or {}).get("run"), path=path)
            if out.get("staged"):
                queue_state.staged_mode(entry, mode)
            if out.get("staged") or (entry.get("staged") or {}).get("planSha256") == declaration["planSha256"]:
                # The queue lock also orders the draft. A recovered staging cannot leave its declaration absent.
                rounds.write_declaration(caller, declaration)
        except rounds.Problem as exc:
            # A plan that is sealed and a declaration that differs from it: say exactly where, from the landed one.
            where = ""
            if round_ in known:
                with contextlib.suppress(q.Problem, rounds.Problem, OSError, ValueError):
                    where = "; ".join(rounds.differs(landed_declaration(q, home, entry, round_), declaration))
            raise q.Problem(str(exc) + (f". It differs from the sealed plan in: {where}" if where else "")) from None
    if out.get("staged"):
        q.log(home, "delegate", name, round=round_, planSha256=declaration["planSha256"], declaration=path,
              positions=len(declaration["positions"]), members=len(rounds.memberships(declaration)), family=family,
              **({"run": submitter["run"]} if submitter else {}), **({"replaces": out["replaces"]} if out.get("replaces") else {}))
        q.commit(home, [q.LOG], f"Stage round {round_} of {name}",
                 f"The brief {name} declared its round {round_} ({len(declaration['positions'])} position(s), "
                 f"{len(rounds.memberships(declaration))} membership(s), plan {declaration['planSha256'][:12]}). It is staged: "
                 f"nothing of it is released until the brief's phase has landed with the declaration.")
    # A hint is most of what a member's fresh session starts with: what case_material.py's checks name in the hints this
    # round lists is repeated here for the parent to reword. Advice: the round is staged all the same.
    import case_material
    wording = case_material.declared(caller, declaration)
    return {**out, "parent": name, "family": family, "declaration": path,
            "positions": len(declaration["positions"]), "members": len(rounds.memberships(declaration)),
            **({"wording": wording} if wording else {}),
            "next": (f"commit `{path}` with your work, say in your closing message that round {round_} now waits on the line, "
                     f"and end the turn. The watcher answers `await-round`; once your run has landed with this declaration "
                     f"the queue releases the round, and this brief is started again with its results. Don't wait for "
                     f"the round yourself, and don't work its cases")}


def _sealed_by_policy(home: Path, state: dict, slot: str) -> dict | None:
    """The sealed outcome of SLOT in the round STATE (a brief's record of one of its rounds) when that is
    `held-by-policy`, read from the round's receipt; None for any other outcome and for a receipt that cannot be read."""
    try:
        receipt = json.loads((home / state["results"]).read_bytes())
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return next((row for row in rounds.policy_held(receipt) if row.get("slot") == slot), None)


def withdraw(q, root: Path, name: str, round_: str, reason: str) -> dict:
    """Give up a round that is staged and not released: the brief then closes or goes on as its watcher says."""
    with q.locked(root) as data:
        entry = named(q, data, name)
        staged = (entry or {}).get("staged")
        if not staged or staged["round"] != round_:
            raise q.Problem(f"{name} has no staged round {round_}" + (f" (round {round_} is {rounds.rounds_of(entry)[round_]['state']}: "
                            f"a released round is abandoned with `rounds abandon`)" if entry and round_ in rounds.rounds_of(entry) else ""))
        queue_state.discard_field(entry, "staged")
    q.log(root, "delegate-withdrawn", name, round=round_, planSha256=staged["planSha256"], reason=reason)
    q.commit(root, [q.LOG], f"Withdraw the staged round {round_} of {name}", reason)
    return {"withdrawn": round_, "parent": name, "planSha256": staged["planSha256"]}


# -- await

def handoff_of(q, root: Path, run: str) -> dict:
    """The watcher's structured answer for the run's last leg (`single_run.py answer RUN await-round`), or {}."""
    record = q.single_run.Run(root, run).read()
    said = record.get("handoff") or {}
    return said if said.get("leg") == len(record.get("legs") or []) else {}


def handoff_due(q, root: Path, data: dict, entry: dict) -> dict | None:
    """After a brief's domain run has landed: None when the brief goes on to its close (checkpoint, cleanup, done),
    else why it stops here. A staged round with no word of the watcher is not guessed at: the brief neither closes
    nor waits until `await-round` or a withdrawal says which."""
    run = (entry.get("runs") or {}).get("domain")
    staged = entry.get("staged")
    said = handoff_of(q, root, run) if run else {}
    if not staged:
        if said.get("verdict") == "await-round":
            raise q.Problem(f"the watcher answered `await-round` for {run}, and {entry['name']} has staged no round: its run "
                            f"declares one with `brief_queue.py delegate FILE`, or the answer is `stop`")
        return None
    if said.get("verdict") != "await-round":
        return {"needsHandoff": run, "staged": {k: staged[k] for k in ("round", "planSha256", "positions", "members", "decision")},
                "next": (f"{run} has landed, and {entry['name']} staged round {staged['round']} ({staged['members']} membership(s)) "
                         f"with no word of what becomes of it: `single_run.py handoff {run} await-round --reason TEXT` "
                         f"releases the round and keeps the brief open for its results; `brief_queue.py delegate --withdraw "
                         f"{entry['name']} {staged['round']} --reason TEXT` gives the round up, and the brief then closes")}
    return await_round(q, root, data, entry, run, said)


def await_round(q, root: Path, data: dict, entry: dict, run: str, said: dict) -> dict:
    staged, name = entry["staged"], entry["name"]
    round_ = staged["round"]
    landed = q.Landed(root)
    on_line = landed.json(staged["declaration"])
    if on_line is None:
        raise q.Problem(f"round {round_} of {name} is staged with the plan {staged['planSha256'][:12]}, and the landed line "
                        f"({(landed.commit or landed.why or '?')[:12]}) has no declaration at {staged['declaration']}: nothing is "
                        f"released. The brief commits the file `delegate` wrote, and its run lands again")
    try:
        declaration = rounds.normalized(on_line)
    except rounds.Problem as exc:
        raise q.Problem(f"the landed {staged['declaration']} is no declaration: {exc}") from None
    if declaration["planSha256"] != staged["planSha256"]:
        raise q.Problem(f"round {round_} of {name} is staged with the plan {staged['planSha256'][:12]}, and the landed line holds "
                        f"another ({declaration['planSha256'][:12]}) at {staged['declaration']}: nothing is released. Stage the "
                        f"landed one again (`brief_queue.py delegate {staged['declaration']}`), or land the staged one")
    record = q.single_run.Run(root, run).read()
    phase = rounds.phase_number(entry)
    spent = q.single_run.session_costs.spent(q.single_run.Run(root, run).dir) or {}
    earlier = [p for p in entry.get("phases") or [] if p.get("run") == run]
    cost = ({"usd": round(spent["usd"] - sum(p.get("usd") or 0 for p in earlier), 6),
             "turns": spent["turns"] - sum(p.get("turns") or 0 for p in earlier),
             "unknownTurns": spent.get("unknownTurns", 0) - sum(p.get("unknownTurns") or 0 for p in earlier)} if spent else {})
    members = rounds.memberships(declaration)
    family = families.key_of(entry)
    queue_state.phase_log(entry, "phases").append({
        "phase": phase, "run": run, "leg": len(record.get("legs") or []), "session": record.get("session"),
        "client": record.get("client"), "landed": (entry.get("landed") or {}).get(run), "line": landed.commit,
        "ended": (record.get("loop") or {}).get("ended"), "declared": round_, "handoff": said, **cost})
    rounds.rounds_of(entry)[round_] = {
        "planSha256": declaration["planSha256"], "state": "released", "phase": phase, "releasedAt": q.now(), "line": landed.commit,
        "proofMode": staged.get("proofMode", "as-briefed"),
        "declaration": staged["declaration"], "family": family, "epoch": (data.get("families") or {}).get("epoch"),
        "slots": [m["slot"] for m in members], "assessments": {m["slot"]: m["assessment"] for m in members},
        "urls": {m["slot"]: m["url"] for m in members},
        "decision": declaration["decision"], "policy": declaration["policy"],
        **({"amends": declaration["amends"]} if declaration.get("amends") else {}),
        **({"exclusive": declaration["exclusive"]} if declaration.get("exclusive") else {})}
    queue_state.transition(entry, "await-round", "queue", "landed declaration", record={"round": round_, "planSha256": declaration["planSha256"], "since": q.now(), "phase": phase, "run": run})
    queue_state.discard_field(entry, "staged")
    try:   # the landed checkpoint goes to develop as at any landing; a refusal is the line's, and holds no round back
        queue_state.phase_log(entry, "phases")[-1]["checkpoint"] = q.checkpoint(root)["checkpoint"]
    except q.Problem as exc:
        queue_state.phase_log(entry, "phases")[-1]["checkpointRefused"] = str(exc)
    q.log(root, "await-round", name, round=round_, planSha256=declaration["planSha256"], phase=phase, run=run,
          line=landed.commit, members=len(members), family=family)
    return {"awaiting": round_, "phase": phase, "members": len(members), "family": family,
            **({"checkpointRefused": queue_state.phase_log(entry, "phases")[-1]["checkpointRefused"]} if entry["phases"][-1].get("checkpointRefused") else {}),
            "next": (f"{name} waits for its round {round_}: it holds no session and no slot, and is started again, once, when "
                     f"every one of the round's {len(members)} membership(s) has a landed report or a recorded disposition")}


# -- release

def member_path(parent: str, round_: str, slot: str) -> Path:
    return rounds.folder(parent, round_) / "members" / f"{slot}.json"


def _refused_at_release(home: Path, parent: str, round_: str, slot: str) -> bool:
    """Whether a membership got no entry when its round was released: its record says so. One that cannot be read
    counts as attempted."""
    try:
        return bool(json.loads((home / member_path(parent, round_, slot)).read_bytes()).get("refused"))
    except (OSError, ValueError):
        return False


def landed_declaration(q, root: Path, entry: dict, round_: str) -> dict:
    path = rounds.rounds_of(entry)[round_]["declaration"]
    on_line = q.Landed(root).json(path)
    if on_line is None:
        raise q.Problem(f"the landed line no longer holds {path}, the declaration of round {round_} of {entry['name']}")
    declaration = rounds.normalized(on_line)
    if declaration["planSha256"] != rounds.rounds_of(entry)[round_]["planSha256"]:
        raise q.Problem(f"{path} on the landed line is not the plan round {round_} of {entry['name']} was released with "
                        f"({declaration['planSha256'][:12]}, released {rounds.rounds_of(entry)[round_]['planSha256'][:12]})")
    return declaration


def observe_round(root, document):
    """A gap in local history cannot undo committed memberships or request another release."""
    cli = os.environ.get("ITL_EVENT_CLI")
    if not cli:
        return
    try:
        positions = document.get("positions") or document["members"]
        if positions and all("mergeIntake" in p for p in positions):
            import round_events
            round_events.record(root, document, cli)
    except Exception as exc:
        print(f"ITL round history gap ({type(exc).__name__}). Recover with import-round PARENT ROUND.", file=sys.stderr)


def _release_one(q, root: Path, name: str, round_: str, done: list[dict]) -> None:
    data = q.read(root)
    entry = named(q, data, name)
    state = rounds.rounds_of(entry)[round_]
    try:
        declaration = landed_declaration(q, root, entry, round_)
    except (q.Problem, rounds.Problem) as exc:
        _note(q, root, name, held=str(exc))
        return
    unsealed = [need["round"] for need in declaration["requires"] if rounds.rounds_of(entry).get(need["round"], {}).get("state") != "sealed"]
    if unsealed:
        _note(q, root, name, held=f"round {round_} is released when round {', '.join(unsealed)} of {name} is sealed")
        return
    if state.get("membersOnLine"):
        return
    members = rounds.memberships(declaration)
    todo = [m for m in members if not (root / member_path(name, round_, m["slot"])).is_file()]
    # A record that a release cut off before its commit left in the checkout is committed with the rest: the
    # commit takes every record of the round that the line does not hold yet, whoever wrote it.
    family, written = state["family"], [str(member_path(name, round_, m["slot"])) for m in members if m not in todo]
    unanswered, on_file = None, len(written)
    for member in todo:
        member = {**member, "proofMode": state.get("proofMode", "as-briefed")}
        child, refused = None, None
        if member["operation"] == "observe" and "mergeIntake" in member:
            import merge_intake
            try:
                merge_intake.reopen(root, declaration, member)
            except (KeyError, TypeError, ValueError, OSError) as exc:
                refused = {"why": f"withheld merge intake: {exc}"}
        if member["operation"] == "delegate":
            current = q.read(root)
            child = next((e for _, e in carriers(q, current, name, round_).get(member["slot"]) or []), None)
            if child is None:
                try:
                    # What its phases would be started with is resolved and checked before anything is submitted
                    # for it (resolve_member): a refusal there leaves no entry. Until 2026-12-06 the check came after
                    # the submission, and the entry of a member refused for its proving session stayed in the queue
                    # as a case of nobody's, which was then worked on the kind's defaults.
                    # Its view is resolved before anything is generated for it too: a view that cannot be given as
                    # declared refuses the member, with the reason, and the member stays in the denominator.
                    made = (settings_refusal(q, current, declaration, member, family)
                            or view_refusal(q, root, declaration["views"][member["view"]]) or q.submit_member(root, declaration, member))
                except q.project_pr.Unreachable as exc:
                    # Nothing is known about the member: no record is written for it (a record is for good), the
                    # members behind it are not asked for in this call, and the next call asks again.
                    unanswered = (f"round {round_} is not released yet: {member['slot']} could not be submitted ({exc}). It is asked "
                                  f"for again by the next `next`, and nothing of the round starts before then")
                    break
                except (q.Problem, q.project_pr.Problem, rounds.Problem) as exc:
                    made = {"refused": {"why": f"it could not be submitted: {exc}"}}
                refused = made.get("refused")
                if made.get("linked"):
                    member["existingIntake"] = made["linked"]
                elif not refused:
                    with q.locked(root) as fresh:
                        child = named(q, fresh, made["entry"])
                        try:
                            bind(q, fresh, child, declaration, member, family)
                        except families.Problem as exc:
                            if made.get("new") and not (child.get("member") or child.get("runs") or child.get("done")):
                                # The entry this release made for it is nobody's now: it leaves the queue with the
                                # refusal, as one whose pins differ does (brief_queue.submit_member).
                                queue_state.transition(child, "remove", "queue", "round member removed")
                                queue_state.update_entry(child, disposition=f"refused: {exc}", ended=q.now())
                            refused, child = {"why": str(exc)}, None
        record = q.recordable(root, rounds.membership_record(declaration, member, child, family=family, outcome=refused, admitted={
            "at": q.now(), "by": q.who(), "line": q.line(root), "epoch": (q.read(root).get("families") or {}).get("epoch"),
            **({"settings": _settings(q, q.read(root), child)} if child else {})}))
        target = member_path(name, round_, member["slot"])
        immutable.publish(root / target, (json.dumps(record, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode())
        written.append(str(target))
        q.log(root, "member", name, round=round_, slot=member["slot"], url=member["url"], operation=member["operation"],
              assessment=member["assessment"], arm=member["arm"], view=member["view"], mode=member["mode"],
              **({"entry": child["name"], "project": child.get("project")} if child else {}),
              **({"refused": refused["why"]} if refused else {}))
        done.append({"parent": name, "round": round_, "slot": member["slot"], "entry": child["name"] if child else None,
                     **({"refused": refused["why"]} if refused else {})})
    if unanswered:
        if len(written) > on_file:   # only what this call wrote: at the polls that follow there is nothing new to record
            q.commit(root, [*written, q.LOG], f"Record the memberships of round {round_} of {name} so far",
                     f"{len(written)} of the {len(members)} membership(s) of round {round_} of the brief {name} have their record "
                     f"under {rounds.folder(name, round_)}/members/. The release is not finished and no case of the round "
                     f"is started: {unanswered}")
            observe_round(root, declaration)
        _note(q, root, name, held=unanswered)
        raise q.Problem(unanswered)
    q.commit(root, [*written, q.LOG], f"Release round {round_} of {name}",
             f"Each membership of round {round_} of the brief {name} (plan {declaration['planSha256'][:12]}) has its record "
             f"under {rounds.folder(name, round_)}/members/, with the queue entry that works it, the view it was "
             f"declared with and what was in force when it was admitted.")
    with q.locked(root) as fresh:
        owner = named(q, fresh, name)
        queue_state.transition(owner, "round-release", "queue", "membership committed", round_id=round_, plan=declaration["planSha256"])
    _note(q, root, name, held=None)
    observe_round(root, declaration)


def release(q, root: Path, report: dict | None = None) -> list[dict]:
    """Give every membership of every released round its queue entry and its record. Called with no working copy of
    the queue open (a submission takes the queue's lock itself). What is done already is found and left: a release
    that was cut off is finished by the next call, and no entry is made twice."""
    done, problems = [], []
    for name, round_ in [(e["name"], e["awaiting"]["round"]) for e in parents(q, q.read(root), settled=False)]:
        try:
            _release_one(q, root, name, round_, done)
            _problem(q, root, name, "release", None)
        except (q.Problem, rounds.Problem, families.Problem, OSError, ValueError) as exc:
            problems.append(_problem(q, root, name, "release", exc))
    _said(q, report, problems)
    if report is not None and done:
        report.setdefault("released", []).extend(done)
    return done


def view_refusal(q, root: Path, view: dict) -> dict | None:
    """Why a member under VIEW gets no entry, as {"refused": ...}, or None: a fork with no fallback (in a record: a
    new declaration names no `fork` view, rounds.declared), or an asset that the landed line does not hold with the
    digest the view names, whatever the view's mode and whether it narrows or not."""
    if view["mode"] == "fork" and view.get("fallback") != "fresh":
        return {"refused": {"blocker": "fork", "why": (
            f"its view {view['name']} forks the session {view['forkOf']}, and starting a case's session as a fork of a named "
            f"session is not built for this view. The view names no fallback (`fallback: fresh`), so "
            f"nothing is generated for it")}}
    if not view.get("assets"):
        return None
    head = q.Landed(root).commit
    if not head:
        return {"refused": {"blocker": "view", "why": "the landed revision for the view's assets is unavailable"}}
    missing = worker_view.unavailable_assets(view, lambda path: q.landed_bytes(root, path, head),
                                             lambda path: q.landed_is_file(root, path, head))
    if missing:
        return {"refused": {"blocker": "view", "why": f"its view cannot be given as declared: {'; '.join(missing)}"}}
    return None


def _note(q, root: Path, name: str, *, held: str | None) -> None:
    with q.locked(root) as data:
        entry = named(q, data, name)
        if entry and entry.get("awaiting"):
            queue_state.round_hold(entry, held)


def _settings(q, data: dict, child: dict) -> dict:
    """What each phase of a case is started with: its kind's settings, with the dispatcher's own in place of them
    where it overrides (proof_line.admit: every phase of a case starts a session of its own, whatever the kind's
    session policy says for a brief)."""
    s = {**q.effective(data, child), "session": proving.key_of(child) or "new", "generateSession": "new"}
    return {phase: {k: s.get(k) for k in q.PHASE_KEYS[phase]} for phase in ("generate", "setup", "domain")}


def parent_domain(q, data: dict, parent: str | None) -> dict | None:
    """The client, model and effort the brief PARENT's own domain run works with as the queue stands, or None when
    the brief is not on the queue: what a case of a forked family session follows (the user, 2026-12-06)."""
    entry = named(q, data, parent) if parent else None
    if entry is None or entry.get("project"):
        return None
    s = q.effective(data, entry)
    return {"entry": parent, **{field: s.get(rounds.SETTING_KEYS["domain", field]) for field in ("client", "model", "effort")}}


def member_settings(q, data: dict, child: dict, family: str, member: dict, parent: str | None = None) -> tuple[dict, dict]:
    """What each phase of a member is started with, and for each field where it came from: the kind's defaults, under
    the family's settings for its members (`families set KEY members.PHASE.FIELD=VALUE`), under the round's
    declaration, under the position's own. Resolved once, when the round is released: the member's entry is given
    every one of them as its own setting, so nothing that changes afterwards (a kind's default) changes a released
    member, and no hand step between two of its phases is needed.

    A member whose domain session is `parent-fork` (the family's proving session, started as a fork of the brief
    PARENT's own session) follows its parent in what nobody named: a fork can only be made on the parent's own
    client, so its domain client is the parent's, and its model and effort are the parent's unless the family or the
    round set them. `forkLife` is `round` unless said otherwise, and nothing for any other session."""
    base = q.effective(data, child)
    of_family = (families.settings(data, family).get("members") or {})
    declared = member.get("settings") or {}
    owner = rounds.TWO_PR_FORK if member.get("proofMode") == "two-pr-fork" else {}
    # An explicitly independent arm uses its own session and has no fork lifetime or capacity.
    independent = (declared.get("domain") or {}).get("session") == "fresh"
    if independent and owner:
        of_family = {**of_family, "domain": {k: v for k, v in of_family.get("domain", {}).items() if k not in owner}}
        owner = {}
    if owner:
        for field, value in owner.items():
            requested = (declared.get("domain") or {}).get(field, value)
            if requested != value:
                raise families.Problem(f"proofMode=two-pr-fork requires domain.{field}={value} for assisted members, "
                                       f"but the declaration requests {requested}")
    said = lambda phase, field: ((declared.get(phase) or {}).get(field) is not None and (declared[phase][field], "the round's declaration")
                                 or phase == "domain" and field in owner and (owner[field], "the brief’s two-pr-fork setting")
                                 or (of_family.get(phase) or {}).get(field) is not None and (of_family[phase][field], f"the family {family}")
                                 or None)
    forks = (said("domain", "session") or ("fresh",))[0] == rounds.PARENT_FORK
    follows = parent_domain(q, data, parent) if forks else None
    table, origin = {}, {}
    for phase, fields in rounds.PHASE_FIELDS.items():
        for field in fields:
            if named_ := said(phase, field):
                value, where = named_
            elif field == "openCases":
                if not forks or table[phase].get("forkLife") != "brief":
                    continue
                value, where = "2", "the brief-lived PR owner may overlap two cases"
            elif field == "session":
                value, where = "fresh", "the default: a session of its own"
            elif field == "forkLife":
                if not forks:
                    continue   # no fork, no life: a member of any other session has no such setting
                if said("domain", "openCases"):
                    value, where = "brief", "the PR owner continues across its brief"
                else:
                    value, where = "round", "the default: each round forks its parent afresh"
            elif phase == "domain" and follows:
                value, where = follows[field], f"its parent {parent}: a case of a forked session follows the brief it was forked from"
            else:
                value, where = base.get(rounds.SETTING_KEYS[phase, field]), "its kind's settings"
            table.setdefault(phase, {})[field] = value
            origin.setdefault(phase, {})[field] = where
    if not forks and "forkLife" in table["domain"]:
        # A life somebody named for a session that is no fork: kept out of the member, and said.
        table["domain"].pop("forkLife")
        origin["domain"]["forkLife"] = (f"{origin['domain']['forkLife']} names a fork's life, and its session is "
                                        f"`{table['domain']['session']}`: no fork, no life")
    return table, origin


def prospective(q, data: dict) -> dict:
    """A Proof Workflow entry as a submission makes it (brief_queue.submit_project), on no queue: what a member's
    phases would be started with can be resolved from it before any entry is made."""
    return {"name": "-", "project": "-", "state": "queued", "done": [], "runs": {}, "kind": "pull-requests",
            "settings": {"generate": q.single_run.GENERATE_MODEL}, "auto": ["generate"],
            **({q.SETTINGS_BY: "kind"} if data.get("kinds") else {})}


def fork_over_view(table: dict, view: dict) -> bool:
    """Whether a member with the resolved settings TABLE under the declared VIEW is a fork case whose view is not
    applied: its domain session is `parent-fork`, and its view asks to narrow its checkout and is not `blind`."""
    return table["domain"]["session"] == rounds.PARENT_FORK and rounds.narrows(view) and view.get("mode") != "blind"


def resolve_member(q, data: dict, child: dict, family: str, member: dict, view: dict, parent: str | None = None) -> tuple[dict, dict, str | None]:
    """A member's resolved settings (member_settings), where each came from, and the key of the proving session its
    domain phase is a turn of (None: a session of its own), or families.Problem saying why no entry may work it so:

      - its proving session is another client's, or a key that is not on record;
      - its view narrows its checkout (rounds.narrows: only a view that asks to, since 2026-12-06) or is `blind`, and
        its round names a shared session for it: the session's one checkout is not narrowed, and the session knows
        the cases before it. When only the family's settings name the session, the member works in a session of its
        own, and its record says why. A member under any other view may share a session. One narrowing view does
        not take the session away: a case of a forked session (`parent-fork`) that is not `blind` keeps it, and
        its view is what is not applied (fork_over_view);
      - a phase whose client, model or effort the family or the round named resolves to three that do not go
        together (agent_client.plan): found here, and not at the phase's start after the phases before it were
        paid for. A phase that has its kind's own three is the kinds' file's to keep right, and is not asked about.

      - its session is `parent-fork` and somebody named another client for its domain phase than its parent's: a fork
        is made on the parent's own client, and a member that would quietly start fresh on another is refused here.

    CHILD is the member's entry, or `prospective` before one is made. PARENT is the brief that declared its round."""
    table, origin = member_settings(q, data, child, family, member, parent)
    session = table["domain"]["session"]
    # A case of a forked session under a view that asks to narrow: the fork wins (the user, 2026-12-06). It keeps its
    # session and works in the session's whole checkout, and its entry and receipt say the view was not applied
    # (`fork_over_view`, bind). `blind` is no statement about a checkout: it says the worker knows nothing of the
    # earlier work, which a copy of the brief's own session cannot be, so a blind member keeps a session of its own.
    if session != "fresh" and not fork_over_view(table, view) and (rounds.narrows(view) or view.get("mode") == "blind"):
        if origin["domain"]["session"] == "the round's declaration":
            raise families.Problem(f"it works under the view {view.get('name')}, which is `{view['mode']}`, and its round names the "
                                   f"proving session `{session}` for it: " + (
                                       "a case that shares a session works in the session's one checkout, which is not narrowed to a view"
                                       if rounds.narrows(view) else "a session that is shared knows the cases before it, and a blind member works in one of its own"))
        # Resolved again as a member with a session of its own: nothing of a fork is left in its settings (its life,
        # the parent's client, model and effort that a fork follows), and it is not refused for a fork's client.
        apart = {**member, "settings": {**(member.get("settings") or {}), "domain": {**((member.get("settings") or {}).get("domain") or {}), "session": "fresh"}}}
        table, origin = member_settings(q, data, child, family, apart, parent)
        session = table["domain"]["session"] = "fresh"
        origin["domain"]["session"] = (f"its view {view.get('name')} is `{view['mode']}`: a session of its own, whatever the "
                                       f"family {family} says for its members")
    if "openCases" in table["domain"]:
        if view.get("mode") == "blind" and session == "fresh":
            table["domain"].pop("openCases")
            origin["domain"].pop("openCases")
        elif session != rounds.PARENT_FORK or table["domain"].get("forkLife") != "brief":
            raise families.Problem("domain.openCases needs a parent-fork with brief lifetime")
    client = table["domain"]["client"]
    if session == rounds.PARENT_FORK:
        follows = parent_domain(q, data, parent)
        if follows is None:
            raise families.Problem(f"its domain session is `{rounds.PARENT_FORK}` ({origin['domain']['session']}), and its parent "
                                   f"{parent or '(none)'} is not a brief on the queue: there is no session to fork")
        if client != follows["client"]:
            raise families.Problem(f"its domain session is `{rounds.PARENT_FORK}` ({origin['domain']['session']}), a fork of its parent "
                                   f"{parent}'s own session, which is {follows['client']}'s, and {origin['domain']['client']} names "
                                   f"{client} for its domain phase: a fork can only be made on the parent's own client. Take the "
                                   f"client back (`brief_queue.py families set {family} members.domain.client=`), or give the "
                                   f"member another session")
    key = None
    if session != "fresh":
        own = session in ("family", rounds.PARENT_FORK)   # the family's own proving session, however it starts
        key = f"{family}/{client}" if own else session
        if key.rsplit("/", 1)[1] != client:
            raise families.Problem(f"its domain phase is worked by {client}, and the proving session {key} is "
                                   f"{key.rsplit('/', 1)[1]}'s: a session is continued by the client that keeps it")
        if not own and key not in (data.get("proving") or {}):
            raise families.Problem(f"no proving session {key} is on record ({', '.join(sorted(data.get('proving') or {})) or 'none is'}): "
                                   f"`family` names this family's own, which is started with its first case")
    named = {phase for phase, fields in origin.items() if any(where != "its kind's settings" for f, where in fields.items() if f not in ("session", "forkLife", "openCases"))}
    wrong = rounds.triple_problems(table, q.single_run.agent_client.plan, q.single_run.SETUP_CLIENT, named)
    if wrong:
        raise families.Problem(f"{'; '.join(wrong)}. What the family and the round say for a phase names a client, a model and "
                               f"an effort that go together (`brief_queue.py rounds` shows where each came from)")
    return table, origin, key


def settings_refusal(q, data: dict, declaration: dict, member: dict, family: str) -> dict | None:
    """Why no entry is submitted for MEMBER, as {"refused": ...}, or None: what its phases would be started with
    cannot be given as the family and the round say it (resolve_member), asked of a submission that is not made yet."""
    try:
        resolve_member(q, data, prospective(q, data), family, member, declaration["views"][member["view"]], declaration["parent"])
    except families.Problem as exc:
        return {"refused": {"blocker": "settings", "why": str(exc)}}
    return None


def bind(q, data: dict, child: dict, declaration: dict, member: dict, family: str) -> None:
    """Make CHILD the queue entry of MEMBER: its membership, its inherited family, what it may write and its view."""
    parent, round_ = declaration["parent"], declaration["round"]
    known = child.get("member")
    if known and (known.get("parent"), known.get("round"), known.get("slot")) != (parent, round_, member["slot"]):
        raise families.Problem(f"{child['name']} is the member {known.get('slot')} of round {known.get('round')} of {known.get('parent')} "
                               f"already: one entry works one membership")
    source_closed = ("mergeIntake" in member and child.get("state") == "done"
                     and not child.get("runs") and child.get("disposition") == "pinned-source")
    if not known and not source_closed and (child.get("runs") or child.get("done") or child.get("state") != "queued"):
        raise families.Problem(f"its question is being worked already, by {child['name']} ({child.get('state')}), outside this round: a "
                               f"fresh attempt has an assessment key of its own, and a review that exists is taken with an "
                               f"`observe` member")
    table, origin, key = resolve_member(q, data, child, family, member, declaration["views"][member["view"]], parent)
    forks = table["domain"]["session"] == rounds.PARENT_FORK
    queue_state.update_entry(child, member={"parent": parent, "family": family, "round": round_, "slot": member["slot"], "position": member["position"],
                       "assessment": member["assessment"], "arm": member["arm"], "attempt": member["attempt"],
                       "planSha256": declaration["planSha256"], "record": str(member_path(parent, round_, member["slot"])),
                       **({"mergeIntake": member["mergeIntake"]} if "mergeIntake" in member else {}),
                       "settings": table, "settingsFrom": origin,
                       **({"proving": key, "label": "assisted"} if key else {}),
                       # A case of a forked family session (proving.py): which life its fork has. What it was forked
                       # from, or why it began fresh, is added when its turn starts (proving.began).
                       **({"fork": {"life": table["domain"]["forkLife"]}} if forks else {})})
    # Every resolved field is the entry's own setting from here on (and the generated brief's, which takes its list's).
    own = queue_state.settings_of(child)
    for (phase, field), name in rounds.SETTING_KEYS.items():
        if table[phase][field] is not None:
            own[name] = table[phase][field]
    if child.get("auto"):
        queue_state.update_entry(child, auto=[k for k in child["auto"] if k not in rounds.SETTING_KEYS.values()])
    families.assign(child, family, method="inherited", by=q.who(), at=q.now(), parent=parent)
    queue_state.update_entry(child, work={"type": member["workType"], "writes": list(member["writes"]),
                     "after": [rounds.slot_of(a, m["assessment"]) for p in declaration["positions"] if p["position"] in member["after"]
                               for a, m in ((p["position"], mm) for mm in p["members"])]})
    view = declaration["views"][member["view"]]
    resolved_view = {**view, "session": member["session"], "requested": member["mode"]}
    if key and fork_over_view(table, view):
        # The fork wins (the user, 2026-12-06): the case works in its proving session's whole checkout. The entry's
        # copy keeps the view as it was declared, with its digest, and says that it was not applied: rounds.narrows
        # reads that, so nothing narrows the checkout, nothing is withheld and no exposure is looked for. What the
        # view names for the case (its hints, its previous report) still reaches its comparison (worker_view.inputs).
        resolved_view["notApplied"] = {"narrow": True, "session": key, "why": (
            f"its declared view {view['name']} asks to narrow its checkout and was not applied: the case is a turn of the "
            f"forked proving session {key}, which works in one whole checkout and knows what its brief's session knew. "
            f"The fork wins over the view (the user, 2026-12-06); the files the view names were given to the case as "
            f"paths in that checkout")}
        view = resolved_view
    # What the other views of its round list and its own does not: hidden from it wherever it is (worker_view.hidden),
    # when its view narrows its checkout. A view that does not hides nothing, and withholds nothing.
    if rounds.narrows(view):
        mine = {a["path"] for a in view.get("assets") or []}
        withheld = {a["path"] for other in declaration["views"].values() for a in other.get("assets") or []}
        # A new queue entry can keep the original brief's filename under a different name.
        parent_copy = (named(q, data, parent) or {}).get("copy")
        if parent_copy:
            withheld.add(parent_copy)
            withheld.add(f"llm-dlc/loops/{Path(parent_copy).stem}-results.md")
        if withheld - mine:
            resolved_view["withheld"] = sorted(withheld - mine)
    if view["mode"] == "fork":   # reached only with `fallback: fresh` (view_refusal): the fork itself is not built
        resolved_view.update(session="fresh", effective="fresh", fallbackTaken=(
            f"fresh: starting a case's session as a fork is not built, so the worker began without the context of the session "
            f"{view['forkOf']}; it was given the view's assets and nothing else of the project"))
    queue_state.update_entry(child, view=resolved_view)
    queue_state.discard_field(child, "generatorRun", None)   # the line produces a delegated review: no run is waited for


# -- settle

class Facts:
    """What a membership's outcome is read from: the landed line and the queue (rounds.outcome_of)."""

    def __init__(self, q, root: Path):
        self.q, self.root, self.landed = q, root, q.Landed(root)

    def _review(self, path: str, commit: str | None = None):
        revision = commit or self.landed.commit
        raw = self.q.landed_bytes(self.root, path, revision) if revision else None
        if raw is None:
            return None, None
        try:
            return json.loads(raw), hashlib.sha256(raw).hexdigest()
        except ValueError:
            return None, None

    def reported(self, entry: dict):
        if not entry.get("project"):
            return None
        path = f"{entry['project']}/review.json"
        review, sha = self._review(path)
        pair = self.landed.json(f"{entry['project']}/comparison.json") if review else None
        same, _ = self.q.reported_for(pair, review)
        return {"review": path, "reviewSha256": sha, "commit": self.landed.commit} if same else None

    def observed(self, record: dict):
        return self._observed(record)[0]

    def missing(self, record: dict):
        """Why no review answers an observed member: what was looked for, and what the landed line holds."""
        return self._observed(record)[1]

    def _observed(self, record: dict):
        """The reported review an observed member takes, found by what identifies it: the pull request, both
        revisions where the position pins them, and the assessment key. First as the member names it (its path, at
        the commit it was read at), then on the landed line as it is: a commit a member names may have left the
        line since (a rewrite of the line's history did that to Kafka #24425's review on 2026-12-05, and the member
        was refused though the review was there). Returns (evidence, None) or (None, why)."""
        key = json.dumps([record.get("url"), record.get("assessment"), record.get("origin"), record.get("pinned")], sort_keys=True)
        if key in getattr(self, "_seen", {}):
            return self._seen[key]
        origin, pins, url, assessment = record.get("origin") or {}, record.get("pinned"), record["url"], record.get("assessment") or None

        def read(path, commit=None):
            review, sha = self._review(path, commit)
            named_ = (self.q.review_identity(review) or {}) if isinstance(review, dict) else {}
            fits = bool(isinstance(review, dict) and review.get("state") == "reported" and named_.get("url") == url
                        and (named_.get("assessment") or None) == assessment
                        and (not pins or (named_.get("parent"), named_.get("landed")) == (pins["parent"], pins["fix"])))
            return review, sha, named_, fits

        def evidence(path, sha, commit, named_, how=None):
            return {"review": path, "reviewSha256": sha, "commit": commit,
                    "revisions": {"parent": named_.get("parent"), "fix": named_.get("landed")}, **({"foundBy": how} if how else {})}

        on_line = bool(origin.get("commit")) and self.landed.commit and self.q.landed_holds(self.root, origin["commit"], self.landed.commit)
        out = None
        if on_line and origin.get("review"):
            _, sha, named_, fits = read(origin["review"], origin["commit"])
            if fits:
                out = (evidence(origin["review"], sha, origin["commit"], named_), None)
        if out is None:
            listed = getattr(self.q, "landed_reviews", None)
            paths = list(dict.fromkeys([*([origin["review"]] if origin.get("review") else []), *(listed(self.root, url, self.landed.commit) if listed and self.landed.commit else [])]))
            matches, there = [], []
            for path in paths:
                review, sha, named_, fits = read(path)
                if not isinstance(review, dict):
                    continue
                there.append(f"{path} ({review.get('state') or 'no state'}, " + (f"of {named_.get('url')}, " if named_.get("url") != url else "")
                             + f"assessment {named_.get('assessment') or 'original'}, "
                               f"{str(named_.get('parent'))[:12]}..{str(named_.get('landed'))[:12]})")
                if fits:
                    matches.append((path, sha, named_))
            wanted = (f"a reported review of {url}" + (f" at {pins['parent'][:12]}..{pins['fix'][:12]}" if pins else "")
                      + f" under the assessment {assessment or 'original'}")
            named_as = (f"{origin.get('review')} at {str(origin.get('commit'))[:12]}"
                        + ("" if on_line else ", a commit that is not on the landed line"))
            if len(matches) == 1:
                path, sha, named_ = matches[0]
                out = (evidence(path, sha, self.landed.commit, named_,
                                f"its identity (the pull request, {'both revisions' if pins else 'its revisions as reported'} and the "
                                f"assessment key), on the landed line as it is: the member names {named_as}"), None)
            elif matches:
                out = (None, f"{len(matches)} reviews on the landed line are {wanted} ({', '.join(m[0] for m in matches)}): the "
                             f"position pins both revisions (`revisions`) to say which")
            else:
                out = (None, f"no review on the landed line ({str(self.landed.commit)[:12]}) is {wanted}. Looked for: the review as named "
                             f"({named_as}), then every review of the pull request on the line. There: "
                             + ("; ".join(there[:8]) + (f"; and {len(there) - 8} more" if len(there) > 8 else "") if there else
                                "no review of this pull request"))
        self.__dict__.setdefault("_seen", {})[key] = out
        return out

    def stopped(self, entry: dict):
        return (entry.get("budgetStop") or {}).get("why")


def members_state(q, data: dict, parent: str, round_: str) -> str:
    """Where a round's members stand, in one digest: each one's entries with their state, the steps they have taken,
    their runs, whether they wait, and what set them aside. It changes with every start, landing and disposition, so
    a round's last progress is the last time this changed (until 2026-12-06 it was the last change of the outcomes'
    counts, and a round whose cases landed phase after phase read as without progress for hours)."""
    rows = []
    for slot, chain in sorted(carriers(q, data, parent, round_).items()):
        for key, e in chain:
            rows.append([slot, key, e["name"], e.get("state"), list(e.get("done") or []), sorted((e.get("runs") or {}).items()),
                         bool(e.get("waiting")), bool(e.get("attention")), ((e.get("deadLetter") or {}).get("blocker") or {}).get("why")])
    return rounds.digest(rows)


def looked_at(q, data: dict, entry: dict) -> bool:
    """Whether the round ENTRY waits for has been looked at as its members stand now (settle). A round is not judged
    stuck on what an earlier look saw: its members may have been set aside, or landed, since."""
    waits = entry.get("awaiting") or {}
    return (waits.get("progress") or {}).get("membersState") == members_state(q, data, entry["name"], waits.get("round"))


def records_of(root: Path, parent: str, round_: str) -> dict[str, dict]:
    out = {}
    for path in sorted((root / rounds.folder(parent, round_) / "members").glob("*.json")):
        record = json.loads(path.read_bytes())
        out[record["slot"]] = record
    return out


def effective(q, root: Path, chain: list[dict]) -> dict:
    """What a member's entries really ran with: their runs with their sessions, the tool revision the case's
    generation was stamped with, the mode that was in force, and what its checkout held (`checkout`).

    Under a view that narrows (rounds.narrows), `only its view`, or in how many phases it was not narrowed. A run
    whose own record says a leg of it was started under a narrowed view counts so too, whatever the entry's view
    says now: an entry bound before 2026-12-06, when every declared view narrowed, holds a view without `narrow`.
    Under a declared view that did not narrow, `whole`, with the reason (`checkoutWhy`): the worker was shown the
    whole line by its own view, which is no exposure. Under the line as it stands nothing is said, as before."""
    runs, shown = {}, {}
    for entry in chain:
        for phase, run in (entry.get("runs") or {}).items():
            record = q.single_run.Run(root, run).read()
            runs[phase] = {"run": run, "session": record.get("session"), "client": record.get("client"), "model": record.get("model"),
                           "legs": len(record.get("legs") or []), **({"forkOf": record["fork"]} if record.get("fork") else {})}
            shown[phase] = record.get("view")
    entry = chain[-1]
    view = entry.get("view") or {}
    checkout = {}
    if view.get("notApplied"):
        # A fork case under a view that asked to narrow: the declared view was not applied, and the receipt says why.
        checkout = {"checkout": rounds.WHOLE, "checkoutWhy": view["notApplied"]["why"], "viewNotApplied": view["notApplied"]}
    elif rounds.narrows(view) or any(shown.values()):
        open_ = [phase for phase, leg in shown.items() if not (leg or {}).get("enforced")]
        checkout = {"checkout": rounds.NARROWED if not open_ else f"not narrowed in {len(open_)} of {len(runs)} phase(s)"}
    elif view.get("mode") not in (None, "ordinary"):
        checkout = {"checkout": rounds.WHOLE, "checkoutWhy": "its view does not narrow: a view hides nothing unless it asks to (`narrow: true`)"}
    # A case of a forked proving session: the life it ran under, the session it was a turn of, and what that session
    # was forked from, or why it began fresh (proving.began), so that the lives can be compared from the receipts.
    fork = (entry.get("member") or {}).get("fork")
    return {"runs": runs, "toolRevision": entry.get("toolRevision"), "generation": entry.get("generation"), **checkout,
            **({"fork": fork} if fork else {}),
            "mode": view.get("effective") or view.get("mode") or "ordinary", "requestedMode": view.get("requested") or view.get("mode") or "ordinary",
            **({"viewSha256": view["sha256"]} if view.get("sha256") else {}),
            **({"fallback": view["fallbackTaken"]} if view.get("fallbackTaken") else {}),
            **({"landed": entry["landed"]} if entry.get("landed") else {})}


def costs_of(q, root: Path, data: dict, executions: list[tuple[str, str, str]], referenced: int = 0) -> dict:
    """What a set of executions cost, each once: EXECUTIONS are (who, phase, run), and a run named twice counts once
    (two memberships that share an execution, a restart, a repeated collection). `actualUsd` is what the runs' turns
    reported; `estimatedUsd` what is known only from the cycles the watcher was asked about; `reservedUsd` what the
    ledger still holds for a phase that is open; turns with no cost and executions with no cost record are counted,
    never priced. REFERENCED: reviews that were taken as inputs and cost nothing new here."""
    ledger = (data.get("assemblyLedger") or {}).get("phases") or {}
    rows, seen = [], set()
    totals = {"executions": 0, "turns": 0, "actualUsd": 0.0, "estimatedUsd": 0.0, "reservedUsd": 0.0, "unknownTurns": 0,
              "unpricedExecutions": 0, "starts": 0, "referenced": referenced}
    for who, phase, run in executions:
        if run in seen:
            continue
        seen.add(run)
        said = q.proof_line.run_spent(root, run)
        held = ledger.get(run) or {}
        row = {"for": who, "phase": phase, "run": run}
        if said and said.get("basis") == "the run's turns":
            row.update(actualUsd=round(said["cents"] / 100, 2) if "usd" not in said else said["usd"], turns=said["turns"],
                       unknownTurns=said.get("unknownTurns", 0), basis="the run's turns")
            exact = q.single_run.session_costs.spent(q.single_run.Run(root, run).dir) or {}
            row["actualUsd"] = round(exact.get("usd", row["actualUsd"]), 6)
            totals["actualUsd"] += row["actualUsd"]
        elif said:
            row.update(estimatedUsd=round(said["cents"] / 100, 2), turns=said["turns"], unknownTurns=0, basis=said["basis"])
            totals["estimatedUsd"] += row["estimatedUsd"]
        else:
            row.update(unpriced=True, turns=0, unknownTurns=0, basis="no cost on record for this execution")
            totals["unpricedExecutions"] += 1
        if held.get("open"):
            reserved = max(0, (held.get("reservedCents") or 0) - (held.get("reportedCents") or 0)) / 100
            if reserved:
                row["reservedUsd"] = round(reserved, 2)
                totals["reservedUsd"] += reserved
        totals["executions"] += 1
        totals["turns"] += row["turns"]
        totals["unknownTurns"] += row["unknownTurns"]
        # A case's starts are its admissions in the ledger; a brief's run has no row there, and each of its legs was a start.
        totals["starts"] += held.get("admissions") or len(q.single_run.Run(root, run).read().get("legs") or []) or (1 if said else 0)
        rows.append(row)
    for key in ("actualUsd", "estimatedUsd", "reservedUsd"):
        totals[key] = round(totals[key], 6)
    return {"executions": rows, "totals": totals,
            "note": "each execution once, by its run; a turn that reported no cost and an execution with no cost record are counted and not priced"}


def executions_of(entries: list[dict]) -> list[tuple[str, str, str]]:
    return [(e["name"], phase, run) for e in entries for phase, run in (e.get("runs") or {}).items()]


def _problem(q, root: Path, name: str, step: str, exc) -> str | None:
    """What kept NAME's round from STEP (`release`, `settle`) in this call, as the report says it. The queue's log gets
    one line for it when it is new, not one a poll: the entry remembers what it last said for the step, and forgets it
    when the step goes through (EXC None)."""
    text = f"{step}: {name}: {exc}" if exc is not None else None
    if text is None and not ((named(q, q.read(root), name) or {}).get("awaiting") or {}).get("problems"):
        return None   # the usual poll: nothing was wrong and nothing is: the queue is not written for it
    new, round_ = False, None
    with q.locked(root) as data:
        entry = named(q, data, name)
        if entry and entry.get("awaiting") is not None:
            round_ = entry["awaiting"].get("round")
            new = queue_state.round_problem(entry, step, text)
    if new:
        q.log(root, "round-problem", name, round=round_, step=step, why=str(exc))
    return text


def _said(q, report: dict | None, problems: list[str]) -> None:
    """What kept single rounds from a release or a seal: in the report of the `next` that asked, else raised."""
    if problems and report is None:
        raise q.Problem("; ".join(problems))
    if problems:
        report.setdefault("roundProblems", []).extend(problems)


def _settle_one(q, root: Path, name: str) -> dict | None:
    """One brief's round: its progress on record, and its receipt, summary and seal once every member is accounted for."""
    data = q.read(root)
    entry = named(q, data, name)
    round_ = entry["awaiting"]["round"]
    state = rounds.rounds_of(entry)[round_]
    base = rounds.folder(name, round_) / "results"
    existing = sorted((root / base).glob("*.json"))
    if existing:
        receipt = json.loads(existing[0].read_bytes())
        target = base / existing[0].name
    else:
        # The look itself is on record, with the members as they stand, before anything can end it early (a
        # release that has not finished, a declaration that cannot be read): whether a round is stuck is judged on
        # what was seen now, and its last progress is the last time its members moved.
        seen = members_state(q, data, name, round_)
        if (entry["awaiting"].get("progress") or {}).get("membersState") != seen:
            with q.locked(root) as fresh:
                mine = named(q, fresh, name)
                if mine and mine.get("awaiting"):
                    progress = {**mine["awaiting"].get("progress", {}), "membersState": seen, "at": q.now()}
                    queue_state.round_progress(mine, progress, changed_at=q.now())
        try:
            declaration = landed_declaration(q, root, entry, round_)
        except (q.Problem, rounds.Problem):
            return None
        records = records_of(root, name, round_)
        members = rounds.memberships(declaration)
        if any(m["slot"] not in records for m in members):
            return None   # its release has not finished
        carried = carriers(q, data, name, round_)
        facts = Facts(q, root)
        outcomes, children = {}, []
        for m in members:
            chain = carried.get(m["slot"]) or []
            # The entry that stands for the member now: the last of its chain that is not done, else the last.
            key, child = next(((k, e) for k, e in chain if e.get("state") != "done"), chain[-1] if chain else (None, None))
            outcomes[m["slot"]] = q.recordable(root, rounds.outcome_of(records[m["slot"]], child, key, facts))
            if chain:
                outcomes[m["slot"]]["effective"] = effective(q, root, [e for _, e in chain])
                children.extend(e for _, e in chain)
        pending = [slot for slot, o in outcomes.items() if o["state"] not in rounds.TERMINAL]
        progress = {"pending": len(pending), "of": len(members), "byOutcome": _counted(outcomes), "at": q.now(), "membersState": seen}
        with q.locked(root) as fresh:
            mine = named(q, fresh, name)
            if mine and mine.get("awaiting"):
                before = mine["awaiting"].get("progress") or {}
                changed_at = progress["at"]
                if before.get("byOutcome") == progress["byOutcome"] and before.get("at"):
                    progress["at"] = before["at"]   # nothing moved since the look above: its time stands
                    changed_at = None
                queue_state.round_progress(mine, {**progress, "pendingSlots": pending[:40]}, changed_at=changed_at)
        if pending:
            return None
        exposures = q.member_exposures(root, declaration, records, outcomes, children) if hasattr(q, "member_exposures") else {}
        if hasattr(q, "fork_questions_counted"):
            q.fork_questions_counted(root, data, state["family"])   # a question a fork asked is a turn of its case's run
        observed = sum(1 for o in outcomes.values() if o["state"] == "observed")
        receipt = rounds.results(declaration, records, outcomes, family=state["family"], at=q.now(), line=q.line(root),
                                 exposures=exposures, costs=costs_of(q, root, data, executions_of(children), referenced=observed),
                                 waited={"since": entry["awaiting"]["since"], "until": q.now()})
        target = base / f"{receipt['sealSha256']}.json"
        immutable.publish(root / target, (json.dumps(receipt, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode())
    summary = target.with_suffix(".md")
    if not (root / summary).is_file():
        immutable.publish(root / summary, rounds.summary_text(receipt, str(target)).encode())
    published = q.publish_sealed(root, name, round_) if hasattr(q, "publish_sealed") else []
    # The receipt is on the line before the queue says the round is settled: a call cut off at the commit is
    # finished by the next one (the receipt on file is found, the log's line is not written twice), and no brief
    # is returned to with a summary the line does not hold.
    if not _logged(q, root, "settled", name, receipt["sealSha256"]):
        q.log(root, "settled", name, round=round_, sealSha256=receipt["sealSha256"], results=str(target),
              byOutcome=receipt["denominator"]["byOutcome"], blockers=len(rounds.blocked(receipt)),
              **({"heldByPolicy": len(held)} if (held := rounds.policy_held(receipt)) else {}), exposures=len(receipt["exposures"]))
    q.commit(root, [str(target), str(summary), *published, q.LOG], f"Seal round {round_} of {name}",
             f"Every membership of round {round_} of the brief {name} has a landed report or a recorded disposition "
             f"({', '.join(f'{n} {s}' for s, n in sorted(receipt['denominator']['byOutcome'].items()))}). The results receipt "
             f"{target} is the round's one record of them, and {summary} is what the brief's next phase is given.")
    observe_round(root, receipt)
    with q.locked(root) as fresh:
        mine = named(q, fresh, name)
        if not mine or (mine.get("awaiting") or {}).get("round") != round_:
            return None   # given up while its seal was written (`rounds abandon`): nothing waits for it any more
        queue_state.transition(mine, "round-seal", "queue", "receipt committed", round_id=round_, plan=state["planSha256"], record={"sealSha256": receipt["sealSha256"], "results": str(target), "summary": str(summary),
                                       "at": q.now(), "byOutcome": receipt["denominator"]["byOutcome"]})
        # `setAside`: the entries the seal recorded as set aside (blocked, or held by policy). They stay with this
        # round's record (dead_letter.closed_with_round); a member the seal recorded otherwise does not.
        rounds.rounds_of(mine)[round_].update(state="sealed", sealSha256=receipt["sealSha256"], results=str(target),
                                              summary=str(summary), sealedAt=receipt["sealedAt"],
                                              setAside=sorted(m["outcome"]["entry"] for m in receipt["members"]
                                                              if m["outcome"].get("state") in ("blocked", "held-by-policy") and m["outcome"].get("entry")))
        # A fork with the life `round` served this round alone (proving.py): it is closed with the seal, and the next
        # round's first case forks the brief's session afresh, with the brief's review of this round in the copy.
        ended = proving.round_sealed(fresh, name, round_, at=q.now())
    for row in ended:
        q.log(root, "proving-session-ended", name, round=round_, **row)
    if hasattr(q, "fork_record_refresh"):
        q.fork_record_refresh(root, q.read(root), state["family"],
                              f"Round {round_} of {name} was sealed: the record of the family's forks takes the round's facts, and "
                              f"its entries wait for the brief's curation.")
    kept_back = q.unpublished_sealed(root, name, round_) if hasattr(q, "unpublished_sealed") else []
    return {"parent": name, "round": round_, "sealSha256": receipt["sealSha256"], "results": str(target),
                   "byOutcome": receipt["denominator"]["byOutcome"],
                   **({"provingSessionsEnded": ended} if ended else {}),
                   # A note that was sealed until this round and whose text this machine does not have stays a digest.
                   **({"sealedNotesNotPublished": kept_back} if kept_back else {})}


def settle(q, root: Path, report: dict | None = None) -> list[dict]:
    """Write the results receipt of every round whose members have all a landed report or a terminal disposition, and
    mark its brief's return as due. A round with a receipt on file is sealed by that receipt, whatever has happened
    to its cases since."""
    sealed, problems = [], []
    for name in [e["name"] for e in parents(q, q.read(root), settled=False)]:
        # Each brief's round by itself: one that cannot be sealed now (its commit fails) keeps no other from its seal.
        try:
            row = _settle_one(q, root, name)
            _problem(q, root, name, "settle", None)
        except (q.Problem, rounds.Problem, families.Problem, OSError, ValueError) as exc:
            problems.append(_problem(q, root, name, "settle", exc))
            continue
        if row:
            sealed.append(row)
    _said(q, report, problems)
    if report is not None and sealed:
        report.setdefault("settledRounds", []).extend(sealed)
    return sealed


def _logged(q, root: Path, action: str, name: str, seal: str) -> bool:
    """Whether the queue's log has this round's line already (a call that was cut off after it wrote it)."""
    try:
        lines = queue_state.journal_lines(root)
    except OSError:
        return False
    for line in reversed(lines):
        if seal in line:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if (row.get("action"), row.get("name"), row.get("sealSha256")) == (action, name, seal):
                return True
    return False


def _counted(outcomes: dict) -> dict:
    counts = {}
    for o in outcomes.values():
        counts[o["state"]] = counts.get(o["state"], 0) + 1
    return counts


def budget_stop(q, root: Path, data: dict, why: str) -> list[str]:
    """For a round declared with {"budget": "seal"}, when the dispatcher says the budget is exhausted: each member
    that could go on only with a start the budget no longer allows is recorded as budget-stopped, so that the round
    returns with what it has. One that has not begun leaves the queue. One that has begun keeps what it landed and
    its place: it goes on as an ordinary case of its family when the budget allows, outside the round's seal. A
    budget stop authorizes no spend: a member with a session at work or a landing due finishes under what was
    admitted for it, and is asked again when its next start is due."""
    stopped = []
    policy = {**q.proof_line.DEFAULTS, **(data.get("assembly") or {})}
    ledger = data.get("assemblyLedger") or {}
    cap, most, unlimited = policy["maxSpendCents"], policy["maxStarts"], q.proof_line.UNLIMITED

    def refused(child: dict, stage: str) -> bool:
        """Whether the budget refuses this member's own next start. Limits by batch are each batch's: a member of
        another batch, which only waits for a slot, is not stopped for a batch that is spent."""
        if " intake share exhausted" in why:
            return bool(q.proof_line.intake_limit((child.get("member") or {}).get("mergeIntake"), ledger,
                                                  q.proof_line.reservation(policy, stage)))
        if policy.get("limitScope") != "batch":
            return True   # one budget for all that is dispatched: the dispatcher's word is for every start
        started, spent = q.proof_line.scope_usage(ledger, policy, q.dead_letter.batch_of(root, data, child))
        return (most != unlimited and started >= most) or (cap != unlimited and spent + q.proof_line.reservation(policy, stage) > cap)

    active = families.active(data)
    for parent in parents(q, data, settled=False):
        round_ = parent["awaiting"]["round"]
        if (rounds.rounds_of(parent)[round_].get("policy") or {}).get("budget") != "seal":
            continue
        if active and families.key_of(parent) != active:
            continue   # the dispatcher spoke for the active family: a parked family's round is asked in its own turn
        for chain in carriers(q, data, parent["name"], round_).values():
            key, child = next(((k, e) for k, e in chain if e.get("state") != "done"), (None, None))
            if child is None or key != "entries" or child.get("state") == "removed" or child.get("budgetStop"):
                continue
            due = next((n for n in q.steps_of(q.effective(data, child)) if n not in child.get("done", [])), None)
            if not due or not due.endswith("-start") or not refused(child, due.split("-")[0]):
                continue
            queue_state.update_entry(child, budgetStop={"why": why, "at": q.now(), "before": due})
            if not any(e.get("runs") or e.get("done") for _, e in chain):
                queue_state.transition(child, "remove", "queue", "round member removed")
                queue_state.update_entry(child, disposition=f"budget-stopped with round {round_} of {parent['name']}", ended=q.now())
            stopped.append(child["name"])
    return stopped


# -- resume

def resume_text(q, root: Path, entry: dict, cont: str, fresh: dict | None = None, *, open_ended=False) -> str:
    waits = entry["awaiting"]
    settled = waits["settled"]
    state = rounds.rounds_of(entry)[waits["round"]]
    counts = ", ".join(f"{n} {s}" for s, n in sorted(settled["byOutcome"].items()))
    policy = settled["byOutcome"].get("held-by-policy")
    said = (f" {policy} of its memberships {'is' if policy == 1 else 'are'} held by policy after a provider filter stop: "
            f"{rounds.POLICY_NOTE}. Such a member is not a blocked case, and a reassessment of the same material is not declared."
            if policy else "")
    text = (f"Round {waits['round']} of this brief is back: every membership of it has a landed report or a recorded disposition "
            f"({counts}).{said} Its results are in `{settled['summary']}`, and the receipt behind them is `{settled['results']}` (seal "
            f"`{settled['sealSha256'][:12]}`). Read them first. You declared the round to decide this: {state.get('decision')}\n\n"
            f"This is phase {rounds.phase_number(entry)} of the brief. The round's first attempts are sealed: a repeat of one is "
            f"another assessment, declared as a `reassessment` that names it. If the brief calls for another delegated round "
            f"(`python3 llm-dlc/tools/brief_queue.py delegate FILE`), commit, say which round waits, and end your turn")
    text += (". Otherwise report progress and the most valuable next direction.\n\n" if open_ended else
             "; when the brief's stopping point is reached, say so.\n\n")
    curation = q.fork_curation(root, entry, waits["round"]) if hasattr(q, "fork_curation") else None
    if curation:
        text += curation.rstrip() + "\n\n"
    if fresh:
        text += (f"You are in a new session: {fresh['why']}. What the session before knew is in the repository: the brief, the "
                 f"landed checkpoint of its last phase ({fresh.get('checkpoint') or 'the line'}), the brief's rounds under "
                 f"`{rounds.FOLDER}/{entry['name']}/`, and the results above. Reconstruct where the work stands from those "
                 f"before you go on.\n\n")
    return text + cont


def session_there(q, root: Path, record: dict) -> str | None:
    """Why the run's saved session cannot be continued, or None when it can."""
    session, folder = record.get("session"), Path(record.get("folder") or root)
    if not session:
        return "the run has no session on record"
    if (client := record.get("client") or "claude") in ("codex", "agy"):
        return None if q.single_run.agent_client.binding(session, folder) else f"the {'Codex thread' if client == 'codex' else 'Agy conversation'} of session {session} is no longer bound in {folder}"
    return None if q.run_common.transcript(folder, session).exists() else f"the transcript of session {session} is gone from {folder}"


def over_budget(q, data: dict) -> dict | None:
    """Why an evaluator's phase cannot be started under the spend limit as it is now ({"reserve", "spent", "cap"}), or
    None: its reservation must fit, as a case's phase must. Asked each time the return is due, and when the queue
    decides whether the brief's family has something to do (families.stand): a limit raised since is seen at once."""
    policy = {**q.proof_line.DEFAULTS, **(data.get("assembly") or {})}
    cap = policy["maxSpendCents"]
    if not data.get("assembly") or cap == q.proof_line.UNLIMITED:
        return None
    _, spent = q.proof_line.scope_usage(data.get("assemblyLedger") or {}, policy)
    reserve = q.proof_line.reservation(policy, "domain")
    return {"reserve": reserve, "spent": spent, "cap": cap} if spent + reserve > cap else None


def resume(q, root: Path, data: dict, entry: dict, s: dict) -> dict:
    """Start the brief's next phase, once for its round's seal. Returns the stop to report (a run started, or why not)."""
    name, waits = entry["name"], entry["awaiting"]
    round_, settled = waits["round"], waits["settled"]
    state = rounds.rounds_of(entry)[round_]
    last = entry["phases"][-1]
    run = last["run"]
    record = q.single_run.Run(root, run).read()
    # What a `next` that was cut off between the start and its record left: the start's intent, on file before the
    # start was made (in the queue's own folder, beside the queue: it is the queue's note to itself, not a record).
    note = root / "llm-dlc" / "loop-summaries" / f"round-return-{name}-{round_}.json"
    try:
        intent = json.loads(note.read_text())
    except (OSError, ValueError):
        intent = None
    if intent and intent.get("sealSha256") != settled["sealSha256"]:
        intent = None
    if state.get("resumed"):
        raise q.Problem(f"round {round_} of {name} has been given to its brief already ({state['resumed'].get('run')}): one return a seal")
    began = None
    if intent and intent.get("run") and len(q.single_run.Run(root, intent["run"]).read().get("legs") or []) > intent["priorLegs"]:
        began = {"run": intent["run"], "fresh": intent.get("fresh"), "recovered": True}   # started by a `next` that was cut off
    if began is None:
        if over := over_budget(q, data):
            waits["blocked"] = {"kind": "budget", "at": q.now(),
                                "why": f"the evaluator's phase reserves {over['reserve']} cents, and {over['spent']} of {over['cap']} are "
                                       f"charged: its summary is kept ({settled['summary']}), and it is started when the limit allows"}
            return {"awaitingBudget": name, "round": round_, "next": waits["blocked"]["why"]}
        waits.pop("blocked", None)
        _, cont = q.prompt_files(root, entry, s)
        gone = session_there(q, root, record)
        handed = None if gone else q.handover(root, s, record["session"])
        fresh = None
        if gone:
            fresh = {"why": gone, "from": record.get("session"), "checkpoint": last.get("line")}
        elif handed["did"] == "new-session":
            fresh = {"why": handed["why"], "from": record.get("session"), "checkpoint": last.get("line")}
        folder = Path.home() / ".cache" / "in-the-loop" / "prompts"
        folder.mkdir(parents=True, exist_ok=True)
        first = folder / f"{name}-round-{round_}.txt"
        first.write_text(resume_text(q, root, entry, cont.read_text(), fresh, open_ended=s.get("ending") == "open"))
        target = f"{name}-p{rounds.phase_number(entry)}" if fresh else run
        q.single_run.Run(root, target)   # the name must be a run's
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(json.dumps({"run": target, "priorLegs": len(q.single_run.Run(root, target).read().get("legs") or []),
                                    "sealSha256": settled["sealSha256"], "at": q.now(), **({"fresh": fresh} if fresh else {})}))
        if fresh:
            ran = q.ran_with(entry, {**s, "session": "new"}, *q.resolved(data, entry), "domain")
            ran["round"] = {"returns": round_, "phase": rounds.phase_number(entry), "sessionChange": fresh}
            out = q.run_tool(root, "start", target, "--prompt-file", str(first), "--continue-file", str(cont), "--brief", entry["copy"],
                             "--client", s["client"], "--model", s["model"], "--effort", s["effort"], "--workspace", s["workspace"],
                             "--memory", s["memory"], "--cycles", s["cycles"], "--queue-record", json.dumps(ran, sort_keys=True))
        else:
            # Preserve the session and its saved message. The delivery of each cycle appends this leg's policy.
            ran = dict(record.get("queue") or q.ran_with(entry, s, *q.resolved(data, entry), "domain"))
            ran["settings"] = {**(ran.get("settings") or {}), "proofMode": s["proofMode"]}
            ran["from"] = {**(ran.get("from") or {}), "proofMode": q.resolved(data, entry)[1]["proofMode"]}
            out = q.run_tool(root, "start", run, "--prompt-file", str(first), "--queue-record", json.dumps(ran),
                             *(["--compact-first"] if handed and handed["did"] == "compact-first" else []))
        began = {"run": target, "fresh": fresh, "session": out.get("session"), "handover": handed}
    target = began["run"]
    after = q.single_run.Run(root, target).read()
    queue_state.bind_run(entry, "domain", target)
    queue_state.transition(entry, "resume-round", "queue", "returned receipt", round_id=round_, plan=waits["planSha256"], seal=settled["sealSha256"])
    state["resumed"] = {"at": q.now(), "run": target, "leg": len(after.get("legs") or []), "session": after.get("session"),
                        "sealSha256": settled["sealSha256"], **({"sessionChange": began["fresh"]} if began.get("fresh") else {}),
                        **({"recovered": True} if began.get("recovered") else {})}
    queue_state.update_entry(entry, lastRound={"round": round_, **settled})
    client = after.get("client") or s["client"]
    q.session_record.note(data, after.get("session"), client=client, kind=s["kind"], entry=name, phase="domain", run=target,
                          at=q.now(), workspace=s.get("workspace"))
    if began.get("fresh"):
        q.record_session(data, client, after.get("session"), s["kind"] if entry.get(q.SETTINGS_BY) else None)
    return {"started": target, "session": after.get("session"), "round": {"returns": round_, "phase": rounds.phase_number(entry),
                                                                           "sealSha256": settled["sealSha256"], "summary": settled["summary"]},
            **({"sessionChange": began["fresh"]} if began.get("fresh") else {}),
            **({"handover": began["handover"]} if began.get("handover") else {}),
            "next": f"watch it (`single_run.py wait {target}` as a background task); when it has finished, `brief_queue.py next --finished`"}


# -- giving a round up

def abandon(q, root: Path, name: str, reason: str) -> dict:
    """Close a brief whose round is out, on a person's or the watcher's word: the round is recorded as abandoned, its
    members that have not begun leave the queue with that disposition, and those at work finish as ordinary cases
    with their own evidence. The brief is done; nothing is given to it."""
    with q.locked(root) as data:
        entry = named(q, data, name)
        waits = (entry or {}).get("awaiting")
        if not waits:
            raise q.Problem(f"{name} waits for no round")
        round_ = waits["round"]
        left, at_work = [], []
        for child in everywhere(q, data):
            member = child.get("member") or {}
            if (member.get("parent"), member.get("round")) != (name, round_) or child.get("state") in ("done", "removed"):
                continue
            if child.get("runs") or child.get("done"):
                at_work.append(child["name"])
            else:
                queue_state.transition(child, "remove", "queue", "round member removed")
                queue_state.update_entry(child, disposition=f"abandoned with round {round_} of {name}: {reason}", ended=q.now())
                left.append(child["name"])
        rounds.rounds_of(entry)[round_].update(state="abandoned", abandonedAt=q.now(), reason=reason, withdrawn=left, leftAtWork=at_work)
        queue_state.transition(entry, "abandon-round", q.actor_role(), "operator abandoned round", round_id=round_, plan=entry["awaiting"]["planSha256"])
        queue_state.update_entry(entry,  ended=q.now(), disposition=f"abandoned while round {round_} was out: {reason}")
        ended = proving.parent_ended(data, name, at=q.now())   # its forks are closed with it; one at work is closed when its turn lands (proving.overdue)
        for row in ended:
            q.log(root, "proving-session-ended", name, **row)
        if ended and hasattr(q, "fork_record_refresh"):
            q.fork_record_refresh(root, data, families.key_of(entry), f"The brief {name} was abandoned, and its forks ended with it.")
        if q.effective(data, entry).get("holdAfter") == "yes" and not data.get("hold"):
            # As at its last step (brief_queue.next_steps): it is done, and a person looks before the next brief starts.
            queue_state.transition(data, "hold", "queue", "holdAfter", record={"since": q.now(), "by": f"the queue, after {name} (holdAfter=yes)",
                            "reason": f"{name} is done (its round {round_} was abandoned): a person looks at it before the next brief starts"})
    q.log(root, "round-abandoned", name, round=round_, reason=reason, withdrawn=left, leftAtWork=at_work)
    q.log(root, "done", name, disposition="abandoned")
    q.commit(root, [q.LOG], f"Abandon round {round_} of {name}", reason)
    return {"abandoned": round_, "parent": name, "withdrawn": left, "leftAtWork": at_work}


# -- history, read as a family

PROJECTION = "round-projection/v1"


def projection(q, root: Path, data: dict, *, batch: str | None = None, parent: str | None = None) -> dict:
    """A batch that was submitted before rounds existed, or the cases a brief's own run submitted, as a family would
    hold them: each position with its entry, its outcome and review, its hold, what ran for it and what that cost.
    Read from the queue, its runs' records and the landed line, and written nowhere: no entry, record or review of
    the batch is changed, a held entry stays held, and a first attempt stays the first attempt it was. What a round
    would have recorded and history did not (a declared view, a membership record, a seal) is listed as missing."""
    found = [(key, e) for key in ("entries", "deadLetter") for e in data.get(key) or []]
    by_name = {e["name"]: (key, e) for key, e in found}
    owner = None
    if batch:
        heads = sorted(((key, e) for key, e in found if (e.get("submission") or {}).get("batch") == batch),
                       key=lambda row: row[1]["submission"].get("position") or 0)
        if not heads:
            raise q.Problem(f"no entry of the batch {batch} is in the queue or its dead-letter list")
    else:
        owner = (by_name.get(parent or "") or (None, None))[1]
        if owner is None:
            raise q.Problem(f"no queue entry {parent}")
        runs = set((owner.get("runs") or {}).values())
        heads = [(key, e) for key, e in found if (e.get("generatorRun") or {}).get("run") in runs and not e.get("generatedBy")]
    try:
        held_batches = json.loads((root / "llm-dlc/loops/dead-letter-holds.json").read_bytes()).get("batches") or {}
    except (OSError, ValueError):
        held_batches = {}
    facts = Facts(q, root)
    rows, executions, references = [], [], 0
    for n, (key, head) in enumerate(heads, 1):
        chain = [(key, head)]
        child = by_name.get(head.get("queued") or "")
        if child and child[1].get("generatedBy") == head["name"]:
            chain.append(child)
        where, last = next(((k, e) for k, e in chain if e.get("state") != "done"), chain[-1])
        if head.get("reported") and not head.get("runs"):
            # Settled from a review that was landed already (settle_reported): a reference to it, and no execution.
            outcome = {"state": "observed", "evidence": {k: head["reported"].get(k) for k in ("review", "commit")},
                       "note": "its review was on the line when the entry was settled (published by the run that submitted it, "
                               "or earlier): a reference to that review, and the line ran nothing for it"}
            references += 1
        else:
            outcome = rounds.outcome_of({"operation": "delegate"}, last, where, facts)
        ran = executions_of([e for _, e in chain])
        executions.extend(ran)
        its_batch = (head.get("submission") or {}).get("batch")
        mark = (last.get("deadLetter") or {}) if where == "deadLetter" else {}
        rows.append({
            "position": (head.get("submission") or {}).get("position") or n, "entry": head["name"], "case": head.get("project"),
            "pullRequests": head.get("pullRequests") or [], "attempt": "reassessment" if "/assessments/" in (head.get("project") or "") else "first",
            "outcome": outcome, "runs": [run for _, _, run in ran], "toolRevision": head.get("toolRevision"),
            **({"submittedBy": head["generatorRun"]["run"]} if head.get("generatorRun") else {}),
            **({"batch": its_batch} if its_batch else {}),
            **({"held": mark["hold"]} if mark.get("hold") else {}),
            **({"batchHold": held_batches[its_batch]} if its_batch in held_batches else {})})
    counts = {}
    for row in rows:
        counts[row["outcome"]["state"]] = counts.get(row["outcome"]["state"], 0) + 1
    return {"schema": PROJECTION, "readOnly": True, "of": {"batch": batch} if batch else {"parent": parent},
            "family": families.key_of(owner) if owner else None,
            "familyThen": "bau: every case was a standalone submission then, and is shown here under what it was submitted for",
            "denominator": {"positions": len(rows), "byOutcome": counts},
            "positions": rows, "costs": costs_of(q, root, data, executions, referenced=references),
            # What the submitting brief's own runs cost: where the work of a review its run published itself is counted.
            **({"ownRuns": costs_of(q, root, data, executions_of([owner]))["totals"]} if owner else {}),
            **({"batchHold": held_batches[batch]} if batch in held_batches else {}),
            "missing": ["no view was declared: each worker ran from the line as it stood, with every earlier review and hint of its project in "
                        "reach, and what it read was not recorded. By today's names these are ordinary, exposed attempts, never a blind arm",
                        "no membership record: the position, the arm and what was in force at admission are read from the queue's entries",
                        "no round and no seal: the brief read each review itself, and nothing fixed the set of first attempts but its own ledger"],
            "note": "a projection: read from the queue, its runs' records and the landed line. Nothing is written, no entry is "
                    "reopened or rerun, and a hold stays as it is. A later fix of one of these is a reassessment with an assessment "
                    "key of its own, after the study that owns them has sealed its ledger"}


def projection_text(seen: dict) -> str:
    of = seen["of"]
    counts = ", ".join(f"{n} {state}" for state, n in sorted(seen["denominator"]["byOutcome"].items())) or "no position"
    totals = seen["costs"]["totals"]
    lines = [f"Projection of {'the batch ' + of['batch'][:12] if of.get('batch') else 'what ' + of['parent'] + ' submitted'} (read-only): "
             f"{seen['denominator']['positions']} position(s): {counts}",
             f"  cost on record: ${totals['actualUsd']:.2f} reported by {totals['turns']} turn(s) of {totals['executions']} execution(s); "
             f"${totals['estimatedUsd']:.2f} estimated; {totals['unpricedExecutions']} execution(s) with no cost on record; "
             f"{totals['referenced']} reference(s) to a review that was landed already"]
    if seen.get("ownRuns"):
        own = seen["ownRuns"]
        lines.append(f"  the brief's own runs: ${own['actualUsd']:.2f} reported by {own['turns']} turn(s) of {own['executions']} run(s); "
                     f"${own['estimatedUsd']:.2f} estimated; {own['unpricedExecutions']} with no cost on record")
    if seen.get("batchHold"):
        lines.append(f"  the batch is held: {seen['batchHold'].get('reason')} (until {seen['batchHold'].get('until')})")
    for row in seen["positions"]:
        o = row["outcome"]
        what = (o.get("evidence") or {}).get("review") or o.get("why") or ""
        lines.append(f"  {row['position']}. {row['entry']} [{row['attempt']} attempt, {o['state']}"
                     + (", held" if row.get("held") or (row.get("batchHold") and o["state"] == "blocked") else "") + f"] {what}"[:220])
    lines += [f"  missing: {text}" for text in seen["missing"]]
    lines.append(f"  {seen['note']}")
    return "\n".join(lines)


# -- what a reader is shown

def status(q, root: Path, data: dict) -> list[dict]:
    """Every brief with a round on record: its phase, the round that is out with its denominator and each position,
    how long it has waited and when it last moved, what it depends on, and what may be done next."""
    rows = []
    where = {e["name"]: (key, e) for key in ("entries", "deadLetter") for e in data.get(key) or []}
    for entry in everywhere(q, data):
        if not (entry.get("rounds") or entry.get("staged")):
            continue
        row = {"parent": entry["name"], "family": families.key_of(entry), "state": entry.get("state"),
               "phase": rounds.phase_number(entry), "workType": rounds.PARENT_WORK,
               "phases": [{k: p.get(k) for k in ("phase", "run", "session", "landed", "declared", "usd", "turns")} for p in entry.get("phases") or []],
               "rounds": {r: {k: v for k, v in state.items() if k in ("state", "planSha256", "phase", "releasedAt", "sealedAt", "sealSha256",
                                                                       "results", "summary", "resumed", "amends", "exclusive", "reason")}
                          for r, state in rounds.rounds_of(entry).items()}}
        if entry.get("staged"):
            row["staged"] = entry["staged"]
            row["next"] = (f"round {entry['staged']['round']} is staged: it is released when the brief's run has landed with its "
                           f"declaration and the watcher has answered `await-round`")
        waits = entry.get("awaiting")
        if waits:
            round_ = waits["round"]
            positions = []
            for chain in carriers(q, data, entry["name"], round_).values():
                key, child = next(((k, e) for k, e in chain if e.get("state") != "done"), chain[-1])
                member = child["member"]
                due = next((n for n in q.steps_of(q.effective(data, child)) if n not in child.get("done", [])), None)
                view = child.get("view") or {}
                positions.append({
                    "slot": member["slot"], "position": member["position"], "arm": member["arm"], "assessment": member["assessment"] or "original",
                    "entry": child["name"], "state": child.get("state") if key != "deadLetter" else "dead-lettered", "stage": due,
                    "workType": (child.get("work") or {}).get("type"), "writes": (child.get("work") or {}).get("writes") or [],
                    "view": view.get("name"), "mode": view.get("effective") or view.get("mode"),
                    "runs": {phase: run for _, e in chain for phase, run in (e.get("runs") or {}).items()},
                    "toolRevision": child.get("toolRevision"),
                    **({"settings": member["settings"]} if member.get("settings") else {}),
                    **({"provingSession": member["proving"], "label": member.get("label")} if member.get("proving") else {}),
                    **({"fork": member["fork"]} if member.get("fork") else {}),
                    **({"waitsFor": child["scopeHeld"]} if child.get("scopeHeld") else {}),
                    **({"inbox": busy} if due == "domain-start" and key != "deadLetter" and (busy := proving.busy(data, child)) else {}),
                    **({"ended": ended} if (ended := ended_unlanded(q, root, child, due)) and key != "deadLetter" else {}),
                    **({"blocker": (child.get("deadLetter") or {}).get("blocker")} if key == "deadLetter" else {}),
                    **({"problem": child["problem"]} if child.get("problem") else {})})
            progress = waits.get("progress") or {}
            row["awaiting"] = {"round": round_, "since": waits["since"], "lastProgress": waits.get("lastProgress"),
                               "denominator": {"members": len(rounds.rounds_of(entry)[round_].get("slots") or []), **progress},
                               "positions": positions, **({"held": waits["held"]} if waits.get("held") else {}),
                               **({"problems": sorted(waits["problems"].values())} if waits.get("problems") else {}),
                               **({"blocked": waits["blocked"]} if waits.get("blocked") else {}),
                               **({"settled": waits["settled"]} if waits.get("settled") else {})}
            if waits.get("settled"):
                row["next"] = ((waits.get("blocked") or {}).get("why") or
                               f"round {round_} has settled: the brief is started again with `{waits['settled']['summary']}` at its family's next turn")
            elif waits.get("held"):
                row["next"] = waits["held"]
            else:
                row["next"] = (f"round {round_} is out ({progress.get('pending', '?')} of {progress.get('of', len(positions))} pending): "
                               f"the brief returns when every member has a landed report or a recorded disposition; "
                               f"`brief_queue.py rounds abandon {entry['name']} --reason TEXT` closes it without one")
        rows.append(row)
    return rows


def ended_unlanded(q, root: Path, entry: dict, due: str | None) -> dict | None:
    """A phase whose run has ended and that is not landed: the run, when it ended, for how many minutes it has
    waited, and what it waits for where the dispatcher has said (its own jobs, a person). None for any other entry."""
    if not due or (not due.endswith("-land") and due not in ("review-start", "final-start")):
        return None
    runs = entry.get("runs") or {}
    if due == "review-start":
        run = runs.get("domain")
    elif due == "final-start":
        run = runs.get("review")
    elif due == "domain-land" and runs.get("review"):
        run = runs.get("final") or runs.get("review")
    else:
        run = runs.get(due.split("-")[0])
    if not run or q.run_state(root, run) != "stopped":
        return None
    at = q.run_end(root, run).get("ended")
    since = q.proof_line.stamp_epoch(at)
    why = (entry.get("waiting") or entry.get("attention") or {}).get("why")
    return {"run": run, "at": at, "minutes": int((time.time() - since) // 60) if since is not None else None, **({"why": why} if why else {})}


def unlanded(q, root: Path, data: dict) -> list[dict]:
    """Every phase in the queue whose run has ended and that is not landed, for whoever keeps the queue."""
    rows = []
    for entry in data.get("entries") or []:
        if entry.get("state") in ("done", "removed"):
            continue
        settings = q.effective(data, entry)
        steps = q._entry_steps(root, entry, settings) if hasattr(q, "_entry_steps") else q.steps_of(settings)
        due = next((n for n in steps if n not in entry.get("done", [])), None)
        if ended := ended_unlanded(q, root, entry, due):
            rows.append({"entry": entry["name"], "family": families.key_of(entry), "stage": due, **ended})
    return rows


def family_costs(q, root: Path, data: dict, key: str) -> dict:
    """A family's cost so far: its briefs' evaluator phases and its cases' phases, each execution once."""
    mine = [e for e in everywhere(q, data) if families.key_of(e) == key]
    evaluators = [(e["name"], f"evaluator phase {p['phase']}", p["run"]) for e in mine for p in e.get("phases") or []]
    evaluators += [(e["name"], phase, run) for e in mine if not e.get("project") for phase, run in (e.get("runs") or {}).items()]
    cases = executions_of([e for e in mine if e.get("project")])
    both = costs_of(q, root, data, [*evaluators, *cases])
    return {"family": key, "evaluator": costs_of(q, root, data, evaluators)["totals"], "cases": costs_of(q, root, data, cases)["totals"],
            "totals": both["totals"], "note": both["note"]}
