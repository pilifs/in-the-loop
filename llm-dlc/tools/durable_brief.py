"""Versioned durable brief records (`durable-brief/v1`): parsing, validation, definition-only
digests, revision amendments with 3-way conflict reconciliation, defaults adoption, idempotent
causal event delivery, clean-checkout portability preview, and shareable results export.

Standard library only.
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import agent_client
import brief_artifacts
import queue_settings
import run_common
import run_record

FORMAT = "durable-brief/v1"
SUPPORTED_FORMATS = (FORMAT,)
DELIVERY_SCHEMA = "durable-brief-delivery/v1"
RECORD_KINDS = ("runnable", "shareable-result", "handoff-only")
LINEAGE_KINDS = ("commissioned", "amendment", "generated-child", "handoff-only", "legacy-import")
BINDING_STATES = (
    "inactive",
    "deferred",
    "bound",
    "running",
    "completed",
    "failed",
    "stopped",
    "withheld",
    "external",
    "unavailable-prerequisite",
    "unknown-historical",
)
CHANGELOG_KINDS = (
    "created",
    "legacy-import",
    "source-amendment",
    "settings-change",
    "prompt-change",
    "defaults-adoption",
    "setup-handoff",
    "review-notes",
    "generated-handoff",
    "child-policy-change",
    "round-policy-change",
    "whole-brief-revise",
    "rebinding",
    "result-recorded",
    "result-correction",
    "bootstrap-recovery",
)

DEF_START = "<!-- durable-brief:definition:start -->"
DEF_END = "<!-- durable-brief:definition:end -->"
DEL_START = "<!-- durable-brief:delivery:start -->"
DEL_END = "<!-- durable-brief:delivery:end -->"

HEX64 = re.compile(r"^[0-9a-f]{64}$")
FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
LEGACY_KEY_RE = re.compile(r"^\s*queue\.([A-Za-z0-9_]+)\s*:\s*(.*?)\s*$")
DURABLE_HEADER_KEYS = frozenset(("format", "briefId", "revision", "definitionSha256", "predecessor", "recordKind"))
HOST_AUTHORITY = ("capacity", "sourceGrants", "credentials", "liveBudgets", "queueHolds")

# Completeness contract: every key in queue_settings.DEFAULTS has a canonical location in definition.
SETTING_PATHS: dict[str, tuple[str, ...]] = {
    # Generate phase (7)
    "generate": ("settings", "phases", "generate", "model"),
    "generateClient": ("settings", "phases", "generate", "client"),
    "generateEffort": ("settings", "phases", "generate", "effort"),
    "generateSession": ("settings", "phases", "generate", "session"),
    "generateCompactAt": ("settings", "phases", "generate", "compactAt"),
    "generateKind": ("settings", "phases", "generate", "kind"),
    "generatedBrief": ("settings", "phases", "generate", "generatedBrief"),
    # Setup phase (5)
    "setupClient": ("settings", "phases", "setup", "client"),
    "setup": ("settings", "phases", "setup", "model"),
    "setupEffort": ("settings", "phases", "setup", "effort"),
    "setupFirst": ("prompts", "setup", "inlineFirst"),
    "setupContinue": ("prompts", "setup", "inlineContinue"),
    # Domain phase (10)
    "client": ("settings", "phases", "domain", "client"),
    "model": ("settings", "phases", "domain", "model"),
    "effort": ("settings", "phases", "domain", "effort"),
    "session": ("settings", "phases", "domain", "session"),
    "handover": ("settings", "phases", "domain", "handover"),
    "handoverCompactAt": ("settings", "phases", "domain", "handoverCompactAt"),
    "prompt": ("settings", "phases", "domain", "prompt"),
    "proofMode": ("settings", "phases", "domain", "proofMode"),
    "first": ("prompts", "domain", "inlineFirst"),
    "continue": ("prompts", "domain", "inlineContinue"),
    # Execution / placement / post-run (8)
    "ending": ("settings", "execution", "ending"),
    "earlySetup": ("settings", "execution", "earlySetup"),
    "workspace": ("settings", "execution", "workspace"),
    "holdAfter": ("settings", "execution", "holdAfter"),
    "aimsToUnblock": ("settings", "execution", "aimsToUnblock"),
    "memory": ("settings", "execution", "memory"),
    "cycles": ("settings", "execution", "cycles"),
    "kind": ("settings", "execution", "kind"),
    # Review-fixer phase (9)
    "review": ("settings", "phases", "review", "model"),
    "reviewClient": ("settings", "phases", "review", "client"),
    "reviewEffort": ("settings", "phases", "review", "effort"),
    "reviewSession": ("settings", "phases", "review", "session"),
    "reviewCycles": ("settings", "phases", "review", "cycles"),
    "reviewHandover": ("settings", "phases", "review", "handover"),
    "reviewCompactAt": ("settings", "phases", "review", "compactAt"),
    "reviewFirst": ("prompts", "review", "inlineFirst"),
    "reviewContinue": ("prompts", "review", "inlineContinue"),
}

# Completeness contract: every launch argument in single_run.py (start, setup, generate, review)
# is either mapped into definition/delivery or explicitly classified as controller-ephemeral.
LAUNCH_FLAG_REPRESENTATION: dict[str, str] = {
    "client": "settings.phases.<phase>.client",
    "model": "settings.phases.<phase>.model",
    "effort": "settings.phases.<phase>.effort",
    "session": "settings.phases.<phase>.session",
    "fork": "settings.launchArgs.fork / runtimeRules",
    "workspace": "settings.execution.workspace",
    "memory": "settings.execution.memory",
    "cycles": "settings.execution.cycles",
    "compact_at": "settings.phases.<phase>.compactAt / settings.launchArgs.compactAt",
    "compact_first": "settings.launchArgs.compactFirst",
    "prompt": "prompts.<phase>.first",
    "prompt_file": "prompts.<phase>.first",
    "continue": "prompts.<phase>.continue",
    "continue_file": "prompts.<phase>.continue",
    "brief": "identity.lineage.copyPath / body",
    "start_revision": "settings.launchArgs.startRevision / runtimeBindings.baseRevision",
    "verdict_wait": "settings.launchArgs.verdictWait",
    "verification": "settings.launchArgs.verification",
    "no_verification": "settings.launchArgs.verification",
    "summary_interval": "settings.launchArgs.summaryInterval",
    "change_plan": "settings.launchArgs.changePlan",
    "record": "settings.phases.<phase>.recordPath",
    "input": "identity.lineage.sourcePath",
    "output": "identity.lineage.generatedOutputPath",
    "kind": "settings.phases.generate.kind",
    "base": "runtimeBindings.reviewRange.base",
    "head": "runtimeBindings.reviewRange.head",
    "domain_run": "runtimeBindings.domainRun",
    # Controller-ephemeral arguments (bound per attempt by the watcher, not static definition settings)
    "name": "controller-ephemeral:runtimeBindings.run",
    "leg_id": "controller-ephemeral:runtimeBindings.leg",
    "queue_leg": "controller-ephemeral:writer-reservation",
    "force": "controller-ephemeral:setup-wait-override",
    "queue_record": "controller-ephemeral:derived-from-definition",
    "command": "controller-ephemeral:subcommand",
    "root": "controller-ephemeral:checkout-root",
}

# Completeness contract: every member phase field in rounds.PHASE_FIELDS.
MEMBER_FIELD_REPRESENTATION: dict[tuple[str, str], tuple[str, ...]] = {
    ("generate", "client"): ("members", "defaults", "generate", "client"),
    ("generate", "model"): ("members", "defaults", "generate", "model"),
    ("generate", "effort"): ("members", "defaults", "generate", "effort"),
    ("setup", "model"): ("members", "defaults", "setup", "model"),
    ("setup", "effort"): ("members", "defaults", "setup", "effort"),
    ("domain", "client"): ("members", "defaults", "domain", "client"),
    ("domain", "model"): ("members", "defaults", "domain", "model"),
    ("domain", "effort"): ("members", "defaults", "domain", "effort"),
    ("domain", "session"): ("members", "defaults", "domain", "session"),
    ("domain", "forkLife"): ("members", "defaults", "domain", "forkLife"),
    ("domain", "openCases"): ("members", "defaults", "domain", "openCases"),
}

WHOLE_BRIEF_FIELDS = (
    "executionPolicy",
    "rosterPath",
    "revision",
    "briefSha256",
    "rosterSha256",
    "sourceRevision",
    "allReady",
    "view",
    "after",
    "positions",
    "supersedes",
    "preparationPolicy",
)

ALLOWED_DEFINITION_KEYS = frozenset((
    "schema",
    "recordKind",
    "identity",
    "settings",
    "prompts",
    "members",
    "wholeBrief",
    "dependencies",
    "runtimeRules",
    "withheld",
))

ALLOWED_SETTINGS_KEYS = frozenset(("phases", "execution", "origins", "launchArgs", "requestedEnvelope", "defaultsSnapshot", "artifacts"))
LAUNCH_ARG_KEYS = frozenset(("fork", "compactAt", "compactFirst", "startRevision", "verdictWait",
                             "verification", "summaryInterval", "changePlan"))
ALLOWED_EXECUTION_KEYS = frozenset(("kind", "workspace", "memory", "cycles", "holdAfter", "ending", "earlySetup", "aimsToUnblock", "placement"))
ALLOWED_PHASE_KEYS = {
    "generate": frozenset(("enabled", "client", "model", "effort", "session", "compactAt", "kind", "generatedBrief", "recordPath")),
    "setup": frozenset(("enabled", "client", "model", "effort", "recordPath")),
    "domain": frozenset(("enabled", "client", "model", "effort", "session", "handover", "handoverCompactAt", "prompt", "proofMode")),
    "review": frozenset(("enabled", "client", "model", "effort", "session", "cycles", "handover", "compactAt", "raw")),
}
ALLOWED_PROMPT_PHASE_KEYS = frozenset((
    "templateName",
    "templatePath",
    "templateSha256",
    "handoffPath",
    "handoffSha256",
    "kind",
    "first",
    "continue",
    "inlineFirst",
    "inlineContinue",
    "firstInline",
    "continueInline",
    "placeholders",
    "withheld",
))

EXPLICIT_ORIGINS = frozenset(("entry", "frontmatter", "cli", "amended", "rebinding", "workflow"))


class Problem(queue_settings.Problem):
    """Validation or operational error on a durable brief."""


class ConflictError(Problem):
    """Immutable revision conflict or unmergeable concurrent edit."""

    def __init__(self, message: str, *, expected: str | None = None, actual: str | None = None,
                 conflicts: list[dict] | None = None):
        super().__init__(message)
        self.expected = expected
        self.actual = actual
        self.conflicts = conflicts or []


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_json_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def pretty_json(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalize_body(body: str) -> str:
    text = body.replace("\r\n", "\n").replace("\r", "\n")
    text = text.strip("\n")
    if not text:
        return ""
    lines = [line.rstrip(" \t") for line in text.split("\n")]
    return "\n".join(lines).rstrip("\n") + "\n"


def canonical_definition_payload(definition: dict) -> dict:
    payload = copy.deepcopy(definition)
    payload.pop("definitionSha256", None)
    payload.pop("delivery", None)
    return payload


def definition_digest(body: str, definition: dict) -> str:
    """Exact SHA-256 of a durable brief's immutable definition.

    Covers:
      1. The format tag (`durable-brief/v1\\n`)
      2. Normalized authored Markdown body (`normalize_body(body)`)
      3. NUL separator (`\\n\\0`)
      4. Canonical compact sorted-key UTF-8 JSON of `definition` excluding `definitionSha256` and `delivery`.

    Excludes the top frontmatter's own `definitionSha256` field and the entire delivery section
    (runtime bindings, changelog, runs, results, annotations, applied events).
    """
    raw = (
        f"{FORMAT}\n".encode("utf-8")
        + normalize_body(body).encode("utf-8")
        + b"\n\0"
        + canonical_json_bytes(canonical_definition_payload(definition))
        + b"\n"
    )
    return sha256_bytes(raw)


def _get_nested(obj: dict, path: tuple[str, ...], default=None):
    cur = obj
    for part in path:
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _set_nested(obj: dict, path: tuple[str, ...], value) -> None:
    cur = obj
    for part in path[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[path[-1]] = value


def _extract_marked_json(text: str, start_marker: str, end_marker: str, label: str) -> tuple[dict | None, tuple[int, int] | None]:
    start = text.find(start_marker)
    end = text.find(end_marker)
    if start == -1 and end == -1:
        return None, None
    if start == -1 or end == -1 or end < start:
        raise Problem(f"{label}: mismatched markers ({start_marker} / {end_marker})")
    if text.find(start_marker, start + len(start_marker)) != -1:
        raise Problem(f"{label}: duplicate start marker ({start_marker})")
    block = text[start + len(start_marker):end]
    matches = list(re.finditer(r"```json[ \t]*\r?\n(.*?)\r?\n```", block, re.S))
    if not matches:
        raise Problem(f"{label}: missing fenced ```json payload inside markers")
    try:
        parsed = json.loads(matches[-1].group(1))
    except ValueError as exc:
        raise Problem(f"{label}: invalid JSON payload: {exc}") from None
    if not isinstance(parsed, dict):
        raise Problem(f"{label}: JSON payload must be an object")
    return parsed, (start, end + len(end_marker))


def _parse_frontmatter_scalars(raw_header: str) -> tuple[dict[str, str], bool]:
    """Parse flat frontmatter key-value lines. Returns (dict, is_durable_candidate)."""
    scalars: dict[str, str] = {}
    legacy: dict[str, str] = {}
    has_durable_key = False
    for lineno, line in enumerate(raw_header.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if m := LEGACY_KEY_RE.match(line):
            legacy[m.group(1)] = m.group(2)
            continue
        k, sep, v = line.partition(":")
        if not sep:
            raise Problem(f"frontmatter line {lineno}: expected `key: value`, got {line!r}")
        key, val = k.strip(), v.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key in DURABLE_HEADER_KEYS or key == "format":
            has_durable_key = True
        scalars[key] = val
    if has_durable_key:
        if legacy:
            raise Problem("frontmatter mixes durable brief header keys with legacy `queue.*` keys")
        return scalars, True
    if scalars and not legacy:
        # Unknown non-queue keys in frontmatter when `format` is absent: keep only if harmless metadata,
        # unless someone misspelled `format` or `queue.KEY`.
        for key in scalars:
            if key.startswith("queue") and not key.startswith("queue."):
                raise Problem(f"frontmatter key {key!r}: expected `queue.<setting>`")
    return legacy, False


def is_durable_text(text: str) -> bool:
    """Quick check whether TEXT declares a durable brief header or marker."""
    if DEF_START in text:
        return True
    m = FRONTMATTER_RE.match(text)
    if not m:
        return False
    for line in m.group(1).splitlines():
        if re.match(r"^\s*format\s*:\s*durable-brief/", line):
            return True
    return False


DIRECTION = re.compile(r"^(#{2,4})[ \t]+Direction and progress[ \t]*$", re.I | re.M)
STOP_CLAIM = re.compile(r"^#{1,6}[ \t]+Stopping point\b", re.I | re.M)


def strip_for_body(text: str) -> str:
    """Return the human-authored Markdown body of a durable, legacy-frontmatter, or headerless brief."""
    parsed = parse(text, strict=False)
    return parsed["body"]


def extract_flat_settings(definition: dict) -> dict[str, str]:
    """Derive the flat `queue_settings.DEFAULTS`-compatible settings dict from a durable definition."""
    out: dict[str, str] = {}
    phases = (definition.get("settings") or {}).get("phases") or {}
    execution = (definition.get("settings") or {}).get("execution") or {}
    prompts = definition.get("prompts") or {}

    gen = phases.get("generate") or {}
    out["generate"] = "none" if not gen.get("enabled") else str(gen.get("model") or run_record.GENERATE_MODEL)
    out["generateClient"] = str(gen.get("client") or queue_settings.DEFAULTS["generateClient"])
    out["generateEffort"] = str(gen.get("effort") or queue_settings.DEFAULTS["generateEffort"])
    out["generateSession"] = str(gen.get("session") or queue_settings.DEFAULTS["generateSession"])
    out["generateCompactAt"] = str(gen.get("compactAt") or queue_settings.DEFAULTS["generateCompactAt"])
    out["generateKind"] = str(gen.get("kind") or queue_settings.DEFAULTS["generateKind"])
    out["generatedBrief"] = str(gen.get("generatedBrief") or queue_settings.DEFAULTS["generatedBrief"])

    setup = phases.get("setup") or {}
    out["setup"] = "none" if not setup.get("enabled") else str(setup.get("model") or queue_settings.DEFAULTS["setup"])
    out["setupClient"] = str(setup.get("client") or queue_settings.DEFAULTS["setupClient"])
    out["setupEffort"] = str(setup.get("effort") or queue_settings.DEFAULTS["setupEffort"])

    dom = phases.get("domain") or {}
    out["client"] = str(dom.get("client") or queue_settings.DEFAULTS["client"])
    out["model"] = str(dom.get("model") or queue_settings.DEFAULTS["model"])
    out["effort"] = str(dom.get("effort") or queue_settings.DEFAULTS["effort"])
    out["session"] = str(dom.get("session") or queue_settings.DEFAULTS["session"])
    out["handover"] = str(dom.get("handover") or queue_settings.DEFAULTS["handover"])
    out["handoverCompactAt"] = str(dom.get("handoverCompactAt") or queue_settings.DEFAULTS["handoverCompactAt"])
    out["prompt"] = str(dom.get("prompt") or queue_settings.DEFAULTS["prompt"])
    out["proofMode"] = str(dom.get("proofMode") or queue_settings.DEFAULTS["proofMode"])

    out["workspace"] = str(execution.get("workspace") or queue_settings.DEFAULTS["workspace"])
    out["holdAfter"] = str(execution.get("holdAfter") or queue_settings.DEFAULTS["holdAfter"])
    out["ending"] = execution.get("ending", "bounded")
    out["earlySetup"] = execution.get("earlySetup", "no")
    aims = execution.get("aimsToUnblock")
    if isinstance(aims, list):
        out["aimsToUnblock"] = ", ".join(str(x) for x in aims if str(x).strip())
    else:
        out["aimsToUnblock"] = str(aims or "")
    out["memory"] = str(execution.get("memory") or queue_settings.DEFAULTS["memory"])
    out["cycles"] = str(execution.get("cycles") if execution.get("cycles") is not None else queue_settings.DEFAULTS["cycles"])
    out["kind"] = str(execution.get("kind") or queue_settings.DEFAULTS["kind"])

    rev = phases.get("review") or {}
    if not rev.get("enabled"):
        out["review"] = "none"
    else:
        raw_rev = rev.get("raw") or {}
        out["review"] = str(rev.get("model") or raw_rev.get("model") or run_record.REVIEW_AUTO)
    out["reviewClient"] = str(rev.get("client") or queue_settings.DEFAULTS["reviewClient"])
    out["reviewEffort"] = str(rev.get("effort") or queue_settings.DEFAULTS["reviewEffort"])
    out["reviewSession"] = str(rev.get("session") or queue_settings.DEFAULTS["reviewSession"])
    out["reviewCycles"] = str(rev.get("cycles") if rev.get("cycles") is not None else queue_settings.DEFAULTS["reviewCycles"])
    out["reviewHandover"] = str(rev.get("handover") or queue_settings.DEFAULTS["reviewHandover"])
    out["reviewCompactAt"] = str(rev.get("compactAt") or queue_settings.DEFAULTS["reviewCompactAt"])

    # Inline prompt overrides
    out["first"] = str((prompts.get("domain") or {}).get("inlineFirst") or "")
    out["continue"] = str((prompts.get("domain") or {}).get("inlineContinue") or "")
    out["setupFirst"] = str((prompts.get("setup") or {}).get("inlineFirst") or "")
    out["setupContinue"] = str((prompts.get("setup") or {}).get("inlineContinue") or "")
    out["reviewFirst"] = str((prompts.get("review") or {}).get("inlineFirst") or "")
    out["reviewContinue"] = str((prompts.get("review") or {}).get("inlineContinue") or "")
    return out


def validate_definition(definition: dict, *, root: Path | None = None, check_plan: bool = False) -> dict:
    """Validate durable definition schema, version, and every executable setting key before dispatch."""
    if not isinstance(definition, dict):
        raise Problem("definition: must be a JSON object")
    schema = definition.get("schema")
    if schema not in SUPPORTED_FORMATS:
        raise Problem(f"format: unsupported durable brief version {schema!r}; supported: {', '.join(SUPPORTED_FORMATS)}")
    unknown_top = sorted(set(definition) - ALLOWED_DEFINITION_KEYS)
    if unknown_top:
        raise Problem(f"definition: unknown field(s) {', '.join(unknown_top)}")
    record_kind = definition.get("recordKind")
    if record_kind not in RECORD_KINDS:
        raise Problem(f"recordKind: expected one of {', '.join(RECORD_KINDS)}, got {record_kind!r}")

    identity = definition.get("identity")
    if not isinstance(identity, dict):
        raise Problem("identity: must be an object")
    brief_id = identity.get("briefId")
    if not isinstance(brief_id, str) or not brief_id.strip():
        raise Problem("identity.briefId: must be a non-empty string")
    revision = identity.get("revision")
    if type(revision) is not int or revision < 1:
        raise Problem(f"identity.revision: must be an integer >= 1, got {revision!r}")
    predecessor = identity.get("predecessor")
    if predecessor is not None and (not isinstance(predecessor, str) or not HEX64.fullmatch(predecessor)):
        raise Problem(f"identity.predecessor: must be null or a 64-hex SHA-256 digest, got {predecessor!r}")
    if revision > 1 and predecessor is None and (identity.get("lineage") or {}).get("kind") != "legacy-import":
        raise Problem("identity.predecessor: revision > 1 requires its predecessor digest")
    lineage = identity.get("lineage")
    if not isinstance(lineage, dict) or lineage.get("kind") not in LINEAGE_KINDS:
        raise Problem(f"identity.lineage.kind: must be one of {', '.join(LINEAGE_KINDS)}")

    settings = definition.get("settings")
    if not isinstance(settings, dict):
        raise Problem("settings: must be an object")
    if "artifacts" in settings:
        try:
            brief_artifacts.validate(settings["artifacts"])
        except queue_settings.Problem as exc:
            raise Problem(str(exc)) from None
    unknown_settings = sorted(set(settings) - ALLOWED_SETTINGS_KEYS)
    if unknown_settings:
        raise Problem(f"settings: unknown field(s) {', '.join(unknown_settings)}")
    for name, fields, allowed in (("settings.launchArgs", settings.get("launchArgs", {}), LAUNCH_ARG_KEYS),
                                  ("wholeBrief", definition.get("wholeBrief", {}), WHOLE_BRIEF_FIELDS)):
        if not isinstance(fields, dict):
            raise Problem(f"{name}: must be an object")
        if unknown := sorted(set(fields) - set(allowed)):
            raise Problem(f"{name}: unknown setting(s) {', '.join(unknown)}")

    phases = settings.get("phases")
    if not isinstance(phases, dict):
        raise Problem("settings.phases: must be an object")
    unknown_phases = sorted(set(phases) - set(ALLOWED_PHASE_KEYS))
    if unknown_phases:
        raise Problem(f"settings.phases: unknown phase(s) {', '.join(unknown_phases)}")
    for phase_name, allowed in ALLOWED_PHASE_KEYS.items():
        if phase_name not in phases:
            raise Problem(f"settings.phases.{phase_name}: missing required phase configuration")
        pdoc = phases[phase_name]
        if not isinstance(pdoc, dict):
            raise Problem(f"settings.phases.{phase_name}: must be an object")
        bad = sorted(set(pdoc) - allowed)
        if bad:
            raise Problem(f"settings.phases.{phase_name}: unknown setting(s) {', '.join(bad)}")
        if type(pdoc.get("enabled")) is not bool:
            raise Problem(f"settings.phases.{phase_name}.enabled: must be true or false")
        if record_kind == "runnable":
            required = allowed - {"recordPath", "raw"}
            if missing := sorted(required - set(pdoc)):
                raise Problem(f"settings.phases.{phase_name}: missing setting(s) {', '.join(missing)}")
            if phase_name == "domain" and not pdoc["enabled"]:
                raise Problem("settings.phases.domain.enabled: a runnable brief requires a domain phase")
            if phase_name != "domain" and pdoc["enabled"] != (pdoc["model"] != "none"):
                raise Problem(f"settings.phases.{phase_name}.enabled: inconsistent with model")

    execution = settings.get("execution")
    if not isinstance(execution, dict):
        raise Problem("settings.execution: must be an object")
    bad_exec = sorted(set(execution) - ALLOWED_EXECUTION_KEYS)
    if bad_exec:
        raise Problem(f"settings.execution: unknown setting(s) {', '.join(bad_exec)}")
    # Earlier v1 definitions did not store these opt-ins. Keep their definition bytes untouched.
    if record_kind == "runnable" and (missing := sorted(ALLOWED_EXECUTION_KEYS - {"placement", "earlySetup", "ending"} - set(execution))):
        raise Problem(f"settings.execution: missing setting(s) {', '.join(missing)}")

    prompts = definition.get("prompts") or {}
    if not isinstance(prompts, dict):
        raise Problem("prompts: must be an object")
    bad_prompt_phases = sorted(set(prompts) - {"domain", "setup", "generate", "review"})
    if bad_prompt_phases:
        raise Problem(f"prompts: unknown phase(s) {', '.join(bad_prompt_phases)}")
    for pname, pval in prompts.items():
        if not isinstance(pval, dict):
            raise Problem(f"prompts.{pname}: must be an object")
        bad_pk = sorted(set(pval) - ALLOWED_PROMPT_PHASE_KEYS)
        if bad_pk:
            raise Problem(f"prompts.{pname}: unknown field(s) {', '.join(bad_pk)}")

    # Validate members defaults if present
    members = definition.get("members") or {}
    if members:
        if not isinstance(members, dict):
            raise Problem("members: must be an object")
        mdef = members.get("defaults") or {}
        if not isinstance(mdef, dict):
            raise Problem("members.defaults: must be an object")
        import rounds as rounds_mod
        for mphase, fields in mdef.items():
            if mphase not in rounds_mod.PHASE_FIELDS:
                raise Problem(f"members.defaults.{mphase}: unknown phase")
            if not isinstance(fields, dict):
                raise Problem(f"members.defaults.{mphase}: must be an object")
            bad_mf = sorted(set(fields) - set(rounds_mod.PHASE_FIELDS[mphase]))
            if bad_mf:
                raise Problem(f"members.defaults.{mphase}: unknown field(s) {', '.join(bad_mf)}")

    # Validate every executable setting using queue_settings.checked (skipping template file check on
    # shareable copies or clean checkouts where prompts are already embedded in the file).
    if record_kind == "runnable":
        flat = extract_flat_settings(definition)
        # Validate inline texts & enum values via queue_settings.checked (root=None when prompt is embedded)
        domain_embedded = bool((prompts.get("domain") or {}).get("first") and (prompts.get("domain") or {}).get("continue"))
        check_root = None if domain_embedded else root
        source_hint = (lineage.get("copyPath") or lineage.get("sourcePath"))
        queue_settings.checked(flat, root=check_root, source=source_hint)
        queue_settings.validate_early_setup(flat, definition)
        queue_settings.validate_verbatim(flat)
        if flat["prompt"] == "verbatim" and any(prompts["domain"].get(k) != flat[k] for k in ("first", "continue")):
            raise Problem("verbatim domain prompts differ from the approved inline texts")
        if check_plan:
            if phases["domain"].get("enabled"):
                try:
                    agent_client.plan(flat["client"], flat["model"], flat["effort"])
                except agent_client.Problem as exc:
                    raise Problem(f"settings.phases.domain: {exc}") from None
            if phases["generate"].get("enabled") and flat["generate"] != "none":
                try:
                    agent_client.plan(flat["generateClient"], flat["generate"], flat["generateEffort"])
                except agent_client.Problem as exc:
                    raise Problem(f"settings.phases.generate: {exc}") from None
            if phases["setup"].get("enabled") and flat["setup"] != "none":
                try:
                    agent_client.plan(flat["setupClient"], flat["setup"], flat["setupEffort"])
                except agent_client.Problem as exc:
                    raise Problem(f"settings.phases.setup: {exc}") from None
            if phases["review"].get("enabled") and flat["review"] != "none":
                rc, rm, reff = run_record.resolve_review(
                    flat["reviewClient"], flat["review"], flat["reviewEffort"], flat["client"], flat["model"]
                )
                try:
                    agent_client.plan(rc, rm, reff)
                except agent_client.Problem as exc:
                    raise Problem(f"settings.phases.review: {exc}") from None
    return definition


def validate_delivery(delivery: dict, brief_id: str, expected_sha: str) -> dict:
    if not isinstance(delivery, dict):
        raise Problem("delivery: must be a JSON object")
    if delivery.get("schema") != DELIVERY_SCHEMA:
        raise Problem(f"delivery.schema: expected {DELIVERY_SCHEMA!r}, got {delivery.get('schema')!r}")
    if delivery.get("briefId") != brief_id:
        raise Problem(f"delivery.briefId ({delivery.get('briefId')!r}) differs from definition briefId ({brief_id!r})")
    if delivery.get("definitionSha256") != expected_sha:
        raise ConflictError(
            f"delivery.definitionSha256 ({delivery.get('definitionSha256')}) differs from definition ({expected_sha})",
            expected=expected_sha,
            actual=delivery.get("definitionSha256"),
        )
    for list_key in ("runtimeBindings", "changelog", "runs", "annotations"):
        if list_key in delivery and not isinstance(delivery[list_key], list):
            raise Problem(f"delivery.{list_key}: must be a list")
    for b in delivery.get("runtimeBindings") or []:
        if not isinstance(b, dict) or b.get("state") not in BINDING_STATES:
            raise Problem(f"delivery.runtimeBindings: invalid binding state {b.get('state') if isinstance(b, dict) else b!r}")
    return delivery


def parse(text: str, *, strict: bool = True, root: Path | None = None, check_plan: bool = False) -> dict:
    """Parse a durable brief (`durable-brief/v1`), legacy `queue.KEY:` brief, or headerless Markdown."""
    m = FRONTMATTER_RE.match(text)
    header_raw = m.group(1) if m else ""
    rest = text[m.end():] if m else text
    scalars, is_durable = _parse_frontmatter_scalars(header_raw) if m else ({}, False)

    if not is_durable:
        if DEF_START in rest or DEL_START in rest:
            raise Problem("durable-brief structured markers present without a `format: durable-brief/v1` frontmatter header")
        # Legacy flat frontmatter or headerless file
        if strict and scalars:
            legacy_check = {k: v for k, v in scalars.items() if k != "family"}
            queue_settings.checked(legacy_check, root=root)
        return {
            "kind": "legacy",
            "format": "legacy-flat" if scalars else "legacy-headerless",
            "header": scalars,
            "body": rest,
            "raw": text,
        }

    fmt = scalars.get("format")
    if fmt not in SUPPORTED_FORMATS:
        raise Problem(f"format: unsupported durable brief version {fmt!r}; supported: {', '.join(SUPPORTED_FORMATS)}")
    unknown_hdr = sorted(set(scalars) - DURABLE_HEADER_KEYS)
    if unknown_hdr:
        raise Problem(f"frontmatter: unknown durable brief header key(s) {', '.join(unknown_hdr)}")

    definition, def_span = _extract_marked_json(rest, DEF_START, DEF_END, "durable-brief definition")
    if definition is None or def_span is None:
        raise Problem("durable-brief/v1 file is missing its definition block (`<!-- durable-brief:definition:start -->`)")
    delivery, del_span = _extract_marked_json(rest, DEL_START, DEL_END, "durable-brief delivery")

    if del_span is not None and del_span[0] < def_span[1]:
        raise Problem("durable-brief delivery block must follow the definition block")

    body = rest[:def_span[0]]
    # Ensure no stray prose silently sits between definition end and delivery start (or EOF)
    trailing_start = def_span[1]
    trailing_end = del_span[0] if del_span is not None else len(rest)
    between = rest[trailing_start:trailing_end].strip()
    after_delivery = rest[del_span[1]:].strip() if del_span is not None else ""
    if strict and (between or after_delivery):
        raise Problem(
            "unexpected text outside the authored body and durable brief blocks: edit the Markdown body above "
            "`<!-- durable-brief:definition:start -->` through an amendment instead"
        )

    validate_definition(definition, root=root, check_plan=check_plan)
    ident = definition["identity"]
    brief_id = ident["briefId"]
    revision = ident["revision"]
    predecessor = ident.get("predecessor")
    record_kind = definition["recordKind"]

    # Header consistency checks
    if scalars.get("briefId") != brief_id:
        raise Problem(f"frontmatter.briefId ({scalars.get('briefId')!r}) differs from definition ({brief_id!r})")
    if scalars.get("revision") != str(revision):
        raise Problem(f"frontmatter.revision ({scalars.get('revision')!r}) differs from definition ({revision!r})")
    hdr_pred = None if scalars.get("predecessor") in (None, "", "null", "none") else scalars.get("predecessor")
    if hdr_pred != predecessor:
        raise Problem(f"frontmatter.predecessor ({hdr_pred!r}) differs from definition ({predecessor!r})")
    if scalars.get("recordKind") != record_kind:
        raise Problem(f"frontmatter.recordKind ({scalars.get('recordKind')!r}) differs from definition ({record_kind!r})")

    artifacts = definition["settings"].get("artifacts")
    try:
        expected_body = brief_artifacts.with_section(body, artifacts)
    except queue_settings.Problem as exc:
        raise Problem(str(exc)) from None
    if normalize_body(expected_body) != normalize_body(body):
        raise Problem("attached artifact section differs from the admitted settings")
    computed = definition_digest(body, definition)
    claimed = scalars.get("definitionSha256")
    if not claimed or not HEX64.fullmatch(claimed):
        raise Problem(f"frontmatter.definitionSha256: invalid digest {claimed!r}")
    if claimed != computed:
        raise ConflictError(
            f"definitionSha256 mismatch for {brief_id} rev {revision}: header claims {claimed}, actual content hashes to {computed}",
            expected=claimed,
            actual=computed,
        )

    if delivery is None:
        delivery = empty_delivery(brief_id, computed)
    else:
        validate_delivery(delivery, brief_id, computed)

    return {
        "kind": "durable",
        "format": fmt,
        "header": {
            "format": fmt,
            "briefId": brief_id,
            "revision": revision,
            "definitionSha256": computed,
            "predecessor": predecessor,
            "recordKind": record_kind,
        },
        "body": normalize_body(body),
        "definition": definition,
        "delivery": delivery,
        "definitionSha256": computed,
        "raw": text,
    }


def read_admitted(path: Path, digest: str) -> dict:
    """Recheck the definition at the point of use. Delivery changes do not affect this comparison."""
    try:
        doc = parse(path.read_text(), strict=True)
    except OSError as exc:
        raise Problem(f"cannot read admitted brief {path}: {exc}") from None
    if doc.get("definitionSha256") != digest or doc["header"]["recordKind"] != "runnable":
        raise ConflictError(f"{path} differs from the admitted durable brief {digest}",
                            expected=digest, actual=doc.get("definitionSha256"))
    return doc


def empty_delivery(brief_id: str, def_sha: str) -> dict:
    return {
        "schema": DELIVERY_SCHEMA,
        "briefId": brief_id,
        "definitionSha256": def_sha,
        "runtimeBindings": [],
        "changelog": [],
        "runs": [],
        "results": {
            "status": "open",
            "summary": "Not yet executed.",
            "scope": None,
            "caveats": [],
            "consumedDefinitionSha256": None,
            "consumedRevision": None,
            "resultRevision": None,
            "publicationState": "pending-publication",
            "items": [],
            "evidenceLinks": [],
            "bootstrapRecovered": False,
        },
        "annotations": [],
        "appliedEvents": {},
    }


def _load_template(root: Path | None, rel_path: str) -> tuple[str | None, str | None, str | None]:
    """Return (first, continue, sha256) for a two-section prompt template, or (None, None, None) if unavailable."""
    if root is None:
        return None, None, None
    path = root / rel_path
    if not path.is_file():
        return None, None, None
    raw = path.read_bytes()
    digest = sha256_bytes(raw)
    try:
        first, cont = run_record.template_texts(raw.decode("utf-8"), {}, rel_path)
    except (UnicodeDecodeError, run_record.Problem):
        return None, None, digest
    return first.rstrip("\n"), cont.rstrip("\n"), digest


def build_prompts(root: Path | None, flat: dict[str, str], *, embed_templates: bool = True) -> dict:
    """Embed selected prompt templates and inline overrides with exact multiline text and placeholders."""
    prompts: dict[str, dict] = {}
    prompt_name = flat.get("prompt") or queue_settings.KIND_PROMPT.get(flat.get("kind", "pull-requests"), "aspirational")
    if prompt_name == queue_settings.BY_KIND:
        prompt_name = queue_settings.KIND_PROMPT.get(flat.get("kind", "pull-requests"), "aspirational")
    dom_path = queue_settings.PROMPT_TEMPLATE.format(prompt_name)
    t_first, t_cont, t_sha = _load_template(root, dom_path) if embed_templates else (None, None, None)
    inline_first = flat.get("first") or ""
    inline_cont = flat.get("continue") or ""
    prompts["domain"] = {
        "templateName": prompt_name,
        "templatePath": dom_path,
        "templateSha256": t_sha,
        "first": inline_first or t_first or "",
        "continue": inline_cont or t_cont or "",
        "inlineFirst": inline_first,
        "inlineContinue": inline_cont,
        "firstInline": bool(inline_first),
        "continueInline": bool(inline_cont),
        "placeholders": list(queue_settings.TEXT_KEYS["first"]),
    }

    if flat.get("setup", "none") != "none" or flat.get("setupFirst") or flat.get("setupContinue"):
        s_first, s_cont, s_sha = _load_template(root, run_record.SETUP_TEMPLATE) if embed_templates else (None, None, None)
        s_in_f, s_in_c = flat.get("setupFirst") or "", flat.get("setupContinue") or ""
        prompts["setup"] = {
            "templateName": "setup-agent",
            "templatePath": run_record.SETUP_TEMPLATE,
            "templateSha256": s_sha,
            "first": s_in_f or s_first or "",
            "continue": s_in_c or s_cont or "",
            "inlineFirst": s_in_f,
            "inlineContinue": s_in_c,
            "firstInline": bool(s_in_f),
            "continueInline": bool(s_in_c),
            "placeholders": list(queue_settings.TEXT_KEYS["setupFirst"]),
        }

    if flat.get("generate", "none") != "none":
        g_kind = flat.get("generateKind") or "pull-requests"
        g_tpl, g_handoff = run_record.GENERATE_KINDS.get(g_kind, (run_record.GENERATE_TEMPLATE, run_record.GENERATE_HANDOFF))
        g_first, g_cont, g_sha = _load_template(root, g_tpl) if embed_templates else (None, None, None)
        h_sha = sha256_bytes((root / g_handoff).read_bytes()) if (root and (root / g_handoff).is_file()) else None
        prompts["generate"] = {
            "kind": g_kind,
            "templatePath": g_tpl,
            "templateSha256": g_sha,
            "handoffPath": g_handoff,
            "handoffSha256": h_sha,
            "first": g_first or "",
            "continue": g_cont or "",
            "firstInline": False,
            "continueInline": False,
            "placeholders": ["input", "output", "record", "routing", "lookup", "handoff"],
        }

    if flat.get("review", "none") != "none" or flat.get("reviewFirst") or flat.get("reviewContinue"):
        r_first, r_cont, r_sha = _load_template(root, run_record.REVIEW_TEMPLATE) if embed_templates else (None, None, None)
        r_in_f, r_in_c = flat.get("reviewFirst") or "", flat.get("reviewContinue") or ""
        prompts["review"] = {
            "templateName": "review-agent",
            "templatePath": run_record.REVIEW_TEMPLATE,
            "templateSha256": r_sha,
            "first": r_in_f or r_first or "",
            "continue": r_in_c or r_cont or "",
            "inlineFirst": r_in_f,
            "inlineContinue": r_in_c,
            "firstInline": bool(r_in_f),
            "continueInline": bool(r_in_c),
            "placeholders": list(queue_settings.TEXT_KEYS["reviewFirst"]),
        }
    return prompts


def build_runtime_rules(flat: dict[str, str], *, members: dict | None = None) -> dict:
    """Explicit selection rules and binding points for values resolved only at execution."""
    def _session_rule(val: str, scope: dict) -> dict:
        if val == "previous":
            return {"rule": "previous", "value": "previous", "bindingPoint": "phase-start", "scope": scope}
        if val == "new":
            return {"rule": "new", "value": "new", "bindingPoint": "phase-start", "scope": scope}
        return {"rule": "fixed", "value": val, "bindingPoint": "admission", "scope": scope}

    rules: dict = {
        "hostAuthority": list(HOST_AUTHORITY),
        "phases": {
            "generate": {
                "enabled": flat.get("generate", "none") != "none",
                "session": _session_rule(
                    flat.get("generateSession", "previous"),
                    {"generateKind": flat.get("generateKind", "pull-requests"), "generateClient": flat.get("generateClient", "codex")},
                ),
            },
            "setup": {
                "enabled": flat.get("setup", "none") != "none",
                "session": {"rule": "new", "value": "new", "bindingPoint": "phase-start", "scope": {"client": flat.get("setupClient", run_record.SETUP_CLIENT)}},
            },
            "domain": {
                "enabled": True,
                "session": _session_rule(
                    flat.get("session", "previous"),
                    {"client": flat.get("client", "codex"), "kind": flat.get("kind", "pull-requests")},
                ),
                "handover": {
                    "rule": flat.get("handover", "compact"),
                    "threshold": flat.get("handoverCompactAt", "450k"),
                    "bindingPoint": "phase-start",
                },
            },
            "review": {
                "enabled": flat.get("review", "none") != "none",
                "profile": {
                    "rule": "disabled" if flat.get("review", "none") == "none"
                    else ("opposing-family" if flat.get("review") == run_record.REVIEW_AUTO or flat.get("reviewClient") == run_record.REVIEW_AUTO else "explicit"),
                    "bindingPoint": "review-start",
                },
                "session": _session_rule(
                    flat.get("reviewSession", "previous"),
                    {"reviewClient": flat.get("reviewClient", run_record.REVIEW_AUTO)},
                ),
                "handover": {
                    "rule": flat.get("reviewHandover", "compact"),
                    "threshold": flat.get("reviewCompactAt", run_record.REVIEW_COMPACT),
                    "bindingPoint": "review-start",
                },
            },
        },
    }
    if members and (members.get("defaults") or {}).get("domain"):
        dom_m = members["defaults"]["domain"]
        rules["members"] = {
            "domainSession": {
                "rule": dom_m.get("session", "fresh"),
                "forkLife": dom_m.get("forkLife"),
                "openCases": dom_m.get("openCases"),
                "bindingPoint": "round-release",
            }
        }
    return rules


def _default_bindings(definition: dict) -> list[dict]:
    """Initialize phase bindings distinguishing inactive phases from deferred late-bound phases."""
    phases = definition["settings"]["phases"]
    rules = definition["runtimeRules"]["phases"]
    out = []
    for phase in ("generate", "setup", "domain", "review"):
        pdoc = phases[phase]
        if not pdoc.get("enabled"):
            out.append({
                "phase": phase,
                "state": "inactive",
                "selectionRule": "disabled",
                "bindingPoint": "admission",
            })
        else:
            srule = rules[phase]["session"]
            out.append({
                "phase": phase,
                "state": "deferred",
                "selectionRule": srule["rule"],
                "requestedSession": srule["value"],
                "bindingPoint": srule["bindingPoint"],
                "client": pdoc.get("client"),
                "model": pdoc.get("model"),
                "effort": pdoc.get("effort"),
            })
    return out


def build(
    *,
    brief_id: str,
    body: str,
    flat_settings: dict[str, str],
    origins: dict[str, str],
    root: Path | None = None,
    record_kind: str = "runnable",
    revision: int = 1,
    predecessor: str | None = None,
    queue_name: str | None = None,
    family: dict | str | None = None,
    intent: str | None = None,
    lineage: dict | None = None,
    placement: dict | None = None,
    members: dict | None = None,
    whole_brief: dict | None = None,
    dependencies: dict | None = None,
    launch_args: dict | None = None,
    requested_envelope: dict | None = None,
    defaults_snapshot: dict | None = None,
    prompts: dict | None = None,
    raw_review: dict | None = None,
    actor: str = "brief_queue.py",
    reason: str = "Initial durable brief creation",
    changelog_kind: str = "created",
    event_ref: str | None = None,
    at: str | None = None,
    delivery: dict | None = None,
    embed_templates: bool = True,
    artifacts: dict | None = None,
) -> dict:
    """Build a validated `durable-brief/v1` document dict."""
    flat = {**queue_settings.DEFAULTS, **flat_settings}
    orig = {k: origins.get(k, "built-in") for k in queue_settings.DEFAULTS}
    for k, v in origins.items():
        if k not in orig:
            orig[k] = v

    # Resolve review raw vs effective
    rev_enabled = flat["review"] != "none"
    if raw_review is None:
        raw_review = {
            "client": flat["reviewClient"],
            "model": flat["review"],
            "effort": flat["reviewEffort"],
        }
    if rev_enabled:
        r_client, r_model, r_effort = run_record.resolve_review(
            flat["reviewClient"], flat["review"], flat["reviewEffort"], flat["client"], flat["model"]
        )
    else:
        r_client, r_model, r_effort = flat["reviewClient"], "none", flat["reviewEffort"]

    fam_obj = {"key": family} if isinstance(family, str) else (copy.deepcopy(family) if isinstance(family, dict) else None)
    lin = copy.deepcopy(lineage) if isinstance(lineage, dict) else {"kind": "commissioned"}
    lin.setdefault("kind", "commissioned")

    aims_raw = flat.get("aimsToUnblock") or ""
    aims_list = [x.strip() for x in aims_raw.split(",") if x.strip()] if isinstance(aims_raw, str) else list(aims_raw)

    embedded_prompts = copy.deepcopy(prompts) if prompts is not None else build_prompts(root, flat, embed_templates=embed_templates)

    if defaults_snapshot is None and root is not None:
        kinds_path = root / queue_settings.KINDS
        defaults_snapshot = {
            "kindsFile": queue_settings.KINDS if kinds_path.is_file() else None,
            "kindsSha256": sha256_bytes(kinds_path.read_bytes()) if kinds_path.is_file() else None,
        }

    envelope = copy.deepcopy(requested_envelope) if requested_envelope is not None else {
        "memory": flat["memory"],
        "cycles": int(flat["cycles"]) if str(flat["cycles"]).isdigit() else flat["cycles"],
        "reviewCycles": int(flat["reviewCycles"]) if str(flat["reviewCycles"]).isdigit() else flat["reviewCycles"],
    }

    definition = {
        "schema": FORMAT,
        "recordKind": record_kind,
        "identity": {
            "briefId": brief_id,
            "queueName": queue_name or brief_id,
            "family": fam_obj,
            "revision": revision,
            "predecessor": predecessor,
            "intent": intent or flat.get("kind") or "product",
            "lineage": lin,
        },
        "settings": {
            "phases": {
                "generate": {
                    "enabled": flat["generate"] != "none",
                    "client": flat["generateClient"],
                    "model": flat["generate"],
                    "effort": flat["generateEffort"],
                    "session": flat["generateSession"],
                    "compactAt": flat["generateCompactAt"],
                    "kind": flat["generateKind"],
                    "generatedBrief": flat["generatedBrief"],
                },
                "setup": {
                    "enabled": flat["setup"] != "none",
                    "client": flat["setupClient"],
                    "model": flat["setup"],
                    "effort": flat["setupEffort"],
                },
                "domain": {
                    "enabled": True,
                    "client": flat["client"],
                    "model": flat["model"],
                    "effort": flat["effort"],
                    "session": flat["session"],
                    "handover": flat["handover"],
                    "handoverCompactAt": flat["handoverCompactAt"],
                    "prompt": flat["prompt"],
                    "proofMode": flat["proofMode"],
                },
                "review": {
                    "enabled": rev_enabled,
                    "client": r_client,
                    "model": r_model,
                    "effort": r_effort,
                    "session": flat["reviewSession"],
                    "cycles": str(flat["reviewCycles"]),
                    "handover": flat["reviewHandover"],
                    "compactAt": flat["reviewCompactAt"],
                    "raw": raw_review,
                },
            },
            "execution": {
                "kind": flat["kind"],
                "workspace": flat["workspace"],
                "memory": flat["memory"],
                "cycles": str(flat["cycles"]),
                "holdAfter": flat["holdAfter"],
                "ending": flat["ending"],
                "earlySetup": flat["earlySetup"],
                "aimsToUnblock": aims_list,
                "placement": placement or {"position": "end", "other": None},
            },
            "origins": orig,
            "launchArgs": copy.deepcopy(launch_args or {}),
            "requestedEnvelope": envelope,
            "defaultsSnapshot": copy.deepcopy(defaults_snapshot or {}),
        },
        "prompts": embedded_prompts,
        "members": copy.deepcopy(members or {}),
        "wholeBrief": copy.deepcopy(whole_brief or {}),
        "dependencies": copy.deepcopy(dependencies or {}),
        "runtimeRules": build_runtime_rules(flat, members=members),
        "withheld": [],
    }
    if artifacts is not None:
        definition["settings"]["artifacts"] = copy.deepcopy(artifacts)
    validate_definition(definition, root=root)
    norm_body = normalize_body(brief_artifacts.with_section(body, artifacts))
    def_sha = definition_digest(norm_body, definition)

    if delivery is None:
        stamp = at or now_utc()
        deliv = empty_delivery(brief_id, def_sha)
        deliv["runtimeBindings"] = _default_bindings(definition)
        ev_id = _make_event_id(changelog_kind, brief_id, def_sha, event_ref or "init")
        deliv["changelog"].append({
            "eventId": ev_id,
            "at": stamp,
            "priorRevision": None,
            "newRevision": revision,
            "priorDefinitionSha256": predecessor,
            "newDefinitionSha256": def_sha,
            "actor": actor,
            "kind": changelog_kind,
            "affected": ["definition", "body"],
            "changes": [],
            "reason": reason,
            "eventRef": event_ref,
        })
        deliv["appliedEvents"][ev_id] = {"at": stamp, "kind": changelog_kind}
    else:
        deliv = copy.deepcopy(delivery)
        deliv["briefId"] = brief_id
        deliv["definitionSha256"] = def_sha
        validate_delivery(deliv, brief_id, def_sha)

    doc = {
        "kind": "durable",
        "format": FORMAT,
        "header": {
            "format": FORMAT,
            "briefId": brief_id,
            "revision": revision,
            "definitionSha256": def_sha,
            "predecessor": predecessor,
            "recordKind": record_kind,
        },
        "body": norm_body,
        "definition": definition,
        "delivery": deliv,
        "definitionSha256": def_sha,
    }
    doc["raw"] = render(doc)
    return doc


def _make_event_id(*parts) -> str:
    return "ev-" + sha256_bytes(canonical_json_bytes(list(parts)))[:16]


def _render_frontmatter(header: dict) -> str:
    pred = header.get("predecessor") or "null"
    lines = [
        "---",
        f"format: {header['format']}",
        f"briefId: {header['briefId']}",
        f"revision: {header['revision']}",
        f"definitionSha256: {header['definitionSha256']}",
        f"predecessor: {pred}",
        f"recordKind: {header['recordKind']}",
        "---",
    ]
    return "\n".join(lines)


def _render_definition_block(definition: dict) -> str:
    return (
        f"{DEF_START}\n"
        "<details>\n"
        "<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>\n\n"
        "```json\n"
        f"{pretty_json(canonical_definition_payload(definition))}\n"
        "```\n"
        "</details>\n"
        f"{DEF_END}"
    )


def _md_cell(value) -> str:
    if value is None or value == "":
        return "—"
    text = str(value).replace("\n", " ").replace("|", "\\|")
    return text[:140] + ("…" if len(text) > 140 else "")


def _short_token(value: str | None, width: int = 12) -> str:
    if not value:
        return "—"
    s = str(value).strip()
    if s.startswith("[WITHHELD:"):
        return s
    token = s.split()[0]
    return token[:width]


def _render_delivery_block(doc: dict) -> str:
    delivery = doc["delivery"]
    header = doc["header"]
    results = delivery.get("results") or {}
    runs = delivery.get("runs") or []
    bindings = delivery.get("runtimeBindings") or []
    changelog = delivery.get("changelog") or []

    lines = [
        DEL_START,
        "## Durable Brief Record",
        "",
        f"- **Brief ID:** `{header['briefId']}` · **Revision:** `{header['revision']}` · "
        f"**Record kind:** `{header['recordKind']}`",
        f"- **Definition SHA-256:** `{header['definitionSha256']}`"
        + (f" · **Predecessor:** `{header['predecessor']}`" if header.get("predecessor") else ""),
        "",
        "### Runs and Results",
        "",
        f"**Status:** `{results.get('status', 'open')}`"
        + (f" · **Publication:** `{results.get('publicationState')}`" if results.get("publicationState") else "")
        + (f" · **Result revision:** `{results.get('resultRevision')}`" if results.get("resultRevision") else ""),
        "",
    ]
    if results.get("summary"):
        lines += [str(results["summary"]), ""]
    if results.get("scope"):
        lines += [f"**Scope:** {results['scope']}", ""]
    if results.get("bootstrapRecovered"):
        lines += ["> Note: includes bootstrap evidence recovered after launch (labeled per entry below).", ""]
    if results.get("caveats"):
        lines.append("**Caveats and open items:**")
        for c in results["caveats"]:
            lines.append(f"- {c}")
        lines.append("")

    if runs:
        lines += [
            "| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in runs:
            usage = r.get("usage") or {}
            usd = f"${usage['usd']:.2f}" if isinstance(usage.get("usd"), (int, float)) else (
                f"ext ${usage['externalCostUsd']:.2f}" if isinstance(usage.get("externalCostUsd"), (int, float)) else "unknown"
            )
            profile = f"{r.get('client') or '?'} / {r.get('model') or '?'} ({r.get('effort') or '?'})"
            rev = _short_token(r.get("landedRevision") or r.get("baseRevision") or r.get("definitionSha256"))
            sess = _short_token(r.get("session"))
            lines.append(
                f"| {_md_cell(r.get('phase'))} | {_md_cell(r.get('attempt', 1))} | {_md_cell(r.get('attemptKind', 'original'))} "
                f"| {_md_cell(r.get('status'))} | {_md_cell(profile)} | `{_md_cell(sess)}` | {_md_cell(usd)} | `{_md_cell(rev)}` |"
            )
        lines.append("")

    if results.get("items"):
        lines += [
            "| Item | Kind | Status | Revision | Receipt / Note |",
            "|---|---|---|---|---|",
        ]
        for item in results["items"]:
            rev = (item.get("revision") or "")[:12]
            detail = item.get("receiptPath") or item.get("note") or ""
            lines.append(
                f"| {_md_cell(item.get('id'))} | {_md_cell(item.get('kind'))} | {_md_cell(item.get('status'))} "
                f"| `{_md_cell(rev)}` | {_md_cell(detail)} |"
            )
        lines.append("")

    if results.get("evidenceLinks"):
        lines.append("**Evidence links:**")
        for link in results["evidenceLinks"]:
            label = link.get("label") or link.get("path")
            path = link.get("path")
            sha = f" (`sha256:{link['sha256'][:12]}`)" if link.get("sha256") else ""
            lines.append(f"- [{label}]({path}){sha}" if path else f"- {label}{sha}")
        lines.append("")

    if bindings:
        lines += [
            "### Runtime Bindings",
            "",
            "| Phase | State | Rule | Binding Point | Session / Target | Receipt |",
            "|---|---|---|---|---|---|",
        ]
        for b in bindings:
            sess = (b.get("resolvedSession") or {}).get("session") if isinstance(b.get("resolvedSession"), dict) else b.get("resolvedSession")
            target = sess or b.get("requestedSession") or "—"
            receipt = b.get("launchReceipt")
            if isinstance(receipt, dict):
                receipt = receipt.get("path") or receipt.get("id") or receipt.get("seal")
            lines.append(
                f"| {_md_cell(b.get('phase'))} | {_md_cell(b.get('state'))} | {_md_cell(b.get('selectionRule'))} "
                f"| {_md_cell(b.get('bindingPoint'))} | `{_md_cell(target)}` | {_md_cell(receipt)} |"
            )
        lines.append("")

    if changelog:
        lines += [
            "### Durable Changelog",
            "",
            "| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |",
            "|---|---|---|---|---|---|",
        ]
        for ch in changelog:
            rev_s = f"{ch.get('priorRevision') or '—'} → {ch.get('newRevision') or '—'}"
            aff = ", ".join(ch.get("affected") or [])
            lines.append(
                f"| {_md_cell(ch.get('at'))} | {_md_cell(rev_s)} | {_md_cell(ch.get('kind'))} "
                f"| {_md_cell(ch.get('actor'))} | {_md_cell(aff)} | {_md_cell(ch.get('reason'))} |"
            )
        lines.append("")

    if doc["definition"].get("withheld"):
        lines.append("### Withheld Fields (Publication / Privacy Policy)")
        lines.append("")
        for w in doc["definition"]["withheld"]:
            lines.append(f"- `{w.get('field')}` — `{w.get('label')}`: {w.get('reason')}")
        lines.append("")

    lines += [
        "<details>",
        f"<summary>Machine-readable runtime bindings, changelog and results ({DELIVERY_SCHEMA})</summary>",
        "",
        "```json",
        pretty_json(delivery),
        "```",
        "</details>",
        DEL_END,
    ]
    return "\n".join(lines)


def render_definition_only(doc: dict) -> str:
    """Render ONLY frontmatter + authored body + definition block (omitting delivery annotations).

    This byte representation is invariant to appending runs, results, bindings, or delivery annotations,
    so canonical-writer raw-file custody (`writer_runs.py` / `.git/itl-writer-v1/run-inputs/<64-hex>`)
    remains valid when results or annotations are delivered.
    """
    body = normalize_body(doc["body"])
    parts = [_render_frontmatter(doc["header"]), "", body.rstrip("\n"), "", _render_definition_block(doc["definition"])]
    return "\n".join(parts).rstrip("\n") + "\n"


def render(doc: dict) -> str:
    """Render the full `durable-brief/v1` Markdown document."""
    body = normalize_body(doc["body"])
    parts = [
        _render_frontmatter(doc["header"]),
        "",
        body.rstrip("\n"),
        "",
        _render_definition_block(doc["definition"]),
        "",
        _render_delivery_block(doc),
    ]
    return "\n".join(parts).rstrip("\n") + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write a durable brief atomically so an interrupted write can never corrupt the file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.partial")
    data = text.encode("utf-8")
    try:
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Diffing, amending, 3-way stale/concurrent edit reconciliation, defaults adoption
# ---------------------------------------------------------------------------

def _flatten_dict(obj: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in obj.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict) and v:
            out.update(_flatten_dict(v, key))
        else:
            out[key] = v
    return out


def diff_docs(before: dict, after: dict) -> dict:
    """Structured revision diff between two parsed durable briefs."""
    b_flat = _flatten_dict(canonical_definition_payload(before["definition"]))
    a_flat = _flatten_dict(canonical_definition_payload(after["definition"]))
    # Ignore pure identity revision/predecessor counters in semantic diff, report separately
    meta_keys = {"identity.revision", "identity.predecessor"}
    changes = []
    for key in sorted(set(b_flat) | set(a_flat)):
        if key in meta_keys:
            continue
        bv, av = b_flat.get(key), a_flat.get(key)
        if bv != av:
            changes.append({"field": key, "before": bv, "after": av})
    body_diff = list(difflib.unified_diff(
        before["body"].splitlines(),
        after["body"].splitlines(),
        fromfile=f"rev-{before['header']['revision']}",
        tofile=f"rev-{after['header']['revision']}",
        lineterm="",
    ))
    return {
        "briefId": after["header"]["briefId"],
        "fromRevision": before["header"]["revision"],
        "toRevision": after["header"]["revision"],
        "fromSha256": before["definitionSha256"],
        "toSha256": after["definitionSha256"],
        "bodyChanged": before["body"] != after["body"],
        "bodyDiff": body_diff,
        "fieldChanges": changes,
        "deliveryRunsAdded": len(after["delivery"].get("runs") or []) - len(before["delivery"].get("runs") or []),
        "deliveryChangelogAdded": len(after["delivery"].get("changelog") or []) - len(before["delivery"].get("changelog") or []),
    }


def _merge_body_3way(base: str, current: str, proposed: str) -> tuple[str | None, list[dict]]:
    if current == proposed or base == current:
        return proposed, []
    if base == proposed:
        return current, []
    base_lines = base.splitlines(keepends=True)
    cur_lines = current.splitlines(keepends=True)
    prop_lines = proposed.splitlines(keepends=True)

    def _ops(a, b):
        sm = difflib.SequenceMatcher(None, a, b)
        return [op for op in sm.get_opcodes() if op[0] != "equal"]

    cur_ops = _ops(base_lines, cur_lines)
    prop_ops = _ops(base_lines, prop_lines)
    # Check for overlapping ranges in base_lines
    for _, c1, c2, _, _ in cur_ops:
        for _, p1, p2, _, _ in prop_ops:
            overlap = (c1 < p2 and p1 < c2) or (c1 == c2 == p1 == p2)
            if overlap:
                return None, [{
                    "field": "body",
                    "reason": "overlapping prose edits in authored Markdown body",
                    "base": "".join(base_lines[min(c1, p1):max(c2, p2)]),
                    "current": "".join(cur_lines),
                    "proposed": "".join(prop_lines),
                }]

    # Disjoint hunks: apply both in ascending base-line order
    tagged = [(c1, c2, cur_lines[j1:j2]) for _, c1, c2, j1, j2 in cur_ops] + [
        (p1, p2, prop_lines[j1:j2]) for _, p1, p2, j1, j2 in prop_ops
    ]
    tagged.sort(key=lambda item: (item[0], item[1]))
    out: list[str] = []
    pos = 0
    for start, end, repl in tagged:
        out.extend(base_lines[pos:start])
        out.extend(repl)
        pos = end
    out.extend(base_lines[pos:])
    return normalize_body("".join(out)), []


def _merge_dict_3way(base, current, proposed, prefix: str = "") -> tuple[object, list[dict]]:
    if current == proposed or base == current:
        return copy.deepcopy(proposed), []
    if base == proposed:
        return copy.deepcopy(current), []
    if isinstance(base, dict) and isinstance(current, dict) and isinstance(proposed, dict):
        merged = {}
        conflicts = []
        for k in sorted(set(base) | set(current) | set(proposed)):
            sub = f"{prefix}.{k}" if prefix else k
            in_b, in_c, in_p = k in base, k in current, k in proposed
            bv, cv, pv = base.get(k), current.get(k), proposed.get(k)
            if in_c and in_p:
                val, sub_conf = _merge_dict_3way(bv if in_b else None, cv, pv, sub)
                merged[k] = val
                conflicts.extend(sub_conf)
            elif in_c and not in_p:
                if in_b and cv == bv:
                    continue  # proposed deleted unchanged key
                conflicts.append({"field": sub, "reason": "concurrent delete vs modify", "base": bv, "current": cv, "proposed": None})
            elif in_p and not in_c:
                if in_b and pv == bv:
                    continue  # current deleted unchanged key
                if not in_b:
                    merged[k] = copy.deepcopy(pv)
                else:
                    conflicts.append({"field": sub, "reason": "concurrent modify vs delete", "base": bv, "current": None, "proposed": pv})
        return merged, conflicts
    return None, [{"field": prefix or "root", "reason": "conflicting concurrent edits", "base": base, "current": current, "proposed": proposed}]


def _apply_settings_updates(definition: dict, updates: dict[str, str], *, origin_label: str = "amended",
                            root: Path | None = None, embed_templates: bool = True) -> dict:
    """Apply flat `queue_settings.DEFAULTS` key updates cleanly onto a copy of DEFINITION."""
    new_def = copy.deepcopy(definition)
    flat = extract_flat_settings(new_def)
    origins = dict((new_def.get("settings") or {}).get("origins") or {})
    unknown = sorted(set(updates) - set(queue_settings.DEFAULTS) - {"family"})
    if unknown:
        raise Problem(f"unknown setting(s) {', '.join(unknown)}")

    if "family" in updates:
        fam = updates["family"]
        new_def["identity"]["family"] = {"key": fam} if fam else None
        origins["family"] = origin_label

    clean_updates = {k: v for k, v in updates.items() if k != "family"}
    for k, v in clean_updates.items():
        flat[k] = v
        origins[k] = origin_label

    # Rebuild settings & prompts consistently
    phases = new_def["settings"]["phases"]
    phases["generate"].update({
        "enabled": flat["generate"] != "none",
        "client": flat["generateClient"],
        "model": flat["generate"],
        "effort": flat["generateEffort"],
        "session": flat["generateSession"],
        "compactAt": flat["generateCompactAt"],
        "kind": flat["generateKind"],
        "generatedBrief": flat["generatedBrief"],
    })
    phases["setup"].update({
        "enabled": flat["setup"] != "none",
        "client": flat["setupClient"],
        "model": flat["setup"],
        "effort": flat["setupEffort"],
    })
    phases["domain"].update({
        "enabled": True,
        "client": flat["client"],
        "model": flat["model"],
        "effort": flat["effort"],
        "session": flat["session"],
        "handover": flat["handover"],
        "handoverCompactAt": flat["handoverCompactAt"],
        "prompt": flat["prompt"],
        "proofMode": flat["proofMode"],
    })

    rev_raw = dict(phases["review"].get("raw") or {})
    for rk, fk in (("client", "reviewClient"), ("model", "review"), ("effort", "reviewEffort")):
        if fk in clean_updates:
            rev_raw[rk] = clean_updates[fk]
    rev_enabled = flat["review"] != "none"
    if rev_enabled and clean_updates.keys() & {"review", "reviewClient", "reviewEffort", "client", "model"}:
        rc, rm, reff = run_record.resolve_review(
            rev_raw.get("client", flat["reviewClient"]),
            rev_raw.get("model", flat["review"]),
            rev_raw.get("effort", flat["reviewEffort"]),
            flat["client"],
            flat["model"],
        )
        for rk, fk in (("client", "reviewClient"), ("model", "review"), ("effort", "reviewEffort")):
            if rev_raw.get(rk) == run_record.REVIEW_AUTO and not str(origins.get(fk, "")).startswith("opposing family"):
                origins[fk] = f"opposing family ({origins.get(fk, origin_label)})"
    else:
        rc, rm, reff = flat["reviewClient"], flat["review"], flat["reviewEffort"]
    phases["review"].update({
        "enabled": rev_enabled,
        "client": rc,
        "model": rm,
        "effort": reff,
        "session": flat["reviewSession"],
        "cycles": str(flat["reviewCycles"]),
        "handover": flat["reviewHandover"],
        "compactAt": flat["reviewCompactAt"],
        "raw": rev_raw,
    })

    aims_list = [x.strip() for x in (flat.get("aimsToUnblock") or "").split(",") if x.strip()]
    new_def["settings"]["execution"].update({
        "kind": flat["kind"],
        "workspace": flat["workspace"],
        "memory": flat["memory"],
        "cycles": str(flat["cycles"]),
        "holdAfter": flat["holdAfter"],
        "ending": flat["ending"],
        "earlySetup": flat["earlySetup"],
        "aimsToUnblock": aims_list,
    })
    new_def["settings"]["origins"] = origins
    new_def["settings"]["requestedEnvelope"] = {
        **(new_def["settings"].get("requestedEnvelope") or {}),
        "memory": flat["memory"],
        "cycles": int(flat["cycles"]) if str(flat["cycles"]).isdigit() else flat["cycles"],
        "reviewCycles": int(flat["reviewCycles"]) if str(flat["reviewCycles"]).isdigit() else flat["reviewCycles"],
    }

    # Rebinding or changing an unrelated setting must not adopt the receiving checkout's templates.
    prompts = copy.deepcopy(new_def.get("prompts") or {})
    rebuilt = build_prompts(root, flat, embed_templates=embed_templates)
    for phase_name in ("domain", "setup", "generate", "review"):
        if phase_name not in rebuilt:
            prompts.pop(phase_name, None)
            continue
        prev_p = prompts.get(phase_name) or {}
        nxt_p = rebuilt[phase_name]
        if prev_p and all(prev_p.get(k) == nxt_p.get(k) for k in ("templatePath", "inlineFirst", "inlineContinue")):
            continue
        if prev_p.get("templatePath") == nxt_p.get("templatePath"):
            # Only clearing an override needs a fresh template section. Keep the other
            # section byte-for-byte, even if the local template changed in the meantime.
            restored = False
            for key in ("first", "continue"):
                if nxt_p.get(key + "Inline"):
                    continue
                if prev_p.get(key + "Inline"):
                    if not nxt_p.get(key):
                        raise Problem(f"prompts.{phase_name}.{key}: cannot restore missing template")
                    restored = True
                else:
                    nxt_p[key] = prev_p.get(key, "")
            if not restored:
                nxt_p["templateSha256"] = prev_p.get("templateSha256")
            if "handoffSha256" in prev_p:
                nxt_p["handoffSha256"] = prev_p["handoffSha256"]
        prompts[phase_name] = nxt_p
    new_def["prompts"] = prompts
    new_def["runtimeRules"] = build_runtime_rules(flat, members=new_def.get("members"))
    return new_def


def _expected_matches(doc: dict, expected: str | int) -> bool:
    if isinstance(expected, int):
        return doc["header"]["revision"] == expected
    if isinstance(expected, str):
        if expected.isdigit():
            return doc["header"]["revision"] == int(expected)
        return doc["definitionSha256"] == expected
    return False


def amend(
    current: dict,
    *,
    expected: str | int,
    actor: str,
    reason: str,
    kind: str = "settings-change",
    body: str | None = None,
    settings_updates: dict[str, str] | None = None,
    prompt_updates: dict[str, dict] | None = None,
    member_updates: dict | None = None,
    whole_brief_update: dict | None = None,
    dependency_updates: dict | None = None,
    lineage_updates: dict | None = None,
    placement_update: dict | None = None,
    artifacts: dict | None = None,
    origin_label: str = "amended",
    event_ref: str | None = None,
    at: str | None = None,
    root: Path | None = None,
    reconcile_base: dict | None = None,
    check_plan: bool = False,
) -> dict:
    """Create a new immutable revision of a durable brief with predecessor check and 3-way reconciliation."""
    if not reason or not str(reason).strip():
        raise Problem("amendment requires a non-empty reason")
    if kind not in CHANGELOG_KINDS:
        raise Problem(f"unsupported changelog kind {kind!r}")

    def _apply_edits(base_doc: dict) -> tuple[str, dict]:
        next_body = normalize_body(body) if body is not None else base_doc["body"]
        next_def = copy.deepcopy(base_doc["definition"])
        if settings_updates:
            next_def = _apply_settings_updates(next_def, settings_updates, origin_label=origin_label, root=root)
        if prompt_updates:
            prompts = next_def.setdefault("prompts", {})
            for phase_name, pfields in prompt_updates.items():
                cur_p = prompts.setdefault(phase_name, {})
                cur_p.update(pfields)
                if "inlineFirst" in pfields:
                    cur_p["firstInline"] = bool(pfields["inlineFirst"])
                    if pfields["inlineFirst"]:
                        cur_p["first"] = pfields["inlineFirst"]
                if "inlineContinue" in pfields:
                    cur_p["continueInline"] = bool(pfields["inlineContinue"])
                    if pfields["inlineContinue"]:
                        cur_p["continue"] = pfields["inlineContinue"]
        if member_updates:
            m = next_def.setdefault("members", {})
            for k, v in member_updates.items():
                if k == "defaults" and isinstance(v, dict):
                    md = m.setdefault("defaults", {})
                    for mp, mf in v.items():
                        md.setdefault(mp, {}).update(mf)
                else:
                    m[k] = copy.deepcopy(v)
            next_def["runtimeRules"] = build_runtime_rules(extract_flat_settings(next_def), members=m)
        if whole_brief_update is not None:
            next_def["wholeBrief"] = copy.deepcopy(whole_brief_update)
        if dependency_updates:
            next_def.setdefault("dependencies", {}).update(copy.deepcopy(dependency_updates))
        if lineage_updates:
            next_def["identity"].setdefault("lineage", {}).update(copy.deepcopy(lineage_updates))
        if artifacts is not None:
            next_def["settings"]["artifacts"] = copy.deepcopy(artifacts)
        if placement_update is not None:
            next_def["settings"]["execution"]["placement"] = copy.deepcopy(placement_update)
        return next_body, next_def

    reconciled_from: list[str] | None = None
    if _expected_matches(current, expected):
        merged_body, merged_def = _apply_edits(current)
    else:
        if reconcile_base is None or not _expected_matches(reconcile_base, expected):
            raise ConflictError(
                f"stale predecessor for {current['header']['briefId']}: expected {expected}, "
                f"current is rev {current['header']['revision']} ({current['definitionSha256']})",
                expected=str(expected),
                actual=current["definitionSha256"],
            )
        proposed_body, proposed_def = _apply_edits(reconcile_base)
        merged_body, body_conflicts = _merge_body_3way(reconcile_base["body"], current["body"], proposed_body)
        # Strip revision/predecessor before 3-way dict merge so counter bumps don't false-conflict
        base_clean = copy.deepcopy(reconcile_base["definition"])
        cur_clean = copy.deepcopy(current["definition"])
        prop_clean = copy.deepcopy(proposed_def)
        for d in (base_clean, cur_clean, prop_clean):
            d["identity"].pop("revision", None)
            d["identity"].pop("predecessor", None)
        merged_def, dict_conflicts = _merge_dict_3way(base_clean, cur_clean, prop_clean)
        all_conflicts = [*body_conflicts, *dict_conflicts]
        if all_conflicts:
            names = ", ".join(c["field"] for c in all_conflicts[:5])
            raise ConflictError(
                f"concurrent edit conflict on {current['header']['briefId']} ({names}): resolve manually before amending",
                expected=reconcile_base["definitionSha256"],
                actual=current["definitionSha256"],
                conflicts=all_conflicts,
            )
        reconciled_from = [reconcile_base["definitionSha256"], current["definitionSha256"]]

    old_rev = current["header"]["revision"]
    old_sha = current["definitionSha256"]
    merged_def["identity"]["revision"] = old_rev + 1
    merged_def["identity"]["predecessor"] = old_sha
    if merged_def["identity"]["lineage"].get("kind") == "commissioned":
        merged_def["identity"]["lineage"] = {**merged_def["identity"]["lineage"], "kind": "amendment"}

    validate_definition(merged_def, root=root, check_plan=check_plan)
    merged_body = normalize_body(brief_artifacts.with_section(merged_body, merged_def["settings"].get("artifacts")))
    new_sha = definition_digest(merged_body, merged_def)
    if new_sha == old_sha:
        return copy.deepcopy(current)

    # Preserve all prior delivery history (runs, bindings, results, changelog, annotations, appliedEvents)
    delivery = copy.deepcopy(current["delivery"])
    delivery["definitionSha256"] = new_sha

    temp_after = {
        "header": {**current["header"], "revision": old_rev + 1, "definitionSha256": new_sha, "predecessor": old_sha},
        "body": merged_body,
        "definition": merged_def,
        "delivery": delivery,
        "definitionSha256": new_sha,
    }
    diff = diff_docs(current, temp_after)
    affected = [c["field"] for c in diff["fieldChanges"]]
    if diff["bodyChanged"]:
        affected.insert(0, "body")
    stamp = at or now_utc()
    ev_id = _make_event_id(kind, current["header"]["briefId"], old_sha, new_sha, event_ref or stamp)
    entry = {
        "eventId": ev_id,
        "at": stamp,
        "priorRevision": old_rev,
        "newRevision": old_rev + 1,
        "priorDefinitionSha256": old_sha,
        "newDefinitionSha256": new_sha,
        "actor": actor,
        "kind": kind,
        "affected": affected,
        "changes": diff["fieldChanges"],
        **({"bodyDiff": diff["bodyDiff"]} if diff["bodyChanged"] else {}),
        **({"reconciledFrom": reconciled_from} if reconciled_from else {}),
        "reason": reason,
        "eventRef": event_ref,
    }
    delivery["changelog"].append(entry)
    delivery["appliedEvents"][ev_id] = {"at": stamp, "kind": kind}

    result = {
        "kind": "durable",
        "format": FORMAT,
        "header": {
            "format": FORMAT,
            "briefId": current["header"]["briefId"],
            "revision": old_rev + 1,
            "definitionSha256": new_sha,
            "predecessor": old_sha,
            "recordKind": merged_def["recordKind"],
        },
        "body": merged_body,
        "definition": merged_def,
        "delivery": delivery,
        "definitionSha256": new_sha,
    }
    result["raw"] = render(result)
    return result


def adopt_defaults(
    doc: dict,
    *,
    queue_data: dict,
    root: Path,
    actor: str,
    reason: str | None = None,
    preview: bool = False,
    include_explicit: bool = False,
    at: str | None = None,
) -> tuple[dict, dict]:
    """Preview or explicitly adopt current checkout/queue ambient defaults into a durable brief."""
    if not preview and (not reason or not reason.strip()):
        raise Problem("adopting updated defaults requires --reason")
    cur_flat = extract_flat_settings(doc["definition"])
    cur_origins = dict((doc["definition"].get("settings") or {}).get("origins") or {})
    entry_sim = {
        "name": doc["definition"]["identity"].get("queueName") or doc["header"]["briefId"],
        "kind": cur_flat["kind"],
        "settings": {k: v for k, v in cur_flat.items() if (not include_explicit and cur_origins.get(k) in EXPLICIT_ORIGINS)},
        **({queue_settings.SETTINGS_BY: "kind"} if queue_data.get("kinds") else {}),
    }
    # Preserve whether generation was enabled so kind settings don't flip generate on/off unexpectedly
    if cur_flat["generate"] == "none":
        entry_sim["settings"]["generate"] = "none"
    ambient, ambient_origins = queue_settings.resolved(queue_data, entry_sim)

    updates: dict[str, str] = {}
    changes = []
    for k in sorted(queue_settings.DEFAULTS):
        if k in ("earlySetup", "ending"):
            continue  # This authorization never comes from a checkout or queue default.
        if not include_explicit and cur_origins.get(k) in EXPLICIT_ORIGINS:
            continue
        if ambient.get(k) != cur_flat.get(k):
            updates[k] = ambient[k]
            changes.append({"field": k, "before": cur_flat.get(k), "after": ambient.get(k), "newOrigin": ambient_origins.get(k)})

    # Also detect prompt template text changes on disk for non-inline prompts
    rebuilt_prompts = build_prompts(root, {**cur_flat, **updates}, embed_templates=True)
    prompt_changes = []
    prompt_updates: dict[str, dict] = {}
    for pname, new_p in rebuilt_prompts.items():
        old_p = (doc["definition"].get("prompts") or {}).get(pname) or {}
        if not old_p.get("firstInline") and new_p.get("first") and new_p.get("first") != old_p.get("first"):
            prompt_changes.append({"phase": pname, "field": "first", "oldSha": old_p.get("templateSha256"), "newSha": new_p.get("templateSha256")})
            prompt_updates.setdefault(pname, {})["first"] = new_p["first"]
            prompt_updates[pname]["templateSha256"] = new_p.get("templateSha256")
        if not old_p.get("continueInline") and new_p.get("continue") and new_p.get("continue") != old_p.get("continue"):
            prompt_changes.append({"phase": pname, "field": "continue", "oldSha": old_p.get("templateSha256"), "newSha": new_p.get("templateSha256")})
            prompt_updates.setdefault(pname, {})["continue"] = new_p["continue"]
            prompt_updates[pname]["templateSha256"] = new_p.get("templateSha256")

    report = {
        "briefId": doc["header"]["briefId"],
        "currentRevision": doc["header"]["revision"],
        "currentSha256": doc["definitionSha256"],
        "preview": preview,
        "settingChanges": changes,
        "promptTemplateChanges": prompt_changes,
        "hasChanges": bool(changes or prompt_changes),
    }
    if preview or not report["hasChanges"]:
        return doc, report

    amended = amend(
        doc,
        expected=doc["definitionSha256"],
        actor=actor,
        reason=reason or "",
        kind="defaults-adoption",
        settings_updates=updates or None,
        prompt_updates=prompt_updates or None,
        origin_label="defaults-adoption",
        root=root,
        at=at,
    )
    # Record updated kinds snapshot & per-key ambient origins
    kinds_path = root / queue_settings.KINDS
    amended["definition"]["settings"]["defaultsSnapshot"] = {
        "kindsFile": queue_settings.KINDS if kinds_path.is_file() else None,
        "kindsSha256": sha256_bytes(kinds_path.read_bytes()) if kinds_path.is_file() else None,
        "adoptedAt": at or now_utc(),
    }
    for c in changes:
        amended["definition"]["settings"]["origins"][c["field"]] = f"defaults-adoption ({c['newOrigin']})"
    new_sha = definition_digest(amended["body"], amended["definition"])
    amended["header"]["definitionSha256"] = new_sha
    amended["definitionSha256"] = new_sha
    amended["delivery"]["definitionSha256"] = new_sha
    amended["delivery"]["changelog"][-1]["newDefinitionSha256"] = new_sha
    amended["raw"] = render(amended)
    report["newRevision"] = amended["header"]["revision"]
    report["newSha256"] = new_sha
    return amended, report


# ---------------------------------------------------------------------------
# Idempotent, causal-order event delivery (never alters definitionSha256)
# ---------------------------------------------------------------------------

def _causal_key(item: dict) -> tuple:
    co = item.get("causalOrder")
    if isinstance(co, list) and co:
        return tuple(str(x) for x in co)
    return (str(item.get("at") or ""), str(item.get("eventId") or ""))


def merge_deliveries(base: str, left: str, right: str) -> str:
    """Join independent deliveries to one admitted definition. Never guess a run or result."""
    docs = [parse(text) for text in (base, left, right)]
    if (any(doc["kind"] != "durable" or render(doc) != doc["raw"] for doc in docs)
            or len({render_definition_only(doc) for doc in docs}) != 1):
        raise ConflictError("expected the same canonical brief definition on all three revisions")
    original, ours, theirs = (doc["delivery"] for doc in docs)
    merged = docs[0]["delivery"].copy()
    if original.keys() != ours.keys() or original.keys() != theirs.keys():
        raise ConflictError("delivery fields changed")

    def keyed(field, delivery):
        if field == "appliedEvents":
            return delivery[field]
        rows = {}
        for row in delivery[field]:
            key = row["eventId"]
            if not key or key in rows:
                raise ConflictError(f"missing or duplicate {field} event identity")
            rows[key] = row
        return rows

    for field in original:
        if field in ("appliedEvents", "annotations", "changelog"):
            before, a, b = (keyed(field, d) for d in (original, ours, theirs))
            if (not before.keys() <= a.keys() & b.keys()
                    or any(a[k] != before[k] for k in before)
                    or any(a[k] != b[k] for k in a.keys() & b.keys())):
                raise ConflictError(f"removed or contradictory {field} event")
            union = a | b
            merged[field] = union if field == "appliedEvents" else sorted(union.values(), key=_causal_key)
        else:
            # Launch replaces a deferred binding. Preserve the changed side intact,
            # including its run attempts and any result correction metadata.
            if ours[field] != original[field] and theirs[field] not in (original[field], ours[field]):
                raise ConflictError(f"competing edits to delivery.{field}")
            merged[field] = theirs[field] if ours[field] == original[field] else ours[field]
    return render({**docs[0], "delivery": merged})


def add_review_notes(doc: dict, review_run: str, notes: str, stamp: str) -> tuple[dict, bool]:
    """Create the exact review annotation, including its changelog and idempotence record."""
    digest = sha256_bytes(notes.encode("utf-8"))
    return deliver_event(doc, {
        "eventId": f"review-notes-{review_run}-{digest[:12]}",
        "kind": "annotation",
        "at": stamp,
        "actor": review_run,
        "changelogKind": "review-notes",
        "affected": ["annotations.reviewNotes"],
        "reason": f"Recorded pre-landing review & fixer notes from {review_run}",
        "eventRef": review_run,
        "payload": {
            "kind": "review-notes",
            "reviewRun": review_run,
            "sha256": digest,
            "text": notes,
        },
    })


def review_annotations(doc: dict, run: str):
    """Yield the reviewer's notes in their recorded order, excluding unrelated deliveries."""
    for row in doc["delivery"].get("annotations", ()):
        if (isinstance(row, dict) and row.get("kind") == "review-notes" and row.get("reviewRun") == run
                and isinstance(row.get("text"), str) and row["text"].strip()
                and isinstance(row.get("at"), str) and row["at"]):
            yield row


