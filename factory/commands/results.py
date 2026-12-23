"""What a proof found, on its way to the people who can repair it."""
from ..areas import ROOT, load
from ..run import CHANGE, Answer, command


@command("result hold", CHANGE)
def hold(case, *, why):
    """Stop a case that might be a security problem until a person has looked at it.

    CASE is its folder, WHY is for that person alone. Until they decide, the case can't land, what its jobs measured
    isn't pushed, and no session log is uploaded.
    """
    row = load("held_results").add(ROOT, case, why)
    return Answer([f"{row['id']} waits for a person. Go on with the other cases.",
                   f"Take this one's files out of the workspace, or leave them uncommitted. A copy is kept.",
                   f"Commits, notes and messages say no more about it than {row['id']}."], {"id": row["id"], "at": row["at"]})


def waiting():
    """The number and the time only: an answer to an agent ends up in its log."""
    return [{"id": row["id"], "at": row["at"]} for row in load("held_results").waiting(ROOT)]


def said(rows):
    return [f"needs a person: {row['id']} might be a security problem: {load('held_results').TOOL} show {row['id']}" for row in rows]


@command("result held")
def held():
    """The cases that wait for a person because they might be a security problem."""
    rows = waiting()
    return Answer(said(rows) or ["none"], rows)
