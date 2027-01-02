"""The operator approves frozen work, a fixed set of editor sessions and narrow scheduling rights."""
from __future__ import annotations

from pathlib import Path
import re

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules
from factory.rules.standing import LIMITS
from factory.rules.pair_dispatch import canonical, decode, require
from factory.services import dispatch_permission as permission
from factory.services.dispatch_files import read_file
from factory.services.dispatch_pages import PAGE, snapshot
from factory.services.dispatch_terminal import quoted
from factory.services.pair_dispatch import CONTROL, guards, intake, roster, still_current

GRANT = "dispatch/standing"
COUNT = GRANT + "/list-counter"
CURSOR = GRANT + "/cursor"
NUMBER = r"L[1-9][0-9]{0,11}"
FORMAT = "pairs.dispatch.standing/1"
CLOSED = "standing permission closed, expired or replaced"


class StandingKey(permission.ChatKey):
    @property
    def namespace(self):
        return "itl-pairs-standing-v1"


def list_key(number):
    require(isinstance(number, str) and re.fullmatch(NUMBER, number), "use a list number such as L1")
    return GRANT + "/list/" + number


def catalog(d):
    """Expand 'any' now. A new seat, a new owner or a new team never joins a signed list."""
    seen, teams = set(), {}
    for row in d.work.events(kind="PairAssigned", newest=True):
        data = row["event"]["data"]
        name = data["seat"]
        if name in seen:
            continue
        seen.add(name)
        if data["role"] in pairing.EDITORS:
            teams.setdefault(data["team"], []).append(name)
    return {team: sorted(names) for team, names in teams.items()}


def pair(d, names):
    require(len(names) == 2, "expected two editor seats")
    entries, snap = roster(d.work, names)
    seats = {}
    for seat, _, actor in entries:
        if d.programs:
            d.programs.check(d, seat["name"], actor)
        seats[seat["role"]] = {k: seat[k] for k in ("name", "client", "owner", "team")}
    require(set(seats) == set(pairing.EDITORS) and seats["worker"]["team"] == seats["reviewer"]["team"],
            "expected one worker and one reviewer on the same team")
    return seats, snap


def directory(d):
    if d.verifier.rehearsal:
        return d.vault.folder.parent.resolve()
    from factory.services.dispatch_installation import home
    return (home() / ".cache/in-the-loop/reports").resolve()


def proposal(d, path, *, preview=False):
    """Preview can collect independent problems but never stores pages or makes a list."""
    path = Path(path).absolute()
    doc = decode(read_file(path))
    require(isinstance(doc, dict) and set(doc) == {"entries"} and isinstance(doc["entries"], list)
            and 1 <= len(doc["entries"]) <= 100, "expected 1 to 100 work entries")
    gate = intake(d)
    checks, issues = gate.proposal(doc["entries"]) if gate else [], {}
    choices, teams, entries, omitted = catalog(d), {}, {}, set()
    for row in doc["entries"]:
        require(isinstance(row, dict) and set(row) == {"queue", "title", "pages", "pairs"},
                "give queue, title, pages and pairs for each entry")
        queue = row["queue"]
        require(isinstance(queue, str) and re.fullmatch(r"Q[1-9][0-9]{0,11}", queue)
                and queue not in entries, "use distinct queue numbers such as Q24")
        title = rules.message(row["title"], 256)
        require("\n" not in title, "give a single line title")
        any_pair = row["pairs"] == "any"
        names = []
        for name in sorted(choices) if any_pair else rules.names(row["pairs"]):
            if name not in teams:
                try:
                    require(name in choices, f"no eligible pair named {name}")
                    seats, state = pair(d, choices[name])
                    require(seats["worker"]["team"] == name, "team changed during selection")
                except Problem as exc:
                    if not any_pair and not preview:
                        raise
                    if preview and not any_pair:
                        issues.setdefault(queue, []).append(f"{name} · {exc}")
                    omitted.add(name)
                    continue
                teams[name] = seats
                checks.extend(guards(state))
            names.append(name)
        require(names or preview, "no eligible pairs")
        require(isinstance(row["pages"], list) and 1 <= len(row["pages"]) <= 32, "name the work pages")
        pages = []
        for spelling in row["pages"]:
            rules.prose(spelling, 1024)
            require("\n" not in spelling and (gate or spelling.endswith((".md", ".txt"))), "name a Markdown or text page")
            if gate:
                ref = Path(spelling).name
                raw = gate.verifier.log.copies.read(ref)
                page = dict(path=spelling, digest=ref if preview else d.vault.save(raw))
            else:
                page = snapshot(d, spelling, path.parent, directory(d), save=not preview)
            if preview and not page["digest"]:
                issues.setdefault(queue, []).append(f"cannot freeze {spelling} · {page.get('reason')}")
                continue
            require(page["digest"], f"cannot freeze {spelling} · {page.get('reason')}")
            rules.prose(page["path"], 2048)
            pages.append(dict(path=page["path"], digest=page["digest"]))
        entries[queue] = dict(title=title, pages=pages, pairs=names)
        if gate:
            entries[queue]["intake"] = gate.stamp([title.split()[-1]])
            gate.check_entry(entries[queue], queue=queue)
    return dict(teams=teams, entries=entries, omitted=sorted(omitted)), checks, issues


