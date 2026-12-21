#!/usr/bin/env python3
"""A round of proofs that a product brief delegates to the Proof Workflow, and what comes back from it.

A product brief's run is the evaluator of a campaign: it commits its work, declares one finite round of cases, and
ends its run. The watcher lands it, the queue releases the round's cases on its assembly line, and when every case
has a landed report or a recorded disposition the same brief is started again, once, with the round's results
(brief_queue.py: `delegate`, the `await-round` handoff, `next`). This file owns the records of that exchange:

  llm-dlc/loops/rounds/PARENT/ROUND/declaration.json   the round as its parent declared it (`round-declaration/v1`),
        written by `delegate` in the parent's own workspace and landed with the parent's phase. Its `planSha256` is
        the plan's seal: once the round is released the declaration is not changed, and an amendment is a round of
        its own that names the one it amends (`amends`) and leaves the earlier denominator as it was.
  llm-dlc/loops/rounds/PARENT/ROUND/members/SLOT.json  one record a membership (`round-membership/v1`), written when
        the round is released: the family, the parent, the round, the position, the pull request with both
        revisions, the assessment, the arm, the work type and what it may write, the session mode and the view that
        were asked for, the queue entry that works it, and what was in force at admission.
  llm-dlc/loops/rounds/PARENT/ROUND/results/SEAL.json  the one results receipt (`round-results/v1`), keyed by the
        parent, the round and the seal's digest, with `SEAL.md` beside it for the evaluator: every declared position
        with its outcome and evidence, the blockers, the exposures, and what the round cost. It is written when every
        member has a landed report or a terminal disposition, and never again: a later recovery of a case does not
        rewrite a sealed first attempt, and a repeat after the seal is another assessment that names the first.

A membership is one of two operations. `delegate` asks for a review the line produces after the parent's checkpoint
has landed. `observe` takes a review that is landed already as an input: it authorizes no run, costs nothing new,
and counts the original execution once however many families refer to it. A fresh attempt is never settled from an
earlier report: a delegated member whose question is reported already is refused, with the report named.

    python3 llm-dlc/tools/rounds.py check DECLARATION [--json]      validate a declaration and print its plan digest
    python3 llm-dlc/tools/rounds.py forecast FORECAST [--json]      a campaign's rounds from a read-only forecast:
                                                                   sizes, memberships, evaluator phases and handoffs.
                                                                   It starts nothing and writes nothing
    python3 llm-dlc/tools/rounds.py show PARENT [ROUND] [--json]    the rounds on record in this checkout

Standard library only.
"""
from __future__ import annotations

import queue_state

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import immutable  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
FOLDER = "llm-dlc/loops/rounds"
DECLARATION = "round-declaration/v1"
MEMBERSHIP = "round-membership/v1"
RESULTS = "round-results/v1"
FORECAST = "round-forecast/v1"
ROUND = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
PULL = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)/pull/([1-9][0-9]*)/?", re.I)
SHORT = re.compile(r"([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)#([1-9][0-9]*)")
WORK_TYPES = ("proof-case", "shared-change")   # a parent's own run is the third, `parent-evaluation`
PARENT_WORK = "parent-evaluation"
MODES = ("ordinary", "blind", "assisted-assets", "fork")
# What a declaration made now may name (`declared`). The `fork` view mode, a worker started from a named session, was
# never built and left new declarations on 2026-12-06 (in-the-loop-forked-proving-sessions, item 8), so that it is not
# taken for a forked proving session, which is a member setting (`members.domain.session=parent-fork`, proving.py). A
# record that names it is read as before (MODES): none does.
DECLARABLE = ("ordinary", "blind", "assisted-assets")
NARROWING = ("blind", "assisted-assets")   # the modes whose view may ask for a narrowed checkout (`narrow: true`)
# A receipt's `effective.checkout` (round_handoff.effective): what the checkout of a member under a declared view held.
NARROWED, WHOLE = "only its view", "whole"
OPERATIONS = ("delegate", "observe")
LINE_VIEW = "line"   # the line as it stands: what every submission saw until 2026-12-05
# What a member's outcome may be. `reported` needs the landed review of the very same question; it may still hold
# open proof obligations. The others are terminal dispositions with their own evidence and reason; `pending` is not
# terminal, and a round with a pending member is not sealed.
TERMINAL = ("reported", "observed", "blocked", "withdrawn", "refused", "budget-stopped", "held-by-policy")
# A member set aside by a policy, not by a blocker a fix can lift (`brief_queue.py hold NAME --policy KIND`): its
# outcome is `held-by-policy`, and the seal and the brief's restart say so in these words. Until 2026-12-06 such a
# member read as `blocked`, and a brief could take a provider's filter stop for a case to repair and declare again.
POLICIES = {"provider-filter-stop": "held by policy after a provider filter stop"}
POLICY_NOTE = ("the case is neither retried nor rerouted to another model or client (the user's policy; VF-061): replace the "
               "position, or work without it")


# What a parent may settle for the phases of its members (since 2026-12-06; until then a released member had its
# kind's defaults, and the watcher changed each one by hand between two of its phases): who works the phase, with
# which model and effort, and for the domain phase in which session (proving.py). A family's own settings say it for
# every member of the family (`brief_queue.py families set KEY members.PHASE.FIELD=VALUE`), a round's declaration for
# its round (`settings`), and a position for itself. The setup phase's client is the setup tool's own.
PHASE_FIELDS = {"generate": ("client", "model", "effort"), "setup": ("model", "effort"),
                "domain": ("client", "model", "effort", "session", "forkLife", "openCases")}
SETTING_KEYS = {("generate", "client"): "generateClient", ("generate", "model"): "generate", ("generate", "effort"): "generateEffort",
                ("setup", "model"): "setup", ("setup", "effort"): "setupEffort",
                ("domain", "client"): "client", ("domain", "model"): "model", ("domain", "effort"): "effort"}
CLIENTS = ("claude", "codex", "agy")
SESSION_KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,47}/(?:" + "|".join(CLIENTS) + ")")
# `domain.session`: `fresh` (a session of the case's own, the default), `family` (the family's proving session for
# the phase's client, which starts knowing nothing), `parent-fork` (since 2026-12-06: the family's proving session,
# started as a fork of its parent brief's own session and compacted before its first case; proving.py) or a kept
# session's key. `domain.forkLife` says how long such a fork serves: `round` (the default: each round forks the
# parent afresh at its first case, and the fork is closed when the round seals) or `brief` (one fork serves all the
# brief's rounds and is closed when the parent ends). It means nothing for any other session.
PARENT_FORK = "parent-fork"
TWO_PR_FORK = {"session": PARENT_FORK, "forkLife": "brief", "openCases": "2"}
SESSION_WORDS = ("fresh", "family", PARENT_FORK)
FORK_LIVES = ("round", "brief")


class Problem(ValueError):
    pass


# What a declaration that reaches for a forked session is told, wherever it does (a `fork` view, a view's `forkOf`, a
# member's `session: fork`).
FORK_IS_A_SETTING = ("A forked proving session is a member setting, not a view: `members.domain.session=parent-fork` gives a "
                     "family's cases a proving session that starts as a fork of the parent brief's own session")


def checked_settings(value, what: str) -> dict:
    """Member settings in their one form, {PHASE: {FIELD: VALUE}}, or Problem saying what is wrong with them."""
    if value is None:
        return {}
    said = "; ".join(f"{phase}: {', '.join(fields)}" for phase, fields in PHASE_FIELDS.items())
    if not isinstance(value, dict):
        raise Problem(f"{what}: `settings` is a table of phases, each with its fields ({said})")
    out = {}
    for phase, fields in value.items():
        if phase not in PHASE_FIELDS or not isinstance(fields, dict):
            raise Problem(f"{what}: `settings` has the phases {', '.join(PHASE_FIELDS)}, each a table of its fields ({said}), not {phase!r}")
        for field, given in fields.items():
            if field not in PHASE_FIELDS[phase]:
                raise Problem(f"{what}: the {phase} phase has the settings {', '.join(PHASE_FIELDS[phase])}, not {field!r}")
            if not isinstance(given, str) or not given.strip():
                raise Problem(f"{what}: {phase}.{field} is a text, not {given!r}")
            if field == "client" and given not in CLIENTS:
                raise Problem(f"{what}: {phase}.client is one of {', '.join(CLIENTS)}, not {given!r}")
            if field == "session" and given not in SESSION_WORDS and not SESSION_KEY.fullmatch(given):
                raise Problem(f"{what}: domain.session is `fresh` (a session of the case's own), `family` (the family's proving "
                              f"session for the phase's client), `{PARENT_FORK}` (that session, started as a compacted fork of "
                              f"the parent brief's own) or a proving session's key (FAMILY/CLIENT), not {given!r}")
            if field == "openCases" and given not in ("1", "2"):
                raise Problem(f"{what}: domain.openCases is 1 or 2")
            if field == "forkLife" and given not in FORK_LIVES:
                raise Problem(f"{what}: domain.forkLife is `round` (each round forks the parent afresh, and its fork is closed "
                              f"when the round seals) or `brief` (one fork serves all the brief's rounds), not {given!r}")
            out.setdefault(phase, {})[field] = given.strip()
    return out


