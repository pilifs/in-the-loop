"""Read existing session formats at one cutoff. Temporary joins are private to one comparison."""
from collections import Counter, defaultdict
from dataclasses import asdict, fields
from hashlib import sha256
from itertools import groupby
import json

from factory.base.refs import key
from factory.landing import session_inventory as legacy
from factory.services import session_events as events, session_occurrences, session_pages as pages
from factory.services import session_scale as scale, session_store_parity as parity
from factory.services.session_history import encode, digest, require

SOURCES = legacy.CAPTURES + legacy.EVENTS


def schema(db):
    # We never reopen a scratch index. Keep savepoint rollback, without durable writes.
    db.executescript("""
        PRAGMA synchronous=OFF;
        PRAGMA temp_store=FILE;
        PRAGMA mmap_size=0;
        CREATE TABLE inventory(name PRIMARY KEY, identity, disposition, state, descriptor UNIQUE);
        CREATE TABLE material(name PRIMARY KEY, material);
        CREATE TABLE coverage(name PRIMARY KEY, identity, disposition, state, material, cut);
        CREATE TABLE edge(source, name, revision, PRIMARY KEY(source,name,revision));
        CREATE TABLE wanted(role, name, identity, PRIMARY KEY(role,name));
        CREATE TABLE observed(role, name, PRIMARY KEY(role,name));
    """)


def _need(stages, *names):
    require(all(stages[n]["status"] == "checked" for n in names), "dependency")


def _expect(db, role, name, identity):
    db.execute("INSERT INTO wanted VALUES(?,?,?)", (role, name, key(identity)))


def journal(source, db, stages, name):
    """Recompute Q171 requests on the original predecessor chain, including wide envelopes."""
    p = source.position
    origin = scale._Origin(**{f.name: p[f.name] for f in fields(scale._Origin)})
    end = scale._End(0, origin.generation, key(asdict(origin)), 0)
    view = scale.index.View(db, p["repo"], 0, writing=True)
    h, wide = sha256(b'{"events":['), False
    for request, head, batch in source.records(name, 4 << 20):
        require(type(batch) is list and 0 < len(batch) <= scale.PAGE and scale._digest(head))
        actual, chain = end.batch(batch)
        require(request == actual and end.head != head, "changed")
        for event in batch:
            if view.seq:
                h.update(b",")
            h.update(encode(event))
            wide |= event["version"] != events.FORM
            require(view.add(event) is not None)
        end = scale._End(view.seq, head, chain, end.batches + 1)
        scale._remember(db, end)
    h.update(b'],' + encode(dict(form=events.FORM, repo=p["repo"], seq=view.seq))[1:])
    prefix = scale.Prefix(origin, end, view)
    require(scale.position(prefix) == p and h.hexdigest() == source.boundary["prefix"], "changed")
    require(not view.pending and not view.reserved and not view.gaps and not any(view.joins()), "incomplete")
    for stream, obs in view.observed.items():
        require(view.cut(view.heads[stream])["observation"] == obs)
    for attempt, event in view.git.items():
        require(attempt in view.prepared or view.events[event]["data"]["outcome"] == "refused")
    commits = set(source.boundary["commits"])
    require(all(r in commits for r in view.bindings))
    pending, obligations = 0, sha256()
    for effect in view.effects():
        obligations.update(encode(effect) + b"\n")
        pending += 1
    require(obligations.hexdigest() == source.boundary["pending"], "differs")
    return dict(events=end.seq, batches=end.batches, pending=pending, wide=wide)


