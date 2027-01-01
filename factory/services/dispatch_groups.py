"""Immutable numbered groups and one atomic decision for a frozen subset."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import uuid

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules
from factory.rules.pair_dispatch import canonical, decode, require
from factory.services.dispatch_files import read_file
from factory.services.dispatch_pages import freeze_pages, locations, reference
from factory.services.dispatch_terminal import availability, quoted
from factory.services.pair_dispatch import event, guards, intake, roster, slot

COUNTER = "dispatch/group-counter"
MAX_MESSAGES = 32
NUMBER = r"[1-9][0-9]{0,11}"
SELECTOR = re.compile(rf"({NUMBER})-(all|{NUMBER}(?:,{NUMBER})*)")
RESERVED = re.compile(
    r"(?:^|[.!?;]\s+|\n)\s*(?:[-*]\s*)?(?:(?:please|run|now|then|you may|go ahead and)\s+)*[`]*"
    r"(?:(?:python3\s+)?(?:factory\s+)?(?:change\s+land|dispatch\s+(?:approve|open|close|stop|restart))"
    r"|(?:git|jj git)\s+push|push|land|promote|publish|grant\s+permissions?|permission granted"
    r"|(?:/usr/local/lib/itl-pairs/|\./)?dispatch\s+(?:compact|settings)|sudo|/compact|/autocompact|/effort|/model\s+--reasoning|/orchestrate-run|/review-findings|dispatch-approve)\b", re.I)


def group_id(number):
    return key(["dispatch-group", number])


def latest(author):
    return "dispatch/refresh/" + rules.label(author)


def parse(word):
    match = SELECTOR.fullmatch(word)
    require(match, "use GROUP-all, GROUP-N or GROUP-N,M")
    number, value = match.groups()
    selected = [] if value == "all" else [int(n) for n in value.split(",")]
    require(len(selected) <= MAX_MESSAGES and len(set(selected)) == len(selected), "duplicate or excess numbers")
    return int(number), selected


def reserved(work, packet):
    """Keep known person-only operations and watcher traffic out of every selection."""
    names = rules.names(packet["seats"])
    for name in names:
        ref = work.value(pairing.active(name))[0]
        if ref and pairing.event(work, ref, "PairAssigned")["data"]["role"] == "watcher":
            return True
    import unicodedata
    for text, _ in locations(packet):
        normal = unicodedata.normalize("NFKC", rules.prose(text)).strip().casefold()
        if RESERVED.search(normal) or rules.DIRECT.search(normal):
            return True
    return False


@dataclass(frozen=True)
class Fallback:
    packet: dict
    pages: list
    queue: str | None
    marker: str
    generation: int


def required_fields(packets):
    """The watcher and direct-command checks need an audience and text before full validation."""
    for i, packet in enumerate(packets, 1):
        require(isinstance(packet, dict), f"message {i} must be an object")
        for name in ("seats", "message", "everybody", "sections"):
            require(name in packet, f"message {i} needs {name}")
        require(isinstance(packet["sections"], list) and packet["sections"],
                f"message {i} needs a nonempty list of sections")
        for j, section in enumerate(packet["sections"], 1):
            require(isinstance(section, dict), f"section {j} of message {i} must be an object")
            for name in ("members", "text"):
                require(name in section, f"section {j} of message {i} needs {name}")


def submit(d, actor, file, *, single=False, fallback=None, expected_window=""):
    from factory.services import dispatch_blanket as blanket, dispatch_sources as sources
    from factory.rules import blanket as policy
    path = Path(file).absolute()
    data = dict(messages=[fallback.packet], windows={}) if fallback else decode(read_file(path))
    require(isinstance(data, dict) and {"messages", "windows"} <= data.keys() <= {"messages", "windows", "yours"},
            "expected messages, windows and optionally yours")
    packets, windows = data["messages"], data["windows"]
    require(isinstance(windows, dict) and isinstance(packets, list) and len(packets) <= MAX_MESSAGES)
    require(not single or len(packets) <= 1, "submit one message with --single")
    required_fields(packets)
    gate = intake(d)
    if gate:
        # Validate the entire group before the first page, draft or suggested direct action.
        checks, stamps = gate.group(data, fallback)
    require(isinstance(data.get("yours", []), list))
    manual = [rules.prose(text) for text in data.get("yours", [])]
    require(packets or manual, "give a message or a direct item")
    if not packets:
        single = True  # Nothing to dispatch. Do not replace an earlier refresh.
    author = d.work.value(pairing.session(actor))[0]
    require(author, "the sender must hold the actions seat")
    roles, snapshot = roster(d.work, [author])
    origin, _, who = roles[0]
    require(origin["role"] == "actions" and actor == who and actor["client"] == "claude",
            "only the assigned Claude actions advisor may submit a group")
    if d.programs:
        d.programs.check(d, author, actor)
    previous, generation = d.work.value(COUNTER)
    number = generation + 1
    require((previous or 0) == generation, "group counter out of sequence")
    changes = [*guards(snapshot), itl.put(COUNTER, number, generation)]
    if gate:
        changes.extend(checks)
    if not single:
        changes.append(itl.put(latest(author), number, d.work.value(latest(author))[1]))
    refs = []
    grant, window = blanket.current(d)
    unattended = policy.unattended(grant)
    require(not expected_window or (unattended and grant["number"] == expected_window),
            "expected unattended window is not active · check dispatch window")
    require(not unattended or not fallback, "standing fallback cannot enter an unattended window")
    if window:
        changes.extend([itl.check(name=blanket.GRANT, generation=grant["generation"]),
                        itl.put(blanket.keep(number), window, 0)])
    for index, packet in enumerate(packets):
        packet, requests = policy.split(packet)
        if reserved(d.work, packet):
            require(not gate, "unsupported action in a sourced group")
            manual.append(", ".join(packet["seats"]) + " · " + "\n".join(text for text, _ in locations(packet)))
            continue
        from factory.services.dispatch_line import finalize
        names = rules.validate_packet(packet)["seats"]
        raw = canonical(finalize(d, packet))
        d.expiry(rules.deadline(packet))
        entries, state = roster(d.work, names)
        changes.extend(guards(state))
        for seat, _, caller in entries:
            if d.programs:
                d.programs.check(d, seat["name"], caller)
        labels = {n: windows.get(n) for n in names}
        require(fallback or all(type(w) is int and 0 <= w <= 99999 for w in labels.values()), "supply a window number for each seat")
        ref = key(["draft", d.scope, uuid.uuid4().hex])
        doc = rules.freeze(raw, scope=d.scope, occurrence=ref, author=author, seats=[t[0] for t in entries])
        if gate:
            doc["intake"] = stamps[index]
        pages = [] if gate else fallback.pages if fallback else freeze_pages(d, packet, path.parent)
        doc.update(origin=origin, group=dict(number=number, index=len(refs)+1, windows=labels, pages=pages))
        if unattended:
            doc["group"]["unattended"] = window
        if any(requests) or window and not gate:
            doc["group"]["requests"] = requests
            doc["group"]["checked"] = sources.freeze(d, doc, grant, window)
        facts = dict(scope=d.scope, author=origin["owner"], document=d.vault.save(canonical(doc)))
        changes.extend([event(actor, "DispatchDraft", ref, facts), itl.put(slot(ref), "open", 0)])
        refs.append(ref)
    group = dict(number=number, refs=refs, origin=origin, scope=d.scope, single=single, yours=manual)
    if unattended:
        group["unattended"] = window
    if fallback:
        require(refs, "use the direct channel for this request")
        changes.append(itl.put(fallback.marker, number, fallback.generation))
        if fallback.queue:
            group["queue"] = fallback.queue
    facts = dict(scope=d.scope, document=d.vault.save(canonical(group)))
    changes.append(event(actor, "DispatchGroup", group_id(number), facts))
    d.work.apply(*changes)
    return number


def frozen(d, number):
    require(re.fullmatch(NUMBER, str(number)), "expected a group number")
    entry = pairing.event(d.work, group_id(int(number)), "DispatchGroup")
    data = entry["data"]
    group = decode(d.vault.read(data["document"]))
    require(data["scope"] == group["scope"] == d.scope and group["number"] == int(number)
            and pairing.session(entry["actor"]) == "pairs/session/" + group["origin"]["owner"],
            "wrong group or activation")
    docs = []
    for i, ref in enumerate(group["refs"], 1):
        doc = d.proposal(ref)
        require(doc["origin"] == group["origin"] and doc["group"]["number"] == int(number)
                and doc["group"]["index"] == i, "wrong group member")
        docs.append(doc)
    return group, docs


def group_guard(d, group):
    from factory.services.dispatch_blanket import keep
    name = latest(group["origin"]["name"])
    replacement, generation = d.work.value(name)
    if (replacement or 0) > group["number"]:
        saved = keep(group["number"])
        ref, version = d.work.value(saved)
        require(ref, f"group replaced by {replacement}, show the new group")
        return itl.check(name=saved, generation=version)
    return itl.check(name=name, generation=generation)


def label(doc):
    return f"{doc['group']['number']}-{doc['group']['index']}"


def personal_rounds(d, doc, checks=None):
    """For retained drafts only, pin today's assignments before spending a personal approval."""
    from factory.services.dispatch_blanket import keep
    marker = keep(doc["group"]["number"])
    ref, generation = d.work.value(marker)
    if not ref:
        return {}
    people, snapshot = roster(d.work, [s["name"] for s in doc["recipients"]])
    updates = {}
    for seat, (now, _, who) in zip(doc["recipients"], people, strict=True):
        if now == seat:
            continue
        name = seat["name"]
        update = {k: now[k] for k in ("round", "assignment", "binding")}
        require(dict(seat, **update) == now and seat["round"] != now["round"],
                f"{name} · session, role or team changed")
        old, new = (pairing.event(d.work, s["assignment"], "PairAssigned") for s in (seat, now))
        require(old["actor"] == new["actor"] == who and dict(old["data"], round=now["round"]) == new["data"],
                f"{name} · owner or workspace changed")
        updates[name] = update
    if checks is not None:
        checks.extend([itl.check(name=marker, generation=generation), *guards(snapshot)])
    return updates


