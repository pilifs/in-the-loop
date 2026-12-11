#!/usr/bin/env python3
"""Load, validate, and resolve the complexity-to-effort mapping and per-work overrides."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import agent_client
import queue_settings
import run_record

SCHEMA = "effort-policy/v1"
POLICY = "merged-subject-effort/v2"
LEGACY_POLICY = "merged-subject-effort/v1"
DEFAULT_CONFIG = "llm-dlc/effort-policy.json"
LEVELS = ("scope", "routine", "transfer", "novel")
PHASES = ("generate", "setup", "domain")
PHASE_FIELDS = {
    "generate": ("effort", "client", "model"),
    "setup": ("effort", "model"),
    "domain": ("effort", "client", "model", "session"),
}
DEFAULT_TIERS = {
    "scope": {"generate": None, "setup": None, "domain": None},
    "routine": {"generate": "low", "setup": "high", "domain": "low"},
    "transfer": {"generate": "medium", "setup": "high", "domain": "high"},
    "novel": {"generate": "high", "setup": "high", "domain": "max"},
}
SETUP_CLIENT = "claude"
GITHUB_TARGET = re.compile(r"^(github:[1-9][0-9]*:[1-9][0-9]*):([^:]+)(?::(.*))?$")


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _safe_path(root: Path, path_value: str | Path) -> tuple[Path, str]:
    path = Path(path_value)
    if path.is_absolute():
        resolved = path.resolve()
        root_resolved = root.resolve()
        label = str(resolved.relative_to(root_resolved)) if resolved.is_relative_to(root_resolved) else str(resolved)
        return resolved, label
    if ".." in path.parts:
        raise ValueError(f"effort policy path must not traverse outside the repository: {path_value}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"effort policy path must stay inside the repository: {path_value}")
    return resolved, path.as_posix()


def phase_defaults(root: Path) -> dict[str, dict[str, str]]:
    """Client/model defaults for each proof phase from brief-kinds.json, with built-in fallbacks."""
    defaults = {
        "generate": {
            "client": run_record.GENERATE_CLIENT,
            "model": run_record.GENERATE_MODEL,
        },
        "setup": {
            "client": SETUP_CLIENT,
            "model": run_record.SETUP_MODEL,
        },
        "domain": {
            "client": queue_settings.DEFAULTS["client"],
            "model": queue_settings.DEFAULTS["model"],
        },
    }
    kinds_path = root / queue_settings.KINDS
    if not kinds_path.is_file():
        return defaults
    try:
        doc = json.loads(kinds_path.read_bytes())
    except (OSError, ValueError):
        return defaults
    kinds = doc.get("kinds") if isinstance(doc, dict) else None
    if not isinstance(kinds, dict):
        return defaults
    gen = (kinds.get("proof-generate") or {}).get("settings") or {}
    if isinstance(gen.get("generateClient"), str) and gen["generateClient"].strip():
        defaults["generate"]["client"] = gen["generateClient"].strip()
    if isinstance(gen.get("generate"), str) and gen["generate"].strip():
        defaults["generate"]["model"] = gen["generate"].strip()
    setup = (kinds.get("proof-setup") or {}).get("settings") or {}
    if isinstance(setup.get("setup"), str) and setup["setup"].strip():
        defaults["setup"]["model"] = setup["setup"].strip()
    dom = (kinds.get("proof-domain") or {}).get("settings") or {}
    if isinstance(dom.get("client"), str) and dom["client"].strip():
        defaults["domain"]["client"] = dom["client"].strip()
    if isinstance(dom.get("model"), str) and dom["model"].strip():
        defaults["domain"]["model"] = dom["model"].strip()
    return defaults


def _checked_effort(value, where: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or value not in agent_client.EFFORTS:
        raise ValueError(f"{where}: effort must be null or one of {', '.join(agent_client.EFFORTS)}, not {value!r}")
    return value


def normalize_phase(phase: str, value, where: str, *, allow_missing_effort: bool = False) -> dict:
    if phase not in PHASES:
        raise ValueError(f"{where}: unknown phase {phase!r} (expected one of {', '.join(PHASES)})")
    if value is None:
        return {"effort": None}
    if isinstance(value, str):
        return {"effort": _checked_effort(value, f"{where}.{phase}")}
    if not isinstance(value, dict):
        raise ValueError(f"{where}.{phase}: expected null, an effort string, or a phase object")
    allowed = set(PHASE_FIELDS[phase])
    extra = sorted(set(value) - allowed)
    if extra:
        raise ValueError(f"{where}.{phase}: unsupported field(s) {', '.join(extra)}")
    out = {}
    if "effort" in value:
        out["effort"] = _checked_effort(value["effort"], f"{where}.{phase}")
    elif not allow_missing_effort:
        raise ValueError(f"{where}.{phase}: object must specify `effort` (string or null)")
    if "client" in value and value["client"] is not None:
        if not isinstance(value["client"], str) or value["client"] not in agent_client.CLIENTS:
            raise ValueError(f"{where}.{phase}.client: must be one of {', '.join(agent_client.CLIENTS)}, not {value['client']!r}")
        out["client"] = value["client"]
    if "model" in value and value["model"] is not None:
        if not isinstance(value["model"], str) or not value["model"].strip():
            raise ValueError(f"{where}.{phase}.model: must be a non-empty model string")
        out["model"] = value["model"].strip()
    if "session" in value and value["session"] is not None:
        if not isinstance(value["session"], str) or not value["session"].strip():
            raise ValueError(f"{where}.{phase}.session: must be a non-empty string")
        out["session"] = value["session"].strip()
    return out


def normalize_tiers(raw, where: str, *, partial: bool = False) -> dict[str, dict[str, dict]]:
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: `tiers` must be an object mapping complexity tiers to phase effort specs")
    unknown = sorted(set(raw) - set(LEVELS))
    if unknown:
        raise ValueError(f"{where}: unknown complexity tier(s) {', '.join(unknown)} (expected {', '.join(LEVELS)})")
    if not partial:
        missing = [lvl for lvl in LEVELS if lvl not in raw]
        if missing:
            raise ValueError(f"{where}: missing complexity tier(s) {', '.join(missing)}")
    out: dict[str, dict[str, dict]] = {}
    for level, phases in raw.items():
        if not isinstance(phases, dict):
            raise ValueError(f"{where}.{level}: must map phase names ({', '.join(PHASES)}) to effort specs")
        unknown_phases = sorted(set(phases) - set(PHASES))
        if unknown_phases:
            raise ValueError(f"{where}.{level}: unknown phase(s) {', '.join(unknown_phases)}")
        if not partial:
            missing_phases = [p for p in PHASES if p not in phases]
            if missing_phases:
                raise ValueError(f"{where}.{level}: missing phase(s) {', '.join(missing_phases)}")
        out[level] = {
            phase: normalize_phase(phase, spec, f"{where}.{level}", allow_missing_effort=partial)
            for phase, spec in phases.items()
        }
    return out


def _merge_phase(base: dict, patch: dict) -> dict:
    merged = dict(base)
    for k, v in patch.items():
        if k == "effort" and v is None:
            return {"effort": None}
        merged[k] = v
    return merged


def _resolve_phase_invocation(phase: str, spec: dict, defaults: dict[str, dict[str, str]], where: str) -> dict | None:
    effort = spec.get("effort")
    if effort is None:
        return None
    client = SETUP_CLIENT if phase == "setup" else (spec.get("client") or defaults[phase]["client"])
    model = spec.get("model") or defaults[phase]["model"]
    try:
        planned = agent_client.plan(client, model, effort)
    except agent_client.Problem as exc:
        raise ValueError(f"{where}.{phase}: unsupported invocation ({exc})") from exc
    if phase == "domain" and spec.get("session"):
        planned = {**planned, "session": spec["session"]}
    return planned


def _validate_all_tiers(tiers: dict[str, dict[str, dict]], defaults: dict[str, dict[str, str]], where: str) -> None:
    for level in LEVELS:
        for phase in PHASES:
            _resolve_phase_invocation(phase, tiers[level][phase], defaults, f"{where}.{level}")


def load_config(root: Path, path: str | Path | None = None, *, expected_sha256: str | None = None) -> dict:
    """Load and validate project effort-policy config (default llm-dlc/effort-policy.json)."""
    defaults = phase_defaults(root)
    if path is None:
        default_file = root / DEFAULT_CONFIG
        if not default_file.is_file():
            tiers = normalize_tiers(DEFAULT_TIERS, "built-in")
            _validate_all_tiers(tiers, defaults, "built-in")
            effective_sha = digest({"policy": POLICY, "tiers": tiers})
            return {
                "policy": POLICY,
                "tiers": tiers,
                "defaults": defaults,
                "configRef": {
                    "path": None,
                    "source": "built-in",
                    "sha256": None,
                    "effectiveSha256": effective_sha,
                },
                "overrides": [],
            }
        resolved, label = default_file.resolve(), DEFAULT_CONFIG
    else:
        resolved, label = _safe_path(root, path)
    if not resolved.is_file():
        raise ValueError(f"effort policy config not found: {label}")
    raw = resolved.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and actual_sha != expected_sha256:
        raise ValueError(f"effort policy config digest differs for {label}: expected {expected_sha256}, got {actual_sha}")
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"invalid JSON in effort policy config {label}: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ValueError(f"{label}: expected schema {SCHEMA!r}")
    policy = doc.get("policy") or POLICY
    if policy not in (POLICY, LEGACY_POLICY):
        raise ValueError(f"{label}: unsupported effort policy {policy!r}")
    tiers = normalize_tiers(doc.get("tiers"), label)
    _validate_all_tiers(tiers, defaults, label)
    effective_sha = digest({"policy": policy, "tiers": tiers})
    return {
        "policy": policy,
        "tiers": tiers,
        "defaults": defaults,
        "configRef": {
            "path": label,
            "source": "project-config",
            "sha256": actual_sha,
            "effectiveSha256": effective_sha,
        },
        "overrides": [],
    }


def validate_override(raw, where: str, *, source: str = "registration", require_reason: bool = True) -> dict:
    """Validate a per-work complexity tier or phase effort override."""
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: override must be a JSON object")
    allowed = {"tier", "level", "effort", "settings", "reason", "target"}
    extra = sorted(set(raw) - allowed)
    if extra:
        raise ValueError(f"{where}: unsupported override field(s) {', '.join(extra)}")
    tier = raw.get("tier") if "tier" in raw else raw.get("level")
    if tier is not None:
        if not isinstance(tier, str) or tier not in LEVELS:
            raise ValueError(f"{where}: override tier must be one of {', '.join(LEVELS)}, not {tier!r}")
    phases: dict[str, dict] = {}
    if "effort" in raw and raw["effort"] is not None:
        if not isinstance(raw["effort"], dict):
            raise ValueError(f"{where}.effort: must be an object mapping phase names to effort specs")
        for phase, spec in raw["effort"].items():
            phases[phase] = normalize_phase(phase, spec, f"{where}.effort", allow_missing_effort=True)
    if "settings" in raw and raw["settings"] is not None:
        if not isinstance(raw["settings"], dict):
            raise ValueError(f"{where}.settings: must be an object mapping phase names to settings")
        for phase, spec in raw["settings"].items():
            normalized = normalize_phase(phase, spec, f"{where}.settings", allow_missing_effort=True)
            phases[phase] = _merge_phase(phases.get(phase, {}), normalized)
    if tier is None and not phases:
        raise ValueError(f"{where}: override must specify a `tier` or at least one phase under `effort`/`settings`")
    reason = raw.get("reason")
    if require_reason and (not isinstance(reason, str) or not reason.strip()):
        raise ValueError(f"{where}: operator override requires a non-empty `reason`")
    reason_text = reason.strip() if isinstance(reason, str) and reason.strip() else "CLI operator override"
    return {"tier": tier, "phases": phases, "reason": reason_text, "source": source}


def parse_cli_override(spec: str, root: Path | None = None) -> list[tuple[str, dict]]:
    """Parse `--override` flag value(s): JSON object, `@file.json`, or `TARGET:KEY=VAL[,...][:REASON]`."""
    text = spec.strip()
    if not text:
        raise ValueError("empty --override specification")
    if text.startswith("@"):
        file_path = Path(text[1:])
        if not file_path.is_absolute() and root is not None:
            file_path = root / file_path
        data = json.loads(file_path.read_bytes())
        if isinstance(data, dict):
            return [(str(target), validate_override(val, f"{text}[{target}]", source="cli", require_reason=False))
                    for target, val in data.items()]
        if isinstance(data, list):
            out = []
            for idx, item in enumerate(data):
                if not isinstance(item, dict) or not item.get("target"):
                    raise ValueError(f"{text}[{idx}]: list entries must include `target`")
                out.append((str(item["target"]), validate_override(item, f"{text}[{idx}]", source="cli", require_reason=False)))
            return out
        raise ValueError(f"{text}: expected a JSON object or list of override objects")
    if text.startswith("{"):
        item = json.loads(text)
        if not isinstance(item, dict) or not item.get("target"):
            raise ValueError("--override JSON must include `target`")
        return [(str(item["target"]), validate_override(item, "--override", source="cli", require_reason=False))]
    match = GITHUB_TARGET.match(text)
    if match:
        target, assigns, reason = match.group(1), match.group(2), match.group(3)
    else:
        parts = text.split(":", 2)
        if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
            raise ValueError(f"invalid --override {spec!r}: expected TARGET:KEY=VAL[,...][:REASON]")
        target, assigns = parts[0].strip(), parts[1].strip()
        reason = parts[2].strip() if len(parts) == 3 and parts[2].strip() else None
    raw: dict = {}
    effort_map: dict[str, dict] = {}
    for token in assigns.split(","):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise ValueError(f"invalid assignment {token!r} in --override {spec!r}: expected KEY=VALUE")
        key, val = token.split("=", 1)
        key, val = key.strip(), val.strip()
        if key in ("tier", "level"):
            raw["tier"] = val
        elif key in PHASES:
            effort_map.setdefault(key, {})["effort"] = None if val.lower() in ("none", "null") else val
        elif "." in key:
            phase, field = key.split(".", 1)
            if phase not in PHASES or field not in PHASE_FIELDS[phase]:
                raise ValueError(f"unsupported override key {key!r} in --override {spec!r}")
            effort_map.setdefault(phase, {})[field] = None if field == "effort" and val.lower() in ("none", "null") else val
        else:
            raise ValueError(f"unsupported override key {key!r} in --override {spec!r}")
    if effort_map:
        raw["effort"] = effort_map
    if reason:
        raw["reason"] = reason
    return [(target, validate_override(raw, f"--override({target})", source="cli", require_reason=False))]


def for_request(root: Path, request: dict | None = None, *, config_path: str | Path | None = None,
                cli_overrides: list[str] | None = None) -> dict:
    """Resolve effective project effort policy + wave override + per-work overrides for a request."""
    wave_spec = (request or {}).get("effortPolicy")
    chosen_path = config_path
    expected_sha = None
    wave_tiers = None
    wave_reason = None
    if isinstance(wave_spec, str):
        if wave_spec in (POLICY, LEGACY_POLICY):
            # Explicit policy version pin without custom config path
            cfg = load_config(root, chosen_path)
            cfg["policy"] = wave_spec
            cfg["configRef"]["effectiveSha256"] = digest({"policy": cfg["policy"], "tiers": cfg["tiers"]})
        else:
            chosen_path = chosen_path or wave_spec
            cfg = load_config(root, chosen_path)
    elif isinstance(wave_spec, dict):
        if chosen_path is None and wave_spec.get("config"):
            chosen_path = wave_spec["config"]
            expected_sha = wave_spec.get("sha256")
        cfg = load_config(root, chosen_path, expected_sha256=expected_sha)
        if wave_spec.get("policy"):
            if wave_spec["policy"] not in (POLICY, LEGACY_POLICY):
                raise ValueError(f"wave effortPolicy: unsupported policy {wave_spec['policy']!r}")
            cfg["policy"] = wave_spec["policy"]
        if "tiers" in wave_spec and wave_spec["tiers"] is not None:
            wave_tiers = normalize_tiers(wave_spec["tiers"], "wave effortPolicy.tiers", partial=True)
            wave_reason = wave_spec.get("reason")
            if not isinstance(wave_reason, str) or not wave_reason.strip():
                raise ValueError("wave effortPolicy.tiers override requires a non-empty `reason`")
            merged = {lvl: dict(phases) for lvl, phases in cfg["tiers"].items()}
            for lvl, phases in wave_tiers.items():
                for phase, patch in phases.items():
                    merged[lvl][phase] = _merge_phase(merged[lvl][phase], patch)
            _validate_all_tiers(merged, cfg["defaults"], "wave effortPolicy")
            cfg["tiers"] = merged
            cfg["configRef"]["waveOverride"] = {"tiers": wave_tiers, "reason": wave_reason.strip()}
        cfg["configRef"]["effectiveSha256"] = digest({"policy": cfg["policy"], "tiers": cfg["tiers"]})
    elif wave_spec is not None:
        raise ValueError("effortPolicy must be a policy name, config path, or policy override object")
    else:
        cfg = load_config(root, chosen_path)

    overrides: list[tuple[str, dict, int]] = []  # (target, override, priority)
    req_overrides = (request or {}).get("effortOverrides")
    if isinstance(req_overrides, dict):
        for target, raw in req_overrides.items():
            overrides.append((str(target), validate_override(raw, f"effortOverrides[{target}]", source="registration"), 1))
    elif isinstance(req_overrides, list):
        for idx, item in enumerate(req_overrides):
            if not isinstance(item, dict) or not item.get("target"):
                raise ValueError(f"effortOverrides[{idx}]: entry must include `target`")
            overrides.append((str(item["target"]), validate_override(item, f"effortOverrides[{idx}]", source="registration"), 1))
    elif req_overrides is not None:
        raise ValueError("effortOverrides must be a dict or list of target override objects")

    for pos in (request or {}).get("positions") or []:
        if pos.get("effortOverride") is not None:
            ov = validate_override(pos["effortOverride"], f"position[{pos.get('position')}].effortOverride", source="position")
            if pos.get("position"):
                overrides.append((str(pos["position"]), ov, 2))
            if pos.get("repository") and pos.get("number") is not None:
                overrides.append((f"{pos['repository']}#{pos['number']}", ov, 2))

    for spec in cli_overrides or []:
        for target, ov in parse_cli_override(spec, root=root):
            overrides.append((target, ov, 3))

    # Validate every override's phase specs against brief-kinds defaults eagerly
    for target, ov, _ in overrides:
        base_lvl = ov["tier"] or "transfer"
        for phase, patch in ov["phases"].items():
            merged_phase = _merge_phase(cfg["tiers"][base_lvl][phase], patch)
            _resolve_phase_invocation(phase, merged_phase, cfg["defaults"], f"override({target})")

    cfg["overrides"] = overrides
    return cfg


def _candidate_keys(*, repo_name: str | None = None, repo_key: str | None = None, identity: str | None = None,
                    number: int | None = None, position: str | None = None, subject_id: str | None = None) -> list[tuple[str, int]]:
    """Matching target keys paired with specificity rank (higher wins)."""
    keys: list[tuple[str, int]] = []
    if number is not None:
        keys.append((str(number), 1))
        keys.append((f"#{number}", 1))
    if repo_name and number is not None:
        keys.append((f"{repo_name}#{number}", 2))
    if repo_key and number is not None:
        keys.append((f"{repo_key}#{number}", 3))
    if identity:
        keys.append((identity, 4))
    if position:
        keys.append((position, 5))
    if subject_id:
        keys.append((subject_id, 6))
        if repo_name and number is not None:
            keys.append((f"{repo_name}#{number}/{subject_id}", 7))
        if identity:
            keys.append((f"{identity}/{subject_id}", 7))
    return keys


def match_override(policy_cfg: dict, *, repo_name: str | None = None, repo_key: str | None = None,
                   identity: str | None = None, number: int | None = None,
                   position: str | None = None, subject_id: str | None = None) -> dict | None:
    """Return the combined matching per-work override for this target, or None."""
    overrides = policy_cfg.get("overrides") or []
    if not overrides:
        return None
    rank_by_key = {k.lower(): r for k, r in _candidate_keys(
        repo_name=repo_name, repo_key=repo_key, identity=identity,
        number=number, position=position, subject_id=subject_id,
    )}
    matched = []
    for order, (target, ov, prio) in enumerate(overrides):
        spec_rank = rank_by_key.get(target.lower())
        if spec_rank is not None:
            matched.append(((prio, spec_rank, order), target, ov))
    if not matched:
        return None
    matched.sort(key=lambda item: item[0])
    tier = None
    phases: dict[str, dict] = {}
    reasons: list[str] = []
    sources: list[str] = []
    targets: list[str] = []
    for _, target, ov in matched:
        if ov["tier"] is not None:
            tier = ov["tier"]
        for phase, patch in ov["phases"].items():
            phases[phase] = _merge_phase(phases.get(phase, {}), patch)
        if ov["reason"] not in reasons:
            reasons.append(ov["reason"])
        if ov["source"] not in sources:
            sources.append(ov["source"])
        if target not in targets:
            targets.append(target)
    return {
        "tier": tier,
        "phases": phases,
        "reason": "; ".join(reasons),
        "source": sources[-1],
        "targets": targets,
    }


def resolve_tier(root: Path, policy_cfg: dict, level: str, *, override: dict | None = None) -> dict:
    """Resolve a complexity tier + optional per-work override into phase efforts and validated invocations."""
    if level not in LEVELS:
        raise ValueError(f"unknown complexity tier: {level!r}")
    defaults = policy_cfg.get("defaults") or phase_defaults(root)
    base_specs = policy_cfg["tiers"][level]
    policy_effort = {phase: base_specs[phase]["effort"] for phase in PHASES}

    effective_level = override["tier"] if (override and override.get("tier")) else level
    effective_specs = {phase: dict(policy_cfg["tiers"][effective_level][phase]) for phase in PHASES}
    if override and override.get("phases"):
        for phase, patch in override["phases"].items():
            effective_specs[phase] = _merge_phase(effective_specs[phase], patch)

    invocations = {
        phase: _resolve_phase_invocation(phase, effective_specs[phase], defaults, f"tier({effective_level})")
        for phase in PHASES
    }
    effective_effort = {phase: (inv["effort"] if inv else None) for phase, inv in invocations.items()}
    recorded_override = None
    if override:
        recorded_override = {
            "source": override["source"],
            "reason": override["reason"],
            **({"targets": override["targets"]} if override.get("targets") else {}),
            **({"tier": override["tier"]} if override.get("tier") is not None else {}),
            **({"phases": override["phases"]} if override.get("phases") else {}),
            "policyLevel": level,
            "policyEffort": policy_effort,
        }
    return {
        "level": effective_level,
        "policyLevel": level,
        "effort": effective_effort,
        "policyEffort": policy_effort,
        "invocations": invocations,
        "override": recorded_override,
    }


def position_settings(root: Path, policy_cfg: dict, level: str, *, override: dict | None = None,
                      existing_settings: dict | None = None) -> dict:
    """Build round-declaration `settings` dict from resolved invocations, preserving explicit fields."""
    resolved = resolve_tier(root, policy_cfg, level, override=override)
    settings = {}
    for phase in PHASES:
        inv = resolved["invocations"][phase]
        given = (existing_settings or {}).get(phase)
        if given:
            settings[phase] = dict(given)
            if inv and "effort" not in settings[phase]:
                settings[phase]["effort"] = inv["effort"]
        elif inv:
            entry = {"model": inv["model"], "effort": inv["effort"]}
            if phase != "setup":
                entry["client"] = inv["client"]
            if phase == "domain":
                entry["session"] = inv.get("session", "fresh")
            settings[phase] = entry
    return settings
