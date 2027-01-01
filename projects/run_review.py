"""Local run review shared by the example applications. Adapters supply data explicitly."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import stat
from typing import Callable

__all__ = [
    "Card", "Catalog", "Comparison", "Phase", "Source",
    "checked", "cites", "describe", "directories", "files", "identity",
    "main", "observed", "read", "regular", "strict_json",
]


@dataclass(frozen=True)
class Source:
    role: str
    path: str
    sha256: str


@dataclass
class Phase:
    entry: str
    phase: str
    run: str
    starts: int
    returns: int
    sources: list[Source]


@dataclass
class Card:
    id: str
    title: str
    kind: str
    summary: str
    sources: list[Source]
    details: list[str] = field(default_factory=list)
    phases: list[Phase] = field(default_factory=list)


@dataclass
class Comparison:
    title: str
    details: list[str]
    sources: list[Source]
    complete: bool = True


@dataclass
class Catalog:
    cards: list[Card]
    notes: list[str] = field(default_factory=list)
    inventory: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        if len({card.id for card in self.cards}) != len(self.cards):
            raise ValueError("duplicate review ID in this loop")


def strict_json(raw: bytes):
    """Reject ambiguous evidence before selecting any fields from it."""
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("duplicate JSON key")
        return result

    def finite(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("non-finite number")
        return number

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=finite, parse_float=finite)
    except RecursionError:
        raise ValueError("JSON nesting too deep") from None


_SEEN: ContextVar[dict | None] = ContextVar("seen", default=None)


@contextmanager
def observed():
    """Collect the identity of everything the readers below look at, also of what they don't find."""
    token = _SEEN.set({})
    try:
        yield _SEEN.get()
    finally:
        _SEEN.reset(token)


def _saw(kind, path, digest):
    seen = _SEEN.get()
    if seen is not None and seen.setdefault(f"{kind}:{path}", digest) != digest:
        raise ValueError(f"{path} changed during this review")
    return digest


def identity(root: Path, name: str) -> str | None:
    """Look again at one name that `observed` collected. The answer is a digest, or None if there is nothing."""
    kind, _, path = name.partition(":")
    look = {"file": lambda: _bytes(root, path), "files": lambda: files(root, path),
            "folders": lambda: directories(root, path), "regular": lambda: regular(root, path)}.get(kind)
    if look is None:
        return None
    with observed() as seen:
        look()
    return seen[name]