def freeze(d, actor, path):
    origin, who, snap = permission.origin(d)
    require(actor == who, "only the enrolled actions session may freeze a list")
    proposed, checks, _ = proposal(d, path)
    _, generation = d.work.value(COUNT)
    number = f"L{generation+1}"
    book = dict(number=number, scope=d.scope, origin=origin, **proposed)
    ref = d.vault.save(canonical(book))
    d.work.apply(*guards(snap), *checks, itl.put(COUNT, generation+1, generation), itl.put(list_key(number), ref, 0))
    return number


def frozen(d, number):
    ref, generation = d.work.value(list_key(number))
    require(ref and generation == 1, "no such immutable work list")
    book = decode(d.vault.read(ref))
    require(book["number"] == number and book["scope"] == d.scope, "wrong list or activation")
    return book


def intact(d, entry):
    if gate := intake(d):
        gate.check_entry(entry)
    for page in entry["pages"]:
        try:
            path = Path(page["path"])
            require(path.is_relative_to(directory(d)) and path.resolve() == path)
            require(read_file(path) == d.vault.read(page["digest"]))
        except (Problem, OSError, RuntimeError):
            raise Problem("page changed or unavailable · " + page["path"]) from None


def describe(d, book, *, full=True):
    if gate := intake(d):
        gate.book(book)
    lines = [f"Standing work list {book['number']} · {len(book['entries'])} entries"]
    if book.get("omitted"):
        lines.append("Left out of any pair · " + ", ".join(book["omitted"]))
    for team, seats in sorted(book["teams"].items()):
        for role in pairing.EDITORS:
            seat = seats[role]
            lines.append(f"{team} · {role} {seat['name']} · {seat['client']} · owner {seat['owner'][:12]}")
    for number, entry in book["entries"].items():
        lines.extend([f"{number} · " + ", ".join(entry["pairs"]), quoted(entry["title"])])
        for page in entry["pages"]:
            raw = d.vault.read(page["digest"])
            text = raw.decode("utf8").replace("\r\n", "\n").expandtabs()
            lines.append(f"Frozen page · {page['path']} · SHA-256 {page['digest']}")
            if full:
                lines.append(quoted("".join(c if c.isprintable() or c == "\n" else ascii(c)[1:-1] for c in text)))
            references = sorted(set(PAGE.findall(text)) - {p["path"] for p in entry["pages"]})
            if references:
                lines.append("Other references, no extra authority · " + ", ".join(references))
        from factory.services.dispatch_history import taken, assignment
        if not full and (old := d.work.value(taken(number))[0]):
            lines.append("Previously assigned · " + assignment(d, old))
    return lines


def verify(d, ref):
    value = decode(d.vault.read(ref))
    grant = d.verifier.verify(d.vault.read(value["payload"]), d.vault.read(value["signature"]))
    require(grant["format"] == FORMAT and grant["scope"] == d.scope and grant["authority"] == rules.SCOPE
            and grant["limits"] == LIMITS and grant["origin"]["name"] == permission.advisor(d)
            and 0 < grant["until"] - grant["start"] <= 72 * 3600, "not a standing permission")
    book = frozen(d, grant["list"])
    require(grant["book"] == key(book) and grant["origin"] == book["origin"], "work list changed")
    return grant, book


