"""The one step every command passes through. It checks who may ask, runs one function of one area, answers briefly and
keeps a line about the call.

A command is a function in `commands/`, declared with `@command`. Its name, its first line of text and its parameters are
all that `factory` shows and reads, so a command and its help cannot disagree. A plain parameter is a word on the command
line, a keyword-only one an option: a switch when its default is False, and given several times when it is (). A text as
annotation is what the help calls its value.

Standard library only, and nothing of an area is loaded here: a question for help or a wrong word costs nothing.
"""
from __future__ import annotations

import argparse
from collections.abc import Iterator
import dataclasses
import inspect
import json
import sys
import time

from ..libs.problem import Problem

ASK, CHANGE, START, PERSON = "ask", "change", "start work", "only a person"
KINDS = {ASK: "Ask", CHANGE: "Change", START: "Start work", PERSON: "Only a person, in their own terminal"}

# How a call ends. These mean the same for every command.
DONE = 0       # answered, or done
NO = 1         # the answer is no, or it failed
WRONG = 2      # asked in a way the command does not know
LATER = 3      # not now: something else has to happen first
PERSONS = 4    # only a person may do this
STOPPED = 130  # Ctrl-C ended a command that keeps answering, as a shell counts it

LINES = 15     # an answer is no longer than this unless --full asks for all of it
CALL = "python3 factory"  # how it is typed, from the top of a checkout
TABLE: dict[str, "Command"] = {}


@dataclasses.dataclass(frozen=True)
class Command:
    name: str
    kind: str
    call: object
    replaces: tuple = ()   # the older commands it answers for
    person: str = ""       # for a person's command: the line to type

    group: bool = False    # list child commands under this entry's help

    @property
    def text(self) -> str:
        return inspect.getdoc(self.call) or ""

    @property
    def summary(self) -> str:
        return self.text.partition("\n")[0]

    @property
    def use(self) -> str:
        return " ".join([self.name, *(_shown(p) for p in inspect.signature(self.call).parameters.values())])

    @property
    def short(self) -> str:
        """Without the options, which only its help lists."""
        return " ".join([self.name, *(_shown(p) for p in inspect.signature(self.call).parameters.values() if p.kind is not p.KEYWORD_ONLY)])


@dataclasses.dataclass
class Answer:
    lines: list            # what is read
    data: object = None    # everything, for --json
    next: str = ""         # the one command that helps from here
    code: int = DONE
    whole: bool = False    # a text to be read as it is: never cut
    details: tuple = ()    # supporting evidence after a complete short answer, only with --full


class Refused(Problem):
    """A command's own no, in words. `code` says which kind of no it is."""

    def __init__(self, why: str, code: int = NO, next: str = ""):
        super().__init__(why)
        self.code, self.next = code, next


def command(name: str, kind: str = ASK, *, replaces=(), person: str = "", group=False):
    def add(call):
        if name in TABLE:
            raise ValueError(f"two commands are called {name!r}")
        TABLE[name] = Command(name, kind, call, tuple(replaces), person, group)
        return call
    return add


def _option(parameter) -> str:
    name = parameter.name.rstrip("_").replace("_", "-")    # `from_`, where the plain word is Python's
    return f"-{name}" if len(name) == 1 else f"--{name}"


def _shown(parameter) -> str:
    """A parameter as the help writes it."""
    word = parameter.annotation if isinstance(parameter.annotation, str) else parameter.name.rstrip("_").upper()
    if parameter.kind is parameter.KEYWORD_ONLY:
        said = _option(parameter) if parameter.default is False else f"{_option(parameter)} {word}" + (" ..." if parameter.default == () else "")
        return said if parameter.default is parameter.empty else f"[{said}]"
    if parameter.kind is parameter.VAR_POSITIONAL:
        return f"[{word} ...]"
    return word if parameter.default is parameter.empty else f"[{word}]"


class _Reader(argparse.ArgumentParser):
    def error(self, message):
        raise Refused(message, WRONG)


def _read(entry: Command, words: list[str]) -> tuple[list, dict]:
    """The words after the command's name, as the arguments of its function."""
    reader, plain, named = _Reader(prog=f"{CALL} {entry.name}", add_help=False, allow_abbrev=False), [], []
    for p in inspect.signature(entry.call).parameters.values():
        if p.kind is p.KEYWORD_ONLY:
            named.append(p.name)
            if p.default is False:
                reader.add_argument(_option(p), dest=p.name, action="store_true")
            elif p.default == ():
                reader.add_argument(_option(p), dest=p.name, action="extend", nargs="+", default=[])
            else:
                kind = type(p.default) if isinstance(p.default, (int, float)) else str
                reader.add_argument(_option(p), dest=p.name, type=kind, required=p.default is p.empty,
                                    default=None if p.default is p.empty else p.default)
        else:
            many = p.kind is p.VAR_POSITIONAL
            plain.append((p.name, many))
            reader.add_argument(p.name, nargs="*" if many else None if p.default is p.empty else "?",
                                default=None if p.default is p.empty else p.default)
    given = vars(reader.parse_args(words))
    out = []
    for name, many in plain:
        out += given[name] if many else [given[name]]
    return out, {name: given[name] for name in named}


