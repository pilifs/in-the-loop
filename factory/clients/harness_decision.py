"""Keep a plan with everything that it was made from, and get it back after the tables have changed. Starts nothing.

    python3 -m factory.clients.harness_decision freeze --client codex --model claude-opus-5-6 --effort high > decision.json
    python3 -m factory.clients.harness_decision recover decision.json    # the request as it was, and what it rested on
    python3 -m factory.clients.harness_decision compare decision.json    # what changed since, and the plan of today

A frozen decision holds the selected provider with the digests of its manifest, contract and rule, the whole policy, the
request with its required capabilities, the plan with its reasons, and what the host decided for the same request.
`recover` never looks at the tables or the catalog of today. Nothing keeps decisions by itself yet: no launcher calls this.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from engine.python import itl_plugins
from factory.clients import agent_client, harness_plan, harness_plugins, harness_rule

SCHEMA = "harness-decision/v1"
ROOT = harness_plugins.ROOT
RECORDED = "factory/clients/"    # where the rule and the declarations lay when the first decisions were kept
HOME = Path(harness_rule.__file__).resolve().parent.relative_to(ROOT).as_posix() + "/"
RULE = HOME + "harness_rule.py"
# The rule that this program runs, as it was when the program started. The file can change under a long-lived one, or ROOT
# can be another checkout. Then the digest of that file says nothing about an answer given here.
LOADED = sha256(Path(harness_rule.__file__).read_bytes()).hexdigest()
ANSWER = ("outcome", "effective", "adjustments", "reasons")  # what the rule says. The rest of a plan is about the provider
PARTS = {"schema", "call", "policy", "plan", "host", "sha256"}


def implementations(rule: str = RULE) -> dict:
    """The one rule behind every provider. Its file is pinned in each decision, and it has no other code."""
    return {name: itl_plugins.Implementation(lambda: {"plan": harness_rule.decide}, files=(rule,)) for name in harness_plan.HARNESSES}


def host(client: str, model: str, effort: str) -> dict:
    """What decides a turn today says to the same request. It knows no required capabilities."""
    try:
        return dict(by="agent_client.plan", turn=agent_client.plan(client, model, effort), refused=None)
    except agent_client.Problem as exc:
        return dict(by="agent_client.plan", turn=None, refused=str(exc))


def freeze(client: str, model: str, effort: str, requires=(), root: Path = ROOT,
           catalog: itl_plugins.Catalog | None = None) -> dict:
    """The plan for a request, as plain data to save as JSON. Also a refusal is kept. PluginError for an unlisted client."""
    catalog, requires = catalog or itl_plugins.load(root), list(requires)
    provider, asked = harness_plugins.provider(client), dict(client=client, model=model, effort=effort, requires=requires)
    chosen = _running(catalog.attach(implementations(), provider, interface=harness_plan.SCHEMA))
    policy = harness_plan.policy(provider)
    answer = chosen.operations["plan"](provider, model, effort, requires, policy)
    plan = harness_plan.propose(client, model, effort, requires, catalog=catalog)
    itl_plugins.require({key: plan[key] for key in ANSWER} == answer, "the plan and the rule gave different answers")
    call = itl_plugins.record(root, chosen, asked, inputs={"policy": itl_plugins.fingerprint(policy)}, result=answer)
    return _sealed(dict(schema=SCHEMA, call=call, policy=policy, plan=plan, host=host(client, model, effort)))


def _running(chosen: itl_plugins.Selection) -> itl_plugins.Selection:
    itl_plugins.require([row["sha256"] for row in chosen.report["code"]] == [LOADED], f"this program runs another {RULE} · start it again")
    return chosen


def _sealed(parts: dict) -> dict:
    """The digest shows damage. It is no signature: who can edit the file can also write a new one."""
    return dict(parts, sha256=itl_plugins.fingerprint(parts))


def read(saved) -> dict:
    """SAVED if it is a whole decision whose parts agree with each other, or PluginError."""
    whole = isinstance(saved, dict) and saved.get("schema") == SCHEMA and saved.keys() == PARTS
    itl_plugins.require(whole, f"expected a saved {SCHEMA}")
    itl_plugins.require(_sealed({key: saved[key] for key in saved if key != "sha256"}) == saved, "the saved decision was changed")
    call, plan = saved["call"], saved["plan"]
    try:
        agree = (call["inputs"] == {"policy": itl_plugins.fingerprint(saved["policy"])}
                 and call["result"] == itl_plugins.fingerprint({key: plan[key] for key in ANSWER})
                 and call["request"] == dict(plan["requested"], client=plan["client"])
                 and (call["selection"]["id"], call["selection"]["version"]) == (plan["provider"], plan["version"]))
    except (KeyError, TypeError):
        agree = False
    itl_plugins.require(agree, "the parts of the saved decision don't belong together")
    return saved


def again(saved: dict, policy: dict, operation=harness_rule.decide) -> dict:
    """What the rule says to the request of SAVED under POLICY."""
    asked, provider = saved["call"]["request"], saved["plan"]["provider"]
    return operation(provider, asked["model"], asked["effort"], asked["requires"], policy)


def _places(selection) -> dict:
    """Where the files that SELECTION names by their earlier place are now. A record keeps the path of its time."""
    if isinstance(selection, dict):
        path = selection.get("path")
        here = {path: HOME + path.removeprefix(RECORDED)} if isinstance(path, str) and path.startswith(RECORDED) else {}
        return here | _places(list(selection.values()))
    return {path: here for item in selection for path, here in _places(item).items()} if isinstance(selection, list) else {}


def _recorded(saved):
    """The policy is in the decision itself (`read` has compared it), so it is there as long as the decision is."""
    return dict(interface=harness_plan.SCHEMA, identify=saved["call"]["inputs"].get)


def recover(saved: dict, root: Path = ROOT, *, moved: dict | None = None) -> dict:
    """The original plan and its basis. `exact` says that the same rule gave the same answer once more from the kept policy.
    Otherwise `gaps` has the reasons, no rule was run, and the plan is what was written down.

    MOVED maps a recorded path to where the same bytes are now (itl_plugins.inspect)."""
    saved = read(saved)
    call, plan = saved["call"], saved["plan"]
    selection, gaps = call["selection"], []
    moved = _places(selection) | (moved or {})
    rule = moved.get(RECORDED + "harness_rule.py", moved.get(RULE, RULE))    # `replay` checks what was recorded. Read nothing of it here
    try:
        chosen = itl_plugins.replay(root, call, implementations(rule), moved=moved, **_recorded(saved))
        if (pinned := selection["code"][0]["sha256"]) != LOADED:
            gaps = [dict(kind="code", name=RULE, recorded=pinned, found=LOADED, reason=f"this program runs another {RULE}")]
        elif itl_plugins.fingerprint(again(saved, saved["policy"], chosen.operations["plan"])) != call["result"]:
            gaps = [dict(kind="result", name=plan["provider"], recorded=call["result"], found=None,
                         reason="the same rule and policy gave another answer")]
    except itl_plugins.Gaps as exc:
        gaps = exc.gaps
    basis = {key: selection[key] for key in ("id", "version", "manifest", "contract", "code")}
    return dict(schema="harness-recovery/v1", requested=call["request"], **{key: plan[key] for key in ANSWER},
                basis=dict(basis, policy=saved["policy"]), host=saved["host"], exact=not gaps, gaps=gaps)


def compare(saved: dict, root: Path = ROOT) -> dict:
    """What changed since, and what the rule of today makes of the same request: with the kept policy and with its own."""
    saved = read(saved)
    asked, provider = saved["call"]["request"], saved["plan"]["provider"]
    chosen, changed = itl_plugins.compare(itl_plugins.load(root), saved["call"], implementations(), provider,
                                          identify=_recorded(saved)["identify"])
    _running(chosen)
    policy = harness_plan.policy(provider)
    then = {key: saved["plan"][key] for key in ANSWER}
    now = again(saved, policy, chosen.operations["plan"])
    return dict(schema="harness-comparison/v1", requested=asked, changed=[*policy_changes(saved["policy"], policy), *changed],
                then=then, kept_policy=again(saved, saved["policy"], chosen.operations["plan"]), now=now, same=then == now,
                host=dict(then=saved["host"], now=host(asked["client"], asked["model"], asked["effort"])))


def policy_changes(old: dict, new: dict):
    """Each entry of a table that differs, and each list that does."""
    def entries(policy):
        for table, value in policy.items():
            yield from ((f"{table}.{key}", item) for key, item in value.items()) if isinstance(value, dict) else [(table, value)]
    before, after = dict(entries(old)), dict(entries(new))
    return [dict(kind="policy", name=name, recorded=before.get(name), current=after.get(name))
            for name in [*before, *(name for name in after if name not in before)] if before.get(name) != after.get(name)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m factory.clients.harness_decision",
                                 description="Keep a plan for an agent client, or read a kept one. Prints JSON, starts nothing.")
    commands = ap.add_subparsers(dest="command", required=True)
    new = commands.add_parser("freeze", help="plan a request and print the decision to keep. Exits 1 if it is a refusal")
    for name in ("client", "model", "effort"):
        new.add_argument(f"--{name}", required=True)
    new.add_argument("--requires", action="append", default=[], help=f"one of {', '.join(harness_rule.CAPABILITIES)}, can be repeated")
    for name, text in (("recover", "print the original plan and its basis. Exits 2 if it can't be worked out again"),
                       ("compare", "print what changed since and the plan of today")):
        commands.add_parser(name, help=text).add_argument("file", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.command == "freeze":
            report = freeze(a.client, a.model, a.effort, a.requires)
            code = int(report["plan"]["outcome"] != "proposed")
        else:
            report = (recover if a.command == "recover" else compare)(json.loads(a.file.read_bytes()))
            code = 0 if report.get("exact", True) else 2
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
