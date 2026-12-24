"""What the dark run decided and what the writer has handed over to it."""
from datetime import datetime, timezone
import subprocess

from ..areas import load
from ..run import CHANGE, LATER, WRONG, Answer, Refused, command
from ..words import cut, when


def line(status: dict | None, now: datetime, jobs: dict | None = None) -> list[str]:
    """One line for `now`, or none where nobody has set this up. JOBS is what the part for jobs found."""
    run, queue = load("factory.services.dark_run"), load("factory.services.dark_queue")
    asks = lambda trouble, part="": [f"needs a person: {trouble}. `python3 factory dark show{part}` says more"] if trouble else []
    wrong = asks(jobs and queue.trouble(jobs, now), " jobs")
    if status is None:
        # For example after the writer was restored on another machine. The older side only looks, and would wait forever.
        try:
            ours = " and the ".join(run.given())
        except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
            return [f"needs a person: cannot check what the writer handed over to itl ({type(error).__name__})", *wrong]
        return ([f"needs a person: itl has to do the {ours}, and there is no dark run on this machine. "
                 f"`{run.BACK}` gives everything back to the older side"] if ours else []) + wrong
    wrong = asks(run.trouble(status, now)) + wrong
    looks = f" and {sum(found['all'] for found in jobs['compared'].values()):,} looks at the job queue" if jobs and not wrong else ""
    return wrong or [f"{status['compared']['landings']['all']:,} landings{looks} decided beside the older side, no unexplained difference"]


def counted(name: str, called: str, found: dict | None, waiting="not finished there yet") -> list[str]:
    if not found:
        return []
    lines = [f"{found['all']:,} {called}: {found['same']:,} as on the older side, {sum(found['explained'].values()):,} differences explained, "
             f"{len(found['unexplained']):,} not" + (f", {found['waiting']:,} {waiting}" if found["waiting"] else "")]
    lines += [f"  {row['id'][:12]} at {row['line'][:12]}: {cut('; '.join(row['what']), 120)}" for row in found["unexplained"][:3]]
    if found["unexplained"]:
        lines.append(f"  `python3 factory dark explain {name} ID --why TEXT` says why one is right. `--json` has them all")
    return lines


def said(status: dict, now: datetime) -> list[str]:
    run = load("factory.services.dark_run")
    compared, trouble = status.get("compared", {}), run.trouble(status, now)
    lines = [f"needs a person: {trouble}"] if trouble else []
    for name, called in (("landings", "landings"), ("uploads", "landings with the logs that they need in the private archive"),
                         ("numbers", "landings that changed the findings, with the numbers of new ones"), ("reviews", "pieces of evidence for reviews"),
                         ("requests", "reviews that were published or still have to be made")):
        lines += counted(name, called, compared.get(name))
    effects = status.get("effects", {})
    if ours := [name for name, one in effects.items() if one["itl"]]:
        lines.append(f"itl carries out {' and '.join(ours)}. `{run.BACK}` gives them back")
    if status.get("last"):
        lines.append(f"the last landing is from {when(status['last'], now)}")
    complete = (compared.get("landings", {}).get("all") and not trouble
                and not any(found["waiting"] for found in compared.values()))
    lines += ["before itl may take this over",
              "  1 history: " + ("agrees or is explained" if complete else "not yet"),
              f"  2 live: {status.get('live', 0)} of {run.LANDINGS} landings and {status.get('briefs', 0)} of {run.BRIEFS} briefs since the rules last changed{changed(status)}",
              "  3 every path seen: yes, in real and made-up cases. factory/README.md says what no case notices, and why that's fine",
              "  4 made-up trouble: kills, two feeds at once, a full disk, lost replies and a wrong clock, all tried by factory/test_dark_run.py",
              "  5 effects: " + ("uploads and the numbers of findings agree too. Generated pages stay out until it's decided whether they stay in Git"
                                 if complete and not any(one["open"] for one in effects.values()) else "not yet"),
              "  6 switching over, back and restoring: practised with uploads and numbers on a stand-in repository by factory/test_hand_over.py",
              "  7 the user's approval of the explained differences: at the end"]
    lines += [f"explained, {'once' if n == 1 else f'{n:,} times'}: {why}" for found in compared.values() for why, n in found["explained"].items()]
    if closed := status.get("broughtIn"):
        lines.append(f"explained: {closed:,} private commits came in with another landing. Git's record closes their requests, and the ledger still shows them as open")
    return lines