def find(words: list[str]) -> tuple[Command | None, list[str]]:
    """The command these words begin with, the longest name first, and the words left for it."""
    for n in (2, 1):
        if entry := TABLE.get(" ".join(words[:n])):
            return entry, words[n:]
    return None, words


def listing(entries) -> list[str]:
    out = []
    for kind, title in KINDS.items():
        rows = [e for e in entries if e.kind == kind]
        if rows:
            out += ["", title, *(f"  {e.short:30} {e.summary}" for e in rows)]
    return out


def overview(full=False) -> list[str]:
    groups = tuple(e.name + " " for e in TABLE.values() if e.group)
    entries = [e for e in TABLE.values() if full or not e.name.startswith(groups)]
    return [f"factory: ask and act in this repository. `{CALL} COMMAND --help` explains one.", *listing(entries)]


def explain(entry: Command) -> list[str]:
    out = [f"{CALL} {entry.use}", "", *entry.text.splitlines()]
    if entry.group:
        out.extend(listing([e for e in TABLE.values() if e.name.startswith(entry.name + " ")]))
    if entry.person:
        out += ["", f"A person types: {entry.person}"]
    if entry.replaces:
        out += ["", "Answers for: " + ", ".join(entry.replaces)]
    return [*out, "", f"Interface  {CALL} guide '{entry.name}' --interface",
            "Every command takes --full (all lines) and --json (all data)."]


def _answer(entry: Command, words: list[str]) -> Answer | Iterator[Answer]:
    if entry.kind == PERSON:
        raise Refused(f"only a person does this, in their own terminal. The line to type: {entry.person}", PERSONS)
    plain, named = _read(entry, words)
    return entry.call(*plain, **named)


def render(answer: Answer, *, full=False, as_json=False) -> str:
    """The actual CLI rendering, also used to check a prospective provider."""
    if as_json:
        shown = [json.dumps(answer.data, ensure_ascii=False, default=str)]
    else:
        shown = answer.lines if full or answer.whole else answer.lines[:LINES]
        if len(shown) < len(answer.lines):
            shown = [*shown, f"... {len(answer.lines) - len(shown)} more lines with --full"]
        if full and answer.details:
            shown = [*shown, *answer.details]
        if answer.next:
            shown = [*shown, f"next: {CALL} {answer.next}"]
    return "\n".join(shown)


def run(argv: list[str], *, record=lambda call: None, out=print, err=lambda line: print(line, file=sys.stderr)) -> int:
    full, as_json = "--full" in argv, "--json" in argv
    words = [w for w in argv if w not in ("--full", "--json")]
    if not words or words[0] in ("help", "--help", "-h"):
        out("\n".join(overview(full=full)))
        return DONE
    entry, rest = find(words)
    if entry is None:
        near = [n for n in TABLE if n.split()[0] == words[0]] or sorted({n.split()[0] for n in TABLE})
        err(f"factory: no command `{' '.join(words[:2])}`. There is: {', '.join(near)}")
        return WRONG
    if "--help" in rest or "-h" in rest:
        out("\n".join(explain(entry)))
        return DONE
    began, said, streaming = time.monotonic(), 0, False
    try:
        answers = _answer(entry, rest)
        streaming = isinstance(answers, Iterator)
        code = DONE
        for answer in answers if streaming else (answers,):
            code, text = answer.code, render(answer, full=full, as_json=as_json)
            out(text)
            said += len(text)
            if streaming and out is print:
                sys.stdout.flush()
    except KeyboardInterrupt:
        if not streaming:    # what an action was doing when it was cut off is worth seeing
            raise
        code = STOPPED
    except Problem as no:    # an area's own no counts like a command's
        code, then = getattr(no, "code", NO), getattr(no, "next", "")
        err(f"factory {entry.name}: {no}" + (f"\nuse: {CALL} {entry.use}" if code == WRONG else "") + (f"\nnext: {CALL} {then}" if then else ""))
    record({"command": entry.name, "seconds": round(time.monotonic() - began, 3), "code": code, "characters": said})
    return code