def personal_status(d, doc):
    if doc["group"].get("unattended"):
        return "Unattended window only. Check dispatch decisions.", False
    try:
        if (gate := intake(d)) and gate.delegated(doc):
            return "Requires the recorded source and its window.", False
        updates = personal_rounds(d, doc)
        if not updates:
            return "", True
        require(not intake(d), "changed round requires fresh source review")
        rules.current_rounds(rules.select(doc, rules.deadline(doc["packet"])), updates)
        rounds = {(s["team"], updates[s["name"]]["round"]) for s in doc["recipients"] if s["name"] in updates}
        if len(rounds) == 1 and len(updates) == len(doc["recipients"]) == 2:
            team, number = rounds.pop()
            return f"{team} is in {number} now. Your approval reaches the pair there.", True
        people = ", ".join(name + " now in " + row["round"] for name, row in updates.items())
        return "Your approval uses the current round · " + people, True
    except Problem as exc:
        return f"{exc} · check the pair before a fresh draft", False


def describe(d, doc, *, personal=None):
    from factory.services.dispatch_blanket import review_reason
    from factory.services.dispatch_line import review
    info, packet = doc["group"], doc["packet"]
    if (gate := intake(d)) and d.work.value(slot(doc["draft"]))[0] == "open":
        gate.validate(doc, "group")
    people = [f"{s['name']} (window {info['windows'][s['name']]}, {s['client']})"
              if info["windows"][s["name"]] is not None else f"{s['name']} ({s['client']})"
              for s in doc["recipients"]]
    lines = [f"{label(doc)} · " + ", ".join(people), "Expires " + packet["expires"],
             quoted(packet["message"]), quoted(packet["everybody"])]
    if "requests" in info:
        for req in info["requests"]:
            lines.append("Declared source · " + quoted(canonical(req).decode()))
        if why := review_reason(d, doc) if d.work.value(slot(doc["draft"]))[0] == "open" else None:
            lines.append(("Held · " if gate or info.get("unattended") else "Needs your approval · ") + why)
        for part in info["checked"].get("sections", []):
            for page in part["pages"]:
                raw = d.vault.read(page["digest"]).decode().expandtabs()
                text = "".join(c if c.isprintable() or c == "\n" else " " for c in raw)
                lines.append("Frozen source · " + page["name"] + " · " + page["digest"])
                lines.append(quoted(text) if len(text) <= 16000 else "Verified copy · " + str(d.vault.folder / page["digest"]))
    if not info.get("unattended") and rules.deadline(packet) <= d.clock() and d.work.value(slot(doc["draft"]))[0] == "open":
        from factory.services.dispatch_blanket import deferred
        from factory.services.dispatch_permission import utc
        until = deferred(d, doc)
        if until > d.clock():
            lines.append("Expired unsigned draft. Personal approval now sets the deadline to " + utc(until))
    if d.work.value(slot(doc["draft"]))[0] == "open":
        note, _ = personal if personal is not None else personal_status(d, doc)
        if note:
            lines.append(note)
    for section in packet["sections"]:
        lines.extend([", ".join(section["members"]), *review(d, section), quoted(section["text"])])
        if gate and "intake" in doc:
            lines.extend(gate.contents(doc, section["members"][0]))
    for page in info["pages"]:
        if page["digest"]:
            lines.append(f"Frozen page · {page['path']} · SHA-256 {page['digest']}")
        else:
            lines.append(reference(page))
    return lines


