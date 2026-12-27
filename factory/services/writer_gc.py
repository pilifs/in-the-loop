"""Retire redundant private writer pins at a paused, recoverable generation.

A descriptor's Git author time is always 1. Neither it nor the producer's commit date
is a retention clock. Start the clock when this writer first observes eligibility.
"""

from __future__ import annotations

from functools import partial
import json
import re
import time
import uuid

import artifacts
from factory.landing.commit_writer import BASE, CONTROL, FORMAT, JOURNAL, LINE, PREFIX, WriterError, key, receipt_aliases
import git_objects
from factory.landing import landing_record
from factory.landing.landing_record import CHAIN, ENDED
from factory.landing.writer_ledger import snapshot
from factory.services import writer_recovery
from factory.landing.writer_workspace import jj

KEEP_DAYS = 7
PREPARED = PREFIX + "prepared/"
ATTEMPTS = PREFIX + "attempts/"
ACCEPTED = PREFIX + "accepted/"
CHECKED = PREFIX + "checked/"


def descriptors(authority, refs):
    """The exact request and all three aliases must agree. No best-effort deletion."""
    pins = {oid for name, oid in refs.items() if name.startswith((ATTEMPTS, ACCEPTED))}
    known = {name for name in (BASE, CONTROL, JOURNAL, LINE, PREFIX + "public") if name in refs}
    requests, receipts = {}, {}
    git = partial(git_objects.git, authority.root, "--no-replace-objects")
    for oid, header, payload in git_objects.commit_objects(git, sorted(pins), 128):
        doc = json.loads(payload)
        parents = [s[7:] for s in header.splitlines() if s.startswith("parent ")]
        if (not isinstance(doc, dict) or doc.get("schema") != FORMAT or
                doc.get("repository") != authority.baseline()["repository"] or
                not all(isinstance(doc.get(k), str) for k in ("submission", "attempt", "candidate", "before"))):
            raise WriterError("unknown writer pin owner " + oid)
        if doc.get("kind") == "SubmissionRecorded":
            attempt, candidate = doc["attempt"], doc["candidate"]
            aliases = [
                ATTEMPTS + key(attempt),
                PREFIX + "submissions/" + key(doc["submission"]) + "/" + key(attempt),
                PREFIX + "candidates/" + candidate + "/" + key(attempt),
            ]
            if parents != list(dict.fromkeys([candidate, doc["before"]])):
                raise WriterError("attempt does not pin its frozen inputs")
            requests[attempt] = (doc, oid, aliases)
        elif doc.get("kind") in ("CommitLanded", "SubmissionSatisfied"):
            aliases = [ACCEPTED + key(doc["submission"])]
            aliases.extend(ACCEPTED + key(name) for name in receipt_aliases(doc["submission"], doc["evidence"]))
            if not isinstance(doc.get("after"), str) or not isinstance(doc.get("previous"), str):
                raise WriterError("invalid writer receipt")
            if doc["kind"] == "CommitLanded":
                aliases.append(CHECKED + doc["after"])
            if parents != [doc["previous"]]:
                raise WriterError("invalid receipt parent")
            receipts[oid] = doc
        else:
            raise WriterError("unknown writer pin kind " + oid)
        if any(refs.get(name) != oid for name in aliases):
            raise WriterError("missing or inconsistent writer alias for " + oid)
        known.update(aliases)
    prepared = {oid: name for name, oid in refs.items() if name.startswith(PREPARED)}
    revisions = sorted(prepared)
    for i in range(0, len(revisions), 100):
        expr = " | ".join(revisions[i:i + 100])
        for line in jj(authority.root, "log", "--no-graph", "-r", expr,
                       "-T", 'commit_id ++ " " ++ change_id ++ "\\n"').splitlines():
            oid, change = line.split()
            known.add(PREPARED + key([oid, change]))
    records = landing_record.check(authority, refs)
    known.update(name for name in refs if name == CHAIN or name.startswith(ENDED))
    for oid in authority.mode().get("replacements", []):
        name = PREFIX + "retained/" + oid
        doc, parents = authority.read(oid)
        if (doc.get("kind") != "LineReplaced" or refs.get(name) != doc.get("before")
                or parents != [doc.get("previous")] or doc.get("repository") != authority.baseline()["repository"]):
            raise WriterError("missing or inconsistent retained history")
        known.add(name)
        receipts[oid] = doc
    if known != set(refs):
        raise WriterError("unknown writer ref ownership: " + sorted(known ^ set(refs))[0])
    # Check the entire retained journal against accepted and checked receipts.
    at, tip = refs[JOURNAL], refs[LINE]
    seen = set()
    while at != refs[BASE]:
        if at in seen or at not in receipts or receipts[at]["after"] != tip:
            raise WriterError("retention found an inconsistent writer journal")
        seen.add(at)
        at, tip = receipts[at]["previous"], receipts[at]["before"]
    if seen != set(receipts) or tip != authority.baseline()["after"]:
        raise WriterError("writer receipts do not cover this journal")
    return requests, receipts, prepared, records