def deliver_event(doc: dict, event: dict) -> tuple[dict, bool]:
    """Idempotently apply a runtime binding, run, result, annotation, or changelog event.

    Returns (updated_doc, applied_bool). Applying the same eventId twice produces exactly one entry.
    Delayed delivery preserves causal ordering and never overwrites a newer result-correction.
    NEVER mutates `body`, `definition`, or `definitionSha256`.
    """
    if not isinstance(event, dict) or not event.get("eventId") or not event.get("kind"):
        raise Problem("event requires non-empty `eventId` and `kind`")
    ev_id = str(event["eventId"])
    applied = doc["delivery"].get("appliedEvents") or {}
    if ev_id in applied:
        return doc, False

    out = copy.deepcopy(doc)
    delivery = out["delivery"]
    delivery.setdefault("appliedEvents", {})
    kind = str(event["kind"])
    at = event.get("at") or now_utc()
    payload = copy.deepcopy(event.get("payload") or {})
    causal = event.get("causalOrder") or [at, ev_id]
    changes = event.get("changes") or []

    if kind == "runtime-binding":
        phase = payload.get("phase")
        state = payload.get("state")
        if not phase or state not in BINDING_STATES:
            raise Problem(f"runtime-binding event requires valid phase and state, got {phase!r}/{state!r}")
        payload.setdefault("definitionSha256", out["definitionSha256"])
        payload.setdefault("revision", out["header"]["revision"])
        payload["eventId"] = ev_id
        payload["at"] = at
        payload["causalOrder"] = causal
        bindings = delivery.setdefault("runtimeBindings", [])
        # Replace placeholder deferred entry for the same phase if no attempt was bound yet;
        # otherwise keep distinct attempts/legs separately (preserving leg 1 vs leg 2 history!).
        attempt = payload.get("attempt")
        run_name = payload.get("run")
        replaced = False
        for idx, existing in enumerate(bindings):
            same_placeholder = existing.get("phase") == phase and existing.get("state") == "deferred" and not existing.get("run")
            same_attempt = (
                existing.get("phase") == phase
                and run_name is not None
                and existing.get("run") == run_name
                and existing.get("attempt") == attempt
            )
            if same_placeholder or same_attempt:
                if _causal_key(payload) >= _causal_key(existing):
                    bindings[idx] = {**existing, **payload}
                replaced = True
                break
        if not replaced:
            bindings.append(payload)
        bindings.sort(key=lambda b: (
            ("generate", "setup", "domain", "review").index(b["phase"]) if b.get("phase") in ("generate", "setup", "domain", "review") else 99,
            b.get("attempt") or 0,
            _causal_key(b),
        ))

    elif kind == "run-recorded":
        run_id = payload.get("runId") or payload.get("run")
        phase = payload.get("phase") or "domain"
        attempt = payload.get("attempt", 1)
        if not run_id:
            raise Problem("run-recorded event requires payload.runId")
        payload["runId"] = run_id
        payload["phase"] = phase
        payload["attempt"] = attempt
        payload.setdefault("definitionSha256", out["definitionSha256"])
        payload.setdefault("briefRevision", out["header"]["revision"])
        payload["eventId"] = ev_id
        payload["at"] = at
        payload["causalOrder"] = causal
        runs = delivery.setdefault("runs", [])
        key = (run_id, phase, attempt)
        idx = next((i for i, r in enumerate(runs) if (r.get("runId"), r.get("phase"), r.get("attempt")) == key), None)
        if idx is None:
            runs.append(payload)
        elif _causal_key(payload) >= _causal_key(runs[idx]):
            runs[idx] = {**runs[idx], **payload}
        runs.sort(key=lambda r: (str(r.get("startedAt") or r.get("at") or ""), r.get("attempt") or 0, str(r.get("runId") or "")))

    elif kind in ("result-recorded", "result-correction"):
        results = delivery.setdefault("results", empty_delivery(out["header"]["briefId"], out["definitionSha256"])["results"])
        # Evidence and publication may arrive separately from a verdict. Order each
        # field independently so a delayed receipt can fill a gap without undoing a correction.
        orders = results.setdefault("_fieldCausalOrder", {})
        incoming = _causal_key({"causalOrder": causal})

        def accepts(field):
            prior = orders.get(field, results.get("_lastCorrectionCausal"))
            if prior and incoming < _causal_key({"causalOrder": prior}):
                return False
            orders[field] = causal
            return True

        for k in ("status", "summary", "scope", "consumedDefinitionSha256", "consumedRevision",
                  "resultRevision", "publicationState", "bootstrapRecovered"):
            if k in payload and accepts(k):
                if kind == "result-correction" and not event.get("changes") and results.get(k) != payload[k]:
                    changes.append({"field": f"results.{k}", "before": results.get(k), "after": payload[k]})
                results[k] = payload[k]
        if "caveats" in payload:
            existing_cav = list(results.get("caveats") or [])
            for c in payload["caveats"]:
                if c not in existing_cav:
                    existing_cav.append(c)
            results["caveats"] = existing_cav
        if "items" in payload:
            existing_items = list(results.get("items") or [])
            by_id = {it.get("id"): i for i, it in enumerate(existing_items) if it.get("id")}
            for item in payload["items"]:
                iid = item.get("id")
                if not iid:
                    existing_items.append(item)
                    continue
                if iid not in by_id:
                    by_id[iid] = len(existing_items)
                    existing_items.append({"id": iid})
                target = existing_items[by_id[iid]]
                for key, value in item.items():
                    if key != "id" and accepts(f"items.{iid}.{key}"):
                        target[key] = value
            results["items"] = existing_items
        if "evidenceLinks" in payload:
            existing_links = list(results.get("evidenceLinks") or [])
            seen_paths = {(l.get("path"), l.get("label")) for l in existing_links}
            for link in payload["evidenceLinks"]:
                lk = (link.get("path"), link.get("label"))
                if lk not in seen_paths:
                    existing_links.append(link)
                    seen_paths.add(lk)
            results["evidenceLinks"] = existing_links

    elif kind == "annotation":
        ann = {**payload, "eventId": ev_id, "at": at, "causalOrder": causal}
        delivery.setdefault("annotations", []).append(ann)
        delivery["annotations"].sort(key=_causal_key)

    elif kind != "changelog":
        raise Problem(f"unsupported delivery event kind {kind!r}")

    # Append changelog entry if requested or for result/annotation/changelog events
    if event.get("recordChangelog", kind in ("result-recorded", "result-correction", "annotation", "changelog")):
        ch = {
            "eventId": ev_id,
            "at": at,
            "priorRevision": event.get("priorRevision", out["header"]["revision"]),
            "newRevision": event.get("newRevision", out["header"]["revision"]),
            "priorDefinitionSha256": event.get("priorDefinitionSha256", out["definitionSha256"]),
            "newDefinitionSha256": event.get("newDefinitionSha256", out["definitionSha256"]),
            "actor": event.get("actor") or "queue",
            "kind": event.get("changelogKind") or (kind if kind in CHANGELOG_KINDS else "result-recorded"),
            "affected": event.get("affected") or [kind],
            "changes": changes,
            "reason": event.get("reason") or f"Delivered event {kind}",
            "eventRef": event.get("eventRef") or ev_id,
            "causalOrder": causal,
        }
        delivery.setdefault("changelog", []).append(ch)
        delivery["changelog"].sort(key=_causal_key)

    delivery["appliedEvents"][ev_id] = {"at": at, "kind": kind, "causalOrder": causal}
    assert definition_digest(out["body"], out["definition"]) == out["definitionSha256"]
    out["raw"] = render(out)
    return out, True


