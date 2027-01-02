"""Keep the exact local pages named in a message with the signed proposal."""
from __future__ import annotations

from pathlib import Path
import re

from factory.base.problem import Problem
from factory.rules.pair_dispatch import PACKET, digest, require
from factory.services.dispatch_terminal import quoted
from factory.services.dispatch_files import read_file

PAGE = re.compile(r"(?<![\w:/])(?:~/|/|\./)?[\w.-]+(?:/[\w.-]+)*\.(?:md|txt)(?![\w/-])", re.I)


def locations(packet):
    yield packet["message"], packet["seats"]
    yield packet["everybody"], packet["seats"]
    for section in packet["sections"]:
        yield section["text"], section["members"]


def snapshot(d, spelling, folder, root, *, save=True):
    """A filename can be an output requested of the reader, not an input."""
    from factory.services.pair_dispatch import intake
    require(not intake(d), "use the committed execution copy")
    page = dict(path=spelling, digest=None, members=[])
    try:
        path = folder / Path(spelling).expanduser()
        if not path.is_relative_to(root) or path == root or path.resolve() != path:
            page["reason"] = "outside the reports folder or indirect path"
        elif path.stat().st_size > PACKET:
            page["reason"] = "too large"
        else:
            raw = read_file(path)
            raw.decode("utf-8")
            require(raw, "empty page")
            page.update(path=str(path), digest=d.vault.save(raw) if save else digest(raw))
    except FileNotFoundError:
        page["reason"] = "not there yet" if path.is_absolute() and spelling.startswith(("/", "~/")) else "not in the reports folder"
    except (OSError, RuntimeError, UnicodeDecodeError, Problem):
        page["reason"] = "could not copy safely"
    return page


def reference(page):
    reason = page.get("reason", "unavailable")
    return f"Reference only · not copied ({reason}) · {page['path']}"


def freeze_pages(d, packet, folder):
    from factory.services.dispatch_installation import home
    from factory.services.pair_dispatch import intake
    require(not intake(d), "attachments cannot supply a scope")
    root = (d.vault.folder.parent if d.verifier.rehearsal else
            home() / ".cache/in-the-loop/reports").resolve()
    pages = {}
    for text, members in locations(packet):
        for match in PAGE.finditer(text):
            name = match.group()
            if name not in pages:
                pages[name] = snapshot(d, name, folder, root)
            page = pages[name]
            page["members"] = sorted(set(page["members"]).union(members))
    return list(pages.values())


def copies(d, manifest, name):
    result = []
    remaining = 18000
    for page in manifest.get("standing", manifest.get("group", {})).get("pages", []):
        if name not in page["members"]:
            continue
        if not page["digest"]:
            result.append(reference(page))
            continue
        if manifest.get("group", {}).get("unattended"):
            # Only exact signed page references pass. The blanket reader renders these with the section.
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