def needs_start_fields(doc):
    from factory.rules import blanket as policy
    for i, part in enumerate(doc["packet"]["sections"]):
        req = doc["group"]["requests"][i] if "requests" in doc["group"] else {}
        if (len(part["members"]) == 2 and req.get("category") not in ("answer", "close", "direction")
                and (req.get("category") not in policy.WORK or not req.get("round"))):
            return True
    return False


def listing(d, number, *, drafting=False):
    from factory.services.dispatch_approval import executable
    from factory.services import dispatch_blanket as blanket
    from factory.rules.blanket import APPROVAL
    group, docs = frozen(d, number)
    gate = intake(d)
    require(not gate or not group["yours"], "pre-transition direct items are not proposals")
    lines = [f"Group {number} · window numbers supplied by {group['origin']['name']}"]
    lines.append(f"Check directly · /dispatch-show {number} · {executable(d)} show {number}")
    if "queue" in group:
        from factory.services.dispatch_history import taken, assignment
        old = d.work.value(taken(group["queue"]))[0]
        if old:
            lines.append(f"Earlier assignment of {group['queue']} · " + assignment(d, old))
    pending, unavailable, held = [], False, set()
    for doc in docs:
        state = d.work.value(slot(doc["draft"]))[0]
        personal = personal_status(d, doc) if state == "open" else None
        try:
            lines.extend(describe(d, doc, personal=personal))
        except Problem:
            if not gate or state != "open":
                raise
            held.add(label(doc))
            lines.append(f"{label(doc)} · held · source unavailable")
            unavailable = True
            continue
        if state == "open":
            if personal[1]:
                pending.append(label(doc))
            else:
                unavailable = True
        elif state not in ("withdrawn", "cancelled") and d.work.show(state)["event"]["kind"] == APPROVAL:
            grant = blanket.verify(d, d.work.show(state)["event"]["data"]["grant"])
            lines.append(f"Released by main:18 under {grant['number']} · no personal approval")
        else:
            lines.append("Already approved" if state not in ("withdrawn", "cancelled") else state)
    if group["yours"]:
        lines.extend(["Yours · outside the numbered messages", *(quoted(t) for t in group["yours"])])
    if drafting:
        missing = [label(doc) for doc in docs if label(doc) not in held and needs_start_fields(doc)]
        if missing:
            lines.append(", ".join(missing) + " · no structured start · later work from these rounds cannot be traced")
        if group["yours"]:
            lines.append("Direct items · " + ", ".join(f"{number}-direct-{i}" for i in range(1, len(group["yours"])+1)))
    if pending:
        try:
            group_guard(d, group)
        except Problem as exc:
            lines.append(str(exc))
        else:
            grant, ref = blanket.current(d)
            if grant and not held and d.work.value(blanket.keep(int(number)))[0] == ref:
                lines.append(f"main:18 · release checked messages with {executable(d)} release {number}-all")
            for word in pending if unavailable else [f"{number}-all", *pending]:
                lines.extend([f"/dispatch-approve {word}", f"{executable(d)} approve {word}"])
    return lines


