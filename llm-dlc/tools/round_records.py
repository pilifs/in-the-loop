"""Read the rounds of proofs and the merge registrations that briefs left on record until December 2026.

A brief could hand a round of cases to an assembly line, and a campaign could register a round from merged pull
requests. Neither is made any more (llm-dlc/retired.md). Their declarations, memberships, results and registrations
stay in the repository, and the event history and the loop review still check them: this module reads them, each
against its own recorded digest, and writes nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import merge_discovery as discovery
import project_pr
from merge_provider import GitHub, digest as provider_digest, instant

FOLDER = "llm-dlc/loops/rounds"
DECLARATION, MEMBERSHIP, RESULTS = "round-declaration/v1", "round-membership/v1", "round-results/v1"
REGISTRATION = "merge-intake/v1"
STAGES = ("generate", "setup", "domain")
CLIENTS = ("claude", "codex", "agy")
ROUND = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
TERMINAL = ("reported", "observed", "blocked", "withdrawn", "refused", "budget-stopped", "held-by-policy")
POOLS = ("catch-up", "incoming", "evaluation", "novel")
ADVISORY = re.compile(r"\b(?:CVE-\d{4}-\d{4,}|GHSA-[a-z0-9]{4}(?:-[a-z0-9]{4}){2})\b", re.I)


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def folder(parent: str, round_: str) -> Path:
    return Path(FOLDER) / parent / round_


def local(root: Path, relative) -> Path:
    path = Path(relative)
    resolved = (root / path).resolve()
    if path.is_absolute() or ".." in path.parts or not resolved.is_relative_to(root.resolve()):
        raise ValueError("a round's record must be a repository-relative path")
    return resolved


def read_declaration(root: Path, parent: str, round_: str) -> dict | None:
    """The declaration on file, checked against the digest of its plan that it carries. None where there is none."""
    path = local(root, folder(parent, round_) / "declaration.json")
    if not path.is_file():
        return None
    document = json.loads(path.read_bytes())
    if document.get("schema") != DECLARATION or document.get("planSha256") != digest({k: v for k, v in document.items() if k != "planSha256"}):
        raise ValueError(f"{folder(parent, round_)}/declaration.json was changed after it was sealed")
    return document


def _settings(*tables) -> dict:
    """Member settings laid over one another, the later table's fields over the earlier one's."""
    out = {}
    for table in tables:
        for phase, fields in (table or {}).items():
            out.setdefault(phase, {}).update(fields)
    return {phase: fields for phase, fields in out.items() if fields}


def memberships(declaration: dict) -> list[dict]:
    """Every membership of a declaration, in the declared order: one row a slot."""
    return [{"position": p["position"], "url": p["url"], "revisions": p.get("revisions"), "workType": p["workType"],
             "writes": p["writes"], "after": p["after"], **({"mergeIntake": p["mergeIntake"]} if "mergeIntake" in p else {}),
             **({"settings": both} if (both := _settings(declaration.get("settings"), p.get("settings"))) else {}), **m}
            for p in declaration["positions"] for m in p["members"]]


def membership_record(declaration: dict, member: dict, entry: dict | None, *, family: str, admitted: dict, outcome: dict | None = None) -> dict:
    """What the record of an admitted member of a retired round (llm-dlc/retired.md) has to say, for a reader that
    compares it with the one on file."""
    view, linked = declaration["views"][member["view"]], member.get("existingIntake") or {}
    return {"schema": MEMBERSHIP, "family": family, "parent": declaration["parent"], "round": declaration["round"],
            **({"proofMode": member["proofMode"]} if member.get("proofMode") in ("two-pr-fork", "single-parent") else {}),
            "planSha256": declaration["planSha256"], "position": member["position"], "slot": member["slot"], "url": member["url"],
            "pinned": member.get("revisions"), "assessment": member["assessment"], "arm": member["arm"],
            **({"mergeIntake": member["mergeIntake"]} if "mergeIntake" in member else {}),
            "attempt": member["attempt"], **({k: member[k] for k in ("of", "reason", "changedInputs", "repairInformed") if k in member}),
            **({"label": "assisted"} if member.get("repairInformed") else {}),
            **({"settings": member["settings"]} if member.get("settings") else {}),
            "operation": member["operation"], "workType": member["workType"], "writes": member["writes"], "after": member["after"],
            "requested": {"mode": member["mode"], "session": member["session"], "view": member["view"], "viewSha256": view["sha256"]},
            "view": view, "entry": entry["name"] if entry else linked.get("entry"), "case": entry["project"] if entry else linked.get("case"),
            **({"existingIntake": linked} if linked else {}),
            **({"origin": {k: member[k] for k in ("review", "commit", "origin") if k in member}} if member["operation"] == "observe" else {}),
            "admitted": admitted, **({"refused": outcome} if outcome else {})}


def _pairs(declaration: dict, outcomes: dict, exposures: dict) -> list[dict]:
    """Each position with more than one arm: whether its arms are a pair, and when not, why."""
    rows = []
    for p in declaration["positions"]:
        if len(p["members"]) < 2:
            continue
        why = []
        for m in p["members"]:
            o = outcomes[m["slot"]]
            if o["state"] != "reported":
                why.append(f"{m['arm']} is {o['state']}" + (f" ({o['why']})" if o.get("why") else ""))
            held = [x for x in exposures.get(m["slot"]) or [] if x.get("kind") not in ("single line", "quoted lines")]
            if held:
                why.append(f"{m['arm']} is exposed ({'; '.join(sorted({x['route'] for x in held}))})")
        effective = {m["arm"]: outcomes[m["slot"]].get("effective") or {} for m in p["members"]}
        tools = {arm: run.get("toolRevision") for arm, run in effective.items()}
        if len({t for t in tools.values() if t}) > 1:
            why.append("the arms ran under different tool revisions (" + ", ".join(f"{arm}: {str(t)[:12]}" for arm, t in tools.items()) + "): "
                       "a tool change between two paired arms is an exposure")
        whole = [arm for arm, run in effective.items() if run.get("checkout") not in (None, "only its view")]
        rows.append({"position": p["position"], "url": p["url"], "arms": [m["arm"] for m in p["members"]],
                     "paired": not why, **({"unpaired": why} if why else {}), **({"notNarrowed": whole} if whole else {})})
    return rows


def seal_of(declaration: dict, outcomes: dict) -> str:
    """The seal's digest: the plan and each slot's outcome with its evidence, in the declared order."""
    rows = [[m["slot"], outcomes[m["slot"]]["state"], outcomes[m["slot"]].get("evidence"), outcomes[m["slot"]].get("why")]
            for m in memberships(declaration)]
    return digest({"planSha256": declaration["planSha256"], "outcomes": rows})


def results(declaration: dict, records: dict, outcomes: dict, *, family: str, at: str, line: str | None, exposures: dict | None = None) -> dict:
    """What the results receipt of a settled round has to say, for a reader that compares it with the one on file."""
    exposures = exposures or {}
    if any(o["state"] not in TERMINAL for o in outcomes.values()):
        raise ValueError("a round is sealed when every member has a landed report or a terminal disposition")
    rows, counts = [], {}
    for m in memberships(declaration):
        record = records.get(m["slot"]) or {}
        rows.append({"position": m["position"], "slot": m["slot"], "url": m["url"], "assessment": m["assessment"], "arm": m["arm"],
                     "attempt": m["attempt"], "operation": m["operation"], "workType": m["workType"],
                     **({"mergeIntake": m["mergeIntake"]} if "mergeIntake" in m else {}),
                     "requested": {"mode": m["mode"], "session": m["session"], "view": m["view"]},
                     "entry": record.get("entry"), "case": record.get("case"),
                     **{k: record[k] for k in ("label", "provingSession", "forkLife") if record.get(k)},
                     "outcome": outcomes[m["slot"]], **({"exposures": exposures[m["slot"]]} if exposures.get(m["slot"]) else {})})
    for row in rows:
        counts[row["outcome"]["state"]] = counts.get(row["outcome"]["state"], 0) + 1
    without = lambda states: [{"slot": r["slot"], "url": r["url"], **{k: v for k, v in r["outcome"].items() if k != "evidence"}}
                              for r in rows if r["outcome"]["state"] in states]
    held = without(("held-by-policy",))
    return {"schema": RESULTS, "family": family, "parent": declaration["parent"], "round": declaration["round"],
            "planSha256": declaration["planSha256"], "sealSha256": seal_of(declaration, outcomes), "sealedAt": at, "line": line,
            "decision": declaration["decision"], "accepts": declaration["accepts"],
            "denominator": {"positions": len(declaration["positions"]), "members": len(rows), "byOutcome": counts},
            "members": rows, "pairs": _pairs(declaration, outcomes, exposures),
            "blockers": without(set(TERMINAL) - {"reported", "observed", "held-by-policy"}), **({"heldByPolicy": held} if held else {}),
            "exposures": [{"slot": slot, **x} for slot, found in sorted(exposures.items()) for x in found]}


# -- a round that was registered from merged pull requests

def hashed_file(root: Path, ref: dict) -> bytes:
    content = local(root, ref["path"]).read_bytes()
    if hashlib.sha256(content).hexdigest() != ref["sha256"]:
        raise ValueError(f"a registered input changed: {ref['path']}")
    return content


def checked_link(link) -> dict:
    if not isinstance(link, dict) or set(link) != {
        "path", "sha256", "subscription", "enrollment", "merge", "observation", "comparison", "pool", "capCents"
    }:
        raise ValueError("a position taken from a merge needs its frozen registration and discovery identities")
    if (not isinstance(link["path"], str) or not link["path"] or Path(link["path"]).is_absolute()
            or ".." in Path(link["path"]).parts or not re.fullmatch(r"github:[1-9][0-9]*", link["subscription"])
            or not re.fullmatch(re.escape(link["subscription"]) + r":[1-9][0-9]*", link["merge"])
            or any(not SHA256.fullmatch(str(link[k])) for k in ("sha256", "enrollment", "observation", "comparison"))
            or link["pool"] not in POOLS or type(link["capCents"]) is not int or link["capCents"] < 0):
        raise ValueError("invalid merge source, digest or wave allowance")
    return link


def registration(root: Path, ref: dict) -> dict:
    """The registration a position names. The digest in the reference covers it whole."""
    request = json.loads(hashed_file(root, ref))
    if request.get("schema") != REGISTRATION or not request.get("positions"):
        raise ValueError("unknown or empty merge registration")
    if len({p["position"] for p in request["positions"]}) != len(request["positions"]):
        raise ValueError("a registered wave repeats a position")
    allowance = request.get("allowanceCents")
    if (not isinstance(allowance, dict) or allowance.keys() != set(POOLS)
            or any(type(n) is not int or n < 0 for n in allowance.values())):
        raise ValueError("a merge registration needs a nonnegative integer allowance for every pool")
    return request


def frozen_snapshot(root: Path, source: dict, at: str) -> tuple[list, dict]:
    """The exported observations of a repository and the roster they give, on the same verified cut."""
    instant(at)
    directory = local(root, source["directory"])
    journal = discovery.Journal(Path(":memory:"), writable=True)
    try:
        _, catalog = discovery.restore_with_catalog(journal, directory, source["digest"])
        repo = discovery.enrollment(journal.events())["config"]["numericId"]
        for action in source.get("actions", []):
            actual = discovery.operator(journal, repo, action["action"], action["at"], action["reason"],
                                        action.get("start"), action.get("end"))
            if actual != action:
                raise ValueError("an operator decision does not follow the exported journal")
        events = journal.events()
    finally:
        journal.close()
    start = discovery.enrollment(events)["config"]["start"]
    end = max((e["end"] for e in events if e.get("operation") == "reconcile" and e.get("end")), default=start)
    return events, discovery.view(events, start, end, at, catalog)


def _comparison(root: Path, source: dict, row: dict) -> dict:
    """Recover the resolver's full comparison from the recorded provider reads, including the original target tip."""
    source_detail = next((ref for ref in row["source"] if ref["key"].startswith("details/")), None)
    if not source_detail:
        raise ValueError("the observation lacks its original PR detail read")
    provider = None
    for tape in source.get("tapes") or [source["tape"]]:
        candidate = GitHub(replay=hashed_file(root, tape))
        entry = candidate.tape["reads"].get(source_detail["key"])
        if entry and entry.get("at") == source_detail["at"] and provider_digest(entry) == source_detail["sha256"]:
            provider = candidate
            break
    if provider is None:
        raise ValueError("supply the poll tape that produced the selected observation")
    _, repo_id, batch = source_detail["key"].split("/")
    repo = provider.repo(int(repo_id))
    details = provider.details(repo, [int(n) for n in batch.split(",")])
    if provider.refs[-1] != source_detail or row["identity"] != f"github:{repo_id}:{row['number']}":
        raise ValueError("the PR detail read belongs to a different observation")
    pr = next((p for p in details["rows"] if p and p["number"] == row["number"]), None)
    if not pr or not pr["merged"] or pr["mergedAt"] != row["mergedAt"]:
        raise ValueError("the source does not confirm the selected merge")
    before = len(provider.refs)
    pair = provider.resolved({**repo, "name": details["name"]}, pr)
    recorded = row["source"][row["source"].index(source_detail) + 1:]
    if (provider.refs[before:] != recorded or pair["url"] != project_pr.canonical(row["locator"])
            or pair["kind"] != "landed" or pair["submittedHead"] != row["head"] or pair["after"] != row["landing"]
            or {k: pair[k] for k in ("before", "after", "method")} != row["pin"]):
        raise ValueError("the source no longer reproduces the enrolled comparison")
    return pair