def merged_settings(*tables) -> dict:
    """Member settings laid over one another, the later table's fields over the earlier one's."""
    out = {}
    for table in tables:
        for phase, fields in (table or {}).items():
            out.setdefault(phase, {}).update(fields)
    return {phase: fields for phase, fields in out.items() if fields}


def triple_problems(table: dict, plan, setup_client: str, phases=None) -> list[str]:
    """Where a phase's client, model and effort in TABLE ({PHASE: {FIELD: VALUE}}) do not go together, in words. PLAN
    is the clients' own rule (agent_client.plan: it raises with the reason); the setup phase's client is the setup
    tool's. A phase that lacks one of the three is not asked about: PHASES narrows to the ones to ask about."""
    out = []
    for phase in PHASE_FIELDS:
        fields = table.get(phase) or {}
        client = setup_client if phase == "setup" else fields.get("client")
        if (phases is not None and phase not in phases) or not all((client, fields.get("model"), fields.get("effort"))):
            continue
        try:
            plan(client, fields["model"], fields["effort"])
        except Exception as exc:   # the rule's own Problem, whatever module's
            out.append(f"the {phase} phase would be worked by {client} {fields['model']} at {fields['effort']}, and {exc}")
    return out


def settings_differ(resolved: dict | None, stage: str, s: dict) -> list[str]:
    """Where the settings S a phase is about to start with differ from what its membership resolved for the stage."""
    return [f"{stage}.{field}: {s.get(SETTING_KEYS[stage, field])!r}, resolved {want!r}" for field, want in ((resolved or {}).get(stage) or {}).items()
            if (stage, field) in SETTING_KEYS and s.get(SETTING_KEYS[stage, field]) != want]


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def folder(parent: str, round_: str) -> Path:
    return Path(FOLDER) / parent / round_


def url_of(value) -> str:
    """The canonical pull request a position names: a GitHub URL, or OWNER/REPO#N."""
    if isinstance(value, str):
        match = PULL.fullmatch(value.strip()) or SHORT.fullmatch(value.strip())
        if match and match[2] not in (".", ".."):
            return f"https://github.com/{match[1].lower()}/{match[2].lower()}/pull/{match[3]}"
    raise Problem(f"a position names a public pull request, as https://github.com/OWNER/REPO/pull/N or OWNER/REPO#N: {value!r}")