# ---------------------------------------------------------------------------
# Clean-checkout portability & import preview (strictly zero side effects)
# ---------------------------------------------------------------------------

def portability_check(doc: dict, root: Path, *, queue_data: dict | None = None) -> dict:
    """Preview a durable brief on a receiving checkout with ZERO launch, release, or spend side effects."""
    import single_run
    import queue_state

    flat = extract_flat_settings(doc["definition"])
    phases = doc["definition"]["settings"]["phases"]
    rules = doc["definition"]["runtimeRules"]["phases"]
    missing: list[dict] = []
    phase_checks: dict[str, dict] = {}
    qdata = queue_data or {}

    for phase in ("generate", "setup", "domain", "review"):
        pdoc = phases[phase]
        if not pdoc.get("enabled"):
            phase_checks[phase] = {"state": "inactive", "enabled": False}
            continue
        client = pdoc["client"]
        model = pdoc["model"]
        effort = pdoc["effort"]
        if phase == "review":
            client, model, effort = run_record.resolve_review(client, model, effort, flat["client"], flat["model"])
        entry_info: dict = {
            "enabled": True,
            "client": client,
            "model": model,
            "effort": effort,
            "sessionRule": rules[phase]["session"]["rule"],
            "requestedSession": rules[phase]["session"]["value"],
            "bindingPoint": rules[phase]["session"]["bindingPoint"],
        }
        try:
            planned = agent_client.plan(client, model, effort)
            entry_info["clientPlan"] = planned
        except agent_client.Problem as exc:
            entry_info["state"] = "unavailable-prerequisite"
            missing.append({
                "kind": "client-model-effort",
                "phase": phase,
                "target": f"{client}/{model}/{effort}",
                "detail": str(exc),
                "rebindHint": f"brief_queue.py brief rebind FILE --{phase}-profile ... --reason ...",
            })
            phase_checks[phase] = entry_info
            continue

        srule = rules[phase]["session"]["rule"]
        sval = rules[phase]["session"]["value"]
        if isinstance(sval, str) and sval.startswith("[WITHHELD:"):
            entry_info["state"] = "deferred"
            entry_info["sessionStatus"] = f"withheld ({doc['header']['recordKind']})"
        elif srule == "fixed":
            flagged = queue_state.flag_of(qdata, sval) if qdata else None
            if flagged:
                entry_info["state"] = "unavailable-prerequisite"
                entry_info["sessionStatus"] = "flagged-policy-stop"
                missing.append({
                    "kind": "flagged-session",
                    "phase": phase,
                    "target": sval,
                    "detail": f"session {sval} has a recorded policy stop ({flagged.get('entry')})",
                    "rebindHint": f"brief_queue.py brief rebind FILE --session new --reason \"rebind off flagged session {sval}\"",
                })
            else:
                # Check both checkout root and named workspace (plus agy/codex bindings)
                ws_name = flat.get("workspace")
                known_ws = run_common.workspaces(root) if (root / ".jj").exists() else {}
                search_folders = [root]
                if ws_name and known_ws.get(ws_name):
                    search_folders.insert(0, known_ws[ws_name])
                for f in known_ws.values():
                    if f and f not in search_folders:
                        search_folders.append(f)
                found_folder = next((f for f in search_folders if f.is_dir() and single_run.has_session(f, client, sval)), None)
                if found_folder:
                    entry_info["state"] = "bound"
                    entry_info["sessionStatus"] = "available"
                    if client in ("codex", "agy"):
                        bpath = agent_client.state_dir(found_folder) / f"{sval}.json"
                        try:
                            entry_info["bindingFile"] = str(bpath.relative_to(found_folder))
                        except ValueError:
                            entry_info["bindingFile"] = str(bpath)
                else:
                    entry_info["state"] = "unavailable-prerequisite"
                    entry_info["sessionStatus"] = "missing"
                    binding_hint = f"llm-dlc/loop-summaries/agent-sessions/{sval}.json" if client in ("codex", "agy") else f"Claude transcript for {sval}"
                    missing.append({
                        "kind": "session",
                        "phase": phase,
                        "target": sval,
                        "client": client,
                        "detail": f"fixed {client} session {sval} is not present on this host ({binding_hint})",
                        "rebindHint": f"brief_queue.py brief rebind FILE --session new --reason \"rebind missing host session {sval}\"",
                    })
        else:
            entry_info["state"] = "deferred"
            entry_info["sessionStatus"] = f"late-bound ({srule})"
        phase_checks[phase] = entry_info

    # Check referenced workspace, roster, view assets, and evidence links
    ws = flat.get("workspace")
    ws_exists = bool(ws and (root / ".jj").exists() and ws in run_common.workspaces(root))
    wb = doc["definition"].get("wholeBrief") or {}
    if wb.get("rosterPath"):
        rpath = root / wb["rosterPath"] / "roster.json"
        if not rpath.is_file():
            missing.append({
                "kind": "whole-brief-roster",
                "phase": "generate",
                "target": str(Path(wb["rosterPath"]) / "roster.json"),
                "detail": "frozen whole-brief roster directory is absent from this checkout",
                "rebindHint": "fetch or restore the committed roster revision before dispatch",
            })

    for view in (doc["definition"].get("members") or {}).get("views") or []:
        for asset in view.get("assets") or []:
            ap = root / asset["path"]
            if not ap.is_file():
                missing.append({
                    "kind": "view-asset",
                    "phase": "domain",
                    "target": asset["path"],
                    "detail": f"declared view asset {asset['path']} is missing",
                    "rebindHint": "restore the asset at its pinned SHA-256",
                })
            elif asset.get("sha256") and sha256_bytes(ap.read_bytes()) != asset["sha256"]:
                missing.append({
                    "kind": "view-asset-digest",
                    "phase": "domain",
                    "target": asset["path"],
                    "detail": f"declared view asset {asset['path']} digest differs from pinned {asset['sha256'][:12]}",
                    "rebindHint": "checkout the pinned revision or record an amendment",
                })

    evidence_checks = []
    for link in (doc["delivery"].get("results") or {}).get("evidenceLinks") or []:
        p = link.get("path")
        if not p or re.match(r"^[a-z][a-z0-9+.-]*://", p):
            evidence_checks.append({**link, "resolved": None})
            continue
        target = root / p
        ok = target.is_file()
        sha_ok = ok and (not link.get("sha256") or sha256_bytes(target.read_bytes()) == link["sha256"])
        evidence_checks.append({**link, "exists": ok, "digestMatches": sha_ok})
        if not ok:
            missing.append({
                "kind": "evidence-link",
                "phase": "results",
                "target": p,
                "detail": f"evidence path {p} not found in this checkout",
                "rebindHint": "check out the result revision containing this evidence",
            })
        elif not sha_ok:
            missing.append({
                "kind": "evidence-link-digest",
                "phase": "results",
                "target": p,
                "detail": f"evidence path {p} differs from pinned SHA-256 {link['sha256']}",
                "rebindHint": "restore the evidence at the recorded result revision",
            })

    try:
        brief_artifacts.check(root, doc["definition"]["settings"].get("artifacts"))
    except (OSError, queue_settings.Problem) as exc:
        missing.append({"kind": "brief-artifacts", "phase": "input", "detail": str(exc),
                        "rebindHint": "restore the approved brief artifact folder at its accepted revision"})

    # Show how this checkout's ambient defaults differ (proving pinned settings were retained!)
    local_diff = []
    if queue_data is not None and doc["header"]["recordKind"] == "runnable":
        norm_q = {"defaults": {}, "entries": [], **queue_data}
        _, adopt_preview = adopt_defaults(doc, queue_data=norm_q, root=root, actor="preview", preview=True)
        local_diff = adopt_preview["settingChanges"]

    return {
        "briefId": doc["header"]["briefId"],
        "revision": doc["header"]["revision"],
        "definitionSha256": doc["definitionSha256"],
        "recordKind": doc["header"]["recordKind"],
        "runnable": doc["header"]["recordKind"] == "runnable",
        "sideEffects": "none",
        "portable": not missing,
        "pinnedPlan": {
            "phases": phases,
            "execution": doc["definition"]["settings"]["execution"],
            "requestedEnvelope": doc["definition"]["settings"].get("requestedEnvelope"),
        },
        "hostAuthority": list(HOST_AUTHORITY),
        "workspace": {"name": ws, "existsLocally": ws_exists},
        "phases": phase_checks,
        "missingPrerequisites": missing,
        "evidenceLinks": evidence_checks,
        "localAmbientDefaultsDiffer": local_diff,
    }


