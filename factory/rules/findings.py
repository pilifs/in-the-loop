"""Which number each new finding gets. The counting is in factory/landing/finding_numbers.py, which also writes the numbers."""
import json

from factory.landing.finding_numbers import MAP, PAGE, PREFIX, entries, numbers_for


def landed(files, revision) -> tuple[str, dict[str, str]]:
    """The page of findings at this revision, and the numbers given so far."""
    page, given = (files.command("cat-file", "blob", f"{revision}:{name}") for name in (PAGE, MAP))
    return "" if page.returncode else page.stdout.decode(), {} if given.returncode else json.loads(given.stdout)["numbered"]


def numbers(files, revision) -> dict[str, str]:
    """The numbers that the new findings of this revision get."""
    return numbers_for(*landed(files, revision))[0]


def waiting(files, revision) -> list[str]:
    """The findings of this revision that have no number yet."""
    page, given = landed(files, revision)
    return [entry for entry in entries(page) if entry.startswith(PREFIX) and entry not in given]
