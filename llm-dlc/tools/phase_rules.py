"""Read the work a phase completed or still owes from its own checkout."""
from __future__ import annotations
import contextlib
import json
from pathlib import Path
import run_record
import run_common


def run_end(root: Path, name: str) -> dict:
    """How a run's last leg ended, from its own record: the loop's exit status (0: it ended by itself, by a stop or
    because its cycles ran out), whether a stop was asked of it, whether it stopped for a person to sign in, and how
    many legs it has had."""
    run = run_record.Run(root, name)
    data = run.read()
    loop = data.get("loop") or {}
    # A stop is recorded by the command that asks it (single_run.py stop: `stopAsked`, cleared by the next start):
    # the loop deletes its command file once it has taken the stop, and then ends with status 0, as a run that ended
    # by itself does. A stop that is still in the file has not been taken yet.
    asked = bool(data.get("stopAsked"))
    for taken in ("commands", "commands.taken"):
        with contextlib.suppress(OSError):
            asked = asked or any(command.split()[:1] == ["stop"] for command in (run.dir / taken).read_text().splitlines())
    needs = run_record.needs_now(data) or {}  # what the loop left for a person (cmd_loop, sign_in_needed)
    return {"status": loop.get("status"), "ended": loop.get("ended"), "stopAsked": asked, "legs": len(data.get("legs") or []),
            **({"continueCase": True} if (data.get("queue") or {}).get("openCases") and run.continuation(data).is_file() else {}),
            "signIn": ((needs.get("reason") or "the client's login no longer works") if needs.get("kind") == "sign-in" or loop.get("status") == run_record.SIGN_IN_STATUS else None),
            **({"signInNext": needs["next"]} if needs.get("next") else {})}


def without_homes(root: Path, text, *folders) -> str:
    """A text that goes into a record or a commit's message, with this checkout's folder (and FOLDERS, a run's
    workspace) taken off the paths it names, and the user's home written `~`."""
    said = str(text)
    forms = {form for folder in (root, *folders) for form in (str(Path(folder).resolve()), str(folder))}
    for form in sorted(forms, key=len, reverse=True):      # a workspace inside the checkout's folder before the folder itself
        said = said.replace(form + "/", "")
    return run_common.portable_value(said, root)     # and whatever else of this machine it names, as every record of the queue's


def setup_owes(root: Path, entry: dict, run_name: str) -> dict | None:
    """What a setup phase that ended by itself has not left behind, read from the run's own checkout: {"kind", "why"},
    or None when nothing is owed. `record`: its page has no `## Setup record` with every part (what `notes` would
    refuse after the landing, single_run.record_state). `plan`: the record its own setup wrote says its plan is not
    complete (a task the plan names is neither ready nor mapped, a runtime the plan pins is not the one prepared:
    jobs/setup.py, `record`). The dispatcher then continues the run instead of landing it (proof_line.OWED_LIMIT).
    A later assessment that reuses another's request is asked for its page alone: the request's record is not its own."""
    data = run_record.Run(root, run_name).read()
    setup = data.get("setup") or {}
    if not setup.get("record"):
        return None
    folder = Path(data.get("folder") or root)
    page = next((p for p in (folder / setup["record"], root / setup["record"]) if p.is_file()), None)
    state, gaps = run_record.record_state(page.read_text()) if page else ("missing", [])
    if state != "written":
        said = {"missing": "has no `## Setup record` section, or an empty one", "gaps": "lacks, or has empty: " + "; ".join(gaps),
                "free-form": "has the free-form notes of setups before 2026-11-28 and no `## Setup record`"}[state]
        return {"kind": "record", "why": f"{setup['record']} {said}: `python3 jobs/setup.py record REQUEST --into {setup['record']}` writes it"}
    if not entry.get("project"):
        return None
    named = json.loads((folder / entry["project"] / "comparison.json").read_bytes()).get("setup") or {}
    if not named.get("created") or not named.get("request"):
        return None
    record = folder / Path(named["request"]).parent / "setup-record.json"
    plan = (json.loads(record.read_bytes()).get("plan") or {}) if record.is_file() else {}
    if plan.get("complete") is False:
        import project_evidence
        left = [*project_evidence.job_setup.incomplete(plan.get("tasks") or []), *(plan.get("runtime") or [])]
        why = "; ".join(str(row.get("why")) for row in left if row.get("why")) or "its record says its plan is not complete"
        return {"kind": "plan", "why": without_homes(root, why, folder)[:900]}
    return None