# ---------------------------------------------------------------------------
# Shareable results export & privacy / worker-view / embargo enforcement
# ---------------------------------------------------------------------------

HOME_PATH_RE = re.compile(r"(?:/(?:home|Users)/[A-Za-z0-9._-]+(?:/[^\s`\"'<>)]*)?|~/[^\s`\"'<>)]+)")
LOCAL_TRACE_RE = re.compile(r"(?:llm-dlc/loop-summaries/agent-sessions/[^\s`\"'<>)]+|\.claude/projects/[^\s`\"'<>)]+)")
SESSION_UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)


def _collect_embargoed_terms(root: Path | None, brief_id: str, extra_embargoed: list[str] | None = None) -> list[str]:
    terms: list[str] = [t for t in (extra_embargoed or []) if t]
    if root is None:
        return terms
    import worker_view
    # Only the public index and a verified publication can say which notes have been released.
    if worker_view.PARENT.fullmatch(brief_id):
        try:
            notes = worker_view.sealed_index(root, brief_id)["notes"]
        except worker_view.Problem as exc:
            raise Problem(str(exc)) from None
        for name, note in notes.items():
            if (not worker_view.NAME.fullmatch(name) or not isinstance(note, dict)
                    or not HEX64.fullmatch(str(note.get("sha256")))):
                raise Problem(f"invalid sealed note in {worker_view.ROUNDS}/{brief_id}/sealed.json")
            if worker_view.published(root, brief_id, name, note["sha256"]) is None:
                terms.extend((name, note["sha256"]))
    return list(dict.fromkeys(terms))


