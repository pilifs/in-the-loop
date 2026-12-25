"""Keep the exact local pages named in a message with the signed proposal."""
from __future__ import annotations

from pathlib import Path
import re

from factory.base.problem import Problem
from factory.rules.pair_dispatch import digest, require
from .dispatch_terminal import quoted
from .dispatch_files import read_file

PAGE = re.compile(r"(?<![\w:/])(?:~/|/|\./)?[\w.-]+(?:/[\w.-]+)*\.(?:md|txt)(?![\w/-])", re.I)


def locations(packet):
    yield packet["message"], packet["seats"]
    yield packet["everybody"], packet["seats"]
    for section in packet["sections"]:
        yield section["text"], section["members"]


def freeze_pages(d, packet, folder):
    from .dispatch_installation import home
    root = (d.vault.folder.parent if d.verifier.rehearsal else
            home() / ".cache/in-the-loop/reports").resolve()
    pages = {}
    for text, members in locations(packet):
        for match in PAGE.finditer(text):
            path = folder / Path(match.group()).expanduser()
            if path not in pages:
                page = pages[path] = dict(path=str(path), digest=None, members=[])
                if path.is_relative_to(root) and path.resolve() == path and path != root:
                    try:
                        raw = read_file(path)
                    except Problem:
                        require(not path.exists() and not match.group().startswith(("/", "~/")),
                                "named report is missing or unreadable")
                    else:
                        raw.decode("utf-8")
                        page["digest"] = d.vault.save(raw)
            pages[path]["members"] = sorted(set(pages[path]["members"]).union(members))
    return list(pages.values())


def copies(d, manifest, name):
    result = []
    remaining = 18000
    for page in manifest.get("group", {}).get("pages", []):
        if name not in page["members"]:
            continue
        if not page["digest"]:
            result.append("Reference only · not copied · " + page["path"])
            continue
        raw = d.vault.read(page["digest"])
        try:
            changed = digest(read_file(page["path"])) != page["digest"]
        except Problem:
            changed = True
        note = " · original changed or unavailable" if changed else ""
        body = raw.decode("utf-8").replace("\r\n", "\n").expandtabs()
        text = quoted("".join(c if c.isprintable() or c == "\n" else ascii(c)[1:-1] for c in body))
        if len(text) > remaining:
            text = f"Read the verified copy ({len(raw)} bytes) at {d.vault.folder / page['digest']}"
        result.append(f"Frozen page · {page['path']}{note}\n" + text)
        remaining -= len(text)
    return result
