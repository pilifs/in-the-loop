"""What a proof found, on its way to the people who can repair it."""
from datetime import date
import json
import shlex
import tempfile
from pathlib import Path

from ..areas import ROOT, cache, load, tool
from ..run import CHANGE, NO, START, Answer, Refused, command


@command("result hold", CHANGE)
def hold(case, *, why):
    """Stop a case that might be a security problem until a person has looked at it.

    CASE is its folder, WHY is for that person alone. Until they decide, the case can't land, what its jobs measured
    isn't pushed, and no session log is uploaded. For a case already held, use its original path to add a new note
    even after its files have left the workspace. Repeating a note still registers your session.
    """
    held = load("held_results")
    row = held.add(ROOT, case, why)
    state = "stays private" if row["state"] == held.KEPT else "waits for a person"
    joined = {True: ["Your reason was added to the one that is there."], False: ["The reason says this already."]}.get(row.get("added"), [])
    if row["case"].startswith("verification/results/"):
        files = "Leave its files where they are. The next collect takes them out of the main checkout and keeps a copy."
    elif joined:
        files = "The original copy is kept. Leave any newer files uncommitted."
    else:
        files = "Take this one's files out of the workspace, or leave them uncommitted. A copy is kept."
    return Answer([f"{row['id']} {state}. Go on with the other cases.", *joined, files,
                   f"Commits, notes and messages say no more about it than {row['id']}."], {"id": row["id"], "at": row["at"]})


@command("result answer", CHANGE)
def answer(folder, *claim: "CLAIM", why="", earlier=False):
    """Say why nobody can use what jobs found false to harm people, or list what is open.

    FOLDER is an experiment by its name, or the whole folder of a case or an example. CLAIM is a name from the list you get
    without it. No push goes out before each claim that is false on a project's current code has its answer, one that is false
    on purpose too. It holds until the claim changes. WHY is "no: REASON". If you can't rule it out, write nothing about it and
    use `result hold`. EARLIER: a push asks although nothing is open here, because another job has replaced a result. Exit code 1
    while one is open.
    """
    held = load("held_results")
    folder = held.folder_of(folder)
    row = held.answer(ROOT, folder, claim, why, earlier=earlier) if claim else {}
    left = held.asked(ROOT, folder)
    if left is None and not row:
        raise Refused(f"there is no result of {folder} here or in the main checkout", NO)
    return Answer([*([f"answered for {len(row['claims'])}"] if row else []), f"open: {shlex.join(left)}" if left else "nothing is open"],
                  {"open": left or [], **({"folder": folder, "claims": sorted(row["claims"]), "at": row["at"]} if row else {})}, code=NO if left else 0)


def waiting():
    """The number and the time only: an answer to an agent ends up in its log."""
    return [{"id": row["id"], "at": row["at"]} for row in load("held_results").waiting(ROOT)]


def said(rows):
    return [f"needs a person: {row['id']} might be a security problem. In your private terminal: {load('held_results').TOOL} show {row['id']}" for row in rows]


@command("result judge", CHANGE, replaces=["review_candidates.py worklist --case CASE --prepare", "review_candidates.py preview FILE --prepare CASE"])
def judge(case):
    """What a case's results still need, and whether the judgments in its judgments.json are complete.

    A result is a refuted claim, or a predicted defect that did happen. Commit the file with the case. Exit code 1 while
    something is missing."""
    judged = load("judged_results")
    try:
        answer = judged.judge(ROOT, case, by=load("factory.base.person").session(), on=date.today().isoformat())  # noqa: DTZ011  The machine's day.
    except (ValueError, OSError) as error:
        raise Refused(str(error), NO) from None
    held = load("held_results")
    held.judged(ROOT, answer["case"], answer["attacks"])
    left = [name for name in held.asked(ROOT, answer["case"]) or () if name in answer["attacks"] or name not in answer["needs"]]
    beside = [f"No judgment covers every result for {shlex.join(left)}, and a push asks. {held.QUESTION} If not: "
              f'{held.ANSWER} {answer["case"]} {shlex.join(left)} --why "no: REASON". {held.DOUBT}'] if left else []
    return Answer(judged.told(answer) + beside + load("upstream_results").left(ROOT, answer), {key: answer[key] for key in ("case", "file", "records", "needs")}, code=NO if answer["needs"] else 0)


@command("result check", START)
def check(case, *more: "CASE", dry_run=False):
    """Run a case's program on the newest release, to see whether what it found still happens there.

    One job for all the cases named, after their own jobs have returned. Commit it. Its readiness picks the releases and gets
    their JARs before it starts. It also runs the programs that judgments.json names. Each case then has
    runs/JOB/release.json. OWNER/NAME stands for all cases of that project that wait for it."""
    try:
        cases = load("upstream_results").cases_of(ROOT, [case, *more])
    except ValueError as error:
        raise Refused(str(error), NO, next="upstream") from None
    spec, operation, inputs = load("release_check").job(ROOT, cases)
    with tempfile.TemporaryDirectory(dir=cache("factory")) as folder:
        file, needs = Path(folder) / "job.json", Path(folder) / "operation.json"
        file.write_text(json.dumps(spec))
        needs.write_text(json.dumps(operation))
        uses = [word for job in inputs for word in ("--use-result", job)]
        said = tool("jobs/pipeline.py", "submit", "--from-file", str(file), "--needs-readiness", str(needs), *uses, *(["--dry-run"] if dry_run else []))
    if said.code:
        raise Refused("the job was not written. " + "\n".join(said.end()), NO)
    return Answer(said.text.strip().splitlines(), {"job": spec, "readiness": operation, "useResults": inputs, "text": said.text},
                  next="" if dry_run else "change commit -m SUMMARY")
