"""Read only named planning editions and the rows in a single, explicit selection table."""
from __future__ import annotations

import os
from pathlib import Path
import re
import stat

from factory.base.problem import Problem
from factory.rules.pair_dispatch import digest, identity, require

NAME = r"[a-z][a-z0-9-]{0,63}"
ID = NAME + "/" + NAME
SHA = r"[0-9a-f]{64}"
NUMBER = r"[1-9][0-9]{0,5}"
DOMAINS = {"factory", "core", "java", "evidence", "consumers", "efficiency", "security", "tech-debt"}
LIMIT, COUNT = 128 * 1024, 32
LABELS = {"handoff id": "id", "home domain": "home", "edition": "edition", "absolute markdown file path": "path",
          "preferred pair": "preference", "dependencies": "dependencies", "ref": "ref", "sha-256": "hash",
          "sha256": "hash"}


def location(root, path):
    prefix = str(root) + "/"
    require(path.startswith(prefix) and len(path) <= 1024, "outside the planning root")
    parts = path[len(prefix):].split("/")
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,100}\.md", parts[-1]) and
            parts[-1][:-3] not in ("manifest", "index", "log", "tasks", "references", "roadmap"),
            "name one Markdown handoff")
    match parts[:-1]:
        case ["domains", domain, "handoffs", *extra] if domain in DOMAINS:
            author = domain
        case ["advisor", "handoffs", *extra]:
            author = "advisor"
        case ["campaigns", name, "handoffs"] if re.fullmatch(NAME, name):
            return "campaign/" + name, False
        case _:
            raise Problem("not an eligible handoff path")
    require(extra in ([], ["batches"]), "no indirect paths or nested batches")
    return author, bool(extra)


def read(root, path):
    """Pin each component while opening the next one. A file alias never stands for a member."""
    location(root, path)
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.split("/")[1:-1]:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        file = os.open(path.split("/")[-1], os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with open(file, "rb") as stream:
            before = os.fstat(file)
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "expected an unaliased regular file")
            raw = stream.read(LIMIT + 1)
            after = os.fstat(file)
            require(0 < len(raw) == after.st_size <= LIMIT and before.st_ctime_ns == after.st_ctime_ns,
                    "empty, changed or oversized handoff")
        text = raw.decode("utf-8")
        require(all(ch.isprintable() or ch in "\r\n\t" for ch in text), "hidden characters in handoff")
        return raw, text.replace("\r\n", "\n")
    except (OSError, UnicodeError):
        raise Problem("missing, indirect or unreadable UTF-8 edition") from None
    finally:
        os.close(fd)


def one(pattern, text, field):
    matches = re.findall("^" + pattern + "$", text, re.MULTILINE)
    require(len(matches) == 1, "missing or ambiguous " + field)
    return matches[0]


def home(value):
    name = value.lower().replace(" ", "-")
    name = {"working-efficiency": "efficiency", "core-itl": "core", "java-proofs": "java"}.get(name, name)
    require(name in DOMAINS, "unknown home domain")
    return name


def meta(text, prefix, *, optional=False):
    found = re.findall(r"^- " + prefix + r" — (.+)$", text, re.M)
    require(len(found) == 1 or optional and not found, "missing or ambiguous " + prefix)
    return found[0] if found else ""


def markdown(text):
    """Separate structural lines from examples. Review and hash the original bytes throughout."""
    prose, blocks, fence = [], [], None
    for line in text.splitlines():
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}[ \t]*", line):
                fence = None
            else:
                blocks[-1].append(line)
        elif match := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
            blocks.append([])
            prose.append("")
        else:
            prose.append(line)
    require(not fence, "unterminated Markdown example")
    return "\n".join(prose), blocks