@dataclass(frozen=True)
class Cancelled:
    draft: str

    def for_display(self, work):
        # Closing replaces the slot. Only the original decision still names the
        # batch. Bind it to this draft and let status verify the signed selection.
        decisions = (row["event"] for row in work.events(input=self.draft))
        batches = [e["id"] for e in decisions if e["kind"] in ("DispatchApproval", "DispatchChatApproval", "DispatchBlanketApproval")
                   and e["data"]["draft"] == self.draft]
        return batches[0] if len(batches) == 1 else "cancelled"


@dataclass(frozen=True)
class Skipped:
    reason: str


def prepare(d, selector, *, checks=None):
    from factory.services import dispatch_close as closing
    from factory.services.dispatch_blanket import deferred
    number, indices = parse(selector)
    group, docs = frozen(d, number)
    require(all(i <= len(docs) for i in indices), "no such message in this group")
    selected, prior = [], []
    for i, doc in enumerate(docs, 1):
        if indices and i not in indices:
            continue
        state, version = d.work.value(slot(doc["draft"]))
        if state == "open" and version == 1:
            if not indices and deferred(d, doc) <= d.clock():
                prior.append((label(doc), "expired"))
            else:
                selected.append(doc)
        elif state == "cancelled" and version == 3:
            prior.append((label(doc), Cancelled(doc["draft"])))
        else:
            prior.append((label(doc), state))
    if not selected:
        return [], prior, None
    group_guard(d, group)
    eligible, messages = [], []
    for doc in selected:
        require(not doc["group"].get("unattended"), "unattended group · check dispatch decisions, no personal fallback")
        if gate := intake(d):
            require(not gate.delegated(doc), "use the evidence-checked grant for this source")
        expires = deferred(d, doc)
        d.expiry(expires)
        d.check_source(doc, doc["recipients"])
        original = rules.deadline(doc["packet"])
        selected_message = rules.select(doc, original)
        # A numbered message is indivisible. Omit unavailable closes from
        # an all selection before signing, never from the signed bytes.
        try:
            closing.reserve(d, selected_message, None)
        except (closing.Finished, closing.Occupied) as exc:
            pairs = dict.fromkeys(f"{s['team']}/{s['round']}" for people, _, _ in closing.sections(selected_message)
                                  for s in people)
            reason = f"{', '.join(pairs)} · {exc} · nothing sent"
            if indices:
                raise Problem(f"{label(doc)} · {reason}") from None
            prior.append((label(doc), Skipped(reason)))
            continue
        updates = personal_rounds(d, doc, checks)
        require(not updates or not intake(d), "changed round requires fresh source review")
        if updates:
            rules.current_rounds(selected_message, updates)
        if expires != original:
            selected_message.update(expires=expires, renewed=original)
        eligible.append(doc)
        messages.append(selected_message)
    if not eligible:
        return [], prior, None
    envelope = dict(format=rules.FORMAT, scope=d.scope, authority=rules.SCOPE,
                    selection=selector, group=key(group), messages=messages)
    return eligible, prior, canonical(envelope)


