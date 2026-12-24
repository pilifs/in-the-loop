"""Which number each new finding gets. The counting is in factory/landing/finding_numbers.py, which also writes the numbers."""
import json

from factory.landing.finding_numbers import MAP, PAGE, PREFIX, entries, numbers_for


def landed(files, revision) -> tuple[str, dict[str, str]]:
    """The page of findings at this revision, and the numbers given so far."""
    from factory.rules.reviews import entries as tree_entries

    # Only a successful listing can show that a file was absent. Failed reads must stop the comparison.
    blobs = {path: oid for path, (_, _, oid) in tree_entries(files, revision, (PAGE, MAP))}
    page = files.call("cat-file", "blob", blobs[PAGE]).decode() if PAGE in blobs else ""
    given = json.loads(files.call("cat-file", "blob", blobs[MAP]))["numbered"] if MAP in blobs else {}
    return page, given


def numbers(files, revision) -> dict[str, str]:
    """The numbers that the new findings of this revision get."""
    return numbers_for(*landed(files, revision))[0]


def waiting(files, revision) -> list[str]:
    """The findings of this revision that have no number yet."""
    page, given = landed(files, revision)
    return [entry for entry in entries(page) if entry.startswith(PREFIX) and entry not in given]
