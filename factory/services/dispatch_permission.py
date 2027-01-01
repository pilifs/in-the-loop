"""A short-lived, seat-limited credential for one Claude actions session."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import subprocess
import uuid

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.rules import pair_dispatch as rules
from factory.rules.pair_dispatch import canonical, decode, identity, require
from factory.services.dispatch_files import read_file
from factory.services.dispatch_signing import KEYGEN, Verifier
from factory.services.pair_dispatch import CONTROL, guards, roster, still_current

PERMISSION = "dispatch/permission"
HOURS = 72
CLOSED = "chat permission closed, expired or replaced"


class ChatKey(Verifier):
    """A grant key can sign only under a separate namespace, never as the operator."""
    @property
    def namespace(self):
        return "itl-pairs-chat-v1"


def utc(at):
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def advisor(d):
    return "Sketch" if d.verifier.rehearsal else "dispatch-18"


def origin(d):
    entries, snapshot = roster(d.work, [advisor(d)])
    seat, _, who = entries[0]
    require(seat["role"] == "actions" and who["client"] == "claude", "expected the Claude actions advisor")
    if d.programs:
        d.programs.check(d, seat["name"], who)
    return seat, who, snapshot


def seats(d, requested):
    if requested:
        names = [rules.label(n) for n in requested]
        require(len(set(names)) == len(names), "duplicate seat")
    else:
        names = sorted({e["event"]["data"]["seat"] for e in d.work.events(kind="PairAssigned")})
    allowed = []
    from factory.base.problem import Problem
    for name in names:
        try:
            require(name != advisor(d), "exclude the sender")
            entries, _ = roster(d.work, [name])
            if d.programs:
                d.programs.check(d, name, entries[0][2])
            allowed.append(name)
        except Problem:
            if requested:
                raise
    require(allowed, "no permitted recipients")
    return allowed


@contextmanager
def signer(d, name, generation, prefix, verifier):
    path = d.vault.folder / (prefix + uuid.uuid4().hex)
    try:
        subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", str(path)],
                       env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=5)
        public = read_file(str(path) + ".pub", 2048).decode("ascii").strip()
        verifier(public, True)
        yield path, public
    finally:
        path.with_suffix(".pub").unlink(missing_ok=True)
        if d.work.value(name)[1] == generation:
            path.unlink(missing_ok=True)


def signed(d, grant):
    from factory.services import dispatch_approval as terminal
    raw = canonical(grant)
    signature = terminal.sign(d, raw)
    terminal.foreground()
    d.verifier.verify(raw, signature)
    return d.vault.save(canonical(dict(payload=d.vault.save(raw), signature=d.vault.save(signature))))


def open_channel(d, hours, requested):
    from factory.services import dispatch_approval as terminal
    terminal.foreground()
    require(d.programs is not None and type(hours) is int and 1 <= hours <= HOURS, "open for 1 to 72 hours")
    sender, who, snapshot = origin(d)
    names = seats(d, requested)
    previous, generation = d.work.value(PERMISSION)
    control = d.work.value(CONTROL)[1]
    start = int(d.clock())
    end = start + 3600 * hours
    with signer(d, PERMISSION, generation, "chat-", ChatKey) as (path, public):
        grant = dict(format="pairs.dispatch.permission/1", authority=rules.SCOPE, scope=d.scope,
                     origin=sender, seats=names, start=start, until=end, control=control,
                     generation=generation+1, public=public, signer=path.name)
        if previous:
            from factory.services.dispatch_wait import pending_chat
            count = pending_chat(d, previous)
            if count:
                terminal.display(f"Replacing this permission stops {count} pending chat deliveries "
                                 "with landing conditions. They will need a new approval.")
        terminal.display(f"Allow typed /dispatch-approve in main:18 · {sender['name']} · Claude {sender['owner']}\n"
                         f"Until {utc(end)} · {hours} hours · only these seats\n" + ", ".join(names) +
                         "\nOrdinary messages only. No landing, push, publication, permission or further delegation."
                         "\nProcesses under the same account can imitate a prompt. Ctrl-C cancels.")
        ref = signed(d, grant)
        require(d.clock() < end, CLOSED)
        d.work.apply(*guards(snapshot), itl.put(PERMISSION, ref, generation))
        terminal.display("Chat open until " + utc(end))
    retire(d, previous)


def permission(d, ref):
    doc = decode(d.vault.read(identity(ref)))
    grant = d.verifier.verify(d.vault.read(doc["payload"]), d.vault.read(doc["signature"]))
    require(grant["format"] == "pairs.dispatch.permission/1" and grant["scope"] == d.scope
            and grant["authority"] == rules.SCOPE and 0 < grant["until"]-grant["start"] <= HOURS*3600
            and grant["origin"]["name"] == advisor(d), "not a permission for this dispatcher")
    return grant


def retire(d, ref, *, standing=False):
    if ref:
        import contextlib
        from factory.base.problem import Problem
        with contextlib.suppress(Problem, OSError, ValueError, KeyError):
            from factory.services.dispatch_list import verify as read_standing
            grant = read_standing(d, ref)[0] if standing else permission(d, ref)
            (d.vault.folder / rules.label(grant["signer"])).unlink(missing_ok=True)


def close_channel(d):
    from factory.services.dispatch_approval import foreground
    foreground()
    close_both(d)


def close_both(d, checks=()):
    from factory.services.dispatch_list import GRANT
    from factory.services import dispatch_blanket as blanket
    chat, standing, window = pairing.values(d.work, PERMISSION, GRANT, blanket.GRANT)
    if chat["value"] or standing["value"] or window["value"]:
        d.work.apply(*checks, *(itl.put(row["name"], None, row["generation"]) for row in (chat, standing, window)))
        retire(d, chat["value"])
        retire(d, standing["value"], standing=True)
        blanket.retire(d, window["value"])


def current(d, ref, grant):
    sender, who, snapshot = origin(d)
    still_current(sender, grant["origin"])
    require(d.work.value(PERMISSION) == (ref, grant["generation"])
            and d.work.value(CONTROL) == (None, grant["control"])
            and grant["start"] <= d.clock() < grant["until"], CLOSED)
    return who, [*guards(snapshot), itl.check(name=PERMISSION, generation=grant["generation"])]


def limited(d, envelope):
    chat = envelope["chat"]
    grant = permission(d, chat["permission"])
    require(grant["start"] <= chat["at"] < grant["until"] == chat["until"], CLOSED)
    for message in envelope["messages"]:
        require(message["chat"] == chat and message["author"] == grant["origin"]["name"],
                "wrong chat or sender")
        outside = sorted({seat["name"] for seat in message["recipients"]} - set(grant["seats"]))
        require(not outside, "selection outside the permitted seats · " + ", ".join(outside))
        require(d.proposal(message["draft"])["origin"] == grant["origin"], "different drafting session")
    return grant


def active(d, chat):
    grant = permission(d, chat["permission"])
    return current(d, chat["permission"], grant)


def bind(raw, chat):
    envelope = decode(raw)
    envelope["chat"] = chat
    for message in envelope["messages"]:
        message["chat"] = chat
    return canonical(envelope)


def endorse(d, raw, session, request):
    from factory.services.pair_dispatch import intake
    if gate := intake(d):
        for message in decode(raw)["messages"]:
            doc = d.proposal(message["draft"])
            rules.verify_selection(doc, message)
            gate.validate(doc, "issue")
            require(not gate.delegated(doc) and not message.get("renewed") and not message.get("currentRounds"),
                    "not an attended selection of this source")
    ref = d.work.value(PERMISSION)[0]
    require(ref, CLOSED)
    chat = dict(permission=ref, at=int(d.clock()), until=permission(d, ref)["until"],
                prompt=key([d.scope, session, request]))
    payload = bind(raw, chat)
    grant = limited(d, decode(payload))
    who, _ = current(d, ref, grant)
    require(who["id"] == session, "wrong Claude session")
    return payload, sign_selection(d, grant, ChatKey, payload)


def sign_selection(d, grant, verifier, payload):
    signer = d.vault.folder / rules.label(grant["signer"])
    result = subprocess.run([KEYGEN, "-Y", "sign", "-n", verifier(grant["public"], True).namespace, "-f", str(signer)],
                            env={"LC_ALL": "C"}, input=payload, capture_output=True, timeout=5)
    require(result.returncode == 0, CLOSED)
    return result.stdout


def verify(d, raw, signature):
    doc = decode(raw)
    if "chat" not in doc:
        require(all("chat" not in item for item in doc["messages"]), "unexpected chat approval")
        return d.verifier.verify(raw, signature)
    grant = limited(d, doc)
    return ChatKey(grant["public"], True).verify(raw, signature)
