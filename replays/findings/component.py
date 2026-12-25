"""Replay two-parent merges that brought different edits to the findings page.
The comparison starts on 25 November 2026, the start of the merge survey. Earlier merges include rewrites
by a person beyond either parent.

The oracle is the blob in the merge commit, including order and whitespace. Only the saved cases shorten the
pages. A refusal to merge is different from any page, even the one a person eventually committed.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from factory.landing import merge_resolution
import git_objects

ROOT = Path(__file__).resolve().parents[2]
WATCH = [merge_resolution]
PAGE = "verification/findings.md"


def git(*args, data=None):
    result = git_objects.git(ROOT, *args, data=data)
    result.check_returncode()
    return result.stdout.decode()


def history():
    rows = git("log", "--full-history", "--merges", "--max-parents=2", "--since-as-filter=2026-11-25T00:00:00Z",
               "--format=%H %P", "HEAD", "--", PAGE)
    merges = [row.split() for row in rows.splitlines()]
    with ThreadPoolExecutor(8) as pool:
        bases = pool.map(lambda row: git("merge-base", *row[1:]).strip(), merges)
        groups = [(base, left, right, merge) for base, (merge, left, right) in zip(bases, merges, strict=True)]

    # Compare names of blobs first. A page can be hundreds of KiB and most merges changed it on one side only.
    revisions = dict.fromkeys(rev for group in groups for rev in group)
    query = "".join(f"{rev}:{PAGE}\n" for rev in revisions)
    names = git("cat-file", "--batch-check=%(objectname) %(objecttype)", data=query.encode())
    blobs = {}
    for rev, row in zip(revisions, names.splitlines(), strict=True):
        oid, kind = row.split()
        if kind != "blob":
            raise ValueError(f"{PAGE} unavailable at {rev}")
        blobs[rev] = oid
    both = [group for group in groups if len({blobs[rev] for rev in group[:3]}) == 3]
    pages = git_objects.blobs(ROOT, [(blobs[rev], None) for group in both for rev in group])
    for *_, merge in both:
        base, left, right, recorded = (next(pages)[2] for _ in range(4))
        yield merge, {"base": base.decode(), "left": left.decode(), "right": right.decode(), "merged": recorded.decode()}, "as recorded"
    next(pages, None)  # check the batch exit status


def answer(given):
    page = merge_resolution.merged_sections(given["base"], given["left"], given["right"])
    return "as recorded" if page == given["merged"] else page


def public(given):
    """Keep changed entries and the boundaries where the order changed. Stand-ins retain equal and different
    bodies, section keys and final blank lines without copying the prose of a finding."""
    pages = {}
    for side, text in given.items():
        sections = merge_resolution.sections(text)
        if sections is None:
            raise ValueError("Duplicate headings need an explicit case to preserve both entries")
        pages[side] = dict(sections)
    entries = {}
    for page in pages.values():
        previous = None
        for key, text in page.items():
            entries.setdefault(key, []).append((previous, text))
            previous = key
    keep = set()
    for key, versions in entries.items():
        if len(versions) != len(pages) or len(set(versions)) > 1:
            keep.add(key)
            keep.update(previous for previous, _ in versions)

    numbers = {key: n for n, key in enumerate(entries)}

    def short(key, text):
        if not text:
            return ""
        title = f"### {key}: " if key.startswith("VF-") else f"## Group {numbers[key]}\n" if key else ""
        body = [value for _, value in entries[key]].index(text)
        return title + str(body) + text[len(text.rstrip("\n")):]
    return {side: "".join(short(key, text) for key, text in page.items() if key in keep) for side, page in pages.items()}
