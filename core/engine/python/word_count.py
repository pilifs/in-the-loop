"""Run with an installed itl from a Git worktree. The caller selects the file."""
from hashlib import sha256
from pathlib import Path
import sys

from itl_events import Events, event


def refresh(path, history):
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8")
    digest = sha256(raw).hexdigest()

    def count(row, request):
        return {"words": len(text.split()), "edition": row["data"]["sha256"]}

    history.subscribe("docs", "Edition", "word-count", count)
    return history.emit(event("docs", digest, "Edition", {"sha256": digest}))


def outcome(history, edition):
    reaction = history.reaction(edition, "word-count")
    return reaction and reaction["outcome"]


if __name__ == "__main__":
    journal = Events()
    source = refresh(sys.argv[1], journal)
    result = outcome(journal, source)
    if result:
        print(result["kind"], result["data"])
    else:
        print("No recorded word count for this edition")