def inventory(source, db, stages, name):
    """Partition by rendered digest so closures and every co-owner stay together."""
    totals, outcomes, counts = Counter(), Counter(), Counter()
    previous = ""
    for sha, group in groupby(source.records(name), lambda pair: pair[1]["sha256"]):
        require(legacy.DIGEST.fullmatch(sha) and sha > previous)
        previous = sha
        cohort = defaultdict(list)
        size = 0
        for i, (kind, row) in enumerate(group):
            size += len(encode(row))
            require(i < 1024 and size <= 2 << 20, "unsupported")
            require("resealed" not in row and row.get("disposition") != "resealed", "unsupported-shape")
            require(kind in source.boundary["sources"] and kind != "jobs", "unsupported-shape")
            require(row.get("file", sha) == sha)
            cohort[kind].append(row)
            counts[kind] += 1
        gaps, differences = Counter(), Counter()
        rows, links, decisions, allowed, _ = legacy.inventory(cohort, source.body, gaps, differences)
        require(not gaps, "incomplete")
        require(not differences, "differs")
        for occ, row in rows.items():
            state = decisions[row["session"], sha]["disposition"]
            require(row["state"] == "verified", "incomplete")
            db.execute("INSERT INTO inventory VALUES(?,?,?,?,?)",
                       (occ, key(legacy.capture(row)), state, row["state"], row["cutId"]))
            outcomes[state] += 1
        for _, rev, occ in links:
            require(rev in source.boundary["commits"])
            db.execute("INSERT OR IGNORE INTO edge VALUES('inventory',?,?)", (occ, rev))
        for role in ("archive", "private"):
            for occ, row in allowed[role].items():
                _expect(db, role, occ, legacy.capture(row))
        totals.update(occurrences=len(rows), links=len(links))
    require(totals["occurrences"] > 0, "zero")
    require(all(counts[s] == n for s, n in source.boundary["sources"].items()), "totals")
    return dict(totals, rows=counts.total(), dispositions=dict(outcomes))


def _bound(source, pin):
    b, p = source.boundary, source.position
    require(type(pin.seq) is int and (pin.repo, pin.revision, pin.head, pin.seq, pin.prefix) ==
            (p["repo"], b["revision"], p["head"], p["seq"], b["prefix"]), "changed")


def _private(source, expected):
    """A Q172 witness pins the owner's checks. Also re-read the separately retained originals."""
    require(expected.custody and expected.sources and expected.selected.keys() <= expected.originals.keys())
    prefixes = defaultdict(dict)
    for item in expected.sources.values():
        identity = key([item["name"], item["digest"]])
        row = expected.custody[identity]
        require(all(row[k] == item[k] for k in ("name", "size", "session", "role")))
        require(legacy.natural(item["boundary"]) and 0 < item["boundary"] <= row["size"])
        require(prefixes[identity].setdefault(item["boundary"], item["prefix"]) == item["prefix"])
    for identity, original in expected.custody.items():
        name, sha = original["name"], original["digest"]
        require(key([name, sha]) == identity and name in expected.originals)
        require(legacy.natural(original["size"]))
        h, length = sha256(), 0
        with source.body("restricted", sha) as src:
            for stop, prefix in sorted(prefixes[identity].items()):
                while length < stop:
                    chunk = src.read(min(stop - length, 65536))
                    require(chunk)
                    h.update(chunk)
                    length += len(chunk)
                require(h.hexdigest() == prefix)
            while chunk := src.read(65536):
                h.update(chunk)
                length += len(chunk)
        require((length, h.hexdigest()) == (original["size"], sha))
    for name, current in expected.originals.items():
        require(expected.custody[key([name, current["digest"]])] == dict(current, name=name))


def _v1(source, stages):
    require(source.position["seq"] <= events.LIMIT, "v1-limit")
    _need(stages, "journal")
    require(not stages["journal"]["wide"], "v2-events")


def supplement(source, db, stages, name):
    _v1(source, stages)
    data, = source.records(name, 4 << 20)
    require(data.keys() == {"pin", "population", "decisions", "document"})
    pin = session_occurrences.Pin(**data["pin"])
    _bound(source, pin)
    require(pin.writer == source.boundary["writer"] and pin.policy == source.boundary["policy"]
            and legacy.DIGEST.fullmatch(pin.custody), "changed")
    expected = session_occurrences.Population(**data["population"])
    _private(source, expected)
    view = scale.index.View(db, pin.repo, pin.seq)
    prefix = encode(dict(form=events.FORM, repo=pin.repo, seq=pin.seq, events=list(view.events.values())))

    def current():
        source.check()
        return pin

    def released(sha):
        with source.body("release", sha) as src:
            require(src.seek(0, 2) <= 4 << 20, "unsupported")
            src.seek(0)
            return src.read(4 << 20)

    reader = session_occurrences.Reader(pin, current, prefix, encode(data["document"]), expected,
                                        data["decisions"], released)
    links, counts = reader.mapping(), Counter()
    require(set(links) == expected.sources.keys())
    for row in reader._rows:
        cut = row["cut"]
        in_range = {e["revision"] for e in links[cut]}
        for revision in in_range:
            db.execute("INSERT INTO edge VALUES('protected',?,?)", (cut, revision))
        if not row["commits"]:
            counts["retained" if in_range else "tail" if row["kind"] == "tail" else "silent"] += 1
            require(row["visibility"] != "public" and reader.occurrence(cut)["archive"] != "verified", "denied")
        material = dict(row)
        del material["commits"]
        db.execute("INSERT INTO material VALUES(?,?)", (cut, key([material, reader._history._grants.get(cut)])))
    info = reader.coverage()
    return dict(privateCustody=len(expected.custody), protectedOnly=dict(counts), release=info["release"],
                archive=info["custody"], open=bool(info["pendingBytes"] or info["attempts"].get("open")
                                                  or info["release"].get("pending")))


