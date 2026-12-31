"""Keep stale files, absent files and path selection disagreements distinct."""
import sys

code: str
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from jobs import result_inventory
finally:
    sys.path.pop(0)

WATCH = [result_inventory]


def history():
    return iter(())


def answer(given):
    def as_bytes(by_path):
        return {p: text.encode() for p, text in by_path.items()}

    view = dict(documents=as_bytes(given["rebuilt"]), nestedIndexes=given["nested"])
    return result_inventory.compare(view, as_bytes(given["saved"]))