def table(root, text, author, blocks, *, queue=False):
    section = one(r"## Selection", text, "Selection")
    body = text.split(section + "\n", 1)[-1].split("\n## ", 1)[0]
    lines = body.strip().splitlines()
    rows = [n for n, line in enumerate(lines) if "|" in line]
    require(3 <= len(rows) <= COUNT + 2 and rows == list(range(rows[0], rows[-1] + 1))
            and "```" not in body and not re.search(r"(?m)^\|.*Handoff ID.*\|", text.replace(body, "")),
            "expected one unambiguous selection table")
    claimed = re.findall(r"(?i)\b([0-9]+) (?:independent |ordinary |Pairs |Advisor )*(?:handoffs|outcomes|members)\b",
                         "\n".join(lines[:rows[0]]))
    require(all(int(n) == len(rows) - 2 for n in claimed), "batch count differs from table")

    def cells(line):
        require(line.startswith("|") and line.endswith("|"), "malformed row")
        parts = [value.strip() for value in line[1:-1].split("|")]
        return [v[1:-1] if len(v) > 1 and v.startswith("`") and v.endswith("`") else v for v in parts]

    labels = {**LABELS, "allowed teams": "allowedTeams"} if queue else LABELS
    keys = [labels.get(k.lower()) for k in cells(lines[rows[0]])]
    require({"id", "home", "path", "edition"} <= set(keys) and None not in keys and len(keys) == len(set(keys)),
            "invalid selection columns")
    sep = cells(lines[rows[1]])
    require(len(sep) == len(keys) and all(re.fullmatch(":?-+:?", part) for part in sep), "invalid header separator")
    members, aliases = [], {}
    for n in rows[2:]:
        parts = cells(lines[n])
        require(len(parts) == len(keys), "ambiguous batch membership")
        row = dict(zip(keys, parts))
        origin, nested = location(root, row["path"])
        require(origin == author and not nested and re.fullmatch(author + "/" + NAME, row["id"]),
                "wrong author, campaign parent or nested cover")
        require(re.fullmatch("e?" + NUMBER, row["edition"]), "invalid member edition")
        row.update(edition=int(row["edition"].removeprefix("e")), home=home(row["home"]))
        if "hash" in row:
            identity(row["hash"])
        for alias in (row["id"], Path(row["path"]).name, row.get("ref")):
            if alias is not None:
                require(alias and alias not in aliases, "ambiguous member name or ID")
                aliases[alias] = row
        members.append(row)
    # The Advisor indexes hashes by basename. Infrastructure covers use the optional Ref.
    listed = False
    for block in blocks:
        if not any(re.search(r"\b[0-9a-fA-F]{64}\b", line) for line in block):
            continue
        listed = True
        for line in filter(str.strip, block):
            items = line.split()
            require(len(items) == 2, "ambiguous hash list")
            name, value = items if items[0] in aliases else items[::-1]
            require(name in aliases and "hash" not in aliases[name], "unknown or repeated member hash")
            aliases[name]["hash"] = identity(value)
    if listed or re.search(r"^## (?:Intake and )?Edition checks?\s*$", text, re.I | re.M):
        require(all("hash" in row for row in members), "missing or malformed hash list")
    return members


def metadata(text, path, raw, edition, pin):
    sha = digest(raw)
    require(text.startswith("# "), "title must start the edition")
    require(not pin or identity(pin) == sha, "review digest differs")
    return dict(title=one(r"# (.+)", text, "title"), path=path, sha256=sha, size=len(raw),
                edition=edition, review="digest matched" if pin else "review current snapshot")


def parse_member(origin, label, text, entry, row):
    require(len(re.findall(r"(?m)^- (?:Handoff|Parent) — ", text)) == 1, "ambiguous member identity")
    parent = label.startswith("campaign/")
    field = "Parent" if parent else "Handoff"
    target = re.fullmatch(r"`?(" + ID + r")`? · Edition (" + NUMBER + r")(?: · Prepared .+)?", meta(text, field))
    require(target and int(target[2]) == entry["edition"], "wrong ID or edition")
    name = target[1]
    require(not row or row["id"] == name, "cover ID differs from member")
    if parent:
        require(origin == name == label and not row, "a campaign parent must be named separately")
        author, domain = one(r"- Product owner — (.+?) · Home domain (.+)", text, "campaign ownership")
        domain = home(domain)
        require("One parent Q" in meta(text, "Intake") and "sole" in meta(text, "Intake"),
                "campaign needs one parent Q and one manager contact")
        kind, scope, preference = "parent", "campaign", "manager"
    else:
        declared, author = one(r"- Home domain — (.+?) · Prepared by (.+)", text, "home and author")
        domain = home(declared)
        require(not row or row["home"] == domain, "cover home differs from member")
        if origin.startswith("campaign/"):
            require(label == "ordinary" and meta(text, "Scope") == "independent ordinary handoff"
                    and author == origin + " owner" and name.startswith(domain + "/"), "campaign task is not a handoff")
        else:
            require(name.startswith(origin + "/") and (origin == "advisor" or domain == origin),
                    "wrong stable ID or home domain")
            if origin == "advisor":
                require(author == "Product Advisor", "wrong Advisor author")
            else:
                require(author.lower() == declared.lower() + " planner" or
                        origin == "factory" and author == "the portfolio planner at Filip's request",
                        "wrong domain author")
        kind, scope = ("advisor" if origin == "advisor" else "domain"), "ordinary"
        preference = meta(text, "Preferred pair", optional=True) or row.get("preference")
        require(preference, "missing routing preference")
    claim = re.search(r"(?i)\b(?:(?:I|we|Filip|this (?:page|handoff)) (?:grant|authori[sz]e|permit)s?"
                      r"|you are (?:authori[sz]ed|permitted) to)\b", text)
    entry.update(id=name, kind=kind, scope=scope, author=author, home=domain, preference=preference,
                 dependencies=meta(text, "Dependencies", optional=True),
                 related=meta(text, "Related work", optional=True),
                 exceptions=meta(text, "Hold", optional=True) or ("review asserted authority" if claim else ""), row=row)
    return entry