def _session_ids(value):
    """Collect IDs from session fields, including old values in a definition diff.

    Other UUIDs, such as the pilot's filesystem identity, are evidence.
    """
    if isinstance(value, list):
        for item in value:
            yield from _session_ids(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            field = str(value.get("field", key)) if key in ("before", "after") else key
            if "session" in field.lower() or field in ("actor", "forkOf", "threadOrConversationId"):
                yield from SESSION_UUID_RE.findall(json.dumps(item))
            elif isinstance(item, (dict, list)):
                yield from _session_ids(item)


def _scrub_value(value, *, embargoed: list[str], withheld: list[dict], field_path: str,
                 sessions: set[str], withhold_host_paths: bool = True, withhold_traces: bool = True):
    if isinstance(value, str):
        updated = value
        if sessions and sessions.intersection(SESSION_UUID_RE.findall(updated)):
            updated = SESSION_UUID_RE.sub(lambda m: "[WITHHELD:host-session]" if m[0] in sessions else m[0], updated)
            withheld.append({"field": field_path, "label": "withheld:executable-only",
                             "reason": "reference to a host session withheld from shareable copy"})
        for term in embargoed:
            if term and term in updated:
                updated = updated.replace(term, "[WITHHELD:embargoed-evaluator]")
                withheld.append({
                    "field": field_path,
                    "label": "withheld:embargoed-evaluator",
                    "reason": "embargoed evaluator material is withheld until its target round seals",
                })
        if withhold_traces and LOCAL_TRACE_RE.search(updated):
            updated = LOCAL_TRACE_RE.sub("[WITHHELD:local-trace]", updated)
            withheld.append({
                "field": field_path,
                "label": "withheld:local-trace",
                "reason": "host-local session binding or transcript path withheld from shareable export",
            })
        if withhold_host_paths and HOME_PATH_RE.search(updated):
            updated = HOME_PATH_RE.sub("[WITHHELD:host-path]", updated)
            withheld.append({
                "field": field_path,
                "label": "withheld:host-path",
                "reason": "host home directory path withheld from shareable export",
            })
        return updated
    if isinstance(value, list):
        return [_scrub_value(v, embargoed=embargoed, sessions=sessions, withheld=withheld, field_path=f"{field_path}[{i}]",
                             withhold_host_paths=withhold_host_paths, withhold_traces=withhold_traces)
                for i, v in enumerate(value)]
    if isinstance(value, dict):
        return {k: _scrub_value(v, embargoed=embargoed, sessions=sessions, withheld=withheld, field_path=f"{field_path}.{k}",
                                withhold_host_paths=withhold_host_paths, withhold_traces=withhold_traces)
                for k, v in value.items()}
    return value


def to_shareable(
    doc: dict,
    *,
    root: Path | None = None,
    withhold_prompts: bool = True,
    withhold_sessions: bool = True,
    withhold_host_paths: bool = True,
    withhold_traces: bool = True,
    embargoed_terms: list[str] | None = None,
) -> dict:
    """Produce a `recordKind: shareable-result` copy enforcing privacy, worker-view, and embargo boundaries.

    Preserves source revision/digest, result grades, caveats, withheld-field labels, and approved evidence links.
    Scrubs private prompts, local paths/traces, and embargoed evaluator material including older changelog values.
    """
    out = copy.deepcopy(doc)
    source_sha = doc["definitionSha256"]
    source_rev = doc["header"]["revision"]
    if doc["header"]["recordKind"] == "shareable-result":
        lineage = doc["definition"]["identity"]["lineage"]
        source_sha = lineage.get("sourceDefinitionSha256", source_sha)
        source_rev = lineage.get("sourceRevision", source_rev)
    brief_id = doc["header"]["briefId"]
    embargoed = _collect_embargoed_terms(root, brief_id, embargoed_terms)
    withheld: list[dict] = list(out["definition"].get("withheld") or [])

    # Attached guidance and file names are execution inputs. Drop them from
    # historical diffs as well, including revisions that disabled attachments.
    attached = out["definition"]["settings"].pop("artifacts", None)
    if attached and attached["enabled"]:
        out["body"] = brief_artifacts.strip_section(out["body"])
        withheld.append({"field": "settings.artifacts", "label": "withheld:executable-only",
                         "reason": "execution attachments omitted from shareable copy"})
    history = out["delivery"].get("changelog") or []
    had_attachments = (attached or {}).get("enabled") or any(
        str(k).startswith("settings.artifacts") for ch in history for k in ch.get("affected") or [])
    for ch in history:
        if any(str(k).startswith("settings.artifacts") for k in ch.get("affected") or []):
            ch["affected"] = [k for k in ch["affected"] if not str(k).startswith("settings.artifacts")]
            ch["changes"] = [row for row in ch.get("changes") or []
                             if not str(row.get("field")).startswith("settings.artifacts")]
        # A body diff may contain the router or a guidance line as context.
        if had_attachments:
            ch.pop("bodyDiff", None)
    out["definition"]["recordKind"] = "shareable-result"
    out["definition"]["identity"]["lineage"] = {
        **(out["definition"]["identity"].get("lineage") or {}),
        "sourceDefinitionSha256": source_sha,
        "sourceRevision": source_rev,
    }
    if withhold_host_paths:
        src_path = out["definition"]["identity"]["lineage"].get("sourcePath")
        if src_path and (str(src_path).startswith("/") or str(src_path).startswith("~")):
            out["definition"]["identity"]["lineage"]["sourcePath"] = "[WITHHELD:host-path]"
            withheld.append({
                "field": "identity.lineage.sourcePath",
                "label": "withheld:host-path",
                "reason": "author home directory path withheld from shareable copy",
            })

    if withhold_prompts:
        for pname, pdoc in (out["definition"].get("prompts") or {}).items():
            for pkey in ("first", "continue", "inlineFirst", "inlineContinue"):
                if pdoc.get(pkey):
                    pdoc[pkey] = ""
                    pdoc["withheld"] = True
            withheld.append({
                "field": f"prompts.{pname}",
                "label": "withheld:private-prompt" if (pdoc.get("firstInline") or pdoc.get("continueInline")) else "withheld:executable-only",
                "reason": "executable prompt text withheld from shareable results copy",
            })

    if withhold_sessions:
        for pname, pdoc in (out["definition"]["settings"]["phases"]).items():
            sval = pdoc.get("session")
            if sval and sval not in ("previous", "new", "fresh", "none"):
                pdoc["session"] = "[WITHHELD:host-session]"
                withheld.append({
                    "field": f"settings.phases.{pname}.session",
                    "label": "withheld:executable-only",
                    "reason": "host-specific provider session ID withheld from shareable results copy",
                })
        for pname, rdoc in ((out["definition"].get("runtimeRules") or {}).get("phases") or {}).items():
            srule = rdoc.get("session") if isinstance(rdoc, dict) else None
            if isinstance(srule, dict) and srule.get("value") not in (None, "previous", "new", "fresh", "none"):
                srule["value"] = "[WITHHELD:host-session]"
                withheld.append({
                    "field": f"runtimeRules.phases.{pname}.session.value",
                    "label": "withheld:executable-only",
                    "reason": "host-specific provider session ID withheld from shareable results copy",
                })
        for binding in out["delivery"].get("runtimeBindings") or []:
            if binding.get("requestedSession") not in (None, "previous", "new", "fresh", "none"):
                binding["requestedSession"] = "[WITHHELD:host-session]"
            if binding.get("selectionRule") not in (None, "previous", "new", "fresh", "none", "disabled", "external-import", "fixed"):
                binding["selectionRule"] = "[WITHHELD:host-session]"
            if isinstance(binding.get("handover"), dict) and binding["handover"].get("session") not in (None, "previous", "new", "fresh", "none"):
                binding["handover"]["session"] = "[WITHHELD:host-session]"
            if isinstance(binding.get("resolvedSession"), dict):
                rs = binding["resolvedSession"]
                if rs.get("session"):
                    rs["session"] = "[WITHHELD:host-session]"
                if rs.get("threadOrConversationId"):
                    rs["threadOrConversationId"] = "[WITHHELD:host-session]"
                if isinstance(rs.get("parent"), dict) and rs["parent"].get("session"):
                    rs["parent"]["session"] = "[WITHHELD:host-session]"
                if isinstance(rs.get("forkOf"), dict):
                    if rs["forkOf"].get("session"):
                        rs["forkOf"]["session"] = "[WITHHELD:host-session]"
                    if rs["forkOf"].get("thread"):
                        rs["forkOf"]["thread"] = "[WITHHELD:host-session]"
                if rs.get("bindingFile"):
                    rs["bindingFile"] = "[WITHHELD:local-trace]"
                    withheld.append({
                        "field": f"runtimeBindings.{binding.get('phase')}.resolvedSession.bindingFile",
                        "label": "withheld:local-trace",
                        "reason": "local session binding path withheld from shareable results copy",
                    })
        for run_row in out["delivery"].get("runs") or []:
            if run_row.get("session") not in (None, "previous", "new", "fresh", "none"):
                run_row["session"] = "[WITHHELD:host-session]"

    for ch in out["delivery"].get("changelog") or []:
        for change in ch.get("changes") or []:
            fld = str(change.get("field") or "")
            if withhold_prompts and (fld.startswith("prompts.") or fld in ("first", "continue", "setupFirst", "setupContinue", "reviewFirst", "reviewContinue")):
                if change.get("before"):
                    change["before"] = "[WITHHELD:private-prompt]"
                if change.get("after"):
                    change["after"] = "[WITHHELD:private-prompt]"
                withheld.append({
                    "field": f"delivery.changelog.{ch.get('eventId')}.{fld}",
                    "label": "withheld:private-prompt",
                    "reason": "historical prompt value withheld from shareable copy",
                })
            if withhold_sessions and (fld in ("session", "generateSession", "reviewSession")
                                      or fld.endswith((".session", ".session.value"))):
                changed_s = False
                for side in ("before", "after"):
                    if change.get(side) not in (None, "", "previous", "new", "fresh", "none", "parent-fork"):
                        change[side] = "[WITHHELD:host-session]"
                        changed_s = True
                if changed_s:
                    withheld.append({
                        "field": f"delivery.changelog.{ch.get('eventId')}.{fld}",
                        "label": "withheld:executable-only",
                        "reason": "historical host session ID withheld from shareable copy",
                    })
    # Preserve approved evidence links only
    results = out["delivery"].get("results") or {}
    approved_links = []
    for i, link in enumerate(results.get("evidenceLinks") or []):
        path = str(link.get("path") or "")
        if (link.get("approved") is True and not HOME_PATH_RE.search(path)
                and not LOCAL_TRACE_RE.search(path) and not any(term in path for term in embargoed)):
            approved_links.append(link)
        else:
            withheld.append({
                "field": f"delivery.results.evidenceLinks[{i}]",
                "label": "withheld:unapproved-evidence-link",
                "reason": "unapproved or host-local evidence link withheld from shareable copy",
            })
    results["evidenceLinks"] = approved_links
    results["publicationState"] = "shareable-copy"
    results["sourceDefinitionSha256"] = source_sha
    results["sourceRevision"] = source_rev
    out["delivery"]["results"] = results

    sessions = set(_session_ids([doc["definition"], doc["delivery"]])) if withhold_sessions else set()
    for section in ("body", "definition", "delivery"):
        out[section] = _scrub_value(
            out[section], embargoed=embargoed, sessions=sessions, withheld=withheld, field_path=section,
            withhold_host_paths=withhold_host_paths, withhold_traces=withhold_traces,
        )

    # Deduplicate withheld labels deterministically
    dedup = []
    seen_w = set()
    for w in withheld:
        wk = (w.get("field"), w.get("label"))
        if wk not in seen_w:
            seen_w.add(wk)
            dedup.append(w)
    out["definition"]["withheld"] = dedup

    new_sha = definition_digest(out["body"], out["definition"])
    out["header"]["recordKind"] = "shareable-result"
    out["header"]["definitionSha256"] = new_sha
    out["definitionSha256"] = new_sha
    out["delivery"]["definitionSha256"] = new_sha
    out["raw"] = render(out)
    return out


def queue_metadata(doc: dict, *, copy_path: str | None = None) -> dict:
    """Compact metadata snapshot stored in `queue.json` `entry["durableBrief"]`."""
    flat = extract_flat_settings(doc["definition"])
    # Keep retries of a previously staged v1 admission byte-compatible.
    for key in ("earlySetup", "ending"):
        if key not in doc["definition"]["settings"]["execution"]:
            flat.pop(key)
    ident = doc["definition"]["identity"]
    return {
        "format": doc["format"],
        "briefId": ident["briefId"],
        "queueName": ident.get("queueName") or ident["briefId"],
        "revision": ident["revision"],
        "definitionSha256": doc["definitionSha256"],
        "predecessor": ident.get("predecessor"),
        "recordKind": doc["header"]["recordKind"],
        **({"copy": copy_path} if copy_path else {}),
        **({"artifacts": copy.deepcopy(doc["definition"]["settings"]["artifacts"])}
           if "artifacts" in doc["definition"]["settings"] else {}),
        "pinnedSettings": flat,
        "pinnedOrigins": dict((doc["definition"].get("settings") or {}).get("origins") or {}),
    }