def release(d, selector, payload, signature):
    """Validate again after signing. Publish every command and its selector guard in one apply."""
    from factory.services import dispatch_permission as permission
    envelope = permission.verify(d, payload, signature)
    actor, checks = None, []
    docs, _, rebuilt = prepare(d, selector, checks=checks)
    if "chat" in envelope and rebuilt:
        chat = envelope["chat"]
        rebuilt = permission.bind(rebuilt, chat)
        actor, active = permission.active(d, chat)
        checks.extend(active)
        checks.append(itl.put("dispatch/prompt/" + rules.identity(chat["prompt"]), key(envelope), 0))
    require(payload == rebuilt, "approval changed, check the group again")
    number, _ = parse(selector)
    group, _ = frozen(d, number)
    changes = [group_guard(d, group), *checks]
    proof = d.vault.save(canonical(dict(envelope=d.vault.save(payload), signature=d.vault.save(signature))))
    batches = []
    for doc, manifest in zip(docs, envelope["messages"], strict=True):
        snapshot = d.check_source(doc, manifest["recipients"])
        batch, issuance = d.issuance(manifest, proof, chat_actor=actor)
        changes.extend([*guards(snapshot), *issuance])
        batches.append((label(doc), batch))
    if "queue" in group:
        from factory.services.dispatch_history import taken
        from factory.services.dispatch_list import GRANT
        from factory.services.dispatch_standing import reservation
        ref, generation = d.work.value(GRANT)
        changes.extend([itl.check(name=GRANT, generation=generation),
                        reservation(d, ref, taken(group["queue"]), batches[0][1])])
    for manifest in envelope["messages"]:
        d.expiry(manifest["expires"])
    if actor:
        require(d.clock() < envelope["chat"]["until"], permission.CLOSED)
    result = d.work.apply(*changes, id=key(["dispatch-selection", key(envelope)]))
    require(not result["repeated"], "already approved, check status")
    return batches