def collect(root, text, *, subset=None, pins=None, queue=False):
    """Only operator-named inputs. An ambiguous cover always fails as a whole."""
    pins = dict(pins or {})
    require(isinstance(text, str) and len(text) <= 32768 and 1 <= len(text.splitlines()) <= COUNT,
            "paste bounded edition and absolute path lines")
    members, covers, excluded, blobs, declared = [], [], [], {}, set()
    chosen = None if subset is None else set(subset)
    require(chosen is None or chosen and len(chosen) == len(subset), "expected a distinct subset")

    def visit(path, edition, label="", row=None, claimed=None):
        row = row or {}
        origin, batch = location(root, path)
        pin = pins.pop(path, None)
        expected = [p for p in (pin, row.get("hash"), claimed) if p is not None]
        require(len(set(expected)) <= 1 and all(identity(p) for p in expected), "conflicting digest claims")
        if batch:
            require(not label and not row, "invalid cover label")
            raw, source = read(root, path)
            source, blocks = markdown(source)
            cover = metadata(source, path, raw, edition, next(iter(expected), None))
            name, ed = one(r"Batch `?(" + ID + r")`? · Edition (" + NUMBER + r")(?: · Prepared .+)?", source, "batch")
            require(name.startswith(origin + "/") and int(ed) == edition and name not in declared, "wrong or duplicate cover")
            declared.add(name)
            rows = table(root, source, origin, blocks, queue=queue)
            covers.append(dict(cover, id=name, rows=rows))
            blobs[path] = raw
            for item in rows:
                visit(item["path"], item["edition"], row=item)
            return
        require(len(members) + len(excluded) < COUNT, "too many handoffs")
        raw = None
        try:
            raw, source = read(root, path)
            source, _ = markdown(source)
            entry = metadata(source, path, raw, edition, next(iter(expected), None))
            m = parse_member(origin, label, source, entry, row)
            if queue:
                m["allowedTeams"] = meta(source, "Allowed teams", optional=True)
        except Problem as exc:
            if not row or chosen is None or row["id"] in chosen or queue and expected and (
                    raw is None or digest(raw) != expected[0]):
                raise Problem(f"{path}: {exc}") from None
            m = dict(id=row["id"], path=path, edition=edition, reason=str(exc))
            if raw is not None:
                m.update(sha256=digest(raw), size=len(raw))
        if queue and expected:
            m["pin"] = expected[0]
        require(m["id"] not in declared, "duplicate handoff ID")
        declared.add(m["id"])
        if chosen is not None and m["id"] not in chosen:
            excluded.append(dict(m, reason=m.get("reason", "operator excluded")))
        else:
            members.append(m)
            blobs[path] = raw

    for line in text.splitlines():
        match = re.fullmatch(r"(?:(ordinary|campaign/" + NAME + r") +)?e(" + NUMBER + r") +(/\S+?)(?: +(" + SHA + r"))?", line)
        require(match, "expected an edition and absolute path, with an optional digest")
        visit(match[3], int(match[2]), match[1] or "", claimed=match[4])
    require(members and not pins and (chosen is None or chosen == {m["id"] for m in members}),
            "selection or digest names do not match")
    return dict(members=members, covers=covers, excluded=excluded), blobs
