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

DOCKER = re.compile(r"^(?:(?:java\.lang\.)?ExceptionInInitializerError: Exception )?(?:(?:java\.lang\.)?IllegalStateException: )?"
                    r"(?:Could not find a valid Docker environment|Previous attempts to find a Docker environment failed)\b")
# An exception's own name, first in its line, or as an outer one repeats it. A message that only mentions one is no match.
NETWORK = re.compile(r"(?:^|Root exception is |Error: Exception )(?:java\.net\.|java\.nio\.channels\.)?(?:(UnknownHost|UnresolvedAddress|NoRouteToHost|PortUnreachable)Exception\b|"
                     r"(?:Socket|Connect)Exception: (Network is unreachable))(?:: ([\w.-]+))?")


def chain(text: str) -> list[str]:
    """The exceptions of a stack trace, from the one thrown to its root cause, one line each."""
    lines = text.strip().splitlines()
    return [line.removeprefix("Caused by: ").strip() for n, line in enumerate(lines) if n == 0 or line.startswith("Caused by: ")]


def reason(text: str) -> str | None:
    """What a failed test lacked, if its trace says that it was a network or a container engine."""
    if re.match(r"(?:[\w$]+\.)*Assertion(?:Failed)?Error\b", text.lstrip()):
        return None  # An assertion about an exception is still an assertion.
    for line in chain(text):
        if DOCKER.search(line):
            return "a container engine"
        if found := NETWORK.search(line):
            return f"the host {found[3]}" if found[1] == "UnknownHost" and found[3] else "a network"
    return None


def cases(reports):
    """The test cases in the readable reports."""
    for path in reports:
        try:
            yield from ET.parse(path).getroot().iter("testcase")
        except (ET.ParseError, OSError):
            continue


def observations(tests):
    """Keep every failure, even when reports use the same test name."""
    for case in tests:
        for said in (*case.findall("failure"), *case.findall("error")):
            yield f"{case.get('classname')}.{case.get('name')}", {
                "class": case.get("classname") or "", "name": case.get("name") or "",
                "text": said.text or said.get("message") or said.get("type") or ""}


def failures(reports) -> dict[str, dict]:
    """One failed observation per test, for diagnostics."""
    return dict(observations(cases(reports)))


def of_cases(tests) -> dict[str, dict]:
    """A name covers all its failures. Set it aside only if every failure gives the same reason."""
    found = {}
    for test, row in observations(tests):
        why = reason(row["text"])
        if test in found and found[test]["why"] != why:
            why = None
        found[test] = {"class": row["class"], "name": row["name"], "why": why}
    return {test: row for test, row in found.items() if row["why"]}


def of_reports(reports) -> dict[str, dict]:
    """The tests of these reports that failed for want of a network: {"class", "name", "why": what it lacked}."""
    return of_cases(cases(reports))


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


def _plain(text: str):
    """Ignore layout and comments outside literals. Spaces inside a literal can change what the test does."""
    literals = []

    def replace(match):
        if match[0].startswith("/"):
            return " "
        literals.append(match[0])
        return '""'

    text = MASKED.sub(replace, text)
    return " ".join(re.sub(r"(?m)^\s*import\s[^\n]*$", " ", text).split()), literals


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
    old, new = of(before), of(after)
    if not old[0] or not new[0]:
        # A display name need not identify the method. Do not assume the edit was to another test.
        return _plain(before) != _plain(after)
    return old != new
