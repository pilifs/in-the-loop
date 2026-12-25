"""End of a successful cycle. Keep an unanswered idle session intact for inspection."""


def decide(*, committed: bool, exhausted: bool, stop_requested: bool, response: str, unwatched: int, limit: int):
    """Read the conductor's first field. 'none' means timeout, empty means unavailable.

    Commands can change the remaining count during compaction. A count
    or command stop must leave that final check to the loop.
    """
    if exhausted:
        return dict(decision="stop" if stop_requested else "not-asked",
                    basis="asked" if stop_requested else "count", unwatched=unwatched, disposition="recheck")
    if response in ("continue", "stop"):
        return dict(decision=response, basis="watcher", unwatched=0,
                    disposition="end" if response == "stop" else "continue")
    if response not in ("none", ""):
        raise ValueError("unknown conductor response")
    unwatched += 1
    if not committed:
        disposition = "attention"
    elif unwatched >= limit:
        disposition = "end"
    else:
        disposition = "continue"
    return dict(decision="continue" if disposition == "continue" else "stop",
                basis="timeout" if response else "unavailable", unwatched=unwatched, disposition=disposition)


if __name__ == "__main__":
    import sys

    committed, left, requested, response, streak, limit = sys.argv[1:]
    result = decide(committed=committed == "yes", exhausted=left == "0", stop_requested=bool(requested),
                    response=response, unwatched=int(streak), limit=int(limit))
    print(result["decision"], result["basis"], result["unwatched"], result["disposition"])
