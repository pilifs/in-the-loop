"""Child of qualify.py history. Generate real fixed approvals with one of the copied archives."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import threading
from unittest.mock import patch
import zipfile


# These are expectations, independent of both the returned roster and the event counts.
PAIRS = {"Birch": "Q1", "Cedar": "Q2", "Elm": "Q3"}
BURST = {**PAIRS, "Fir": "Q4", "Juniper": "Q5", "Willow": "Q6"}
STATES = {"Birch-W": "accepted", "Birch-R": "attempting", "Cedar-W": "accepted", "Cedar-R": "unknown"}
CLIENTS = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID", "agy": "ANTIGRAVITY_CONVERSATION_ID"}
ROOT = Path(__file__).resolve().parents[3]


def seats(pairs):
    return [team + suffix for team in pairs for suffix in ("-W", "-R")]


def seed(lab, pairs):
    """Close the requested seats in the throwaway journal. Return a revision outside its writer line."""
    from engine.python import itl_work as itl
    from factory.base import pairing
    from factory.base.refs import LINE, key

    def git(*words):
        env = dict(os.environ, GIT_AUTHOR_NAME="Trial", GIT_COMMITTER_NAME="Trial",
                   GIT_AUTHOR_EMAIL="trial@example.invalid", GIT_COMMITTER_EMAIL="trial@example.invalid")
        return subprocess.check_output(["git", *words], cwd=lab.packet.parent / "git", env=env,
                                       input=b"", timeout=4).decode().strip()

    tree = git("mktree")
    base = git("commit-tree", tree, "-m", "album")
    git("update-ref", LINE, base)
    work = lab.dispatch.work
    for name in seats(pairs):
        member = pairing.member(work, name)
        ref = key(["closed", member.id])
        work.apply(itl.record(ref, "PairHandoff", 1, "pairs/" + ref, inputs=[member.id], actor=lab.actors[name],
                              data=dict(member=member.id, state="closed", phase=member.data["round"])),
                   member.guard, itl.put(pairing.active(name), None, member.guard["check"]["generation"]))
    return git("commit-tree", tree, "-p", base, "-m", "unlanded")


@contextmanager
def attended(lab):
    from factory.services import dispatch_approval as terminal
    assert lab.dispatch.verifier.rehearsal and lab.child is not None
    with (patch.object(terminal, "foreground"), patch.object(terminal, "display"),
          patch.object(terminal, "sign", side_effect=lambda d, raw: lab.sign(raw))):
        yield


def prepare(lab, desk, pairs, *, standing_team=None, waiting_for=None):
    """Freeze the pages under the original producer without sending anything."""
    from factory.rules.pair_dispatch import canonical
    from factory.services import dispatch_blanket as window
    from factory.services import dispatch_groups as groups, dispatch_list as lists, dispatch_standing as standing
    from factory.services.dispatch_permission import utc

    d, actor = lab.dispatch, lab.actors["Sketch"]
    entries = []
    for team, queue in pairs.items():
        page = lab.packet.with_name(team + ".md")
        page.write_text(f"Check the {team} labels.")
        entries.append(dict(queue=queue, title=team, pairs=[team], pages=[page.name]))
    lab.packet.write_bytes(canonical(dict(entries=entries)))
    book = lists.freeze(d, actor, lab.packet)
    blankets = [team for team in pairs if team != standing_team]
    with attended(lab):
        if standing_team:
            lists.authorize(d, book, 1)
        window.authorize(d, hours=1, number=book, hold=True, requested=seats(blankets))
    grant, pin = window.current(d)
    assert grant["format"] == "pairs.dispatch.blanket/1" and grant["limits"]["messages"] == 60
    batches = {}
    if standing_team:
        request = dict(list=book, team=standing_team, kind="start", queue=pairs[standing_team])
        batches[standing_team] = standing.schedule(d, actor, request)
    for team in blankets:
        names = seats([team])
        section = dict(members=names, text="Check the labels.", category="queue", reference=pairs[team],
                       round=team+"-"+pairs[team].lower(), list=book, sensitive="no")
        if waiting_for and team in waiting_for:
            section["after"] = dict(landed=[waiting_for[team]])
        packet = dict(seats=names, message="Tree album", everybody="Use the sample.", sections=[section])
        packet["expires"] = utc(int(d.clock())+7200).replace(" ", "T", 1).replace(" UTC", "Z")
        lab.packet.write_bytes(canonical(dict(messages=[packet], windows=dict(zip(names, [1, 2])))))
        group = groups.submit(d, actor, lab.packet)
        doc, = groups.frozen(d, group)[1]
        batches[team] = window.release_one(d, actor, doc, grant, pin)
    ids = {}
    for team, batch in batches.items():
        people = desk.manifest(batch)["recipients"]
        assert [p["name"] for p in people] == seats([team])
        ids.update({p["name"]: p["delivery"] for p in people})
    assert list(ids) == seats(pairs) and len(set(ids.values())) == len(ids)
    return batches, ids, pin


def interrupted(desk, ids, actor):
    for name, state in STATES.items():
        relay = name.endswith("-R")
        notice = desk.begin(ids[name], "relay" if relay else "queue", relay=actor if relay else None)
        assert notice and notice.delivery == ids[name]
        if state != "attempting":
            desk.finish(ids[name], state, relay=actor if relay else None)


def active_reader(d, top):
    """The bare trial has no registered transports. Use the bundle's trial roster for an active hold scan."""
    build = runpy.run_path(str(ROOT / "factory/dispatch_bundle.py"))["build"]
    build(top/"dispatch", trial=dict(scope=d.scope, public=d.verifier.public, sessions=sorted(d.programs.trial)))
    with zipfile.ZipFile(top/"dispatch") as active, zipfile.ZipFile(top/"candidate") as bare:
        assert sorted(active.namelist()) == sorted([*bare.namelist(), "trial.json"])
        assert all(active.read(member) == bare.read(member) for member in bare.namelist())