def verify(d, payload, proof):
    """The per-message manifest must occur verbatim in the one signed selection."""
    meta = decode(proof)
    from factory.services import dispatch_permission as permission
    envelope = permission.verify(d, d.vault.read(meta["envelope"]), d.vault.read(meta["signature"]))
    number, indices = parse(envelope["selection"])
    group, docs = frozen(d, number)
    manifest = decode(payload)
    info = manifest["group"]
    if "currentRounds" in manifest:
        from factory.services.dispatch_blanket import keep
        require(d.work.value(keep(number))[0], "only a retained message can follow a later round")
    require(envelope["group"] == key(group) and envelope["scope"] == d.scope
            and envelope["authority"] == rules.SCOPE and info["number"] == number
            and 1 <= info["index"] <= len(docs) and (not indices or info["index"] in indices)
            and docs[info["index"]-1]["draft"] == manifest["draft"]
            and any(canonical(item) == payload for item in envelope["messages"]), "message outside approval")
    return manifest


def receipts(desk, batches, *, concise=False, include_pastes=True):
    """A client acceptance and a relay handoff are different from a confirmed read."""
    from factory.services.dispatch_delivery import Notice
    lines, pastes = [], []
    reasons = {
        "withdrawn": "section withdrawn",
        "stale": "session, assignment or workspace changed",
        "expired": "message expired",
        "permission closed": "chat permission ended",
        "paused": "dispatch is paused",
        "cancelled": "message was cancelled",
    }
    actions = {
        "sender changed": "sender changed · submit a new draft",
        "recipient changed": "recipient changed · submit a new draft",
        "stale": reasons["stale"] + ". Check the seat before a new draft",
        "permission closed": reasons["permission closed"] + ". Ask main:18 for a new draft for unsent seats",
        "unknown": "client result unknown. Check the receipt before any other action",
        "waiting": "no notice yet. Check the client before continuing",
    }
    labels = {"awaiting Claude": "through main:18", "offered": "need a paste",
              "accepted": "accepted by client", "read": "read", "acknowledged": "acknowledged"}
    for number, batch in batches:
        if isinstance(batch, Skipped):
            lines.append(f"{number} · {batch.reason}")
            continue
        if isinstance(batch, Cancelled):
            batch = batch.for_display(desk.work)
        if batch in ("withdrawn", "cancelled", "expired"):
            lines.append(f"{number} · {batch}")
            continue
        rows = desk.status(batch)
        summary = {}
        for row in rows:
            # A later change of seat or deadline cannot undo a receipt.
            received = row["state"] in ("read", "acknowledged")
            if row["availability"] != "open":
                outcome = row["availability"]
            elif row.get("inboxWait") and not received:
                outcome = "Antigravity wait running"
            elif row.get("collecting") and not received:
                outcome = "Antigravity is collecting messages"
            elif row.get("landed") and row["route"] == "paste" and row["state"] in ("waiting", "offered"):
                outcome = "paste via main:18"
            elif row["state"] == "waiting" and row["route"] == "relay":
                outcome = "awaiting Claude"
            else:
                outcome = row["state"]
            if outcome in labels:
                summary.setdefault(labels[outcome], []).append(row["name"])
            else:
                reason = reasons.get(outcome, availability(outcome))
                if outcome == "awaiting landing":
                    reason += " of " + ", ".join(rev[:12] for rev in row["missing"])
                detail = f"{row['state']} · {reason}" if received else actions.get(outcome, reason)
                lines.append(f"{number} · {row['name']} · {detail}")
            if outcome == "offered" and include_pastes:
                window = desk.manifest(batch)["group"]["windows"][row["name"]]
                target = f"in window {window} " if window is not None else ""
                pastes.extend([f"Paste once {target}for {row['name']}",
                               Notice(row["name"], "paste", row["delivery"]).line])
        if summary:
            total = "1 window" if len(rows) == 1 else f"{len(rows)} windows"
            parts = [f"{len(names)} {label}" + (f" ({', '.join(names)})" if label in ("read", "acknowledged") else "")
                     for label, names in summary.items()]
            lines.append(f"{number} · {total} · " + ", ".join(parts))
        if not concise:
            lines.append("Batch " + batch)
    return lines + pastes


