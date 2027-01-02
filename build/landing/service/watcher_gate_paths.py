"""A conservative pilot. The trusted work scope and the pilot exclusions must both allow every path."""
from __future__ import annotations

import re
import unicodedata

from factory.base import layout
from factory.base.refs import path_scope
from factory.briefs import queue_settings, run_record
from factory.landing import merge_resolution
from factory.rules import blanket
from factory.rules.watcher_gates import fields, require
from factory.services import writer_service

# Anything that can start work or modify the readers is outside the first pilot.
RESERVED = ("verification/jobs", "verification/results", "verification/readiness", "verification/batches",
            "verification/setups", "verification/pipeline.toml", "briefs/accepted", "jobs",
            "llm-dlc/regressions", "lib/tools", "engine/python",
            "llm-dlc/infra", "llm-dlc/standing-sessions.json", "verification/priorities.json",
            "briefs/inbox", "examples/tools", "verification/pipeline.py", "llm-dlc/specification.md",
            "llm-dlc/finding-confirmation.md", "llm-dlc/README.md", "factory/README.md",
            "verification/README.md", "lib/README.md", "briefs/README.md")
RESERVED = tuple(place for path in RESERVED for place in layout.places(path))    # a move opens none of them
CONTROL = re.compile(r"(^|[./_-])(hooks?|settings|permissions?|grants?|policy|policies|rules|systemd|"
                     r"authoriz(?:ation|e)|allowlist|approvals?|redaction|reviewed-findings|delegation|"
                     r"watcher|guard|runner|service|timer|socket|target|mount|path-unit|cron)([./_-]|$)")
PRIVATE = frozenset({".git", ".jj", ".itl", ".github", ".claude", ".agents", ".codex", ".gemini", ".config",
                     ".githooks", ".gitconfig", ".env", "claude.local.md", "gemini.local.md",
                     ".gitattributes", ".gitmodules", "claude.md", "agents.md", "agents.override.md", "gemini.md",
                     "skill.md", "makefile", "pyproject.toml", "sitecustomize.py", "usercustomize.py"})


def under(path, names):
    return any(path == part or path.startswith(part + "/") for part in names)


def result_page(path):
    """Only a named report directly in the loops folder. A prompt can itself end in -results.md."""
    folder, _, filename = path.rpartition("/")
    return (folder == queue_settings.LOOPS and filename.endswith("-results.md")
            and not path.startswith(queue_settings.PROMPT_TEMPLATE.partition("{}")[0])
            and run_record.NAME.fullmatch(filename.removesuffix("-results.md")) is not None)


def reason(path, modes, runner):
    if any((before, after) not in (("000000", "100644"), ("100644", "000000"), ("100644", "100644"))
           for before, after in modes):
        return "paths.mode"
    folded = unicodedata.normalize("NFKC", path).casefold()
    if any(value in writer_service.REQUIRED or (under(value, writer_service.FOLDERS) and writer_service.source(value))
           for value in (path, folded)):
        return "paths.maintenance"
    if under(folded, runner):
        return "paths.runner"
    if (any(part.startswith(".") for part in folded.split("/"))
            or under(folded, (queue_settings.LOOPS,)) and not result_page(path)
            or folded.endswith(".py") and ("/" not in folded or folded.startswith("verification/"))):
        return "paths.protected"
    words = " ".join(re.sub(r"[\W_]+", " ", folded).split())
    if (set(folded.split("/")) & PRIVATE or CONTROL.search(folded) or blanket.PROTECTED.search(words)
            or under(path, RESERVED)
            or blanket.RULES.search(words) or under(folded, RESERVED)):
        return "paths.protected"
    return None


def check(p, writer, scope, touched):
    fields(scope, "scope allowed classification helpers", "paths.shape")
    require(scope["scope"] == p["scope"], "paths.scope")
    for paths in (writer["runner"], writer["pilotPaths"], scope["allowed"]):
        require(type(paths) is list and paths and path_scope(paths) == paths, "paths.definitions")
    runner = [unicodedata.normalize("NFKC", path).casefold() for path in writer["runner"]]
    labels, helpers = scope["classification"], scope["helpers"]
    require(type(labels) is dict and labels.keys() == touched.keys(), "paths.coverage", "review")
    require(type(helpers) is dict and helpers.keys() <= touched.keys(), "paths.helpers", "review")
    for path in sorted(touched):
        veto = reason(path, touched[path], runner)
        require(not veto, veto, "review")
        generated = merge_resolution.generated(path) or path == merge_resolution.COSTS
        if path in helpers:
            require(generated and labels[path] == "generated" and helpers[path] == merge_resolution.kind(path),
                    "paths.resolution", "review")
        if labels[path] == "generated" and generated:
            continue
        require(labels[path] == "ordinary", "paths.uncertain", "review")
        require(under(path, writer["pilotPaths"]), "paths.outside-pilot", "review")
        require(under(path, scope["allowed"]), "paths.outside", "review")
