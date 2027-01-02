"""Open only the two explicitly supplied private desk files."""
import json

from factory.base.problem import Problem
from factory.rules import desk_changes
from factory.services.dispatch_files import read_file

LIMIT = 16 * 1024 * 1024


def reject(_):
    raise ValueError


def distinct(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError
    return result


def saved(path):
    raw = read_file(path, LIMIT, private=True)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=distinct, parse_constant=reject, parse_float=reject)


def read(first, second):
    try:
        return desk_changes.compare(saved(first), saved(second))
    except (Problem, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError,
            OverflowError, StopIteration):
        raise Problem("Use two compatible private pairs desk JSON files from one repository, up to 16 MiB each.") from None