def portable(source, db, stages, name):
    """Use the Q158 frame reader and verifier with its index rooted outside the supplied copy."""
    require(not stages["journal"].get("wide"), "v2-events")
    raw = source.files[name]
    require(raw is not None, "withheld")
    pin = pages.Pin(**raw["pin"])
    receipt = pages.Receipt(**dict(raw, pin=pin))
    _bound(source, pin)
    pin.check(lambda: pin)
    require(legacy.natural(receipt.pages) and 0 < receipt.pages <= pages.MAX_PAGES and
            legacy.natural(receipt.size) and 0 < receipt.size <= pages.COPY and legacy.DIGEST.fullmatch(receipt.manifest))
    pin = pages.Pin(**dict(raw["pin"], counts=tuple(pin.counts), lengths=tuple(pin.lengths)))
    receipt = pages.Receipt(**dict(raw, pin=pin))
    work = source.work
    with source.open(name, size=receipt.size) as file, pages.index.scratch(source.tmp, pin.repo, work) as idx:
        frames = pages._Frames(file, pin, receipt.page_bytes, work, writing=False)
        actual = pages._capture(pin.repo, pin.revision, pin.head, pin.seq, pages._source(frames, pin), idx)
        require(actual == pin, "changed")
        pages._checkpoint(idx, frames, pin, lambda: pin, None)
        pages._objects(idx, frames, source.check)
        require(frames.finish(pin) == receipt and not file.read(1), "totals")
        require(idx.one("SELECT COUNT(*) FROM revision") == len(source.boundary["commits"]) and
                all(idx.one("SELECT 1 FROM revision WHERE id=?", rev) for rev in source.boundary["commits"]))
        for raw, grant in idx.sql("SELECT o.data,g.data FROM occurrence o LEFT JOIN grant_row g USING(name)"):
            row = json.loads(raw)
            occ, cut = row["occurrence"], row["cut"]
            require(cut is None or occ == cut)
            approval = json.loads(grant) if grant else None
            db.execute("INSERT INTO coverage VALUES(?,?,?,?,?,?)", (
                occ, key(legacy.capture(row)), row["visibility"], row["state"], key([row, approval]), cut))
            if approval:
                for role in ("legacy", "replacement"):
                    _expect(db, role, occ, approval)
        db.executemany("INSERT INTO edge VALUES('portable',?,?)", idx.sql("SELECT name,revision FROM link"))
        answer = idx.answer(pin, None, None, frames, lambda *_: False, source.check, pages.index.APPROVAL_BYTES)
    return dict(occurrences=answer["coverage"]["occurrences"], partial=answer["partial"], pages=work.pages,
                grants=answer["inventory"]["grants"], objects=work.objects, records=work.records)