def dependencies(authority, ledger, refs):
    """Protect named user work, workspaces and the Git ancestors of outstanding and retained evidence."""
    roots = set(jj(authority.root, "log", "--no-graph", "-r", "visible_heads() | working_copies()",
                   "-T", 'commit_id ++ "\\n"').split())
    roots.discard("0" * len(refs[LINE]))
    for line in authority.call("for-each-ref", "--format=%(refname) %(objectname) %(symref)").decode().splitlines():
        name, oid, *target = line.split()
        if name.startswith(PREFIX):
            if target or refs.get(name) != oid:
                raise WriterError("writer alias is symbolic or changed during selection")
        elif not name.startswith("refs/jj/keep/"):
            # jj keeps historical operations, including abandoned changes. Its live work is
            # already covered by the heads above. Its own object pins are never modified.
            roots.add(oid)
    # A command can outlive its delivery, and a delivery can outlive its command.
    # A receipt that names a private revision keeps that object alive as well.
    names, references = set(), set()
    pattern = re.compile(r"(?<![0-9a-f])[0-9a-f]{%d}(?![0-9a-f])" % len(refs[LINE]))
    rows = ledger.db.execute("""
        SELECT payload, answer FROM commands
        UNION ALL SELECT e.payload,d.detail FROM deliveries d JOIN events e ON d.event=e.id WHERE d.state!='done'
        UNION ALL SELECT NULL,detail FROM deliveries WHERE state='done' AND detail IS NOT NULL
        UNION ALL SELECT payload,NULL FROM events WHERE kind NOT IN
          ('SubmissionRecorded','WriterRetentionObserved','WriterRetentionPlanned')
    """)
    for row in rows:
        for text in row:
            if text:
                references.update(pattern.findall(text))
                names.update(re.findall(r'"attempt"\s*:\s*"([A-Za-z0-9._:/-]+)"', text))
    if references:
        data = ("\n".join(sorted(references)) + "\n").encode()
        for record in authority.call("cat-file", "--batch-check=%(objectname) %(objecttype)", data=data).splitlines():
            oid, kind = record.decode().split()
            if kind == "commit":
                roots.add(oid)
    return roots, names


def private_ancestors(authority, roots, refs):
    if not roots:
        return set()
    # The canonical tree and journal already have permanent roots. Do not walk their whole histories.
    selected = [*sorted(roots), "^" + refs[LINE], "^" + refs[JOURNAL]]
    return set(authority.call("rev-list", "--stdin", data=("\n".join(selected) + "\n").encode()).decode().split())


