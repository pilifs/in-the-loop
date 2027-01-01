"""The headings of a Markdown page, and the text of one section. What a code block shows is an example and no heading."""
from __future__ import annotations

import re
from typing import Iterator, NamedTuple

__all__ = ["Heading", "headings", "prose", "section", "slug"]

FENCE = re.compile(r"\s*(?:(`{3,})[^`]*|(~{3,}).*)")  # ```x``` is a word in a line of text
HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?")


def slug(heading: str) -> str:
    """The Markdown fragment for a heading, before any suffix for repeated headings."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


class Heading(NamedTuple):
    level: int
    words: str
    start: int  # where its line starts, and where the text under it does
    below: int


def prose(text: str) -> Iterator[tuple[str, int, int]]:
    """The lines outside code blocks, each with where it starts and where the next one does."""
    fence, below = "", 0
    for whole in text.split("\n"):
        line, start, below = whole.rstrip(), below, below + len(whole) + 1
        if fence:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
        elif opened := FENCE.fullmatch(line):
            fence = opened[1] or opened[2]
        else:
            yield line, start, below


def headings(text: str) -> list[Heading]:
    return [Heading(len(found[1]), found[2] or "", start, below) for line, start, below in prose(text) if (found := HEADING.fullmatch(line))]


def section(text: str, title: str, levels: tuple[int, ...] = (2, 3, 4)) -> str | None:
    """The text under the heading TITLE, up to the next heading of its level or above. None without one, or with nothing under it."""
    every = headings(text)
    for n, heading in enumerate(every):
        if heading.level in levels and heading.words.lower() == title.lower():
            end = next((later.start for later in every[n + 1:] if later.level <= heading.level), len(text))
            if said := text[heading.below:end].strip():
                return said
    return None
