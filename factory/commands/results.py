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
    isn't pushed, and no session log is uploaded.
    """
    row = load("held_results").add(ROOT, case, why)
    return Answer([f"{row['id']} waits for a person. Go on with the other cases.",
                   f"Take this one's files out of the workspace, or leave them uncommitted. A copy is kept.",
                   f"Commits, notes and messages say no more about it than {row['id']}."], {"id": row["id"], "at": row["at"]})


@command("result answer", CHANGE)
def answer(folder, *claim: "CLAIM", why=""):
    """Say why nobody can use what jobs found false to harm people, or list what is open.

    FOLDER is an experiment by its name, or the whole folder of a case or an example. CLAIM is a name as it is listed without
    one. No push goes out before each claim that is false on a project's current code has its answer, one that is false on
    purpose too. It holds until the claim changes. WHY is "no: REASON". If you can't rule it out, write nothing about it and use
    `result hold`. Exit code 1 while one is open.
    """
    held = load("held_results")
    folder = held.folder_of(folder)
    before = held.asked(ROOT, folder)
    if before is None and not claim:
        raise Refused(f"there is no result of {folder} here or in the main checkout", NO)
    known = {*(before or ()), *held.answers(ROOT).get(folder, ())}
    row = held.answer(ROOT, folder, claim, why) if claim else {}
    # A push also asks about versions that somebody has replaced since, so an unknown name is taken all the same.
    left, strange = [one for one in before or () if one not in claim], [one for one in claim if one not in known]
    return Answer([*([f"answered for {len(row['claims'])}"] if row else []),
                   *([f"no result here calls these false, so check their names: {' '.join(strange)}"] if strange else []),
                   f"open: {shlex.join(left)}" if left else "nothing is open"],
                  {"open": left, "unknown": strange, **{key: row[key] for key in ("folder", "claims", "at") if row}}, code=NO if left else 0)


def waiting():
    """The number and the time only: an answer to an agent ends up in its log."""
    return [{"id": row["id"], "at": row["at"]} for row in load("held_results").waiting(ROOT)]


def said(rows):
    return [f"needs a person: {row['id']} might be a security problem: {load('held_results').TOOL} show {row['id']}" for row in rows]


@command("result judge", CHANGE, replaces=["review_candidates.py worklist --case CASE --prepare", "review_candidates.py preview FILE --prepare CASE"])
def judge(case):
    """What a case's results still need, and whether the judgments in its judgments.json are complete.

    A result is a refuted claim, or a predicted defect that did happen. Commit the file with the case. Exit code 1 while
    something is missing."""
    judged = load("judged_results")
    try:
        answer = judged.judge(ROOT, case, by=load("factory.base.person").session(), on=date.today().isoformat())
    except (ValueError, OSError) as error:
        raise Refused(str(error), NO) from None
    load("held_results").judged(ROOT, answer["case"], answer["attacks"])
    return Answer(judged.told(answer) + load("upstream_results").left(ROOT, answer), {key: answer[key] for key in ("case", "file", "records", "needs")}, code=NO if answer["needs"] else 0)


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
