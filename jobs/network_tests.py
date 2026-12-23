#!/usr/bin/env python3
"""Tests that can't run without a network, told apart from tests that fail.

A case's tests run where nothing answers but its repository door. A test that needs more (a container engine, a host by
name) fails there on every version of the project, and says nothing about a change. Until 2026-12-23 one such test
withheld its whole case (VF-135), and a setup agent then named the other tests by hand. Such a test is now set aside, by
name and with what it asked for, when

  - its own report says that a name, a route or a container engine was missing (`of_reports`),
  - it fails so at the fix and at the parent alike, and
  - the landing did not change it (`changed`).

A test the landing did change is the case's own evidence. The case is then withheld as `needs-network`, and a person
decides. A run with a network is never evidence, so nothing here opens one.

Standard library only: jobs/case_task.py decides with it, and jobs/evidence.py checks it against the reports again.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

DOCKER = re.compile(r"(?:Could not find a valid Docker environment|Previous attempts to find a Docker environment failed)")
# An exception's own name, first in its line, or as an outer one repeats it. A message that only mentions one is no match.
NETWORK = re.compile(r"(?:^|Root exception is |Error: Exception )(?:[\w$]+\.)*(?:(UnknownHost|UnresolvedAddress|NoRouteToHost|PortUnreachable)Exception\b|"
                     r"(?:Socket|Connect)Exception: (Network is unreachable))(?:: ([\w.-]+))?")


def chain(text: str) -> list[str]:
    """The exceptions of a stack trace, from the one thrown to its root cause, one line each."""
    lines = text.strip().splitlines()
    return [line.removeprefix("Caused by: ").strip() for n, line in enumerate(lines) if n == 0 or line.startswith("Caused by: ")]


def reason(text: str) -> str | None:
    """What a failed test lacked, if its trace says that it was a network or a container engine."""
    for line in chain(text):
        if DOCKER.search(line):
            return "a container engine"
        if found := NETWORK.search(line):
            return f"the host {found[3]}" if found[1] == "UnknownHost" and found[3] else "a network"
    return None


def failures(reports) -> dict[str, dict]:
    """The failed tests of these JUnit reports, by CLASS.NAME: {"class", "name", "text"}. A report nobody can read has none."""
    found = {}
    for path in reports:
        try:
            cases = list(ET.parse(path).getroot().iter("testcase"))
        except (ET.ParseError, OSError):
            continue
        for case in cases:
            for said in (case.find("failure"), case.find("error")):
                if said is not None:
                    found[f"{case.get('classname')}.{case.get('name')}"] = {
                        "class": case.get("classname") or "", "name": case.get("name") or "", "text": said.text or said.get("message") or said.get("type") or ""}
    return found


def of_reports(reports) -> dict[str, dict]:
    """The tests of these reports that failed for want of a network: {"class", "name", "why": what it lacked}."""
    return {test: {"class": row["class"], "name": row["name"], "why": why} for test, row in failures(reports).items() if (why := reason(row["text"]))}


def root_cause(text: str) -> str:
    """The last exception of a trace: what a failed test failed on."""
    return (chain(text) or ["no trace"])[-1][:200]


# ------------------------------------------------------------------------------------ did the landing change the test

MASKED = re.compile(r'//[^\n]*|/\*.*?\*/|"""(?:\\.|.)*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
TEST = re.compile(r"@(?:\w+\.)*\w*Test(?:Factory|Template)?\b")


def _blank(found) -> str:
    return re.sub(r"[^\n]", " ", found[0])


def methods(text: str) -> list[tuple[str, int, int]]:
    """The test methods of a source file, as (name, start, end): from the test annotation to the closing brace."""
    code, found, after = MASKED.sub(_blank, text), [], 0
    for mark in TEST.finditer(code):
        if mark.start() < after:
            continue
        depth, name, at = 0, None, mark.end()
        while at < len(code) and not (depth == 0 and code[at] in "{};"):
            if code[at] == "(":
                if depth == 0 and (word := re.search(r"([\w$]+)\s*$", code[mark.start():at])) and code[mark.start():at].rstrip()[:-len(word[1])][-1:] not in ("@", "."):
                    name = word[1]
                depth += 1
            elif code[at] == ")":
                depth -= 1
            at += 1
        if name is None or at >= len(code) or code[at] != "{":
            continue
        opened = 0
        while at < len(code):
            opened += {"{": 1, "}": -1}.get(code[at], 0)
            at += 1
            if opened == 0:
                break
        found.append((name, mark.start(), at))
        after = at
    return found


def _plain(text: str) -> str:
    """A source text without its comments, its imports and its layout."""
    text = MASKED.sub(lambda m: " " if m[0].startswith("/") else m[0], text)
    return " ".join(re.sub(r"(?m)^\s*import\s[^\n]*$", " ", text).split())


def changed(name: str, before: str | None, after: str | None) -> bool:
    """Whether a landing changed the test of this name (as a report gives it), from its file at the parent and at the fix: the test itself, or what the file
    holds beside its tests (a field, a helper, an annotation of the class), which the test may use."""
    if before == after:
        return False
    if before is None or after is None:
        return True
    name = re.match(r"[\w$]*", name)[0]

    def of(text):
        own, rest, last = [], [], 0
        for method, start, end in methods(text):
            rest.append(text[last:start])
            last = end
            if method == name:
                own.append(_plain(text[start:end]))
        return own, _plain("".join([*rest, text[last:]]))
    return of(before) != of(after)