def fixed_cut(lab, start, batches, ids, holds, *, settled=False):
    """Derive the expected recipients and effects from the scenario, before requesting either index."""
    from factory.base import pairing
    from factory.base.refs import key
    from factory.rules.pair_dispatch import canonical, digest

    checker = runpy.run_path(str(Path(__file__).with_name("check_cut.py")))
    top = lab.packet.parent
    binaries = {name: Path.cwd() / name / "itl" for name in ("user", "protected")}
    files = dict(binaries, dispatch=top / "dispatch")
    env = dict(HOME=str(top), PATH=str(binaries["protected"].parent)+":/usr/bin:/bin",
               XDG_STATE_HOME=str(top / "state"), ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
    wanted = []
    for name in seats(PAIRS):
        effects, state = [], "pending"
        if name in STATES:
            state = STATES[name]
            effects = ["attempting"] if state == "attempting" else ["attempting", state]
            if settled or name == "Cedar-W":
                effects.append("read")
                state = "read"
            if settled:
                effects.append("acknowledged")
                state = "completed"
        owner = pairing.session(lab.actors[name]).split("/")[-1]
        wanted.append(dict(delivery=ids[name], batch=batches[name.split("-")[0]], owner=owner,
                           route="relay" if name.endswith("-R") else "queue", state=state, receipts=effects))
    last = (ids["Cedar-R"], "acknowledged") if settled else (ids["Cedar-W"], "read")
    cut = lab.dispatch.work.ask({"status": {}})
    raw = canonical(dict(head=cut["head"], seq=cut["seq"], after=start, lastReceipt=key(["receipt", *last]),
                         artifacts={name: digest(file.read_bytes()) for name, file in files.items()},
                         deliveries=wanted, holds=holds))
    path = top / ("settled.json" if settled else "offered.json")
    path.write_bytes(raw)
    path.chmod(0o600)
    plan = checker["expected"](path, digest(raw))
    with patch.dict(os.environ, env):
        result = checker["observe"](plan, top / "git", files, env)
    assert result["matched"] and result["receipts"]["observed"] == (15 if settled else 8)
    return {name: result[name]["observed"] for name in ("deliveries", "receipts", "holds")}


def replace(lab, desk, ids, missing, held, call):
    """Supersede only the trial window. A later landing cannot release its unoffered starts."""
    from factory.base.problem import Problem
    from factory.base.refs import LINE
    from factory.services import dispatch_blanket as window, dispatch_blanket_audit as audit
    for name in ("Elm-W", "Elm-R"):
        page = call("candidate", "protected", name, "inbox", "--available")
        assert page["held"] and not page["items"] and not page["empty"]
    with attended(lab):
        window.authorize(lab.dispatch, hours=1, hold=True, requested=["Elm-W", "Elm-R"])
    assert window.current(lab.dispatch)[0]["number"] == "B2"
    subprocess.run(["git", "update-ref", LINE, missing], cwd=lab.packet.parent / "git", check=True, timeout=4)
    assert audit.holds(desk) == [held]
    assert call("dispatch", "protected", "Sketch", "holds") == [held]
    lines = call("candidate", "user", "Sketch", "show", "B1", "--impact")
    assert "closed or replaced" in lines[0]
    for name in ("Elm-W", "Elm-R"):
        row, = [line for line in lines if ids[name] in line]
        assert "fresh request needed" in row and "landing confirmed" in row
        try:
            desk.ticket(ids[name], lab.actors[name])
        except Problem as exc:
            assert str(exc) == window.ENDED
        else:
            raise AssertionError("replacement revived an unoffered start")


def exercise(lab, producer, mode):
    from factory.base.problem import Problem
    from factory.base.refs import key
    from factory.services import dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
    from factory.services.dispatch_clients import Programs
    from factory.services.dispatch_delivery import Deliveries
    from factory.services.pair_dispatch import Dispatch

    top = lab.packet.parent
    for name in ("previous", "candidate", "recovery"):
        shutil.copy(Path.cwd() / name, top / name)
    d = lab.dispatch
    d.programs = Programs(d.scope, d.verifier, frozenset((n, a["client"], a["id"]) for n, a in lab.actors.items()))
    active_reader(d, top)
    desk = Deliveries(d)
    pairs = BURST if mode == "burst" else PAIRS
    missing = seed(lab, pairs)
    start = d.work.ask({"status": {}})["seq"]

    def call(program, itl, name, *args, refused=False):
        actor = lab.actors[name]
        env = dict(PATH=str(Path.cwd() / itl)+":/usr/bin:/bin", HOME=str(top), TMPDIR=str(top),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1", **{CLIENTS[actor["client"]]: actor["id"]})
        out = subprocess.run([top/program, *args, "--json"], env=env, cwd=top, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=22 if mode == "burst" else 5, text=True)
        if refused:
            assert out.returncode != 0 and "labels" not in out.stdout
            return out.stdout + out.stderr
        assert out.returncode == 0, (program, itl, name, args[0], out.returncode)
        return json.loads(out.stdout)

    if mode == "burst":
        batches, ids, _ = prepare(lab, desk, pairs)
        return burst(lab, producer, call, start, ids, batches)
    batches, ids, pin = prepare(lab, desk, pairs, standing_team="Birch", waiting_for={"Elm": missing})
    interrupted(desk, ids, lab.actors["Sketch"])
    held = dict(window="B1", team="Cedar", round="Cedar-q2", batch=batches["Cedar"])
    waiting = dict(window="B1", team="Elm", round="Elm-q3", batch=batches["Elm"])
    assert audit.holds(desk) == [held, waiting]
    # New activation and expiry must retain the offered hold and end the unoffered one.
    for other in (Dispatch(d.work, d.vault, key("next activation"), d.verifier),
                  Dispatch(d.work, d.vault, d.scope, d.verifier, clock=lambda: d.clock()+90000)):
        other.programs = Programs(other.scope, other.verifier, d.programs.trial)
        reader = Deliveries(other)
        assert audit.holds(reader) == [held]
        for name in ids:
            try:
                reader.ticket(ids[name], lab.actors[name])
            except Problem:
                continue
            raise AssertionError("unexpected eligibility after expiry or activation")

    # One read loses its output. The two ITL copies must give the same item-by-item answer.
    call(producer, "protected", "Cedar-W", "read", ids["Cedar-W"])
    before = fixed_cut(lab, start, batches, ids, [held, waiting])
    impact = []
    for itl in ("user", "protected"):
        assert call("dispatch", itl, "Sketch", "holds") == [held, waiting]
        lines = call("candidate", itl, "Sketch", "show", "B1", "--impact")
        assert not any("labels" in line or "INCOMPLETE" in line for line in lines)
        for name, state in (("Cedar-W", "read · awaiting acknowledgment"), ("Cedar-R", "outcome unknown"),
                            ("Elm-W", "unoffered"), ("Elm-R", "unoffered")):
            row, = [line for line in lines if ids[name] in line]
            assert name in row and state in row
            assert ("landing hold survives" in row if name.startswith("Cedar") else missing in row)
        impact.append(lines)
    assert impact[0] == impact[1]
    # Bare trial readers have no transport, hence only previously offered holds survive.
    for program in ("candidate", "recovery"):
        assert call(program, "protected", "Sketch", "holds") == [held]
    manifest = d.vault.folder / d.work.show(batches["Cedar"])["event"]["data"]["manifest"]
    saved = manifest.with_suffix(".absent")
    manifest.rename(saved)
    try:
        failure = call("dispatch", "user", "Sketch", "holds", refused=True)
        assert "Incomplete landing evidence" in failure and "HOLD · B1 · Elm · Elm-q3" in failure
    finally:
        saved.rename(manifest)
    assert call("dispatch", "user", "Sketch", "holds") == [held, waiting]
    replace(lab, desk, ids, missing, held, call)

    for name in STATES:
        team = name.split("-")[0]
        option = ["--recover"] if name == "Cedar-W" else []
        page = call("recovery", "user", name, "read", "--next", *option)
        text = page["text"]
        assert page["delivery"] == ids[name] and ids[name] in text and f"Check the {team} labels." in text
        assert ("--quick-only" in text) == (producer == "candidate")
        assert ("standing permission" if team == "Birch" else "Landing waits") in text
        assert call("candidate", "protected", name, "read", ids[name])["text"] == text
        if producer == "previous":
            assert call("previous", "user", name, "read", ids[name])["text"] == text
        call("candidate", "protected", name, "ack", ids[name])
        call("recovery", "user", name, "ack", ids[name])
        assert "Already acknowledged" in call("recovery", "user", name, "read", ids[name])["text"]
    assert d.work.value(limits.lock(pin, ["pair", "Cedar"]))[0] == "unknown"
    assert audit.holds(desk) == [held]
    after = fixed_cut(lab, start, batches, ids, [held], settled=True)
    # Probe a downgrade only after acknowledgment, when even the old reader cannot consume a new delivery.
    if producer == "candidate":
        refused = call("previous", "user", "Birch-W", "read", ids["Birch-W"], refused=True)
        assert "not the signed work" in refused
        stale = call("previous", "protected", "Cedar-R", "read", ids["Cedar-R"])["text"]
        assert "Already acknowledged" in stale and "--quick-only" not in stale and "Landing waits" in stale
    receipts = Counter((ids[n], state) for n in STATES for state in ("attempting", "read", "acknowledged"))
    receipts.update((ids[n], s) for n, s in STATES.items() if s != "attempting")
    events = [row["event"] for row in d.work.events(after=start, limit=100)]
    assert len(events) == d.work.ask({"status": {}})["seq"]-start
    assert Counter(e["kind"] for e in events) == Counter(DispatchGroup=2, DispatchDraft=3, DispatchDelivery=6,
               DispatchStandingApproval=1, DispatchBlanketApproval=2, DispatchReceipt=sum(receipts.values()))
    assert Counter(e["id"] for e in events if e["kind"] == "DispatchDelivery") == Counter(ids.values())
    assert Counter((e["data"]["delivery"], e["data"]["result"]) for e in events if e["kind"] == "DispatchReceipt") == receipts
    return dict(deliveries=len(ids), settled=len(STATES), endedUnoffered=2, receipts=sum(receipts.values()),
                holds=2, surviving=1, blockedPairs=1, fixedCuts=[before, after],
                previousReader="identical" if producer == "previous" else "standing refused, blanket wording stale")


def burst(lab, producer, call, start, ids, batches):
    """Collect pending starts together, then recover all output in fresh processes with the other ITL."""
    work = lab.dispatch.work
    names = seats(BURST)
    assert {lab.actors[name]["client"] for name in names} == set(CLIENTS)
    expected = [dict(window="B1", team=team, round=team+"-"+queue.lower(), batch=batches[team])
                for team, queue in BURST.items()]
    readers = ("user", "protected")

    def check_holds(program):
        for itl in readers:
            assert call(program, itl, "Sketch", "holds") == expected

    def receipts(*results):
        events = [row["event"] for row in work.events(after=start, limit=100)]
        assert len(events) == work.ask({"status": {}})["seq"] - start
        counts = Counter(DispatchGroup=6, DispatchDraft=6, DispatchDelivery=12, DispatchBlanketApproval=6,
                         DispatchReceipt=12*len(results))
        assert Counter(e["kind"] for e in events) == counts
        assert Counter(e["id"] for e in events if e["kind"] == "DispatchDelivery") == Counter(ids.values())
        seen = {ref: [] for ref in ids.values()}
        for event in events:
            if event["kind"] == "DispatchReceipt":
                ref = event["data"]["delivery"]
                assert event["inputs"] == [ref]
                seen[ref].append((event["data"]["result"], event["actor"]))
        assert seen == {ids[name]: [(result, lab.actors[name]) for result in results] for name in names}

    def collect(index, recover):
        name = names[index]
        program = "recovery" if recover else "dispatch"
        itl = readers[(index + int(recover)) % 2]
        team = name.split("-")[0]
        gate.wait(timeout=5)
        page = call(program, itl, name, "read", "--next", *(["--recover"] if recover else []))
        assert page["delivery"] == ids[name] and page["status"] == "complete"
        item, = page["items"]
        assert item["identity"] == ids[name] and item["state"] == ("read" if recover else "unread")
        text = page["text"]
        assert f"For {name} · {team}/{team}-{BURST[team].lower()} · Delivery {ids[name]}" in text
        assert [t for t in BURST if f"Check the {t} labels." in text] == [team]
        assert "Landing waits" in text and ("--quick-only" in text) == (producer == "candidate")
        return text

    def acknowledge(index):
        name = names[index]
        for side, program in enumerate(("dispatch", "recovery")):
            assert call(program, readers[(index+side) % 2], name, "ack", ids[name]) == dict(acknowledged=ids[name])
        page = call("dispatch", readers[index % 2], name, "inbox", "--available")
        assert page["empty"] and not page["items"] and page["status"] == "complete"

    check_holds("dispatch")
    receipts()
    gate = threading.Barrier(len(names))
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        first = list(pool.map(lambda i: collect(i, False), range(len(names))))
        receipts("read")
        recovered = list(pool.map(lambda i: collect(i, True), range(len(names))))
        assert first == recovered
        receipts("read")
        list(pool.map(acknowledge, range(len(names))))
    receipts("read", "acknowledged")
    check_holds("recovery")
    check_holds("dispatch")
    return dict(recipients=len(names), clients=sorted(CLIENTS), recovered=len(recovered),
                receipts=2*len(names), holds=len(expected), pending=0)


if __name__ == "__main__":
    source, mode = sys.argv[1:]
    if mode not in ("history", "burst"):
        raise SystemExit("unknown history comparison")
    if not __debug__ or not sys.flags.isolated or source not in ("previous", "candidate") or os.getenv("HOME") != os.getcwd():
        raise SystemExit("run qualify.py history in a private TMPDIR")
    sys.path.insert(0, str(Path.cwd() / source))
    from factory.services import dispatch_lab, dispatch_clients
    assert Path(dispatch_lab.__file__).is_relative_to(Path.cwd() / source)
    # The portable reader omits event definitions and the trial signer. Use the existing test fixture for those only.
    dispatch_lab.ROOT = ROOT
    with (patch.object(dispatch_clients.Programs, "_run", side_effect=AssertionError("client call")),
          dispatch_lab.rehearsal(16 if mode == "burst" else 6) as lab):
        print(json.dumps(exercise(lab, source, mode), sort_keys=True))
