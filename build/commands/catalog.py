"""Register the ordinary commands in help order, even if an adapter loaded early."""
import factory  # noqa: F401  Set the paths of tools still loaded by their bare names.
from . import (
    now, queue, runs, jobs, tests, sessions, lint, tools, scripts, changes, results, upstream, parity,
    dark, store, dispatch, pairs, collector, memory_limit, findings, guides, redaction, persons,
)
from .run import TABLE

ADAPTERS = (
    now, queue, runs, jobs, tests, sessions, lint, tools, scripts, changes, results, upstream, parity,
    dark, store, dispatch, pairs, collector, memory_limit, findings, guides, redaction, persons,
)


def _order():
    # Sorting is stable within a module. Keep the dictionary already held by other callers.
    rank = {module.__name__: i for i, module in enumerate(ADAPTERS)}
    entries = sorted(TABLE.items(), key=lambda item: rank.get(item[1].call.__module__, len(rank)))
    TABLE.clear()
    TABLE.update(entries)


_order()
