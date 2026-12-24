#!/usr/bin/env python3
"""A Proof Workflow plan and its revisions: the plan as it was frozen, and each successor a later phase recorded.

The generate stage freezes a comparison's `plan.json`. A later phase can see further than that stage did: a setup
serves a task better under another name, a domain run finds that an observation has to go deeper, an environment
has to change. Until 2026-12-04 such a judgment either went unrecorded (the plan was edited in place, or the call was
prose in a setup record) or blocked the case: two setups mapped the plan's `caller-runtime` to another task in
prose, and the proof stage held to the frozen name (VF-108). A revision is now a record of its own:

    plan.json                          the plan in force: the latest revision, which every gate and the review read
    plan-revisions/frozen.json         the plan as the generate stage froze it, byte for byte (kept at the first revision)
    plan-revisions/N.json              revision N: what changed, why, which phase and run made it, and what it follows
    plan-revisions/N.plan.json         the plan as revision N left it, byte for byte

    python3 llm-dlc/tools/project_plan.py show URL [--revision SHA] [--assessment KEY] [--json]
    python3 llm-dlc/tools/project_plan.py check URL [--revision SHA] [--assessment KEY]
    python3 llm-dlc/tools/project_plan.py revise URL [--revision SHA] [--assessment KEY] --phase setup|domain --run RUN
            --what TEXT --why TEXT (--plan FILE | --rename-task OLD=NEW ...) [--dry-run]

`revise` takes the successor whole (`--plan FILE`: a copy of plan.json, edited), or renames a task wherever the plan
names it (`--rename-task caller-runtime=landed-tests`: `route.setupTask` and every `environments.ROLE.task`). It
checks the successor as a plan is checked, says what kind of change it is (`changes`), and writes the records and
then `plan.json`. Nothing asks a phase to look for revisions: a setup's job stays preparing what the plan asks, and
the command is there for when it sees a reason.

A revision never changes what the plan is about (its pull request, its two revisions, its routing decision and
assessment). One that changes a **prediction**, a **control**, the **question** or **how a claim is checked** (the
strict attempt's assumption, assertion or replayed inputs, the tasks or the deployment a claim is proved on, the
roles it requires, which batch the review collects) is a registration, and belongs before the evidence for it is
gathered, as a plan's first registration does. The rule is the cautious one: a change is a registration unless it is
known to change only what serves the plan (`changes`). The record lists the results that were already collected
for the claims it touches (`evidence.seen`: finite observations, target and caller-target receipts, and a strict
attempt's verdict and readbacks), and when there are any it is labelled `afterEvidence`, in the record, in `show`
and in the published review. The publisher labels again from the attempts it collected (`labelled_at_publication`),
since a workspace can make a revision before a result has reached it. An attempt made under an earlier plan is
graded against that plan in the review (`kept_plans`, `project_review.graded_under`), for its finite observations,
so a prediction revised after an attempt contradicted it keeps the contradicted grade on the page.

The chain is checked wherever the plan is read (`project_evidence.registered_plan`): each record follows the bytes
before it, says the changes the two plans show (recomputed, never taken on the record's word), and `plan.json` is
the last record's plan, or the plan kept as frozen when no revision follows it. A comparison with no
`plan-revisions/` is read as before.

What is not anchored: the plan before its first revision. With no `plan-revisions/`, `plan.json` is whatever is on
file, and the first `revise` keeps that as the frozen plan. The generate stage's landing records no digest of the
plan it froze, so an edit in place before the first revision is not detected here.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path

import project_pr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import immutable  # noqa: E402

SCHEMA = "project-plan-revision/v1"
FOLDER = "plan-revisions"
PHASES = ("generate", "setup", "domain", "review")
# What a plan is about: no revision changes these (another comparison, routing decision or assessment is another plan).
IDENTITY = ("schema", "url", "revisions", "routingSha256", "assessment", "entry")
# The kinds of change that are a registration: made before the evidence for them is gathered, or labelled. `check`
# is a change to how a claim is checked: the strict attempt's assumption, assertion or replayed inputs, the tasks a
# claim is proved by, the deployment it is observed on, the roles it requires, which batch's attempts the review
# collects, and anything this file does not know to be something else.
REGISTRATIONS = ("prediction", "control", "question", "check")
# The rule is the cautious one: a change is a registration unless it is one of the few known to change only what
# serves the plan. Those are the task names (`route.setupTask`, `environments.ROLE.task`: a setup's task under the
# name the plan looks it up by), the rest of an environment (which JDK a role runs on), where the route's caller and
# its runtime are (ROUTE_SERVING), and the plan's own description of itself (DESCRIPTIVE). Until the review of
# 2026-12-04 the rule ran the other way, and a revision that cut a strict attempt's replayed inputs to the ones that
# pass was recorded as `observation`, with no label.
ROUTE_SERVING = ("asset", "runtimeSha256", "module", "provider")
DESCRIPTIVE = ("summary", "brief", "priorWork")
# A claim's fields that say what is asked (the question) and how it is checked: every other field of a claim is part
# of what it predicts.
QUESTION_FIELDS = ("statement", "domain", "role", "subjectId")
CHECK_FIELDS = ("requiresRoles", "tasks", "deployment", "method")


def digest(data: bytes) -> str:
    return immutable.digest(data)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def encoded_plan(plan: dict) -> bytes:
    return (json.dumps(plan, indent=2, ensure_ascii=False) + "\n").encode()


def records(directory: Path) -> list[dict]:
    """The revisions of the plan in DIRECTORY, in order, each checked to follow the one before: revision 1 follows
    the frozen plan, revision N the plan revision N-1 left. Empty when the plan was never revised."""
    folder = Path(directory) / FOLDER
    frozen = folder / "frozen.json"
    numbered = sorted(p.name for p in folder.glob("*.json") if p.name.split(".")[0].isdigit()) if folder.is_dir() else []
    if not folder.is_dir() or (not frozen.is_file() and not numbered):
        return []  # never revised; a folder a `revise` made and was interrupted in before it kept anything is the same
    if not frozen.is_file():
        raise project_pr.Problem(f"{FOLDER}/ holds no frozen plan: the plan's revisions cannot be read")
    previous, before, found = digest(frozen.read_bytes()), json.loads(frozen.read_bytes()), []
    for n in range(1, 10_000):
        path = folder / f"{n}.json"
        if not path.is_file():
            break
        record = json.loads(path.read_bytes())
        kept = folder / f"{n}.plan.json"
        if (record.get("schema") != SCHEMA or record.get("revision") != n or record.get("previousSha256") != previous
                or not kept.is_file() or digest(kept.read_bytes()) != record.get("planSha256")):
            raise project_pr.Problem(f"revision {n} of the plan does not follow the plan before it: {FOLDER}/{n}.json")
        # What a record says it changed is what the two plans show: the review prints the kinds, and the gates hold a
        # renamed task to its role by them, so neither is taken on a record's word.
        after = json.loads(kept.read_bytes())
        shown = changes(before, after)
        if record.get("changes") != shown or (record.get("registers") or []) != registers(shown):
            raise project_pr.Problem(f"revision {n} of the plan does not say what it changed: {FOLDER}/{n}.json names "
                                     f"{', '.join(sorted({str(c.get('kind')) for c in record.get('changes') or []})) or 'no change'}, and the plans "
                                     f"before and after it differ by {', '.join(sorted({c['kind'] for c in shown})) or 'nothing'}")
        if registers(shown) and not isinstance(record.get("evidence"), dict):
            raise project_pr.Problem(f"revision {n} of the plan is a registration and does not say what had been collected for it: {FOLDER}/{n}.json")
        previous, before = record["planSha256"], after
        found.append(record)
    # A plan kept for a revision whose record was never written (the command was interrupted between the two) is
    # nobody's yet: `revise` finishes or replaces it, and every reader sees the plan before it.
    later = [name for name in numbered if int(name.split(".")[0]) > len(found) and name != f"{len(found) + 1}.plan.json"]
    if later:
        raise project_pr.Problem(f"the plan's revisions are not in sequence: {', '.join(later[:3])} follows a missing revision {len(found) + 1}")
    return found


def in_force(directory: Path) -> dict:
    """Which plan is in force in DIRECTORY: its revision (0: the plan as frozen), its digest, the frozen plan's
    digest, and each revision in a line. Raises where `plan.json` is not the plan its last revision left."""
    directory = Path(directory)
    current = digest((directory / "plan.json").read_bytes())
    found = records(directory)
    if not found:
        kept = directory / FOLDER / "frozen.json"
        if kept.is_file() and digest(kept.read_bytes()) != current:
            # The frozen plan is kept and no revision follows it: plan.json is that plan, or it was edited in place.
            raise project_pr.Problem(f"plan.json is not the plan kept as frozen ({FOLDER}/frozen.json) and no revision records the change: a change "
                                     "to the plan is recorded as a revision (`project_plan.py revise`), not made in place")
        return {"revision": 0, "planSha256": current, "frozenSha256": current, "revisions": []}
    if found[-1]["planSha256"] != current:
        raise project_pr.Problem(f"plan.json is not the plan its revision {len(found)} left: a change to a revised plan is recorded as the next "
                                 "revision (`project_plan.py revise`), not made in place")
    return {"revision": len(found), "planSha256": current, "frozenSha256": digest((directory / FOLDER / "frozen.json").read_bytes()),
            "revisions": [summary(r) for r in found]}


def summary(record: dict) -> dict:
    """One revision as the review and the gates name it."""
    evidence = record.get("evidence") or {}
    return {"revision": record["revision"], "by": record["by"], "at": record["at"], "what": record["what"], "why": record["why"],
            "kinds": sorted({c["kind"] for c in record["changes"]}), "planSha256": record["planSha256"],
            **({"registers": record["registers"]} if record.get("registers") else {}),
            **({"afterEvidence": True, "evidenceSeen": [e["run"] for e in evidence.get("seen") or []]} if evidence.get("afterEvidence") else {})}


def frozen(directory: Path) -> dict:
    """The plan as it was when the first revision was recorded, which is the plan the generate stage froze unless it
    was edited in place before that (nothing anchors it earlier: see the module's last paragraph)."""
    kept = Path(directory) / FOLDER / "frozen.json"
    return json.loads((kept if kept.is_file() else Path(directory) / "plan.json").read_bytes())


def kept_plans(directory: Path) -> dict[str, dict]:
    """Every plan this comparison has had on record, by digest: {"revision": N (0: as frozen), "plan": the plan}.
    The chain is checked (records). What an attempt made under an earlier plan is graded against
    (project_review.collect): the plan whose digest its execution names."""
    directory = Path(directory)
    found = records(directory)
    folder = directory / FOLDER
    if not (folder / "frozen.json").is_file():
        return {}
    raw = (folder / "frozen.json").read_bytes()
    out = {digest(raw): {"revision": 0, "plan": json.loads(raw)}}
    for record in found:
        out[record["planSha256"]] = {"revision": record["revision"], "plan": json.loads((folder / f"{record['revision']}.plan.json").read_bytes())}
    return out


def changes(old: dict, new: dict) -> list[dict]:
    """What a successor changes, each change with its kind: `task` (a task renamed, merged, added or dropped where
    the plan names the setup's tasks), `environment`, `observation` (where the route's caller and its runtime are),
    `other` (the plan's description of itself, the order of its claims), and the registrations: `prediction`,
    `control`, `question` and `check` (how a claim is checked). A change this function does not know is a `check`
    of every claim (REGISTRATIONS). Raises for a change to what the plan is about."""
    for key in IDENTITY:
        if old.get(key) != new.get(key):
            raise project_pr.Problem(f"a revision does not change the plan's `{key}`: that is another comparison, routing decision or assessment")
    found = []

    def add(kind, path, before, after, claim=None):
        found.append({"kind": kind, "path": path, "from": before, "to": after, **({"claim": claim} if claim else {})})

    old_route, new_route = old.get("route") or {}, new.get("route") or {}
    for key in sorted(set(old_route) | set(new_route)):
        before, after = old_route.get(key), new_route.get(key)
        if before == after:
            continue
        if key == "setupTask":
            add("task", f"route.{key}", before, after)
        elif key in ROUTE_SERVING:
            add("observation", f"route.{key}", before, after)
        elif key == "formalAttempt":
            # The strict attempt: its claim, its entry, what it assumes and asserts, and the inputs the JVM replays.
            # It registers the claim it is of, before and after.
            named = sorted({side.get("claim") for side in (before, after) if isinstance(side, dict) and isinstance(side.get("claim"), str)})
            for claim in named or [None]:
                add("check", f"route.{key}", before, after, claim)
        else:
            add("check", f"route.{key}", before, after)  # the route's kind, what it attests, a field not known here
    old_env, new_env = old.get("environments") or {}, new.get("environments") or {}
    for role in sorted(set(old_env) | set(new_env)):
        before, after = old_env.get(role), new_env.get(role)
        if before == after:
            continue
        if isinstance(before, dict) and isinstance(after, dict):
            if before.get("task") != after.get("task"):
                add("task", f"environments.{role}.task", before.get("task"), after.get("task"))
            rest = lambda need: {k: v for k, v in need.items() if k != "task"}          # noqa: E731
            if rest(before) != rest(after):
                add("environment", f"environments.{role}", rest(before), rest(after))
        else:
            add("environment", f"environments.{role}", before, after)
    old_claims = {c["id"]: c for c in old.get("claims") or [] if isinstance(c, dict) and "id" in c}
    new_claims = {c["id"]: c for c in new.get("claims") or [] if isinstance(c, dict) and "id" in c}
    controls = {i for i, c in {**old_claims, **new_claims}.items() if str(c.get("role", "")).lower() in ("control", "preservation")}
    for ident in sorted(set(old_claims) | set(new_claims)):
        before, after = old_claims.get(ident), new_claims.get(ident)
        if before is None or after is None:
            add("control" if ident in controls else "question", f"claims.{ident}", before and before.get("statement"), after and after.get("statement"), ident)
            continue
        for key in sorted(set(before) | set(after)):
            if before.get(key) == after.get(key):
                continue
            kind = ("control" if key == "control" or ident in controls else "question" if key in QUESTION_FIELDS
                    else "check" if key in CHECK_FIELDS else "prediction")
            add(kind, f"claims.{ident}.{key}", before.get(key), after.get(key), ident)
    if [c.get("id") for c in old.get("claims") or []] != [c.get("id") for c in new.get("claims") or []] and set(old_claims) == set(new_claims):
        add("other", "claims", "order", "order")
    for key in sorted((set(old) | set(new)) - {"route", "environments", "claims", *IDENTITY}):
        if old.get(key) != new.get(key):
            # `verificationBatch` (which batch row's attempts the review collects), `reuse`, `controlCrossChecks` and
            # any key not known here change how every claim is checked.
            add("question" if key == "questions" else "other" if key in DESCRIPTIVE else "control" if key == "controlCrossChecks" else "check",
                key, old.get(key), new.get(key))
    return found


def registers(found: list[dict]) -> list[str]:
    """The claims whose prediction, control or question a revision changes; `*` for a change to the question that
    names no one claim."""
    return sorted({c.get("claim") or "*" for c in found if c["kind"] in REGISTRATIONS})


def is_evidence(row: dict) -> bool:
    """Whether a row of an execution is a result for its claim. The worker writes four kinds: a `finite`
    observation, a numbered `target`'s receipt, a `caller-target`'s (the strict proof of a registered caller), and
    `open`. An open row with a receipt or an execution is the strict attempt's: it carries the checker's verdict and
    the JVM's readbacks, which the review turns into "refuted by original JVM" or "matched on every replayed input".
    An open row with neither is a claim the gate withheld or a route that never ran: no result."""
    return isinstance(row, dict) and (row.get("kind") in ("finite", "target", "caller-target")
                                      or (row.get("kind") == "open" and bool(row.get("receipt") or row.get("execution"))))


def evidence_seen(directory: Path, claims: list[str], runs=None) -> list[dict]:
    """The results already collected under DIRECTORY for these claims (`*`: for any): each run of the proof job whose
    execution holds a result row for one of them (is_evidence). RUNS, when given, are the only runs read."""
    seen = []
    for path in sorted((Path(directory) / "runs").glob("*/execution.json")):
        if runs is not None and path.parent.name not in runs:
            continue
        try:
            execution = json.loads(path.read_bytes())
        except ValueError:
            continue
        rows = sorted({r.get("claim") for r in execution.get("rows") or [] if is_evidence(r)
                       and ("*" in claims or r.get("claim") in claims)} - {None})
        if rows:
            seen.append({"run": path.parent.name, "planSha256": execution.get("planSha256"), "claims": rows})
    return seen


def labelled_at_publication(directory: Path, state: dict, attempts: list[dict]) -> dict:
    """STATE (in_force) with each registration held to what was collected before it, as the publisher knows it. A
    revision's own `evidence` is what the workspace it was made in held: a revision made where a result had not
    arrived yet is recorded as made before its evidence. The publisher has every collected attempt with the time it
    finished (ATTEMPTS, a review's), so a registration that a finished attempt for its claims precedes is labelled
    here whatever its record says. A label is added, never taken away."""
    finished = {a["job"]: a["finishedAt"] for a in attempts if a.get("job") and a.get("finishedAt")}
    out = []
    for row in state["revisions"]:
        row = dict(row)
        if row.get("registers"):
            before = {job for job, at in finished.items() if _time(at) is not None and _time(row["at"]) is not None and _time(at) <= _time(row["at"])}
            seen = [e["run"] for e in evidence_seen(directory, row["registers"], before)]
            if seen and not row.get("afterEvidence"):
                row.update(afterEvidence=True, evidenceSeen=seen, labelledAtPublication=True)
        out.append(row)
    return {**state, "revisions": out}


def _time(text) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def renamed(plan: dict, pairs: dict[str, str]) -> dict:
    """PLAN with each task OLD named NEW wherever the plan names tasks."""
    out = json.loads(json.dumps(plan))
    named = [out["route"]] if isinstance(out.get("route"), dict) else []
    named += [need for need in (out.get("environments") or {}).values() if isinstance(need, dict)]
    known = {row.get("setupTask") for row in named} | {row.get("task") for row in named}
    for old in pairs:
        if old not in known:
            raise project_pr.Problem(f"the plan names no task {old!r}: it names {', '.join(sorted(k for k in known if k)) or 'none'}")
    for row in named:
        for key in ("setupTask", "task"):
            if row.get(key) in pairs:
                row[key] = pairs[row[key]]
    return out


def observe_plan(root, directory, pin, action, *, attempt=None):
    """Optional history after checking or revising a plan. Reading a plan has no effects."""
    if os.environ.get("ITL_EVENT_CLI"):
        if os.environ.get("ITL_EVENT_ATTEMPT_ROSTER") and os.environ.get("ITL_EVENT_INPUT"):
            try:
                import observation_roster
                observation_roster.plan(root, os.environ, directory, pin, action)
            except Exception as exc:
                if attempt is not None:
                    attempt.roster_failed(exc)
                print("ITL plan attempt roster gap", file=sys.stderr)
        try:
            import claim_events
            claim_events.record(root, directory, pin, action)
        except Exception as exc:
            print(f"ITL plan history gap ({type(exc).__name__}). Recover with import-java CASE --plan-only.", file=sys.stderr)


@contextmanager
def _operation(root, operation, dry_run=False):
    """Observe only physical requests. Never repeat a command after an uncertain append."""
    attempt = None
    if (operation in ("check", "revise") and not dry_run and os.environ.get("ITL_EVENT_CLI")
            and os.environ.get("ITL_EVENT_ATTEMPTS") == "1"):
        try:
            from plan_attempts import Attempt
            attempt = Attempt(root, operation)
        except Exception:
            print("ITL plan attempt gap. Observation unconfirmed.", file=sys.stderr)
    try:
        yield attempt
    except (ValueError, OSError) as exc:
        if attempt is not None:
            # Writing to a closed text stream raises ValueError. Once the
            # check or revision completed, an output error cannot reject it.
            failed = isinstance(exc, OSError) or attempt.result is not None
            attempt.finish("failed" if failed else "rejected")
        raise
    else:
        # A command whose result could not be written also exits unsuccessfully.
        if attempt is not None and attempt.result is not None:
            attempt.finish(*attempt.result)


def revise(root: Path, pair: dict, successor: dict, *, phase: str, run: str, what: str, why: str, at: str | None = None, dry_run: bool = False) -> dict:
    """Record SUCCESSOR as the next revision of the comparison's plan and make it the plan in force. Returns the
    record. The successor is checked as a plan is; a revision that changes nothing is refused."""
    with _operation(root, "revise", dry_run) as attempt:
        return _revise(root, pair, successor, phase=phase, run=run, what=what, why=why, at=at, dry_run=dry_run, attempt=attempt)


def _revise(root, pair, successor, *, phase, run, what, why, dry_run, attempt, at=None):
    import project_evidence
    if phase not in PHASES or not str(run).strip() or not str(what).strip() or not str(why).strip():
        raise project_pr.Problem(f"a revision says which phase made it ({', '.join(PHASES)}), in which run, what it changes and why")
    directory = Path(root) / project_pr.folder(pair)
    path, folder = directory / "plan.json", directory / FOLDER
    if not path.is_file():
        raise project_pr.Problem("there is no plan to revise: the generate stage freezes plan.json first")
    current = path.read_bytes()
    found = records(directory)
    data = encoded_plan(successor)
    if found and found[-1]["planSha256"] != digest(current):
        # A revision that was recorded and whose plan.json was never put in place (the command was interrupted).
        if found[-1]["previousSha256"] == digest(current) and digest(data) == found[-1]["planSha256"]:
            if not dry_run:
                project_pr.atomic_text(path, data.decode())
                _applied(root, directory, found[-1], attempt)
            return found[-1]
        raise project_pr.Problem(f"plan.json is not the plan its revision {len(found)} left: restore it from {FOLDER}/{len(found)}.plan.json first")
    kinds = changes(json.loads(current), successor)
    if not kinds:
        raise project_pr.Problem("the successor is the plan in force: nothing to revise")
    project_evidence.validated(successor, directory, pair)
    touched = registers(kinds)
    seen = evidence_seen(directory, touched) if touched else []
    record = {"schema": SCHEMA, "revision": len(found) + 1, "url": pair["url"], "revisions": {"parent": pair["before"], "fix": pair["after"]},
              "previousSha256": digest(current), "planSha256": digest(data), "by": {"phase": phase, "run": " ".join(str(run).split())},
              "at": at or now(), "what": " ".join(str(what).split()), "why": " ".join(str(why).split()), "changes": kinds,
              **({"registers": touched} if touched else {}),
              # A registration is made before its evidence. What had been collected for the claims it touches is said
              # here, and a revision made after any of it is labelled wherever the revision is named.
              **({"evidence": {"seen": seen, "afterEvidence": bool(seen)}} if touched else {})}
    if dry_run:
        return record
    if not found:
        immutable.publish(folder / "frozen.json", current)
    orphan = folder / f"{record['revision']}.plan.json"
    if orphan.is_file() and orphan.read_bytes() != data:
        orphan.unlink()  # kept by a `revise` that was interrupted before its record: no record names it (records)
    immutable.publish(folder / f"{record['revision']}.plan.json", data)
    immutable.publish(folder / f"{record['revision']}.json", immutable.encoded(record))
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    _applied(root, directory, record, attempt)
    return record


def _applied(root, directory, record, attempt):
    observe_plan(root, directory, record["planSha256"], "PlanRevisionApplied", attempt=attempt)
    if attempt is not None:
        attempt.result = ("applied", directory, record["planSha256"], record["revision"])


def shown(state: dict) -> str:
    lines = [f"plan in force: revision {state['revision']}" + (" (the plan as frozen)" if not state["revision"] else f" of the plan frozen as {state['frozenSha256'][:12]}")
             + f", sha256 {state['planSha256'][:12]}"]
    for r in state["revisions"]:
        lines.append(f"  {r['revision']}. {r['by']['phase']} ({r['by']['run']}), {r['at']}: {r['what']} Why: {r['why']} [{', '.join(r['kinds'])}]"
                     + (f" LABELLED: made after results were collected for what it registers ({', '.join(r['evidenceSeen'])})" if r.get("afterEvidence") else ""))
    return "\n".join(lines)


def main(argv=None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("show", "check", "revise"):
        p = sub.add_parser(name)
        p.add_argument("url")
        p.add_argument("--revision")
        p.add_argument("--assessment")
        if name == "show":
            p.add_argument("--json", action="store_true")
        elif name == "revise":
            p.add_argument("--phase", required=True, choices=PHASES)
            p.add_argument("--run", required=True, help="the run that makes the revision")
            p.add_argument("--what", required=True)
            p.add_argument("--why", required=True)
            p.add_argument("--plan", help="the successor, whole: a copy of plan.json, edited")
            p.add_argument("--rename-task", action="append", default=[], metavar="OLD=NEW", help="name a task NEW wherever the plan names it OLD")
            p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        with _operation(root, args.command, getattr(args, "dry_run", False)) as attempt:
            return _execute(root, args, attempt)
    except (project_pr.Problem, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


def registered_questions(root, directory):
    """The claims of the plan in DIRECTORY, once its routing, runtime and readback pins agree. A comparison that is
    blocked or still open is reported with its first blocker, without inventing claims."""
    import project_routing
    from project_evidence import check_answers, check_readback_pins, pinned_runtime, registered_plan

    pair = json.loads((directory / "comparison.json").read_bytes())
    if pair.get("blocker"):
        return {"firstBlocker": pair["blocker"], "questions": []}
    if pair.get("routingSha256"):
        decision = project_routing.checked(directory, pair)
        if decision["decision"] == "open":
            return {"questions": [], "routingSha256": pair["routingSha256"], "firstBlocker": decision["firstBlocker"]}
    plan = registered_plan(directory, pair)
    if plan.get("route", {}).get("kind") == "pinned-source":
        return {"disposition": "pinned-source", "routingSha256": pair["routingSha256"], "questions": []}
    check_answers(root, directory.relative_to(root), plan)
    questions = [{k: r[k] for k in ("id", "role", "statement", "domain", "basis", "subjectId", "method", "control", "falsifier")
                  if k in r} for r in plan["claims"]]
    if plan.get("blocker"):
        return {"firstBlocker": plan["blocker"], "questions": questions}
    pinned_runtime(root, plan)
    check_readback_pins(root, plan)
    roles = {r["role"].lower() for r in questions}
    if "intent" not in roles or not roles.intersection({"control", "preservation"}):
        raise ValueError("a plan owes a registered intent and an unchanged control with their input and independent basis")
    return {"questions": questions}


def _execute(root, args, attempt):
    pair = project_pr.lookup(root, args.url, args.revision, args.assessment)
    directory = root / project_pr.folder(pair)
    if args.command == "check":
        if not (directory / "plan.json").is_file():
            raise project_pr.Problem(f"missing registered plan at {directory.relative_to(root)}/plan.json")
        pin = digest((directory / "plan.json").read_bytes()) if os.environ.get("ITL_EVENT_CLI") else None
        result = registered_questions(root, directory)
        if pin and result["questions"]:
            observe_plan(root, directory, pin, "PlanCheckBlocked" if "firstBlocker" in result else "PlanChecked",
                         attempt=attempt)
        if attempt is not None:
            attempt.result = ("blocked" if "firstBlocker" in result else "checked", directory, pin if result["questions"] else None)
        print(json.dumps(result, indent=2))
        return 0
    if args.command == "show":
        state = in_force(directory)
        print(json.dumps(state, indent=1) if args.json else shown(state))
        return 0
    if bool(args.plan) == bool(args.rename_task):
        raise project_pr.Problem("give the successor whole (--plan FILE) or the tasks to rename (--rename-task OLD=NEW), one of the two")
    if args.plan:
        successor = json.loads(Path(args.plan).read_text())
    else:
        if any("=" not in pair_ or not all(pair_.split("=", 1)) for pair_ in args.rename_task):
            raise project_pr.Problem("--rename-task takes OLD=NEW")
        successor = renamed(json.loads((directory / "plan.json").read_bytes()), dict(p.split("=", 1) for p in args.rename_task))
    record = _revise(root, pair, successor, phase=args.phase, run=args.run, what=args.what, why=args.why,
                     dry_run=args.dry_run, attempt=attempt)
    print(json.dumps({"plan": str(project_pr.folder(pair) / "plan.json"), "dryRun": args.dry_run, **summary(record),
                      "record": str(project_pr.folder(pair) / FOLDER / f"{record['revision']}.json")}, indent=1))
    return 0


if __name__ == "__main__":
    with suppress(ImportError):  # a copy without the recorder works all the same
        sys.path.append(str(ROOT / "engine/python"))
        import factory_launch
        factory_launch.join(ROOT)
    sys.exit(main())