def active(d, ref, grant):
    sender, who, snap = permission.origin(d)
    still_current(sender, grant["origin"])
    require(d.work.value(GRANT) == (ref, grant["generation"]) and
            d.work.value(CONTROL) == (None, grant["control"]) and grant["start"] <= d.clock() < grant["until"], CLOSED)
    return who, [*guards(snap), itl.check(name=GRANT, generation=grant["generation"])]


def check_book(d, book):
    sender, who, snap = permission.origin(d)
    still_current(sender, book["origin"])
    checks = guards(snap)
    if gate := intake(d):
        checks.extend(gate.book(book))
    for names in book["teams"].values():
        seats, state = pair(d, [names[role]["name"] for role in pairing.EDITORS])
        require(seats == names, "recipient changed since the list was frozen")
        checks.extend(guards(state))
    for entry in book["entries"].values():
        intact(d, entry)
    return who, checks


def opening(d, book, who, start, end):
    from factory.services.dispatch_history import observations, problem
    old = d.work.value(GRANT)[0]
    warnings = []
    if old:
        rows = observations(d, old)
        if why := problem(d, old, rows):
            warnings.append("Previous automation stopped · " + why + " · check show today before signing again")
        recipients = [s for m in rows if m["live"] and m["expires"] > start for s in m["members"]]
        pending = sum(s["state"] == "pending" for s in recipients)
        offered = sum(s["state"] in ("accepted", "offered", "attempting", "unknown") for s in recipients)
        warnings.append(f"Replacing standing permission ends {pending} pending and {offered} unread notices.")
        warnings.append("A new signature allows scheduling unread entries again, including uncertain offers. "
                        "Check them first. No automatic retry.")
    return [*describe(d, book, full=False), *warnings, f"Allow {book['origin']['name']} · Claude session {who['id']}",
            f"From {permission.utc(start)} until {permission.utc(end)}",
            "Start listed work once per entry, close a landed round or ask one seat about current work.",
            "One unconfirmed message per seat · at most 40 messages in 24 hours.",
            "Unknown delivery, changed recipient or 3 consecutive misses after 30 idle minutes stop automatic sending.",
            "No watcher, landing, push, publication, permission or exception to a hold or review.",
            "Ordinary chat approval is separate. The list includes only the pages named above.",
            "Processes sharing the account can impersonate the advisor. Ctrl-C cancels."]


def authorize(d, number, hours):
    from factory.services import dispatch_approval as terminal
    terminal.foreground()
    require(d.programs and type(hours) is int and 1 <= hours <= 72, "open standing work for 1 to 72 hours")
    from factory.services.dispatch_history import APPROVAL
    try:
        next(d.work.events(kind=APPROVAL, limit=1, data=False), None)
    except itl.Refused as exc:
        if exc.reason != "undeclared":
            raise
        raise Problem(f"register {APPROVAL} first · check itl work kinds in the main checkout") from None
    book = frozen(d, number)
    who, _ = check_book(d, book)
    previous, generation = d.work.value(GRANT)
    control = d.work.value(CONTROL)[1]
    start = int(d.clock())
    end = start + hours * 3600
    with permission.signer(d, GRANT, generation, "standing-", StandingKey) as (path, public):
        grant = dict(format=FORMAT, authority=rules.SCOPE, scope=d.scope, origin=book["origin"],
                     list=number, book=key(book), limits=LIMITS, start=start, until=end, control=control,
                     generation=generation+1, public=public, signer=path.name)
        terminal.display("\n".join(opening(d, book, who, start, end)))
        ref = permission.signed(d, grant)
        caller, checks = check_book(d, book)
        require(caller == who and d.work.value(CONTROL) == (None, control) and start <= d.clock() < end, CLOSED)
        last = d.work.ask({"status": {}})["seq"]
        d.work.apply(*checks, itl.put(GRANT, ref, generation),
                     itl.put(CURSOR, last, d.work.value(CURSOR)[1]))
    permission.retire(d, previous, standing=True)
    terminal.display(f"Standing {number} open until {permission.utc(end)}. Keep the landing wait running.")
