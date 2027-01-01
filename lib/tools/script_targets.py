"""Closed actions and declarative parallel groups in toolchains.toml."""
import re

# The five that a checkpoint needs. They look at one revision, and all of them have to pass in the same invocation.
REQUIRED = {"changed-tests", "claim-review", "held-results", "redaction-impact", "checkpoint-dry-run"}
# Checks of the files in this checkout. They say nothing about a revision, so they clear no checkpoint.
GUIDES, RETIRED = "llm-dlc/tools/doc_links.py", "llm-dlc/tools/retired.py"
FILES = {"guide-links": GUIDES, "retired-names": RETIRED}


def words(action, since=None):
    """The command of a check of files, for these targets and for `factory change check`. Without SINCE the changed
    guides are compared with each parent. The retired names are always looked for in the whole checkout."""
    if action == "guide-links":
        return GUIDES, *(("--from", since) if since else ("--changed",))
    if action == "retired-names":
        return RETIRED, "check"
    raise ValueError(f"{action} is no check of files")


def about_files(plan):
    """Validated groups never mix the two kinds."""
    return all(row["action"] in FILES for row in plan["checks"])


def validate(scripts, tools):
    def require(ok, why):
        if not ok:
            raise ValueError(f"toolchains.toml scripts: {why}")

    require(isinstance(scripts, dict) and scripts, "expected named targets")
    for name, spec in scripts.items():
        require(re.fullmatch("[a-z][a-z0-9-]*", name) and isinstance(spec, dict), f"invalid target {name}")
        title = spec.get("summary")
        require(isinstance(title, str) and title.strip() and title.isprintable(), f"invalid summary for {name}")
        if "parallel" in spec:
            members = spec["parallel"]
            require(set(spec) == {"parallel", "summary"} and isinstance(members, list) and members
                    and all(isinstance(m, str) and m in scripts for m in members)
                    and len(set(members)) == len(members), f"invalid parallel members for {name}")
            continue
        action = spec.get("action")
        require(isinstance(action, str) and action in REQUIRED | FILES.keys() | {"checkpoint"}, f"unknown action for {name}")
        expected = {"summary", "tools", "action"}
        if action == "checkpoint":
            expected.add("requires")
            require(name == "checkpoint" and spec.get("requires") == "preflight", "checkpoint requires preflight")
        deps = spec.get("tools")
        require(set(spec) == expected and isinstance(deps, list) and deps
                and all(isinstance(t, str) and t in tools for t in deps)
                and len(set(deps)) == len(deps), f"invalid tools or fields for {name}")

    for name, spec in scripts.items():
        if "parallel" in spec:
            actions = [scripts[m].get("action") for m in spec["parallel"]]
            kinds = [set(actions) <= REQUIRED, set(actions) <= FILES.keys()]
            require(any(kinds) and len(set(actions)) == len(actions), f"{name} must group distinct checks of a revision or of files")
        if name == "preflight":
            require("parallel" in spec and {scripts[m]["action"] for m in spec["parallel"]} == REQUIRED,
                    "preflight must contain all five checks")
        if name == "checkpoint":
            require(spec.get("action") == "checkpoint" and "preflight" in scripts, "checkpoint requires preflight")


def plan(scripts, name):
    if name not in scripts:
        raise ValueError("choose a target from " + ", ".join(scripts))
    target = scripts[name]
    group = target.get("requires", name)
    members = scripts[group].get("parallel", [group])
    checks = [dict(name=m, **scripts[m]) for m in members]
    tools = dict.fromkeys(t for row in [*checks, target] for t in row.get("tools", []))
    return dict(target=name, checks=checks, tools=list(tools), publishes=target.get("action") == "checkpoint")


def passed(results):
    """No partial result, duplicate, skipped or failed check can authorize the final step."""
    return len(results) == len(REQUIRED) and {row["action"] for row in results if row.get("ok") is True} == REQUIRED