def recover(desk, prior, *, chat_only=False):
    """Only attempt previously untouched offers, never an unknown client result."""
    from factory.services.dispatch_routes import offer
    for _, batch in prior:
        if not isinstance(batch, (Cancelled, Skipped)) and batch not in ("withdrawn", "cancelled", "expired"):
            if chat_only and "chat" not in desk.manifest(batch):
                continue
            offer(desk, batch)


def approve(desk, selector):
    from factory.services import dispatch_approval as terminal
    from factory.services.dispatch_routes import offer
    terminal.foreground()
    d = desk.d
    docs, prior, payload = prepare(d, selector)
    if not docs:
        recover(desk, prior)
        terminal.display("\n".join(["Nothing new to approve.", *receipts(desk, prior)]))
        return
    require(d.programs is not None, "connected trial or protected installation required")
    lines = ["Approve " + selector + " · " + d.verifier.sender]
    lines.extend(receipts(desk, [(n, skip) for n, skip in prior if isinstance(skip, Skipped)]))
    for doc in docs:
        lines.extend(describe(d, doc))
    total = "1 message" if len(docs) == 1 else f"{len(docs)} messages"
    lines.extend([f"{total} · messages only · no landing, push, publication or permissions",
                  "Ctrl-C cancels. The key password approves the selection above."])
    terminal.display("\n".join(lines))
    require(prepare(d, selector)[2] == payload, "selection changed before signing")
    signature = terminal.sign(d, payload)
    terminal.foreground()
    batches = release(d, selector, payload, signature)
    warnings = []
    for _, batch in batches:
        warnings.extend(t for t in offer(desk, batch) if not t.startswith("Paste for "))
    terminal.display("\n".join([*warnings, *receipts(desk, prior + batches)]))


def wait_group(desk, actor, number, seconds):
    from time import monotonic, sleep
    from factory.services.dispatch_approval import executable
    require(type(seconds) is int and 0 <= seconds <= 28800, "wait at most eight hours")
    d = desk.d
    group, docs = frozen(d, number)
    require(pairing.session(actor) == "pairs/session/" + group["origin"]["owner"], "wrong advisor")
    end = monotonic() + seconds
    # Most approvals in a partial group need no further relay. Poll the cheap
    # slots for new decisions and revisit old batches only once a minute.
    checked = {}
    from factory.services.dispatch_wait import needs_watch, reachable, watch_line
    while True:
        pending, lines, watch = False, [], False
        for doc in docs:
            ref = doc["draft"]
            state, generation = d.work.value(slot(ref))
            if state == "open" and rules.deadline(doc["packet"]) > d.clock():
                pending = True
            elif generation == 2 and state not in ("cancelled", "withdrawn", "superseded"):
                if state in checked and monotonic() < checked[state]:
                    continue
                checked[state] = monotonic() + 60
                rows = desk.status(state)
                watch |= needs_watch(rows)
                ready = [r for r in rows if r["route"] == "relay" and r["state"] == "waiting"
                         and r["availability"] == "open"]
                if any(reachable(desk, actor, row) for row in ready):
                    lines.append(f"{executable(d)} relay {state}")
                elif ready:
                    watch = True
        if watch:
            lines.append("Keep one background wait running · " + watch_line(d))
        if pending and not lines:
            group_guard(d, group)
        if lines or not pending or end <= monotonic():
            return lines + (["Run the wait again for remaining decisions."] if pending and not watch else [])
        sleep(min(2, max(0, end - monotonic())))