def joins(source, db, stages, name):
    _need(stages, "inventory", "portable")
    require(stages["inventory"]["occurrences"] == stages["portable"]["occurrences"], "differs")
    require(not db.execute("""SELECT 1 FROM inventory i LEFT JOIN coverage c USING(name)
        WHERE c.name IS NULL OR i.identity!=c.identity OR i.state!=c.state OR
        (i.disposition='public')!=(c.disposition='public') OR
        (i.disposition='withdrawn' AND c.disposition!='withdrawn') OR
        (i.disposition IN ('withheld','unpublished') AND c.disposition NOT IN ('held','private','withdrawn'))
        LIMIT 1""").fetchone(), "denied")
    # Q158 carries primary bindings. A protected retained edge is absent from that projection by design.
    require(not db.execute("""SELECT name,revision FROM edge WHERE source='portable'
        EXCEPT SELECT name,revision FROM edge WHERE source='inventory'""").fetchone(), "differs")
    require(not db.execute("""SELECT name,revision FROM edge JOIN coverage USING(name)
        WHERE source='inventory' AND cut IS NULL
        EXCEPT SELECT name,revision FROM edge WHERE source='portable'""").fetchone(), "differs")
    if stages["supplement"]["status"] != "checked":
        return dict(protected=False)
    require(not db.execute("""SELECT 1 FROM coverage c LEFT JOIN material m USING(name)
        WHERE c.cut IS NOT NULL AND (m.name IS NULL OR m.material!=c.material) LIMIT 1""").fetchone(), "differs")
    require(db.execute("SELECT count(*) FROM material").fetchone() ==
            db.execute("SELECT count(*) FROM coverage WHERE cut IS NOT NULL").fetchone(), "differs")
    for a, b in (("inventory", "protected"), ("protected", "inventory")):
        require(not db.execute("""SELECT name,revision FROM edge JOIN coverage USING(name)
            WHERE source=? AND cut IS NOT NULL EXCEPT SELECT name,revision FROM edge WHERE source=?""",
                               (a, b)).fetchone(), "differs")
    return dict(protected=True)


def _sessions(source, db, stages):
    _v1(source, stages)
    p = source.position
    view = scale.index.View(db, p["repo"], p["seq"])
    location, generation = source.boundary["stores"]["sessions"]
    require(source.boundary["revision"] in view.bindings)
    for cut in {pin["cut"] for rev in view.bindings for pin in view.required(rev)["pins"]}:
        require(view.status(cut, "ordinary") == "verified", "incomplete")
        decision = view.permissions[cut, "ordinary"]
        target = view.events[decision]["data"]["target"]
        require((target["destination"], target["storeGeneration"], target["receiptFormat"]) ==
                (location, generation, "v1"))
        _expect(db, "sessions", view.requests[decision], [cut, target, view.verification(target)])


def native(source, db, stages, role):
    """Compare detached Q173 observations with exact obligations. Never repeat an origin operation."""
    if role == "sessions":
        _sessions(source, db, stages)
    elif role in ("private", "archive"):
        _need(stages, "inventory")
    else:
        _need(stages, "joins")
    rows = source.records(role)
    report = next(rows, None)
    require(report is not None, "missing")
    cutoff = source.boundary["cutoff"]
    checked = parity.report(cutoff, {role: report})["destinations"][role]
    require(checked["status"] == "verified" and checked["gaps"] == checked["differences"] == {}, "incomplete")
    require(checked["generation"] == source.boundary["stores"][role][1], "changed")
    physical = checked["physical"]
    require(all(legacy.natural(n) for n in physical.values()) and
            all(physical[k] > 0 for k in ("objects", "bytes", "parts", "receipts")))
    require(all(legacy.natural(n) for n in checked["logical"].values()))
    expected, = db.execute("SELECT COUNT(*) FROM wanted WHERE role=?", (role,)).fetchone()
    require(expected > 0, "zero")
    require(expected == checked["logical"]["expected"], "totals")
    if role == "sessions":
        require(checked["progress"]["done"] is True and checked["logical"]["denied"] == 0
                and legacy.natural(checked["progress"]["inspected"])
                and checked["progress"]["inspected"] == physical["objects"]
                and physical["partReads"] == physical["parts"]
                and physical["verified"] == physical["expected"] == physical["objects"]
                and physical["verifiedPointers"] == physical["pointers"] and physical["receipts"] == expected)
    details = {}
    if role in ("private", "archive"):
        require(legacy.natural(checked["excluded"]) and physical["objects"] == physical["parts"] == physical["receipts"])
    if role in ("legacy", "replacement"):
        selected = checked["selected"]
        require(type(selected) is bool and legacy.natural(checked["served"]) and legacy.natural(checked["staged"])
                and (checked["served"], checked["staged"]) == ((expected, 0) if selected else (0, expected))
                and physical["receipts"] == physical["objects"])
        details["selected"] = selected
    count = 0
    for occurrence, identity, state in rows:
        require(state == "verified" and db.execute(
            "SELECT 1 FROM wanted WHERE role=? AND name=? AND identity=?", (role, occurrence, identity)).fetchone(),
                "differs")
        db.execute("INSERT INTO observed VALUES(?,?)", (role, occurrence))
        count += 1
    require(count == expected, "totals")
    return dict(outcomes=count, objects=physical["objects"], **details)