def select(root: Path, request: dict, position: dict, roster: dict) -> tuple[dict, dict]:
    """Where a registered position came from, and its comparison."""
    row = next((r for r in roster["rows"] if r["number"] == position["number"]), None)
    if row is None or row["consumerDisposition"] != "ready-for-assessment":
        why = row["consumerDisposition"] if row else "outside the reconciled enrollment"
        raise ValueError(f"{position['position']} could not be released: {why}")
    if ADVISORY.search(row["title"]):
        raise ValueError("the advisory-linked change is assigned to maintainer review")
    pair, pool = _comparison(root, request["sources"][position["repository"]], row), position["pool"]
    origin = {"subscription": f"github:{roster['enrollment']['numericId']}", "enrollment": roster["enrollmentReceipt"],
              "merge": row["identity"], "observation": row["receipt"],
              "comparison": provider_digest([pair["url"], pair["before"], pair["after"]]), "pool": pool,
              "capCents": request["allowanceCents"][pool]}
    return origin, pair


def checked_launch(case, member: dict, generation: str, event: dict, decision: dict) -> dict:
    """Check a recorded phase start against its effort decision, and give what it asked for and got."""
    from queue_state import digest as event_digest
    stage = event["stage"]
    path = case / "assembly" / generation / f"effort-{stage}.json"
    if (event["intakeEffortReceipt"] != str(path) or event["intakeEffortSha256"] != event_digest(decision)
            or event["generation"] != generation or decision["stage"] != stage
            or decision["revisions"] != member["revisions"] or decision["wave"] != member["mergeIntake"]["sha256"]):
        raise ValueError(f"the {stage} launch and its effort decision disagree: {case}")
    return {"run": event["producer"], "toolRevision": event.get("toolRevision"), "requested": decision["requested"],
            "invocation": decision["selectedInvocation"]}


def check_run(case, stage: str, run: dict, launch: dict) -> None:
    if launch["run"] != run["run"] or any(run[k] != launch["invocation"][k] for k in ("client", "model")):
        raise ValueError(f"the {stage} launch and its effective invocation disagree: {case}")
