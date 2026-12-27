"""Typed restrictions for an attended ordinary selection. This never issues a permission."""
from __future__ import annotations

import re

from . import blanket
from .pair_dispatch import label, prose, require

REFERENCE = "- Read-only reference — `.itl/events/landings.toml`"
TITLE = re.compile(r"# ([A-Za-z0-9][A-Za-z0-9 -]{0,140}) without a collection hook")
DEPENDENCY = re.compile(r"(Fixtures now\. Final check after|After) ([a-z][a-z0-9-]{0,63}/[a-z][a-z0-9-]{0,63}) e([1-9][0-9]{0,5})\.?")


def check(text):
    """Check every line including headings and examples, preserving the original source.

    The only special fields are one literal read-only path and a negative title
    qualifier. Neither can take arguments. Keep checking prose across line breaks.
    """
    text = prose(text.replace("\r\n", "\n"))
    require(not re.search(r"\bintake[ -]only\b", text, re.I),
            "intake-only text cannot be used to start work")
    lines = text.splitlines()
    if any(line == REFERENCE for line in lines):
        words = " ".join(re.sub(r"[\W_]+", " ", blanket.normalized(text)).split())
        require(not re.search(r"\b(?:change|edit|modify|write|update|replace|delete|alter|patch|append|touch|remove|rewrite) "
                              r"(?:\w+ ){0,4}(?:it|reference|referenced|that file|this file|file above|file below|following file|landings)\b",
                              words), "a read-only reference cannot be an edit target")
    ordinary = []
    for index, line in enumerate(lines):
        if line == REFERENCE:
            # This field identifies evidence. It is never an instruction or a work target.
            blanket.check_text("Read-only reference")
        elif index == 0 and (title := TITLE.fullmatch(line)):
            blanket.check_text(line, source=True)
            blanket.check_text(title[1])
        else:
            require(not re.match(r"(?i)^\s*[-*]?\s*read-only reference\b", line), "unknown read-only reference")
            ordinary.append(line)
    blanket.check_text("\n".join(ordinary))


def dependencies(member, extra):
    """Only an explicit, edition-pinned fixture clause may relax a wait for completion."""
    clauses = [member["dependencies"], member["row"].get("dependencies", "")]
    if not any(clauses):
        clauses.append(member["related"])
    pinned, final, independent = {}, set(), False
    for clause in filter(None, clauses):
        if re.fullmatch(r"(?:Independent|None|No prerequisites)\.?", clause, re.I):
            independent = True
            continue
        match = DEPENDENCY.fullmatch(clause)
        require(match, "unresolved dependencies")
        kind, name, edition = match.groups()
        early = kind != "After"
        if name in pinned:
            require(pinned[name] == int(edition) and (name in final) == early, "conflicting prerequisites")
        pinned[name] = int(edition)
        if early:
            final.add(name)
    require(not independent or not pinned, "conflicting prerequisites")
    require(not final.intersection(extra), "explicit wait takes precedence over fixture work")
    return pinned, sorted(final)


def teams(member, requested):
    """Intersect hard restrictions. An ordinary preference supplies no restriction."""
    limits = []
    for route in (member["preference"], member["row"].get("preference", "")):
        require(not re.search(r"(?i)\b(only|must|restricted|required|exclude|except)\b", route),
                "use allowed teams for a binding restriction")
    for source in (member.get("allowedTeams"), member["row"].get("allowedTeams")):
        if source:
            limits.append(source.split(", "))
    if "teams" in requested:
        limits.append(requested["teams"])
    for values in limits:
        require(isinstance(values, list) and values and all(label(team) for team in values)
                and len(values) == len(set(values)), "invalid team restriction")
    if not limits:
        return []
    allowed = set.intersection(*(set(values) for values in limits))
    require(allowed, "conflicting team restrictions")
    return sorted(allowed)