def _round_id(value) -> str:
    """A round's id as text: a string, or a whole number (round 0 is a round); anything else is no id."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return ""
    return str(value)


def slot_of(position: str, assessment: str | None) -> str:
    return f"{position}--{assessment or 'original'}"


# -- a declaration

def _path_scope(value, what) -> str:
    if (not isinstance(value, str) or not value or value.startswith("/") or "\\" in value
            or any(part in ("", ".", "..") for part in value.rstrip("/").split("/"))):
        raise Problem(f"{what}: a repository path with no `..`, such as lib/python/kafka_adapter.py or verification/projects/apache/kafka/assets/: {value!r}")
    return value.rstrip("/")


def overlap(a: list[str], b: list[str]) -> list[tuple[str, str]]:
    """The pairs of declared write scopes that name the same file or one inside the other."""
    return [(x, y) for x in a for y in b if x == y or x.startswith(y + "/") or y.startswith(x + "/")]


def narrows(view) -> bool:
    """Whether VIEW (a declaration's, or the copy a member's entry holds) narrows its worker's checkout: only when it
    asks to (`"narrow": true`). Until 2026-12-06 every view but the ordinary one did. The six cases that ran so (the
    concurrency library's, all `assisted-assets`) met four kinds of failure in it (a reused setup's record could not
    be written from the narrowed checkout, files that landed after the sparse checkout was made were missing from
    disk, a case was refused by its view's pinned digest, and asset lists grew to 69 files), and no result depended
    on what was hidden: no blind arm ran and no pair formed (in-the-loop-forked-proving-sessions, item 8). The part
    that worked, naming a case's hints and earlier report, needs no narrowing. The narrowing itself (worker_view.py)
    stays as it is, for a view that asks and for an assembly line later.

    One view that asks is not applied: the copy on the entry of a case of a forked proving session says so
    (`notApplied`, round_handoff.bind), since the fork wins over the view and the case works in its session's whole
    checkout. A declaration's own view never holds that field."""
    return bool((view or {}).get("narrow")) and not (view or {}).get("notApplied")


def normalized_view(name: str, view) -> dict:
    """One view of a declaration: what a worker under it is given of this repository's earlier work on the upstream
    project, beyond its own pull request. Any view may name `assets`, each one file with its digest and its role: a
    case's comparison names its hints and its previous report from them (worker_view.inputs). `ordinary` is the line
    as it stands, with what it names in place of what would be discovered; `blind` and `assisted-assets` are given
    exactly what they name, and name the `snapshot` they are frozen at. A view hides nothing of the checkout unless it
    asks to (`narrow: true`, for `blind` and `assisted-assets`; `narrows`), and in the one form `narrow` is there only
    when it is true, so that a declaration from before it existed keeps its digest. `fork`, which would have started
    the worker from a named session, is read in a record and refused in a new declaration (`declared`)."""
    if not KEY.fullmatch(name or ""):
        raise Problem(f"a view's name is 1 to 48 lowercase letters, digits and hyphens: {name!r}")
    if not isinstance(view, dict):
        raise Problem(f"the view {name} is a table with its `mode`")
    mode = view.get("mode")
    if mode not in MODES:
        raise Problem(f"the view {name}: `mode` is one of {', '.join(DECLARABLE)}, not {mode!r}")
    unknown = set(view) - {"mode", "snapshot", "assets", "narrow", "forkOf", "admissible", "fallback", "note", "name", "sha256"}   # the last two are derived
    if unknown:
        raise Problem(f"the view {name} has no field {', '.join(sorted(unknown))}")
    if mode != "fork" and any(view.get(k) is not None for k in ("forkOf", "admissible", "fallback")):
        raise Problem(f"the view {name} is `{mode}`: `forkOf`, `admissible` and `fallback` belong to a `fork` view, which a "
                      f"record may name and a new declaration may not. {FORK_IS_A_SETTING}")
    narrow = view.get("narrow")
    if narrow is not None and not isinstance(narrow, bool):
        raise Problem(f"the view {name}: `narrow` is true or false, not {narrow!r}")
    if narrow and mode not in NARROWING:
        raise Problem(f"the view {name} is `{mode}`" + (", the line as it stands: it hides nothing, and cannot narrow its worker's "
                      "checkout" if mode == "ordinary" else ": it cannot narrow its worker's checkout")
                      + f" (`narrow` belongs to a view that is {' or '.join(f'`{m}`' for m in NARROWING)})")
    if view.get("assets") is not None and not isinstance(view["assets"], list):
        raise Problem(f"the view {name}: `assets` is a list")
    out = {"name": name, "mode": mode}
    if view.get("snapshot") is not None:
        if not SHA.fullmatch(str(view["snapshot"])):
            raise Problem(f"the view {name}: `snapshot` is the full commit the assets were frozen at")
        out["snapshot"] = view["snapshot"]
    assets = []
    for row in view.get("assets") or []:
        if not isinstance(row, dict) or not SHA256.fullmatch(str(row.get("sha256") or "")):
            raise Problem(f"the view {name}: each asset is {{\"path\": ..., \"sha256\": ...}} with the file's full digest")
        assets.append({"path": _path_scope(row.get("path"), f"the view {name}, an asset's path"), "sha256": row["sha256"],
                       **({"role": str(row["role"])} if row.get("role") else {})})
    if len({a["path"] for a in assets}) != len(assets):
        raise Problem(f"the view {name} names an asset twice")
    if mode == "ordinary":
        # Since 2026-12-06 the ordinary view may name assets too. It is frozen at no commit, and in its one form the
        # list is there only when it names something: the line as it stands (LINE_VIEW) keeps its digest.
        if "snapshot" in out:
            raise Problem(f"the view {name} is `ordinary`, the line as it stands: it is frozen at no commit (`snapshot` belongs to a "
                          f"view that is `blind` or `assisted-assets`). The assets it names need none")
        if assets:
            out["assets"] = sorted(assets, key=lambda a: a["path"])
    if mode in NARROWING:
        if "snapshot" not in out:
            raise Problem(f"the view {name} is `{mode}`: it names the commit its worker's view of this repository's records is "
                          f"frozen at (`snapshot`). What was recorded since is other work's, and is hidden, when the view narrows "
                          f"(`narrow: true`), unless the view lists it")
        out["assets"] = sorted(assets, key=lambda a: a["path"])
        if narrow:
            out["narrow"] = True
    if mode == "fork":
        if not isinstance(view.get("forkOf"), str) or not view["forkOf"]:
            raise Problem(f"the view {name} is `fork`: it names the session it forks (`forkOf`)")
        if not view.get("admissible"):
            raise Problem(f"the view {name} forks the session {view['forkOf']}: say why its inherited context is admissible "
                          f"(`admissible`). A fork of an evaluator who knows the case's answers is not an asset-only arm")
        out.update(forkOf=view["forkOf"], admissible=str(view["admissible"]),
                   fallback=str(view.get("fallback") or "blocker"))
        if out["fallback"] not in ("blocker", "fresh"):
            raise Problem(f"the view {name}: `fallback` is `blocker` (no fork, no run) or `fresh` (a fresh session, recorded as such)")
        out["assets"] = sorted(assets, key=lambda a: a["path"])
    if view.get("note"):
        out["note"] = str(view["note"])
    out["sha256"] = digest(out)
    return out


def normalized(document) -> dict:
    """A declaration in its one form, with its plan digest, or Problem saying exactly what is wrong with it."""
    if not isinstance(document, dict):
        raise Problem("a round's declaration is a JSON object")
    if document.get("schema") not in (None, DECLARATION):
        raise Problem(f"a round's declaration has the schema {DECLARATION}, not {document.get('schema')!r}")
    unknown = set(document) - {"schema", "parent", "family", "round", "phase", "amends", "requires", "decision", "accepts", "policy",
                               "views", "positions", "planSha256", "exclusive", "settings"}
    if unknown:
        raise Problem(f"a round's declaration has no field {', '.join(sorted(unknown))}")
    parent, round_ = document.get("parent"), _round_id(document.get("round"))
    if not isinstance(parent, str) or not KEY.fullmatch(parent):
        raise Problem("`parent` names the queue entry of the brief that declares the round")
    if not ROUND.fullmatch(round_):
        raise Problem(f"`round` is the round's id, 1 to 32 lowercase letters, digits and hyphens: {document.get('round')!r}")
    decision = document.get("decision")
    if not isinstance(decision, str) or not decision.strip():
        raise Problem("`decision` says what the parent expects to decide when the round is back: the watcher and the next "
                      "phase read it")
    family = document.get("family")
    if family is not None and (not isinstance(family, str) or not KEY.fullmatch(family)):
        raise Problem(f"`family` is a family's name: {family!r}")
    views = {LINE_VIEW: normalized_view(LINE_VIEW, {"mode": "ordinary"})}
    given = document.get("views") or {}
    if not isinstance(given, dict):
        raise Problem("`views` is a table of the views the round's members name")
    for name, view in given.items():
        if name == LINE_VIEW:
            if normalized_view(name, view) != views[LINE_VIEW]:   # a declaration in its one form names it, as it is
                raise Problem(f"the view `{LINE_VIEW}` is the line as it stands, and is not declared otherwise")
            continue
        views[name] = normalized_view(name, view)
    requires = []
    if not isinstance(document.get("requires") or [], list):
        raise Problem("`requires` is a list of earlier rounds of the same parent")
    for row in document.get("requires") or []:
        row = {"round": row} if isinstance(row, (str, int)) and not isinstance(row, bool) else row
        if not isinstance(row, dict) or not ROUND.fullmatch(_round_id(row.get("round"))) or row.get("state", "sealed") != "sealed":
            raise Problem("`requires` lists earlier rounds of the same parent that must be sealed first, as {\"round\": ID}")
        requires.append({"round": _round_id(row["round"]), "state": "sealed"})
    if any(r["round"] == round_ for r in requires):
        raise Problem("a round cannot require itself")
    policy = document.get("policy") or {}
    if not isinstance(policy, dict) or set(policy) - {"budget"} or policy.get("budget", "park") not in ("park", "seal"):
        raise Problem("`policy` may say what becomes of the positions that no longer fit the budget: {\"budget\": \"park\"} (they "
                      "wait, with the family; the default) or {\"budget\": \"seal\"} (they are recorded as budget-stopped and "
                      "the round returns)")
    round_settings = checked_settings(document.get("settings"), "the round")
    rows = document.get("positions")
    if not isinstance(rows, list) or not rows:
        raise Problem("`positions` lists the round's positions, in order: a round is finite and has at least one")
    positions, slots, questions = [], set(), set()
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise Problem(f"position {i} is a table")
        unknown = set(row) - {"position", "case", "url", "revisions", "workType", "writes", "after", "members", "producer", "note", "settings", "mergeIntake"}
        if unknown:
            raise Problem(f"position {i} has no field {', '.join(sorted(unknown))}")
        key = row.get("position")
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise Problem(f"position {i}: `position` is its name within the round, 1 to 48 lowercase letters, digits and hyphens")
        if any(p["position"] == key for p in positions):
            raise Problem(f"the position {key} is declared twice")
        url = url_of(row.get("url") or row.get("case"))
        if row.get("url") and row.get("case") and url_of(row["case"]) != url:
            raise Problem(f"position {key} names two pull requests (`url`: {row['url']}, `case`: {row['case']}): one of the two fields is enough")
        if row.get("producer", "assembly-line") != "assembly-line":
            raise Problem(f"position {key}: a round's reviews are produced by the line (`producer: assembly-line`). A review "
                          f"that exists already is an `observe` member")
        pins = row.get("revisions")
        if pins is not None and (not isinstance(pins, dict) or set(pins) != {"parent", "fix"} or not all(SHA.fullmatch(str(v)) for v in pins.values())):
            raise Problem(f"position {key}: `revisions` pins both full commits, {{\"parent\": SHA, \"fix\": SHA}}")
        if "mergeIntake" in row:
            from merge_intake import checked_link
            try:
                checked_link(row["mergeIntake"])
                if not pins:
                    raise ValueError("a merge-intake position needs both pins")
            except (TypeError, ValueError) as exc:
                raise Problem(f"position {key}: {exc}") from exc
        work = row.get("workType", "proof-case")
        if work not in WORK_TYPES:
            raise Problem(f"position {key}: `workType` is one of {', '.join(WORK_TYPES)}, not {work!r}")
        if not isinstance(row.get("writes") or [], list):
            raise Problem(f"position {key}: `writes` is a list of repository paths, such as [\"lib/python/kafka_adapter.py\"]")
        writes = sorted({_path_scope(w, f"position {key}, `writes`") for w in row.get("writes") or []})
        if work == "shared-change" and not writes:
            raise Problem(f"position {key} is a shared change: it names the shared resource it writes (`writes`), so that one "
                          f"writer at a time is admitted for it")
        after = row.get("after") or []
        if not isinstance(after, list) or not all(isinstance(a, str) for a in after):
            raise Problem(f"position {key}: `after` lists the positions of this round that must have settled first")
        members = row.get("members") or [{}]
        if not isinstance(members, list) or not all(isinstance(m, dict) for m in members):
            raise Problem(f"position {key}: `members` lists its memberships (one, or one an arm)")
        out = []
        for m in members:
            unknown = set(m) - {"assessment", "arm", "mode", "session", "view", "operation", "attempt", "of", "reason", "changedInputs",
                                "repairInformed", "review", "commit", "origin", "slot"}   # `slot` is derived
            if unknown:
                raise Problem(f"position {key}: a member has no field {', '.join(sorted(unknown))}")
            assessment = m.get("assessment")
            if assessment is not None and (not isinstance(assessment, str) or not KEY.fullmatch(assessment)):
                raise Problem(f"position {key}: an assessment key is 1 to 48 lowercase letters, digits and hyphens: {assessment!r}")
            operation = m.get("operation", "delegate")
            if operation not in OPERATIONS:
                raise Problem(f"position {key}: `operation` is `delegate` (the line produces the review) or `observe` (a landed "
                              f"review is taken as an input, and nothing runs), not {operation!r}")
            view = m.get("view", LINE_VIEW)
            if view not in views:
                raise Problem(f"position {key}: the view {view!r} is not declared in `views` ({', '.join(views)})")
            mode = m.get("mode", views[view]["mode"])
            if mode != views[view]["mode"]:
                raise Problem(f"position {key}: the member asks for the mode {mode} under the view {view}, which is {views[view]['mode']}")
            session = m.get("session", "fork" if mode == "fork" else "fresh")
            if session not in ("fresh", "fork") or (session == "fork") != (mode == "fork"):
                raise Problem(f"position {key}: a {mode} member works in a {'forked' if mode == 'fork' else 'fresh'} session "
                              f"(`session: {'fork' if mode == 'fork' else 'fresh'}`), not {session!r}. {FORK_IS_A_SETTING}")
            attempt = m.get("attempt", "first")
            if attempt not in ("first", "reassessment"):
                raise Problem(f"position {key}: `attempt` is `first` or `reassessment`")
            if m.get("slot") not in (None, slot_of(key, assessment)):
                raise Problem(f"position {key}: a member's slot is derived from its position and assessment ({slot_of(key, assessment)}), "
                              f"and is not declared otherwise ({m['slot']!r})")
            if m.get("arm") is not None and (not isinstance(m["arm"], str) or not m["arm"].strip()):
                raise Problem(f"position {key}: `arm` is the arm's name")
            member = {"slot": slot_of(key, assessment), "assessment": assessment, "arm": str(m.get("arm") or (assessment or "single")),
                      "operation": operation, "attempt": attempt, "mode": mode, "session": session, "view": view}
            if any(other["arm"] == member["arm"] for other in out):
                raise Problem(f"position {key}: two members are the arm {member['arm']}: each arm of a position has a name of its own")
            if attempt == "reassessment":
                of = m.get("of")
                if (not isinstance(of, dict) or not ROUND.fullmatch(_round_id(of.get("round"))) or not isinstance(of.get("slot"), str)
                        or not assessment or not isinstance(m.get("reason"), str) or not m["reason"].strip()):
                    raise Problem(f"position {key}: a reassessment has an assessment key of its own, names the first attempt "
                                  f"(`of`: {{\"round\": ID, \"slot\": SLOT}}) and says why it is repeated (`reason`)")
                changed = m.get("changedInputs", [])
                if not isinstance(changed, list) or not all(isinstance(x, str) and x.strip() for x in changed):
                    raise Problem(f"position {key}: `changedInputs` is a list of what differs from the first attempt, each as text")
                if not isinstance(m.get("repairInformed", False), bool):
                    raise Problem(f"position {key}: `repairInformed` is true or false")
                member.update(of={"round": _round_id(of["round"]), "slot": of["slot"]}, reason=m["reason"].strip(),
                              changedInputs=list(changed), repairInformed=bool(m.get("repairInformed")))
                if member["repairInformed"] and mode == "blind":
                    raise Problem(f"position {key}: a rerun that knows of a repair is assisted, and is labelled so: it cannot be `blind`")
            elif any(k in m for k in ("of", "reason", "changedInputs", "repairInformed")):
                raise Problem(f"position {key}: `of`, `reason`, `changedInputs` and `repairInformed` belong to a reassessment")
            if operation == "observe":
                if not isinstance(m.get("review"), str) or not SHA.fullmatch(str(m.get("commit") or "")):
                    raise Problem(f"position {key}: an observed member names the landed review it takes (`review`: its "
                                  f"review.json's path) and the full commit it was read at (`commit`)")
                member.update(review=_path_scope(m["review"], f"position {key}, `review`"), commit=m["commit"],
                              **({"origin": str(m["origin"])} if m.get("origin") else {}))
            elif any(k in m for k in ("review", "commit", "origin")):
                raise Problem(f"position {key}: `review`, `commit` and `origin` belong to an observed member")
            if member["slot"] in slots:
                raise Problem(f"the slot {member['slot']} is declared twice: two arms of one position have assessment keys of their own")
            if (url, assessment) in questions:
                raise Problem(f"{url} is declared twice under the assessment {assessment or 'original'}: two memberships of one "
                              f"pull request have distinct assessments, workspaces and outputs")
            slots.add(member["slot"])
            questions.add((url, assessment))
            out.append(member)
        own_settings = checked_settings(row.get("settings"), f"position {key}")
        shared = merged_settings(round_settings, own_settings).get("domain", {}).get("session", "fresh")
        if shared != "fresh" and any(m["mode"] == "blind" for m in out):
            raise Problem(f"position {key}: a case that shares a proving session (`domain.session: {shared}`) is assisted, and is "
                          f"labelled so: it cannot be `blind`. A blind member works in a session of its own")
        narrowed = next((m for m in out if narrows(views[m["view"]])), None)
        if shared not in ("fresh", PARENT_FORK) and narrowed:
            # A proving session has one checkout and remembers every case it worked: a view that hides part of the
            # line can be given to neither. Until 2026-12-06 only `blind` was refused, and then every view but the
            # ordinary one, while all of them narrowed. A view narrows only when it asks to now (`narrows`), and a
            # member under one that does not may share a session, as a member under the line as it stands may.
            # A forked session (`parent-fork`) is not refused here: the fork wins, the case works in the session's
            # whole checkout, and its receipt says the view was not applied (round_handoff.fork_over_view).
            raise Problem(f"position {key}: the member {narrowed['arm']} works under the view {narrowed['view']}, which is "
                          f"`{narrowed['mode']}` and narrows its checkout (`narrow`), and a case that shares a proving session "
                          f"(`domain.session: {shared}`) works in the session's one checkout, which is not narrowed to a view. Give "
                          f"the position a session of its own (`\"settings\": {{\"domain\": {{\"session\": \"fresh\"}}}}`), or leave "
                          f"`narrow` out of the view")
        if len(out) > 1 and any(m["assessment"] is None for m in out) and any(narrows(views[m["view"]]) for m in out):
            raise Problem(f"position {key}: two arms under declared views each have an assessment key of their own. An arm with "
                          f"none works in the pair's own folder, so the other works inside the other's folder and cannot be hidden from it")
        positions.append({"position": key, "url": url, **({"revisions": {"parent": pins["parent"], "fix": pins["fix"]}} if pins else {}),
                          "workType": work, "writes": writes, "after": list(dict.fromkeys(after)), "members": out,
                          **({"mergeIntake": row["mergeIntake"]} if "mergeIntake" in row else {}),
                          **({"settings": own_settings} if own_settings else {}),
                          **({"note": str(row["note"])} if row.get("note") else {})})
    names = {p["position"] for p in positions}
    for p in positions:
        for a in p["after"]:
            if a not in names:
                raise Problem(f"position {p['position']} comes after {a}, which this round does not declare")
    order, seen = [], set()

    def visit(name, trail=()):
        if name in trail:
            raise Problem(f"the positions' order has a cycle: {' -> '.join((*trail[trail.index(name):], name))}")
        if name in seen:
            return
        for a in next(p for p in positions if p["position"] == name)["after"]:
            visit(a, (*trail, name))
        seen.add(name)
        order.append(name)
    for p in positions:
        visit(p["position"])
    exclusive = document.get("exclusive")
    if exclusive is not None and (not isinstance(exclusive, dict) or set(exclusive) != {"through"} or not ROUND.fullmatch(_round_id(exclusive.get("through")))):
        raise Problem("`exclusive` names the later round through which no other product family lands in between: {\"through\": ROUND}")
    phase, amends, accepts = document.get("phase"), document.get("amends"), document.get("accepts")
    if phase is not None and (isinstance(phase, bool) or not isinstance(phase, int) or phase < 0):
        raise Problem(f"`phase` is the number of the parent's phase that declares the round, a whole number: {phase!r}")
    if amends is not None and not ROUND.fullmatch(_round_id(amends)):
        raise Problem(f"`amends` names the round of this parent that this one amends, by its id: {amends!r}")
    if accepts is not None and (not isinstance(accepts, str) or not accepts.strip()):
        raise Problem(f"`accepts` says who may accept the round's results, in words (the default is `parent`): {accepts!r}")
    out = {"schema": DECLARATION, "parent": parent, **({"family": family} if family else {}), "round": round_,
           **({"phase": phase} if phase is not None else {}),
           **({"amends": _round_id(amends)} if amends is not None else {}),
           "requires": requires, "decision": decision.strip(), "accepts": (accepts or "parent").strip(),
           "policy": {"budget": policy.get("budget", "park")},
           "views": {name: view for name, view in sorted(views.items()) if name == LINE_VIEW or any(
               m["view"] == name for p in positions for m in p["members"])},
           **({"exclusive": {"through": _round_id(exclusive["through"])}} if exclusive else {}),
           **({"settings": round_settings} if round_settings else {}),
           "positions": positions}
    if out.get("amends") == round_:
        raise Problem("a round cannot amend itself: an amendment is a round of its own")
    unused = sorted(set(given) - set(out["views"]) - {LINE_VIEW})
    if unused:
        raise Problem(f"the view{'s' if len(unused) > 1 else ''} {', '.join(unused)} {'are' if len(unused) > 1 else 'is'} declared and no member names "
                      f"{'them' if len(unused) > 1 else 'it'}")
    out["planSha256"] = digest(out)
    if document.get("planSha256") not in (None, out["planSha256"]):
        raise Problem(f"the declaration's planSha256 ({document['planSha256'][:12]}) is not the digest of its plan "
                      f"({out['planSha256'][:12]}): it was changed after it was sealed")
    return out


def declared(document) -> dict:
    """A declaration as one is made now (`brief_queue.py delegate`, `rounds.py check`): in its one form (`normalized`),
    and refused when it names what a new declaration no longer may, the `fork` view mode. What is on record is read
    with `normalized`, which reads that mode as before."""
    views = document.get("views") if isinstance(document, dict) else None
    forks = sorted(str(name) for name, view in (views.items() if isinstance(views, dict) else ()) if isinstance(view, dict) and view.get("mode") == "fork")
    if forks:
        raise Problem(f"the view{'s' if len(forks) > 1 else ''} {', '.join(forks)} {'are' if len(forks) > 1 else 'is'} `fork`, a mode that was "
                      f"never built and that a new declaration does not name (a view's `mode` is one of {', '.join(DECLARABLE)}). "
                      f"{FORK_IS_A_SETTING}")
    return normalized(document)


def memberships(declaration: dict) -> list[dict]:
    """Every membership of a declaration, in the declared order: one row a slot."""
    return [{"position": p["position"], "url": p["url"], "revisions": p.get("revisions"), "workType": p["workType"],
             "writes": p["writes"], "after": p["after"], **({"mergeIntake": p["mergeIntake"]} if "mergeIntake" in p else {}),
             **({"settings": both} if (both := merged_settings(declaration.get("settings"), p.get("settings"))) else {}), **m}
            for p in declaration["positions"] for m in p["members"]]


def differs(old: dict, new: dict) -> list[str]:
    """Where two declarations of one round differ, in words: for the refusal of a changed sealed manifest."""
    out = []
    for key in ("parent", "family", "phase", "amends", "requires", "decision", "accepts", "policy", "exclusive", "settings"):
        if old.get(key) != new.get(key):
            out.append(f"`{key}`")
    a, b = {m["slot"]: m for m in memberships(old)}, {m["slot"]: m for m in memberships(new)}
    out += [f"the slot {slot} is gone" for slot in a if slot not in b]
    out += [f"the slot {slot} is new" for slot in b if slot not in a]
    for slot in a:
        if slot in b and a[slot] != b[slot]:
            fields = sorted(k for k in {*a[slot], *b[slot]} if a[slot].get(k) != b[slot].get(k))
            out.append(f"the slot {slot} changed its {', '.join(fields)}")
    if [m["slot"] for m in memberships(old)] != [m["slot"] for m in memberships(new)] and not out:
        out.append("the order of the positions")
    for name in sorted({*old.get("views", {}), *new.get("views", {})}):
        if old.get("views", {}).get(name) != new.get("views", {}).get(name):
            out.append(f"the view {name}")
    return out


def read_declaration(root: Path, parent: str, round_: str, show=None) -> dict | None:
    """The declaration on file, checked against its own digest; with SHOW (path -> bytes or None) as a commit holds it."""
    path = folder(parent, round_) / "declaration.json"
    raw = show(str(path)) if show else ((root / path).read_bytes() if (root / path).is_file() else None)
    if raw is None:
        return None
    try:
        return normalized(json.loads(raw))
    except ValueError as exc:
        raise Problem(f"{path} cannot be read as a round's declaration: {exc}") from None


def write_declaration(root: Path, declaration: dict) -> str:
    path = folder(declaration["parent"], declaration["round"]) / "declaration.json"
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(declaration, indent=1, ensure_ascii=False) + "\n"
    if not target.is_file() or target.read_text() != text:
        partial = target.with_name(f".{target.name}.partial")
        partial.write_text(text)
        partial.replace(target)
    return str(path)


# -- the parent's side of the queue's record

def rounds_of(entry: dict) -> dict:
    return queue_state.rounds_of(entry)


def unreleased(data: dict, entry: dict) -> tuple[str, str] | None:
    """(parent, round) when ENTRY is the case of a membership whose round's release has not finished: not every
    membership has its entry and its record on the line yet. Nothing of such a round starts: a release that failed
    half way has released no case (round_handoff.release finishes it, or says why it cannot)."""
    member = entry.get("member") or {}
    parent = next((e for e in [*data.get("entries", []), *(data.get("deadLetter") or [])] if e.get("name") == member.get("parent")), None)
    state = ((parent or {}).get("rounds") or {}).get(member.get("round")) or {}
    if state.get("state") != "released" or state.get("membersOnLine"):
        return None
    return parent["name"], member["round"]


def phase_number(entry: dict) -> int:
    """The parent's phase now under way or next to start: its landed evaluator phases, counted from 0."""
    return len(entry.get("phases") or [])


def stage(data: dict, entry: dict, declaration: dict, *, by: str, at: str, run: str | None, path: str) -> dict:
    """Stage a declaration durably for its parent: nothing of it is released until the parent's phase has landed with
    it. The same declaration staged again is the same staging. One that differs is taken in its place while nothing
    is released, and refused, with what differs, once the round is released: its plan is sealed then."""
    name, round_ = entry["name"], declaration["round"]
    if entry.get("project"):
        raise Problem(f"{name} is a Proof Workflow case: a round is declared by a brief")
    if entry.get("state") in ("done", "removed"):
        raise Problem(f"{name} is {entry['state']}: a round is declared by a brief that is at work")
    known = rounds_of(entry).get(round_)
    if known:
        if known["planSha256"] == declaration["planSha256"]:
            return {"staged": False, "round": round_, "planSha256": known["planSha256"], "state": known["state"],
                    "note": "this declaration is on record already: nothing changed"}
        raise Problem(f"round {round_} of {name} is {known['state']} with the plan {known['planSha256'][:12]}, and this declaration "
                      f"is another ({declaration['planSha256'][:12]}): a sealed plan is not changed. Declare the change as a "
                      f"round of its own that names this one (`amends: {round_}`); the earlier positions stay as they are")
    waits = entry.get("awaiting")
    if waits:
        raise Problem(f"{name} waits for its round {waits['round']}: the next round is declared when that one is back")
    for need in declaration["requires"]:
        if need["round"] not in rounds_of(entry):
            raise Problem(f"round {round_} requires round {need['round']} of {name}, which is not on record")
    if declaration.get("amends") and declaration["amends"] not in rounds_of(entry):
        raise Problem(f"round {round_} amends round {declaration['amends']} of {name}, which is not on record")
    if declaration.get("phase") is not None and declaration["phase"] != phase_number(entry):
        raise Problem(f"the declaration says it is made in phase {declaration['phase']} of {name}, and the queue has it in phase "
                      f"{phase_number(entry)}")
    before = entry.get("staged")
    queue_state.update_entry(entry, staged={"round": round_, "planSha256": declaration["planSha256"], "declaration": path, "by": by, "at": at,
                       "run": run, "phase": phase_number(entry), "positions": len(declaration["positions"]),
                       "members": len(memberships(declaration)), "decision": declaration["decision"]})
    return {"staged": True, "round": round_, "planSha256": declaration["planSha256"],
            **({"replaces": before["planSha256"]} if before and before["planSha256"] != declaration["planSha256"] else {})}


def release_plan(declaration: dict, existing: dict[str, dict]) -> list[dict]:
    """What releasing a round still has to do: the memberships with no queue entry bound to them yet. EXISTING maps a
    slot to the entry that names it (`member`). A second call after a partial release finishes the same release."""
    return [m for m in memberships(declaration) if m["slot"] not in existing]


def bound(data_entries: list[dict], parent: str, round_: str) -> dict[str, dict]:
    """The queue's entries that are members of this round, by slot, wherever they are (queue, dead-letter list)."""
    return {e["member"]["slot"]: e for e in data_entries
            if (e.get("member") or {}).get("parent") == parent and e["member"].get("round") == round_}


def membership_record(declaration: dict, member: dict, entry: dict | None, *, family: str, admitted: dict, outcome: dict | None = None) -> dict:
    view = declaration["views"][member["view"]]
    return {"schema": MEMBERSHIP, "family": family, "parent": declaration["parent"], "round": declaration["round"],
            **({"proofMode": member["proofMode"]} if member.get("proofMode") in ("two-pr-fork", "single-parent") else {}),
            "planSha256": declaration["planSha256"], "position": member["position"], "slot": member["slot"], "url": member["url"],
            "pinned": member.get("revisions"), "assessment": member["assessment"], "arm": member["arm"],
            **({"mergeIntake": member["mergeIntake"]} if "mergeIntake" in member else {}),
            "attempt": member["attempt"], **({k: member[k] for k in ("of", "reason", "changedInputs", "repairInformed") if k in member}),
            # A rerun that knows of a repair is an assisted one, whatever its view is called, and is never read as a blind arm.
            # So is a case that shares a proving session: the session knows the cases it worked before.
            **({"label": "assisted"} if member.get("repairInformed") or ((entry or {}).get("member") or {}).get("proving") else {}),
            **({"provingSession": entry["member"]["proving"]} if ((entry or {}).get("member") or {}).get("proving") else {}),
            # A case of a forked proving session: which life its fork has (what it was forked from is known when its
            # turn starts, and is in the round's receipt: `outcome.effective.fork`).
            **({"forkLife": entry["member"]["fork"].get("life")} if ((entry or {}).get("member") or {}).get("fork") else {}),
            **({"settings": member["settings"]} if member.get("settings") else {}),
            "operation": member["operation"], "workType": member["workType"], "writes": member["writes"], "after": member["after"],
            "requested": {"mode": member["mode"], "session": member["session"], "view": member["view"], "viewSha256": view["sha256"]},
            "view": view, "entry": entry.get("name") if entry else (member.get("existingIntake") or {}).get("entry"),
            "case": entry.get("project") if entry else (member.get("existingIntake") or {}).get("case"),
            **({"existingIntake": member["existingIntake"]} if member.get("existingIntake") else {}),
            **({"origin": {k: member[k] for k in ("review", "commit", "origin") if k in member}} if member["operation"] == "observe" else {}),
            "admitted": admitted, **({"refused": outcome} if outcome else {})}


# -- settlement

def outcome_of(member_record: dict, entry: dict | None, where: str | None, facts) -> dict:
    """Where one membership stands. ENTRY is its queue entry (None when none was made), WHERE the list it is in
    (`entries`, `deadLetter`), and FACTS answers what only the queue and the line know: `reported(entry)` (the landed
    report of the very same question, {"review", "commit"} or None), `observed(record)` (the same for an observed
    member's named review) and `stopped(entry)` (a budget stop on record for it, or None)."""
    if member_record.get("refused"):
        return {"state": "refused", **member_record["refused"]}
    if linked := member_record.get("existingIntake"):
        seen = linked.get("publication") or facts.reported({"project": linked["case"]})
        if expected := linked.get("sourceReviewSha256"):
            if not seen:
                return {"state": "pending", "why": "the source handoff awaits its landed review", "entry": linked["entry"]}
            if seen.get("reviewSha256") != expected:
                return {"state": "blocked", "why": "the landed source review differs from the completed handoff", "entry": linked["entry"]}
            return {"state": "reported", "evidence": seen, "entry": linked["entry"], "newStarts": 0,
                    "note": "the manual submission published this wave's pinned-source assessment with zero paid starts"}
        if seen:
            return {"state": "observed", "evidence": seen, "note": "linked the original manual submission with zero new starts"}
        return {"state": "blocked", "why": "the existing manual submission still owns this comparison",
                "entry": linked["entry"], "next": "follow its publication in the project view", "newStarts": 0}
    if member_record["operation"] == "observe":
        seen = facts.observed(member_record)
        if seen:
            return {"state": "observed", "evidence": seen, "note": "a landed review taken as an input: nothing ran for this round"}
        looked = getattr(facts, "missing", None)
        return {"state": "refused", "why": (looked(member_record) if looked else None)
                or "the review it observes is not on the landed line as named, reported for this question"}
    if entry is None:
        return {"state": "pending", "why": "no queue entry is bound to it yet: its release has not finished"}
    held = ((entry.get("deadLetter") or {}).get("blocker") or {}) if where == "deadLetter" else {}
    if held.get("kind") == "policy":
        # Before anything else that is on record for it: a member the budget stopped earlier, which went on when the
        # limit allowed and was then stopped by a provider's filter, is held by policy, and goes on no more.
        said = POLICIES.get(held.get("policy")) or f"held by policy ({held.get('policy')})"
        return {"state": "held-by-policy", "entry": entry["name"], "policy": held.get("policy"), "stage": held.get("stage"),
                "why": f"{said}: {held.get('why') or 'no reason was given'}", "note": POLICY_NOTE,
                **({"given": held["given"]} if held.get("given") else {})}
    if stop := facts.stopped(entry):
        return {"state": "budget-stopped", "why": stop, "entry": entry["name"],
                "note": ("it had not begun, and left the queue" if entry.get("state") == "removed" else
                         "it had begun: what it landed stays, and it goes on as an ordinary case of its family when the budget allows, "
                         "outside this round's seal")}
    if entry.get("state") == "removed":
        return {"state": "withdrawn", "why": entry.get("disposition") or "its entry was removed from the queue", "entry": entry["name"]}
    if entry.get("state") == "done":
        landed = facts.reported(entry)
        if landed:
            return {"state": "reported", "evidence": landed, "entry": entry["name"],
                    "note": "reported; a reported review may still hold open proof obligations"}
        return {"state": "pending", "entry": entry["name"],
                "why": "its entry is done and its review is not on the landed line as reported for this question"}
    if where == "deadLetter":
        mark = entry.get("deadLetter") or {}
        blocker = mark.get("blocker") or {}
        return {"state": "blocked", "entry": entry["name"], "blocker": blocker.get("kind"), "stage": blocker.get("stage"),
                "why": blocker.get("why") or "set aside in the dead-letter list",
                **({"held": mark["hold"]} if mark.get("hold") else {})}
    return {"state": "pending", "entry": entry["name"], "why": f"its entry is {entry.get('state')}"}


def settled(outcomes: list[dict]) -> bool:
    return all(o["state"] in TERMINAL for o in outcomes)


def held_against(found: list | None) -> list:
    """The exposures that count against a member: all but a single matching line, which may be a coincidence and is
    listed for the evaluator to judge."""
    return [x for x in found or [] if x.get("kind") not in ("single line", "quoted lines")]


def pairs(declaration: dict, outcomes: dict[str, dict], exposures: dict[str, list]) -> list[dict]:
    """Each position with more than one arm: whether its arms are a pair (each reported, none exposed, under one
    tool revision), and when not, why. An unpaired or exposed position stays in the denominator. An arm under a
    declared view that did not narrow was shown the whole line by its own view, which is no exposure and unpairs
    nothing: the row names the arms whose checkout was not narrowed throughout (`notNarrowed`), so that a pair of a
    `blind` arm and an assisted one is not read as two arms that were kept apart (since 2026-12-06; a receipt from
    before has no such field)."""
    rows = []
    for p in declaration["positions"]:
        if len(p["members"]) < 2:
            continue
        why = []
        for m in p["members"]:
            o = outcomes[m["slot"]]
            if o["state"] != "reported":
                why.append(f"{m['arm']} is {o['state']}" + (f" ({o['why']})" if o.get("why") else ""))
            held = held_against(exposures.get(m["slot"]))
            if held:
                why.append(f"{m['arm']} is exposed ({'; '.join(sorted({x['route'] for x in held}))})")
        tools = {m["arm"]: (outcomes[m["slot"]].get("effective") or {}).get("toolRevision") for m in p["members"]}
        if len({t for t in tools.values() if t}) > 1:
            why.append("the arms ran under different tool revisions (" + ", ".join(f"{arm}: {str(t)[:12]}" for arm, t in tools.items()) + "): "
                       "a tool change between two paired arms is an exposure")
        whole = [m["arm"] for m in p["members"] if (outcomes[m["slot"]].get("effective") or {}).get("checkout") not in (None, NARROWED)]
        rows.append({"position": p["position"], "url": p["url"], "arms": [m["arm"] for m in p["members"]],
                     "paired": not why, **({"unpaired": why} if why else {}), **({"notNarrowed": whole} if whole else {})})
    return rows


def seal_of(declaration: dict, outcomes: dict[str, dict]) -> str:
    """The seal's digest: the plan and each slot's outcome with its evidence, in the declared order."""
    rows = [[m["slot"], outcomes[m["slot"]]["state"], outcomes[m["slot"]].get("evidence"), outcomes[m["slot"]].get("why")]
            for m in memberships(declaration)]
    return digest({"planSha256": declaration["planSha256"], "outcomes": rows})


def results(declaration: dict, records: dict[str, dict], outcomes: dict[str, dict], *, family: str, at: str, line: str | None,
            exposures: dict[str, list] | None = None, costs: dict | None = None, waited: dict | None = None) -> dict:
    """The results receipt of a settled round."""
    exposures = exposures or {}
    if not settled(list(outcomes.values())):
        raise Problem("a round is sealed when every member has a landed report or a terminal disposition")
    rows = []
    for m in memberships(declaration):
        o = outcomes[m["slot"]]
        rows.append({"position": m["position"], "slot": m["slot"], "url": m["url"], "assessment": m["assessment"], "arm": m["arm"],
                     "attempt": m["attempt"], "operation": m["operation"], "workType": m["workType"],
                     **({"mergeIntake": m["mergeIntake"]} if "mergeIntake" in m else {}),
                     "requested": {"mode": m["mode"], "session": m["session"], "view": m["view"]},
                     "entry": (records.get(m["slot"]) or {}).get("entry"), "case": (records.get(m["slot"]) or {}).get("case"),
                     **{k: records[m["slot"]][k] for k in ("label", "provingSession", "forkLife") if (records.get(m["slot"]) or {}).get(k)},
                     "outcome": o, **({"exposures": exposures[m["slot"]]} if exposures.get(m["slot"]) else {})})
    counts = {}
    for row in rows:
        counts[row["outcome"]["state"]] = counts.get(row["outcome"]["state"], 0) + 1
    out = {"schema": RESULTS, "family": family, "parent": declaration["parent"], "round": declaration["round"],
           "planSha256": declaration["planSha256"], "sealSha256": seal_of(declaration, outcomes), "sealedAt": at, "line": line,
           "decision": declaration["decision"], "accepts": declaration["accepts"],
           "denominator": {"positions": len(declaration["positions"]), "members": len(rows), "byOutcome": counts},
           "members": rows, "pairs": pairs(declaration, outcomes, exposures),
           # What came back without a report, in two lists since 2026-12-06: a blocker is a case its brief may repair
           # and declare again, and a member held by policy is not. A receipt from before has both under `blockers`
           # (policy_held and blocked read either form), and one with no such member has no `heldByPolicy`.
           "blockers": [{"slot": r["slot"], "url": r["url"], **{k: v for k, v in r["outcome"].items() if k != "evidence"}}
                        for r in rows if r["outcome"]["state"] not in ("reported", "observed", "held-by-policy")],
           **({"heldByPolicy": held} if (held := [{"slot": r["slot"], "url": r["url"], **{k: v for k, v in r["outcome"].items() if k != "evidence"}}
                                                  for r in rows if r["outcome"]["state"] == "held-by-policy"]) else {}),
           "exposures": [{"slot": slot, **x} for slot, found in sorted(exposures.items()) for x in found],
           **({"costs": costs} if costs else {}), **({"waited": waited} if waited else {})}
    return out


def policy_held(receipt: dict) -> list[dict]:
    """A receipt's members that are held by policy: its `heldByPolicy`, and for a receipt written before that list
    existed (2026-12-06) the rows of `blockers` in that state."""
    return [*(receipt.get("heldByPolicy") or []), *(b for b in receipt.get("blockers") or [] if b.get("state") == "held-by-policy")]


def blocked(receipt: dict) -> list[dict]:
    """A receipt's blockers proper: what came back without a report and is not held by policy."""
    return [b for b in receipt.get("blockers") or [] if b.get("state") != "held-by-policy"]


def summary_text(receipt: dict, receipt_path: str) -> str:
    """The round's results for the evaluator, as the text its next phase starts with points at."""
    d = receipt["denominator"]
    said = ", ".join(f"{n} {state}" for state, n in sorted(d["byOutcome"].items()))
    lines = [f"# Round {receipt['round']} of {receipt['parent']}: results", "",
             f"Every one of the round's {d['members']} membership(s) in {d['positions']} position(s) has a landed report or a recorded "
             f"disposition: {said}. The receipt is `{receipt_path}` (seal `{receipt['sealSha256'][:12]}`, plan "
             f"`{receipt['planSha256'][:12]}`), sealed {receipt['sealedAt']}. A sealed first attempt is not rewritten: a repeat "
             f"is another assessment that names it.", "",
             f"**The decision this round was declared for.** {receipt['decision']}", "",
             "| Position | Arm | Pull request | Outcome | Review or reason |", "|---|---|---|---|---|"]
    for r in receipt["members"]:
        o = r["outcome"]
        where = (f"`{o['evidence']['review']}` (read at `{str(o['evidence'].get('commit'))[:12]}`)" if o.get("evidence")
                 else (o.get("why") or "")).replace("|", "\\|")
        exposed = " · **exposed**" if held_against(r.get("exposures")) else ""
        lines.append(f"| {r['position']} | {r['arm']} | {r['url']} | {o['state']}{exposed} | {where} |")
    if receipt["pairs"]:
        lines += ["", "**Pairs.** " + "; ".join(
            f"{p['position']}: " + ("paired" if p["paired"] else "unpaired (" + "; ".join(p["unpaired"]) + ")")
            + (f" ({', '.join(p['notNarrowed'])} did not work in a narrowed checkout throughout: a view narrows only when it asks to)" if p.get("notNarrowed") else "")
            for p in receipt["pairs"])]
    if held := policy_held(receipt):
        lines += ["", f"**Held by policy.** Not blocked cases: nothing repairs or returns them. Here {POLICY_NOTE}:"]
        lines += [f"- {b['slot']} ({b['url']}): {b.get('why')}" for b in held]
    if back := blocked(receipt):
        lines += ["", "**Blockers returned to you.** These positions stay in the denominator with their own evidence and reason:"]
        lines += [f"- {b['slot']} ({b['url']}): {b['state']}" + (f", {b['why']}" if b.get("why") else "") for b in back]
    if receipt["exposures"]:
        lines += ["", "**Exposures.** What a worker saw, or could be shown to have reached, beyond its declared view:"]
        lines += [f"- {x['slot']}: {x['route']} ({x['kind']}): {x['what']}" for x in receipt["exposures"]]
    costs = receipt.get("costs")
    if costs:
        t = costs["totals"]
        lines += ["", f"**Cost of the round's own executions.** ${t['actualUsd']:.2f} reported by {t['turns']} turn(s) of {t['executions']} "
                      f"execution(s)" + (f"; {t['unknownTurns']} turn(s) reported no cost" if t["unknownTurns"] else "")
                      + (f"; {t['unpricedExecutions']} execution(s) have no cost on record" if t["unpricedExecutions"] else "")
                      + (f"; ${t['reservedUsd']:.2f} still reserved" if t.get("reservedUsd") else "")
                      + (f"; {t['referenced']} review(s) were referred to and cost nothing new" if t.get("referenced") else "") + "."]
    return "\n".join(lines) + "\n"


# -- a campaign's forecast (read-only)

def forecast(document) -> dict:
    """A campaign's rounds from its forecast: for capacity and for a dry run. It commits nothing: membership and inputs
    are committed round by round, since a later round depends on what the earlier ones found. The forecast lists, for
    each round, its positions with their pull requests and how many arms each has."""
    if not isinstance(document, dict) or document.get("schema") != FORECAST:
        raise Problem(f"a forecast has the schema {FORECAST}")
    parent = document.get("parent")
    if not isinstance(parent, str) or not KEY.fullmatch(parent):
        raise Problem("`parent` names the queue entry of the campaign's brief")
    rounds, seen, slots = [], {}, set()
    for row in document.get("rounds") or []:
        round_ = str(row.get("round"))
        if not ROUND.fullmatch(round_) or any(r["round"] == round_ for r in rounds):
            raise Problem(f"each round of a forecast has an id of its own: {row.get('round')!r}")
        positions = []
        for p in row.get("positions") or []:
            url = url_of(p.get("url") or p.get("case"))
            arms = [str(a) for a in p.get("arms") or ["single"]]
            if len(set(arms)) != len(arms):
                raise Problem(f"round {round_}, {url}: an arm is named twice")
            area = str(p.get("position") or p.get("area") or "")
            if not KEY.fullmatch(area):
                raise Problem(f"round {round_}, {url}: `position` names the line of work")
            if any(q["position"] == area for q in positions):
                raise Problem(f"round {round_} has the position {area} twice")
            if url in seen:
                raise Problem(f"{url} is in round {seen[url]} and in round {round_}: a campaign's comparisons are counted once each")
            seen[url] = round_
            for arm in arms:
                slots.add((round_, area, arm))
            positions.append({"position": area, "url": url, "arms": arms})
        if not positions:
            raise Problem(f"round {round_} of the forecast has no position")
        rounds.append({"round": round_, "positions": positions, "after": str(row["after"]) if row.get("after") is not None else None,
                       **({"evaluator": str(row["evaluator"])} if row.get("evaluator") else {}),
                       **({"seal": str(row["seal"])} if row.get("seal") else {})})
    if not rounds:
        raise Problem("a forecast lists at least one round")
    for i, r in enumerate(rounds):
        if r["after"] is not None and r["after"] not in [x["round"] for x in rounds[:i]]:
            raise Problem(f"round {r['round']} comes after round {r['after']}, which is not an earlier round of the forecast")
    phases = [{"phase": 0, "declares": rounds[0]["round"], "does": document.get("phaseZero") or "records the starting view and declares the first round"}]
    for i, r in enumerate(rounds):
        nxt = rounds[i + 1]["round"] if i + 1 < len(rounds) else None
        phases.append({"phase": i + 1, "evaluates": r["round"], **({"declares": nxt} if nxt else {}),
                       "does": r.get("evaluator") or ("evaluates the round" + (f" and declares round {nxt}" if nxt else " and concludes"))})
    members = sum(len(p["arms"]) for r in rounds for p in r["positions"])
    return {"schema": "round-forecast-rendering/v1", "parent": parent, "family": document.get("family") or parent,
            "simulated": "a forecast: no session, job or spend is started, and no membership is committed",
            "rounds": [{"round": r["round"], "positions": len(r["positions"]), "members": sum(len(p["arms"]) for p in r["positions"]),
                        "after": r["after"], **({"seal": r["seal"]} if r.get("seal") else {}),
                        "pullRequests": [p["url"] for p in r["positions"]],
                        "byPosition": {p["position"]: p["arms"] for p in r["positions"]}} for r in rounds],
            "roundSizes": [sum(len(p["arms"]) for p in r["positions"]) for r in rounds],
            "uniqueComparisons": len(seen), "firstAttemptMemberships": members,
            "pairedComparisons": sum(1 for r in rounds for p in r["positions"] if len(p["arms"]) > 1),
            "evaluatorPhases": len(phases), "automaticHandoffs": len(rounds), "phases": phases}


def forecast_text(view: dict) -> str:
    lines = [f"Forecast of {view['parent']} (family {view['family']}). {view['simulated']}.",
             f"  rounds: {len(view['rounds'])}, of sizes {', '.join(map(str, view['roundSizes']))} membership(s)",
             f"  unique comparisons: {view['uniqueComparisons']}; first-attempt memberships: {view['firstAttemptMemberships']}; "
             f"paired comparisons: {view['pairedComparisons']}",
             f"  evaluator phases: {view['evaluatorPhases']}; automatic handoffs: {view['automaticHandoffs']}"]
    for phase in view["phases"]:
        lines.append(f"  phase {phase['phase']}: " + (f"round {phase['evaluates']} is back; " if phase.get("evaluates") else "")
                     + phase["does"] + (f" -> await-round {phase['declares']}" if phase.get("declares") else " -> stop"))
    for r in view["rounds"]:
        lines.append(f"  round {r['round']}: {r['positions']} position(s), {r['members']} membership(s)"
                     + (f", after round {r['after']}" if r["after"] else "") + (f"; {r['seal']}" if r.get("seal") else ""))
        for position, arms in r["byPosition"].items():
            lines.append(f"    {position}: {' + '.join(arms)}")
    return "\n".join(lines)


# -- reading what is on record

def on_record(root: Path, parent: str | None = None) -> list[dict]:
    """The rounds this checkout holds: each with its declaration's digest, its memberships and its receipts."""
    out = []
    base = root / FOLDER
    for path in sorted(base.glob("*/*/declaration.json")):
        if parent and path.parent.parent.name != parent:
            continue
        try:
            declaration = normalized(json.loads(path.read_bytes()))
        except ValueError as exc:
            out.append({"parent": path.parent.parent.name, "round": path.parent.name, "problem": str(exc)})
            continue
        receipts = sorted(p.stem for p in (path.parent / "results").glob("*.json"))
        out.append({"parent": declaration["parent"], "round": declaration["round"], "planSha256": declaration["planSha256"],
                    "positions": len(declaration["positions"]), "members": len(memberships(declaration)),
                    "released": sorted(p.stem for p in (path.parent / "members").glob("*.json")),
                    "sealed": receipts, "declaration": str(path.relative_to(root))})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=REPO, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    for name, what in (("check", "validate a declaration"), ("forecast", "a campaign's rounds from its forecast")):
        p = sub.add_parser(name, help=what)
        p.add_argument("file", type=Path)
        p.add_argument("--json", action="store_true")
    p = sub.add_parser("show", help="the rounds on record in this checkout")
    p.add_argument("parent", nargs="?")
    p.add_argument("round", nargs="?")
    p.add_argument("--history", type=Path, help="show recorded merge rounds from this ITL snapshot only")
    p.add_argument("--itl", help="ITL reader for --history (default: itl on PATH)")
    p.add_argument("--at", help="ITL revision within --history")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.command == "check":
            declaration = declared(json.loads(a.file.read_text()))
            if a.json:
                print(json.dumps(declaration, indent=1))
            else:
                rows = memberships(declaration)
                print(f"round {declaration['round']} of {declaration['parent']}: {len(declaration['positions'])} position(s), "
                      f"{len(rows)} membership(s), plan {declaration['planSha256']}")
                for m in rows:
                    print(f"  {m['slot']}: {m['url']} · {m['operation']} · {m['workType']} · {m['mode']} under the view {m['view']}"
                          + (", which narrows its checkout" if narrows(declaration["views"][m["view"]]) else "")
                          + (f" · writes {', '.join(m['writes'])}" if m["writes"] else ""))
            return 0
        if a.command == "forecast":
            view = forecast(json.loads(a.file.read_text()))
            print(json.dumps(view, indent=1) if a.json else forecast_text(view))
            return 0
        if a.itl is not None and not a.history:
            ap.error("--itl requires --history")
        if a.itl == "":
            ap.error("--itl must not be empty")
        if a.at is not None and not a.history:
            ap.error("--at requires --history")
        if a.history:
            from factory_events import report_gap
            import round_events
            try:
                history = round_events.Events(executable="itl" if a.itl is None else a.itl)
                events = history.read(offline=a.history, at=a.at, **round_events.ROUND_EVENTS)
                observed = list(round_events.on_record(events, a.parent, on_gap=report_gap))
            except (KeyError, TypeError, AttributeError, IndexError, ValueError) as exc:
                raise Problem("cannot read the selected ITL round history") from exc
        else:
            observed = on_record(a.root, a.parent)
        rows = [r for r in observed if not a.round or r["round"] == a.round]
        if a.json:
            print(json.dumps(rows, indent=1))
        else:
            for r in rows:
                print(f"{r['parent']} round {r['round']}: " + (r["problem"] if r.get("problem") else
                      f"{r['positions']} position(s), {r['members']} membership(s), {len(r['released'])} released, "
                      f"{'sealed ' + ', '.join(s[:12] for s in r['sealed']) if r['sealed'] else 'not sealed'}"))
            if not rows:
                print("no round on record here")
        return 0
    except (Problem, OSError, ValueError) as exc:
        print(f"rounds.py: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