def select(authority, ledger, keep_days, now, *, preview=False):
    refs = writer_recovery.refs(authority)
    mode = authority.mode()
    if not preview and mode["mode"] != "paused":
        raise WriterError("pause the local writer before collecting private pins")
    if mode["ref"] != refs.get(CONTROL) or (mode["mode"] == "paused" and (
            mode.get("kind") != "WriterBarrier" or mode.get("tip") != refs.get(LINE) or
            mode.get("journal") != refs.get(JOURNAL) or mode.get("repository") != authority.baseline()["repository"])):
        raise WriterError("retention needs a consistent writer barrier")
    if not all(refs.get(r) for r in (BASE, LINE, JOURNAL)) or ledger.cursor() != refs[JOURNAL]:
        raise WriterError("reconcile the admitted journal before collecting private pins")
    requests, receipts, prepared, records = descriptors(authority, refs)
    roots, named = dependencies(authority, ledger, refs)
    canonical = {authority.baseline()["after"], *(doc["after"] for doc in receipts.values())}
    private = private_ancestors(authority, prepared, refs)
    ages, stale, eligible = {}, set(), {}
    for row in ledger.db.execute("SELECT payload FROM events WHERE kind='WriterRetentionObserved'"):
        observed = json.loads(row[0])
        for identity in observed["pins"]:
            ages[identity] = observed["since"]
    for attempt, (doc, oid, aliases) in requests.items():
        row = ledger.db.execute("SELECT submission,state,detail FROM attempts WHERE id=?", (attempt,)).fetchone()
        if not row:  # Interrupted between the Git request and its ledger event. Still an active pin.
            roots.add(oid)
            continue
        event_id = key([doc["repository"], aliases[0], oid])
        event = ledger.db.execute("SELECT payload FROM events WHERE id=?", (event_id,)).fetchone()
        if (row["submission"] != doc["submission"] or not event or
                json.loads(event[0]) != {**doc, "id": event_id, "pin": oid}):
            raise WriterError("attempt ownership differs from the frozen request")
        detail = json.loads(row["detail"])
        late = (row["state"] == "stale" and detail.get("expected") == doc["before"]
                and detail.get("observed") in canonical and doc["before"] != detail["observed"]
                and doc["before"] != refs[LINE])
        successor = refs.get(ACCEPTED + key(doc["submission"]))
        replaced = (row["state"] == "superseded" and successor and receipts[successor]["attempt"] != attempt)
        waiting = any(row["kind"] != landing_record.REFUSED for row in records.get(attempt, ()))
        if (not late and not replaced) or attempt in named or doc.get("phase") or waiting:
            roots.add(oid)
            continue
        if ENDED + key(attempt) in refs:  # the chain keeps the record itself
            aliases = [*aliases, ENDED + key(attempt)]
        stale.add(doc["candidate"])
        eligible[oid] = (doc["candidate"], aliases, "stale" if late else "superseded")
    for candidate, alias in prepared.items():
        if candidate not in private or candidate in stale:
            eligible[candidate] = (candidate, [alias], "abandoned" if candidate in private else "admitted")
        else:
            roots.add(candidate)
    cutoff = now - keep_days * 86400
    observing = sorted(set(eligible) - ages.keys())
    young = {oid for oid in eligible if ages.get(oid, now) > cutoff}
    roots.update(young)
    protected = private_ancestors(authority, roots, refs)
    targets = {}
    for oid, (candidate, aliases, reason) in sorted(eligible.items()):
        if oid in young or oid in protected or candidate in protected:
            continue
        for alias in aliases:
            targets[alias] = {"oid": refs[alias], "candidate": candidate, "reason": reason}
    return {
        "before": key(refs), "after": key({name: oid for name, oid in refs.items() if name not in targets}),
        "tip": refs[LINE], "barrier": mode["ref"], "generation": mode["generation"],
        "ownership": key([sorted(roots), sorted(named)]), "keepDays": keep_days,
        "count": len(targets), "pruned": targets, "startRetention": observing,
        "refsBefore": len(refs), "refsAfter": len(refs) - len(targets),
    }, refs


def collect(authority, state_root, *, dry_run=False, keep_days=KEEP_DAYS):
    from factory.landing import landing
    from factory.briefs import queue_state

    if keep_days < 0:
        raise WriterError("the retention period must be nonnegative")
    if queue_state.watcher_root(authority.root) != authority.root.resolve():
        raise WriterError("collect writer pins from the integration workspace")
    now = time.time()
    with snapshot(authority) as db:
        plan, refs = select(authority, db, keep_days, now, preview=dry_run)
        if dry_run:
            return {**plan, "dryRun": True}
        if not plan["count"] and not plan["startRetention"]:
            # The intent was durable before the Git transaction. The ref inventory, including
            # the barrier generation, proves whether that transaction committed after a lost reply.
            row = db.db.execute(
                "SELECT payload FROM events WHERE kind='WriterRetentionPlanned' ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            if row:
                prior = json.loads(row[0])["receipt"]
                if prior["after"] == plan["before"] and prior["keepDays"] == keep_days:
                    return prior
            return {**plan, "dryRun": False}
    receipt = {**plan, "dryRun": False}
    if plan["count"]:
        folder = artifacts.home() / "writer-backups" / uuid.uuid4().hex
        saved = writer_recovery.backup(authority, folder, state_root)
        _, descriptor, held = writer_recovery.verify_backup(authority, folder)
        if (held != refs or descriptor["repository"] != authority.baseline()["repository"] or
                saved["sha256"] != writer_recovery.file_hash(folder / "boundary.json")):
            raise WriterError("retention selection changed before backup")
        receipt["backup"] = {**saved, "path": str(folder)}
    with (authority.effect_lock(exclusive=True), landing.sync_lock(authority.root),
          authority.lock(), authority.ledger() as db):
        repo = authority.baseline()["repository"]
        with db.transaction():
            if select(authority, db, keep_days, now) != (plan, refs):
                raise WriterError("retention selection changed after preview")
            if plan["startRetention"]:
                db.fact(repo, "WriterRetentionObserved", "writer/gc", key(plan),
                        {"pins": plan["startRetention"], "since": now})
            db.fact(repo, "WriterRetentionPlanned", "writer/gc", key(receipt), {"receipt": receipt})
        if plan["count"]:
            with db.transaction():
                current, live = select(authority, db, keep_days, now)
                if live != refs or current != {**plan, "startRetention": []}:
                    raise WriterError("retention selection changed before ref transaction")
                operations = []
                for name, oid in refs.items():
                    verb = "delete" if name in plan["pruned"] else "verify"
                    operations.extend(["option no-deref", f"{verb} {name} {oid}"])
                authority.transaction(operations)
    return receipt