def _open(root: Path, path: str, *, directory=False) -> int:
    """Walk from the trusted checkout with no links, including intermediate components."""
    parts = path.split("/")
    if any(p in ("", ".", "..") or "\x00" in p or "\\" in p for p in parts):
        raise ValueError("expected a repository-relative path")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(root, flags | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        return os.open(parts[-1], flags | (os.O_DIRECTORY if directory else 0), dir_fd=fd)
    finally:
        os.close(fd)


def _entries(root, path, kind, accept):
    names = _names(root, path, accept)
    _saw(kind, path, sha256(json.dumps(names).encode()).hexdigest())
    return names


def _names(root, path, accept):
    try:
        fd = _open(root, path, directory=True)
        try:
            with os.scandir(fd) as entries:
                return sorted(e.name for e in entries if e.name.isprintable() and not e.name.startswith(".") and accept(e))
        finally:
            os.close(fd)
    except (OSError, ValueError):
        return []


def files(root: Path, directory: str) -> list[str]:
    return _entries(root, directory, "files", lambda e: e.is_file(follow_symlinks=False))


def directories(root: Path, directory: str) -> list[str]:
    return _entries(root, directory, "folders", lambda e: e.is_dir(follow_symlinks=False))


def regular(root: Path, path: str) -> bool:
    found = _regular(root, path)
    _saw("regular", path, "yes" if found else None)
    return found


def _regular(root, path):
    try:
        fd = _open(root, path)
        try:
            return stat.S_ISREG(os.fstat(fd).st_mode)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        return False


def read(root: Path, path: str, role: str, *, expected: str | None = None) -> tuple[Source, bytes] | None:
    """Only a visible, regular, small document may contribute evidence."""
    digest, raw = _bytes(root, path)
    if digest is None or expected is not None and digest != expected:
        return None
    return Source(role, path, digest), raw


def _bytes(root, path):
    raw = _small(root, path)
    return _saw("file", path, None if raw is None else sha256(raw).hexdigest()), raw


def _small(root, path):
    limit = 8 * 1024 * 1024
    try:
        with os.fdopen(_open(root, path), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                return None
            raw = stream.read(info.st_size + 1)
    except (OSError, ValueError):
        return None
    return raw if len(raw) == info.st_size else None


def checked(view, kind):
    """What a reader returned, or ValueError. A reader can come from another project, and its answer becomes a record."""
    def need(condition, what):
        if not condition:
            raise ValueError(f"this reader returned {what}")

    def texts(items, what):
        need(isinstance(items, list) and all(isinstance(item, str) for item in items), what)

    def sources(items, owner):
        need(isinstance(items, list), f"no list of sources for {owner}")
        for source in items:
            need(isinstance(source, Source) and isinstance(source.path, str) and isinstance(source.sha256, str)
                 and re.fullmatch("[0-9a-f]{64}", source.sha256), f"a source without a path and a SHA-256 for {owner}")

    need(isinstance(view, kind), f"no {kind.__name__}")
    if kind is Comparison:
        need(type(view.complete) is bool, "a comparison that doesn't say if it is complete")
        texts([view.title], "a comparison without a title")
        texts(view.details, "details of the comparison that are no list of texts")
        sources(view.sources, "the comparison")
        return view
    seen = set()
    need(isinstance(view.cards, list), "no list of entries")
    texts(view.notes, "notes that are no list of texts")
    need(isinstance(view.inventory, dict), "an inventory that is no table")
    for card in view.cards:
        need(isinstance(card, Card), "an entry that is no Card")
        texts([card.id, card.title, card.kind, card.summary], "an entry whose ID, title, kind or summary is no text")
        need(card.id.strip(), "an entry without an ID")
        texts(card.details, f"details of {card.id} that are no list of texts")
        need(isinstance(card.phases, list), f"no list of phases for {card.id}")
        need(card.id not in seen, f"the ID {card.id} twice")
        seen.add(card.id)
        sources(card.sources, card.id)
        for phase in card.phases:
            need(isinstance(phase, Phase), f"a phase of {card.id} that is no Phase")
            texts([phase.entry, phase.phase, phase.run], f"a phase of {card.id} whose names are no texts")
            sources(phase.sources, f"{card.id} · {phase.phase}")
    return view


def _sources(sources):
    for s in sources:
        yield f"  {s.role} · {s.path}  {s.sha256[:12]}"


def cites(card: Card, key: str) -> bool:
    """Match a recorded locator or digest, never a path supplied for opening."""
    return any(key in (source.path, source.sha256)
               for owner in (card, *card.phases) for source in owner.sources)


def describe(card: Card):
    yield f"{card.title}  [{card.kind}]"
    yield card.summary
    yield from card.details
    yield from _sources(card.sources)
    for phase in card.phases:
        yield f"{phase.phase} · {phase.run} · starts {phase.starts} · round returns {phase.returns}"
        yield from _sources(phase.sources)


def _write(root, destination, html):
    target = destination.parent.resolve() / destination.name
    if target.is_relative_to(root.resolve()):
        raise ValueError("choose a new private HTML file outside the checkout")
    with open(target, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
        stream.write(html)
    print(target)


def main(root: Path, loop: str, catalog: Callable[[Path], Catalog],
         compare: Callable[[Path, str, str], Comparison], featured: tuple[str, str], argv=None, *, page_size=12):
    parser = argparse.ArgumentParser(description=f"Review {loop} from visible local evidence.")
    commands = parser.add_subparsers(required=True, dest="command")
    listing = commands.add_parser("list", help="find a question, report or phase run")
    listing.add_argument("query", nargs="?", default="", help="text or an exact source path or SHA-256")
    listing.add_argument("--source", metavar="PATH_OR_SHA256",
                         help="require an exact source path (including any :line) or full SHA-256 on the record or a phase")
    listing.add_argument("--all", action="store_true", help="include every record in an unfiltered text list")
    listing.add_argument("--kind", help="exact review group")
    show = commands.add_parser("show", help="inspect one ID and its sources")
    show.add_argument("id")
    pair = commands.add_parser("compare", help="compare two IDs, e.g. " + " and ".join(featured))
    pair.add_argument("left")
    pair.add_argument("right")
    for command in (listing, show, pair):
        command.add_argument("--json", action="store_true")
    commands.add_parser("browse", help="write a private offline page outside the project").add_argument(
        "destination", type=Path)
    args = parser.parse_args(argv)
    result = dict(schema="loop-review/v1", loop=loop, command=args.command)
    try:
        if args.command == "compare":
            view = checked(compare(root, args.left, args.right), Comparison)
            result.update(left=args.left, right=args.right, comparison=asdict(view))
            lines = [view.title, "Complete" if view.complete else "Partial", *view.details, *_sources(view.sources)]
        else:
            index = checked(catalog(root), Catalog)
            if args.command == "browse":
                import run_html
                html = run_html.render(root, loop, index.cards, checked(compare(root, *featured), Comparison), index.notes)
                _write(root, args.destination, html)
                return
            result.update(notes=index.notes, inventory=index.inventory)
            if args.command == "show":
                card = next((c for c in index.cards if c.id == args.id), None)
                if card is None:
                    raise ValueError("unknown ID in this view")
                result["card"] = asdict(card)
                lines = list(describe(card))
            else:
                def matches(c):
                    if args.kind and args.kind != c.kind:
                        return False
                    if args.source is not None and not cites(c, args.source):
                        return False
                    terms = [c.id, c.title, c.kind, c.summary, *c.details,
                             *(p.run for p in c.phases), *(p.entry for p in c.phases)]
                    return args.query.casefold() in " ".join(terms).casefold() or cites(c, args.query)

                cards = [c for c in index.cards if matches(c)]
                if args.json:
                    result["cards"] = [asdict(c) for c in cards]
                elif not args.all and not args.kind and not args.query and args.source is None and len(cards) > page_size:
                    cards = cards[:page_size]
                    index.notes.append("Use list --all, list QUERY or browse FILE to explore the rest.")
                lines = [f"{c.id}  [{c.kind}] {c.title}" for c in cards]
                lines.append(f"{len(cards)} of {len(index.cards)} entries")
            lines.extend(index.notes)
        if args.json:
            print(json.dumps(result, indent=2, allow_nan=False))
        else:
            print("\n".join(lines))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Use a loop’s runs/review.py for local review. See loops/README.md.",
                                     epilog="Try python3 loops/java-formal-verification/runs/review.py list")
    parser.parse_args()
    parser.print_help()
