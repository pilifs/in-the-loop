"""Derive a replacement for one kept collection without reading the withheld files.

The input is the watcher's private inventory. Its identifiers never enter a message or a receipt.
Build from the admitted Git objects. Accept no caller-supplied tree, parent, message or revision map.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from types import SimpleNamespace

import checkpoint
import git_objects
import held_results
from factory.base.refs import CONTROL, JOURNAL, LINE, PREFIX, WriterError, encoded, full_sha, key
from factory.landing.commit_writer import FORMAT, GUARDED

SAVED = PREFIX + "retained/"
REPLACED = "LineReplaced"
# The user may let exact places of a kept result go out as they are. The digest covers their private list together with the
# hold's private inventory. So nobody can add a place without a reviewed change here, or test a guess against this file.
LET_GO = {"H2": "851849e950fa90e9278856dadeef190acab01f5458409622fa2020819ae483c0"}
PLACES = Path.home() / ".cache/in-the-loop/writer-tmp/held-places.private.json"


def require(ok, reason):
    if not ok:
        raise WriterError(reason)


def inventory(root, number, path):
    record, = [r for r in held_results.holds(root) if r["id"] == number and r["state"] == held_results.KEPT]
    require(not record["decided"].get("mayGo"), "only a whole kept result can be isolated")
    data = json.loads(Path(path).read_bytes())
    case, job, markers = record["case"], data["job"], data["real"]
    require(data["case"] == case and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", job)
            and isinstance(markers, list) and all(isinstance(m, str) and m for m in markers),
            "the private inventory does not identify this hold")
    return case, job, markers


def inventories(authority, mode):
    """What is still refused of the replaced collections, by the decision of this moment. Clearing a hold ends it, for this hold alone.
    A list that can't be read is an error even then."""
    try:
        held = {r["id"]: r for r in held_results.holds(authority.root)}
    except held_results.Problem as exc:
        raise WriterError(str(exc)) from exc    # an ordinary refusal for all who ask
    for oid in mode.get("replacements", []):
        record = authority.read(oid)[0]
        number = record["hold"]
        try:
            digest = record["inventory"]
            require(re.fullmatch("[a-f0-9]{64}", digest), "invalid private inventory key")
            items = json.loads((authority.directory / "private-line" / digest).read_bytes())
            require(key(items) == digest and number in held and items[0] == held[number]["case"],
                    "cannot verify the retained inventory")
            if held[number]["state"] != held_results.CLEARED:
                yield held[number], items
        except (KeyError, OSError, ValueError, RuntimeError, TypeError) as exc:
            raise WriterError("cannot verify retained collection " + number) from exc


def let_go(number, items):
    """The places of hold NUMBER that may go out: (path, blob ID) for one version of a file, ("commit", ID) for a message.
    There are none if the list is missing or isn't the one that was decided."""
    if number not in LET_GO:
        return set()
    try:
        places = json.loads(PLACES.read_bytes())
        return {tuple(place) for place in places} if key([items, places]) == LET_GO[number] else set()
    except (OSError, ValueError):
        return set()


def refuse(authority, mode, candidate, base=None):
    """Check all parents, even when the proposed tree deletes the files again."""
    for first in mode.get("excluded", []):
        if authority.ancestor(full_sha(first), candidate):
            raise WriterError("candidate contains replaced private history. Move only the producer's changes to the current line")
    if base and mode.get("excluded"):
        # A fresh collection can bring back the same outputs even without an old parent.
        for row, items in inventories(authority, mode):
            try:
                verify(authority, base, candidate, items[:2], items[2], active=[row], free=let_go(row["id"], items))
            except WriterError as exc:
                raise WriterError(f"candidate refused: {held_results.STOPPED} ({row['id']}). Check the retained collection") from exc


def object_id(writer, kind, data):
    return writer.call("hash-object", "-w", "-t", kind, "--stdin", data=data).decode().strip()