def changed(status: dict) -> str:
    """Decisions of code that isn't landed don't count, for example while somebody has edits in the default checkout."""
    return ". The last pass ran changed code, which doesn't count" if status.get("code", "").endswith("-changed") else ""


def said_jobs(status: dict, now: datetime) -> list[str]:
    queue = load("factory.services.dark_queue")
    compared, trouble = status.get("compared", {}), queue.trouble(status, now)
    lines = [f"needs a person: {trouble}"] if trouble else []
    for name, called in (("starts", "looks of the job runner at its queue"), ("keeper", "looks of the keeper of jobs that found something to do")):
        lines += counted(name, called, compared.get(name), "decided together within ten minutes")
    if status.get("last"):
        lines.append(f"itl would have started {status['starts']:,} jobs, and the last look is from {when(status['last'], now)}")
    complete = compared and all(found["all"] and not found["waiting"] for found in compared.values()) and not trouble
    lines += ["before itl may take this over",
              "  1 history: " + ("agrees or is explained" if complete else "not yet"),
              f"  2 live: {status.get('live', 0)} of {queue.LOOKS} looks of the runner with {status.get('liveStarts', 0)} of {queue.STARTS} started jobs, and "
              f"{status.get('liveKept', 0)} of {queue.KEPT} looks of the keeper, since the rules last changed{changed(status)}",
              "  3 every path seen: not yet. `python3 lib/tools/replay.py break starts` and `keeper` list what no saved case notices",
              "  4 made-up trouble: kills, two passes at once, a lost status and journal, torn rows and commits that are gone, tried by "
              "factory/test_dark_queue.py. A full disk and lost replies are tried with landings, in the same box",
              f"  5 effects: the jobs at work are compared at every look too. itl saw {status.get('ended', 0):,} of the {status.get('starts', 0):,} jobs end that it would have started",
              "  6 switching over and back: not built. Until then itl starts nothing",
              "  7 the user's approval: at the end"]
    return lines + [f"explained, {'once' if n == 1 else f'{n:,} times'}: {why}" for found in compared.values() for why, n in found["explained"].items()]


@command("dark show")
def show(part=""):
    """What itl decided in the dark run, and how that compares with the older side.

    It's about landings and what follows from them, or with `jobs` as PART about the job queue: its runner and its keeper."""
    if part not in ("", "jobs"):
        raise Refused(f"there is no part {part}. Leave it out for landings, or give `jobs`", WRONG)
    status = load("factory.services.dark_queue" if part else "factory.services.dark_run").known()
    if status is None:
        raise Refused("nobody has set up the dark run on this machine. factory/README.md says how", LATER, "guide factory/README.md#the-dark-run")
    return Answer((said_jobs if part else said)(status, datetime.now(timezone.utc)), status)


@command("dark explain", CHANGE)
def explain(part: "PART", *ids: "ID", why: "TEXT"):
    """Say why a difference between itl and the older side is right.

    PART is a word like `landings`, and an ID can be shortened. `dark show --json` has both. What itl decided and the older side hasn't
    reached is listed there under `ahead`. The reason goes into replays/PART/known.json and holds for exactly this difference. Commit that file."""
    compared = {name: found for area in ("dark_run", "dark_queue") for name, found in (load("factory.services." + area).known() or {}).get("compared", {}).items()}
    found = compared.get(part)
    if not found:
        raise Refused(f"the dark run compares no {part}. There are {', '.join(compared) or 'none yet'}", WRONG, "dark show")
    if not ids or not why.strip():
        raise Refused("give the IDs of the differences and the reason", WRONG)
    rows, pins = [*found["unexplained"], *found.get("ahead", ())], {}
    for given in ids:
        fits = [row for row in rows if row["id"].startswith(given)]
        if len(fits) != 1:
            raise Refused(f"{len(fits) or 'no'} open differences start with {given}", WRONG, "dark show --json")
        pins[fits[0]["id"]] = fits[0]["pin"]
    replay = load("replay")
    component, = replay.components([part])
    replay.explain(component, why, pins)
    return Answer([f"{len(pins)} explained in replays/{part}/known.json. The next pass with that file counts them"], {"explained": pins})
