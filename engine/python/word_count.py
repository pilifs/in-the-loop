"""Run with an installed itl from a Git worktree. The caller selects the file."""
from hashlib import sha256
from pathlib import Path
import sys

from itl_events import Events, event


def refresh(path, history):
    text = Path(path).read_text(encoding="utf-8")
    digest = sha256(text.encode()).hexdigest()

    def count(row, request):
        return {"words": len(text.split()), "edition": row["data"]["sha256"]}

    history.subscribe("docs", "Edition", "word-count", count)
    return history.emit(event("docs", digest, "Edition", {"sha256": digest}))


if __name__ == "__main__":
    journal = Events()
    source = refresh(sys.argv[1], journal)
    rows = journal.read()
    for row in rows:
        if row["source"] == "reaction/word-count" and source in row["inputs"]:
            for outcome in rows:
                if row["id"] in outcome["inputs"]:
                    print(outcome["kind"], outcome["data"])