class Collection:
    """One passed job in a mixed collector commit, with the copies of its report in generated records."""

    def __init__(self, writer, first, case, job):
        self.job, self.case = job, case
        changed = writer.call("diff-tree", "--no-commit-id", "-r", "--no-renames", "--diff-filter=A",
                              "-z", first + "^", first).decode().split("\0")
        paths = changed[1::2]
        folder, = [p.rsplit("/", 1)[0] for p in paths if held_results.RESULT.fullmatch(p) and p.endswith(f"/{job}/result.json")]
        self.index = folder.rsplit("/", 1)[0] + "/index.json"
        self.drop = {p for p in paths if p.startswith((case + "/", folder + "/"))}
        kept = {p for p in self.drop if p.startswith(case + "/")}
        count = len(kept)
        require(count and folder.startswith("verification/results/"), "the collection did not add the kept result")
        receipt = json.loads(writer.call("cat-file", "blob", f"{first}:{folder}/result.json"))
        outputs = [entry["path"] for entry in receipt["outputs"]]
        require(receipt["id"] == job and receipt["status"] == "passed" and len(outputs) == count and set(outputs) == kept,
                "the selected job does not own exactly the kept output files")
        content = writer.call("cat-file", "commit", first)
        head, _, body = content.partition(b"\n\n")
        self.change = re.search(rb"^change-id (\w+)$", head, re.M)[1].decode()
        self.title, _, text = body.decode().partition("\n\n")
        match = re.fullmatch(r"Job results · (\d+) passed(, \d+ failed)?", self.title)
        require(match and int(match[1]) > 1, "expected a mixed job collection")
        passed = int(match[1])
        self.short = self.title.replace(f"· {passed} passed", f"· {passed - 1} passed")
        sentence = re.compile(re.escape(job) + rf": passed: [^\n]*?Applied {count} output\(s\)\. ")
        found, = sentence.findall(text)
        self.sentence = found
        counts = re.match(r"Outputs applied for (\d+) of the (\d+) job\(s\)", text)
        require(counts and int(counts[1]) == passed and int(counts[2]) >= passed, "unexpected collection counts")
        self.counts = counts[0]
        self.less = f"Outputs applied for {passed - 1} of the {int(counts[2]) - 1} job(s)"

    def report(self, text):
        require(text.count(self.sentence) == text.count(self.counts) == 1, "unexpected copy of the collection report")
        return text.replace(self.sentence, "").replace(self.counts, self.less)

    def generated(self, path, data):
        """Regenerate only fields belonging to this change. Preserve every other byte."""
        if path == self.index and self.job.encode() in data:
            doc = json.loads(data)
            original = doc["results"]
            dump = lambda: (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()
            require(dump() == data, "the result index has an unknown format")
            doc["results"] = [row for row in original if row["id"] != self.job]
            require(len(doc["results"]) == len(original) - 1, "expected one row in the result index")
            return dump()
        if path == "llm-dlc/index.json":
            marker = f'"change_id": "{self.change}",\n          "commit_id": null,\n          "summary": "'
            return data.replace((marker + self.title + '"').encode(), (marker + self.short + '"').encode())
        if path == "llm-dlc/traces/README.md":
            marker = f"change `{self.change[:8]}` | "
            return data.replace((marker + self.title + " |").encode(), (marker + self.short + " |").encode())
        if self.job.encode() not in data:
            return data
        require(bool(re.fullmatch(r"llm-dlc/traces/[^/]+/(manifest\.json|summary\.md)", path)),
                "an unexpected file names the private job")
        text = data.decode()
        if path.endswith("/manifest.json"):
            doc = json.loads(text)
            row, = [r for r in doc["commits"] if r["change_id"] == self.change]
            require(row["summary"] == self.title, "unexpected session title")
            before = json.dumps(row["body"], ensure_ascii=False)
            row["summary"], row["body"] = self.short, self.report(row["body"])
            result = text.replace(before, json.dumps(row["body"], ensure_ascii=False), 1)
            start = result.index('"change_id": "' + self.change + '"')
            result = result[:start] + result[start:].replace(self.title, self.short, 1)
            require(json.loads(result) == doc, "the session record changed outside the collection")
        else:
            pos = text.index(self.job)
            start = text.rindex("\n### ", 0, pos)
            end = text.find("\n### ", pos)
            end = len(text) if end < 0 else end
            part = text[start:end]
            require(part.startswith("\n### " + self.title + "\n") and self.change[:12] in part,
                    "the session summary does not identify the collection")
            result = text[:start] + self.report(part).replace(self.title, self.short, 1) + text[end:]
        return result.encode()


def trees(writer, changes):
    """Build only the directories above changed files. All other entries keep their modes and object ids."""
    edits, made = {}, {}
    for path in changes:
        node = edits
        for part in path.split("/")[:-1]:
            node = node.setdefault(part, {})
        node[path.split("/")[-1]] = path

    def replace(tree, node=edits):
        key = (tree, id(node))
        if key not in made:
            out = []
            for line in writer.call("ls-tree", "-z", tree).split(b"\0")[:-1]:
                entry, name = line.split(b"\t", 1)
                edit = node.get(name.decode(errors="surrogateescape"))
                if edit is not None:
                    mode, kind, oid = entry.decode().split()
                    if isinstance(edit, dict):
                        require(kind == "tree", "expected a directory in the collection")
                        updated = replace(oid, edit)
                    else:
                        require(kind == "blob", "expected a file in the collection")
                        updated = changes[edit].get(oid, oid)
                    if updated is None:
                        continue
                    line = f"{mode} {kind} {updated}\t".encode() + name
                out.append(line + b"\0")
            made[key] = writer.call("mktree", "-z", data=b"".join(out)).decode().strip() if out else None
        return made[key]

    return replace


def cleanliness(forbidden, markers):
    """The check of one text. It raises an error if a private identifier is in it."""
    case, job = [s.encode() for s in forbidden]
    # A sibling with a longer name is independent of this case.
    inside = re.compile(re.escape(case) + rb"(?![\w.-])")
    patterns = [(m.encode(), re.compile(rb"(?<![\w.-])" + re.escape(m.encode()) + rb"(?![\w.-])")) for m in markers]

    def clean(data):
        if b"\\/" in data or b"\\u" in data:
            data = data.replace(b"\\/", b"/")
            data = re.sub(rb"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)).encode(errors="replace"), data)
        require(job not in data and not (case in data and inside.search(data))
                and not any(m in data and rule.search(data) for m, rule in patterns),
                "a private identifier remains in the proposed history")
    return clean


def check_file(clean, raw):
    """One file version, and what is inside a container."""
    clean(raw)
    if b"\0" in raw or checkpoint._kind_of(raw):
        content, error = checkpoint.opened_or_why(raw)
        require(not error, "a file version could not be checked")
        clean(content)


def page_check(authority, mode):
    """What `refuse` would say to one generated page, so that a refused one doesn't keep the others back. The answer is a function
    refused(data, path), or None if nothing is excluded. DATA alone stands for a part of a page. The second value changes whenever
    the answers can. This only sorts pages out: `refuse` still checks the commit that is made of the rest."""
    excluded = mode.get("excluded")
    if not excluded:
        return None, key([])
    rules, states = [], [excluded]
    for row, items in inventories(authority, mode):
        free = let_go(row["id"], items)
        rules.append((free, cleanliness(items[:2], items[2])))
        states.append([row["id"], row["state"], LET_GO.get(row["id"]), bool(free)])

    def refused(data, path=""):
        for free, clean in rules:
            if free and (path, git_objects.git_blob_id(data, len(excluded[0]))) in free:
                continue
            try:
                clean(path.encode())
                check_file(clean, data)
            except WriterError:
                return True
        return False
    return refused, key(states)


def verify(writer, base, tip, forbidden, markers, *, active=None, free=()):
    """Every new file version, including merge parents, containers, paths and whole commit messages. Only the exact places in
    FREE are left out. The same bytes under another path and another version of the same file are places of their own."""
    service = SimpleNamespace(repo=SimpleNamespace(REPO=writer.root))
    places = [(oid, path) for oid, path in checkpoint.placements(service, tip, [base]) if (path, oid) not in free]
    clean = cleanliness(forbidden, markers)
    for _, path in places:
        clean(path.encode())
    if active is None:
        active = [row for row in held_results.holds(writer.root) if row["state"] != held_results.CLEARED]
    require(not held_results._stopped(active, [p for _, p in places]), "a held path remains")
    records = {oid for oid, p in places if held_results.RESULT.fullmatch(p)}
    for oid, _, raw in git_objects.blobs(writer.root, [(oid, None) for oid in dict.fromkeys(o for o, _ in places)]):
        check_file(clean, raw)
        if oid in records:
            require(not held_results._in_record(active, raw), "a record still refers to a private result")
    commits = writer.call("rev-list", tip, "^" + base).decode().split()
    for commit, header, message in git_objects.commit_objects(writer.command, commits, 500):
        if ("commit", commit) not in free:
            clean((header + "\n\n" + message).encode())
    return len(places), commits


def build(writer, expected, base, case, job, markers):
    require(writer.ref(LINE) == expected and writer.ref("refs/remotes/origin/develop") == base
            and writer.ancestor(base, expected), "the selected line or its published base moved")
    service = SimpleNamespace(repo=SimpleNamespace(REPO=writer.root))
    require(not checkpoint.altered_view(service), "cannot replace history with a changed Git view")
    history = writer.call("rev-list", "--reverse", "--topo-order", expected, "^" + base).decode().split()
    touches = writer.call("--literal-pathspecs", "rev-list", "--reverse", "--topo-order", expected,
                          "^" + base, "--", case).decode().split()
    require(len(touches) == 1, "expected one unpushed collection of this result")
    first, = touches
    collection = Collection(writer, first, case, job)
    for directory in (case, *{p.rsplit("/", 1)[0] for p in collection.drop if p.endswith(f"/{job}/result.json")}):
        require(not writer.call("--literal-pathspecs", "ls-tree", first + "^", "--", directory),
                "the private folder predates this collection")
    changes = {}
    generated = {}
    for oid, path in checkpoint.placements(service, expected, [base]):
        if path in collection.drop:
            changes.setdefault(path, {})[oid] = None
        elif path in (collection.index, "llm-dlc/index.json", "llm-dlc/traces/README.md") or (
                path.startswith("llm-dlc/traces/") and path.endswith(("/manifest.json", "/summary.md"))):
            generated.setdefault(oid, []).append(path)
    require(collection.drop == set(changes), "incomplete collection")
    for oid, _, raw in git_objects.blobs(writer.root, [(oid, None) for oid in generated]):
        for path in generated[oid]:
            edited = collection.generated(path, raw)
            if edited != raw:
                changes.setdefault(path, {})[oid] = object_id(writer, "blob", edited)
    replace = trees(writer, changes)
    mapping = {}
    for commit, header, body in git_objects.commit_objects(writer.command, history, 500):
        lines = header.split("\n")
        parents = [s[7:] for s in lines if s.startswith("parent ")]
        if commit != first and not any(p in mapping for p in parents):
            continue
        require(lines[0].startswith("tree ") and not any(s.startswith(("gpgsig", "mergetag")) for s in lines),
                "cannot replace a signed commit")
        require(writer.call("cat-file", "commit", commit) == (header + "\n\n" + body).encode(),
                "cannot reproduce the original commit bytes")
        lines[0] = "tree " + replace(lines[0][5:])
        lines = ["parent " + mapping.get(s[7:], s[7:]) if s.startswith("parent ") else s for s in lines]
        if commit == first:
            require(len(parents) == 1, "the collection must have a single parent")
            body = collection.report(body).replace(collection.title, collection.short, 1)
        if body.startswith("Render metrics\n") and len(parents) == 1:
            body = body.replace("\nITL-Input: " + parents[0], "\nITL-Input: " + mapping[parents[0]])
        mapping[commit] = object_id(writer, "commit", ("\n".join(lines) + "\n\n" + body).encode())
    tip = mapping[expected]
    require(writer.ancestor(base, tip) and not writer.ancestor(first, tip), "the rebuilt ancestry is inconsistent")
    size, after = verify(writer, base, tip, [case, job], markers)
    require(len(history) == len(after) and set(after) == {mapping.get(c, c) for c in history},
            "the outgoing history lost or gained a commit")
    return dict(before=expected, after=tip, first=first, base=base, mapping=mapping,
                outgoing=len(after), removed=len(collection.drop), versions=size)


def install(writer, plan, number, barrier):
    """One recoverable writer step. Only called with the exclusive effect and writer locks."""
    from factory.base.decided import actor
    from factory.landing.landing_record import now

    before, after, first = plan["before"], plan["after"], plan["first"]
    step = writer.record.step(also=(LINE, CONTROL))
    require(not step.silent and step.line == step.oid(LINE) == before and barrier["mode"] == "paused"
            and step.oid(CONTROL) == barrier["ref"] and step.journal == barrier["journal"]
            and barrier["tip"] == before, "the paused writer boundary changed")
    base = writer.baseline()
    doc = dict(schema=FORMAT, repository=base["repository"], line=base["line"], kind=REPLACED,
               previous=step.journal, hold=number, **plan)
    previous = step.journal
    step.journal = step.descriptor(doc, [previous])
    step.restart(after)
    control = {k: v for k, v in barrier.items() if k != "ref"}
    control.update(schema=GUARDED, generation=barrier["generation"] + 1, tip=after, journal=step.journal,
                   actor=actor(), occurred=now(),
                   excluded=[*barrier.get("excluded", []), first], replacements=[*barrier.get("replacements", []), step.journal])
    next_mode = step.descriptor(control, [barrier["ref"]])
    writer.transaction([f"create {SAVED}{step.journal} {before}", f"update {LINE} {after} {before}",
                        f"update {JOURNAL} {step.journal} {previous}", f"update {CONTROL} {next_mode} {barrier['ref']}",
                        *step.lines()])
    return step.journal


def isolate(writer, number, inventory_path, expected, base, apply=None, *, collection=None):
    """A preview writes only unattached objects. Applying rebuilds and verifies the same pinned result."""
    expected, base = full_sha(expected), full_sha(base)
    barrier = writer.mode()
    if apply:
        require(barrier["mode"] == "paused" and barrier.get("ref"), "pause the writer before replacing its line")
        full_sha(apply)
    try:
        inputs = inventory(writer.root, number, inventory_path)
        plan = build(writer, expected, base, *inputs)
    except WriterError:
        raise
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, OSError) as exc:
        raise WriterError("the collection or inventory has an unexpected format") from exc
    if apply or collection:
        require(collection and plan["mapping"][plan["first"]] == full_sha(collection),
                "the collection differs from its independent reconstruction")
    if not apply:
        return dict(plan, state="preview")
    require(plan["after"] == apply, "the checked replacement differs from the requested tip")
    from artifacts import write_durably
    with writer.effect_lock(exclusive=True), writer.ledger() as ledger, writer.lock():
        writer.reconcile(ledger)
        require(writer.ref("refs/remotes/origin/develop") == base and inventory(writer.root, number, inventory_path) == inputs,
                "the hold, inventory or published base changed")
        folder = writer.directory / "private-line"
        folder.mkdir(mode=0o700, exist_ok=True)
        plan["inventory"] = key(inputs)
        write_durably(folder / plan["inventory"], encoded(inputs).encode())
        journal = install(writer, plan, number, barrier)
        writer.reconcile(ledger)
    return dict(plan, state="replaced-paused", journal=journal)
