"""Synthetic check results only. Keep private review and publication data off disk."""
import script_targets

WATCH = [script_targets]


def history():
    return iter(())


def answer(given):
    return [script_targets.passed(rows) for rows in given]
