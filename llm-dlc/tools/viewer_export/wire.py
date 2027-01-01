"""Wire protocol primitives, pinned v2 schema validation, redaction, and seed/batch/receipt codecs."""

from __future__ import annotations

import dataclasses
import datetime as _dt
import hashlib
import json
import math
import os
import re
import secrets
from pathlib import Path
from typing import Any, Iterable, Sequence

STREAM = "in-the-loop"
SCHEMA = "in-the-loop@2"
ENVELOPE_VERSION = 1

SEED_FORMAT = "itl-viewer-seed/1"
BATCH_FORMAT = "itl-viewer-batch/1"
RECEIPT_FORMAT = "itl-viewer-receipt/1"

RECORD_TYPES: tuple[str, ...] = (
    "brief",
    "case",
    "change",
    "commit-day",
    "family",
    "issue",
    "job",
    "landing",
    "queue",
    "session",
    "site-copy",
    "trace-archive",
    "usage-day",
)
RECORD_TYPE_SET = frozenset(RECORD_TYPES)
LIVE_TYPES: tuple[str, ...] = ("live-state", "log-event")
ALL_TYPES: tuple[str, ...] = RECORD_TYPES + LIVE_TYPES
ALL_TYPE_SET = frozenset(ALL_TYPES)

COVERAGE_VALUES = frozenset(("complete", "partial", "unavailable"))
LANES = frozenset(("records", "live"))

MAX_SEGMENT_ROWS = 2000
MAX_SEGMENT_BYTES = 524_288
MAX_SAFE_INTEGER = (1 << 53) - 1

# The schema travels with the package. Policy and the still-flat imports stay in llm-dlc.
VIEWER_HOME = Path(__file__).resolve().parent.parent
CHECKOUT = VIEWER_HOME.parents[2] if VIEWER_HOME.parts[-3:] == ("build", "publication", "viewer") else VIEWER_HOME.parents[1]
TOOLS_DIR = CHECKOUT / "llm-dlc/tools"
SCHEMA_DIR = Path(__file__).resolve().parent / "schemas" / "v2"

_HEX32_RE = re.compile(r"^[0-9a-f]{32}$")
_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PROTOCOL_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
_ISO_DT_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
_LOG_EVENT_KEY_RE = re.compile(r"^([0-9a-f]{32})#([1-9][0-9]*)$")

_SEED_KEYS = frozenset(
    (
        "format",
        "stream",
        "schema",
        "epoch",
        "source",
        "coverage",
        "rows",
        "rowsSha256",
        "resume",
    )
)
_RESUME_KEYS = frozenset(("repository", "baseline", "journal", "eventSeq", "eventId"))
_MANIFEST_KEYS = frozenset(
    (
        "format",
        "stream",
        "schema",
        "epoch",
        "lane",
        "kind",
        "source",
        "coverage",
        "previous",
        "from",
        "to",
        "segments",
    )
)
_SEGMENT_REF_KEYS = frozenset(("path", "from", "to", "count", "bytes", "sha256"))
_RECEIPT_KEYS = frozenset(
    (
        "format",
        "stream",
        "epoch",
        "destination",
        "lane",
        "batchId",
        "through",
        "status",
        "acceptedAt",
    )
)


class ExportError(Exception):
    """Base error for viewer_export."""


class ValidationError(ExportError):
    """Raised when a wire document, envelope, or element violates the contract."""


class CollisionError(ValidationError):
    """Raised when record keys collide or contain forbidden delimiters."""


class OversizeRowError(ValidationError):
    """Raised before sequence allocation when a single encoded row exceeds MAX_SEGMENT_BYTES."""


class SeedError(ValidationError):
    """Raised when a private seed fails verification."""


class OutboxConflictError(ExportError):
    """Raised when an existing ready batch or epoch disagrees with persisted bytes/identity."""


class ReceiptError(ValidationError):
    """Raised when a destination receipt is malformed or conflicts with its batch."""


class LaneLockError(ExportError):
    """Raised when another active sequencer already holds the lane lock."""


class AuthorityPausedError(ExportError):
    """Raised when the exporter is paused due to baseline/journal/ledger divergence."""


# ---- Canonical JSON, digests, and timestamps --------------------------------


def canonical_json(value: Any) -> str:
    """Deterministic compact UTF-8 JSON with sorted keys and no NaN/Infinity."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_bytes(value: Any) -> bytes:
    """Canonical compact JSON followed by a single LF, UTF-8 without BOM."""
    return (canonical_json(value) + "\n").encode("utf-8")


def ndjson_bytes(items: Sequence[Any]) -> bytes:
    """Canonical compact NDJSON with one LF after each object including the last."""
    if not items:
        return b""
    return ("".join(canonical_json(item) + "\n" for item in items)).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def logical_hash(value: Any) -> str:
    """Hash of the logical value alone (independent of envelope seq/at/source)."""
    return sha256_hex(canonical_json(value).encode("utf-8"))


def reject_bom(raw: bytes, label: str = "file") -> None:
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValidationError(f"{label} must be UTF-8 without BOM")


def parse_json_bytes(raw: bytes, label: str = "JSON") -> Any:
    reject_bom(raw, label)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError(f"{label} is not valid UTF-8: {exc}") from exc
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ValidationError(f"{label} is not valid JSON: {exc}") from exc


def utc_now_ms() -> str:
    """Current UTC timestamp formatted as YYYY-MM-DDTHH:MM:SS.sssZ."""
    now = _dt.datetime.now(_dt.timezone.utc)
    return format_protocol_ts(now)


def format_protocol_ts(value: _dt.datetime | str) -> str:
    """Format a datetime or ISO string as UTC ISO 8601 with millisecond precision and Z."""
    if isinstance(value, str):
        dt = parse_iso_datetime(value)
    else:
        dt = value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dt.timezone.utc)
    dt = dt.astimezone(_dt.timezone.utc)
    ms = dt.microsecond // 1000
    return dt.strftime("%Y-%m-%dT%H:%M:%S") + f".{ms:03d}Z"


def parse_iso_datetime(value: str) -> _dt.datetime:
    if not isinstance(value, str) or not _ISO_DT_RE.match(value):
        raise ValidationError(f"invalid ISO date-time: {value!r}")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return _dt.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationError(f"invalid ISO date-time {value!r}: {exc}") from exc


def is_iso_datetime(value: Any) -> bool:
    if not isinstance(value, str) or not _ISO_DT_RE.match(value):
        return False
    try:
        parse_iso_datetime(value)
        return True
    except ValidationError:
        return False


def validate_protocol_ts(value: Any, label: str = "timestamp") -> str:
    if not isinstance(value, str) or not _PROTOCOL_TS_RE.match(value):
        raise ValidationError(
            f"{label} must be UTC ISO 8601 with milliseconds and Z, got {value!r}"
        )
    parse_iso_datetime(value)
    return value


def is_safe_int(value: Any, *, minimum: int = 0) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and minimum <= value <= MAX_SAFE_INTEGER
    )


def new_epoch() -> str:
    return secrets.token_hex(16)


def validate_epoch(value: Any) -> str:
    if not isinstance(value, str) or not _HEX32_RE.match(value):
        raise ValidationError(f"epoch must be 32 lowercase hex chars, got {value!r}")
    return value


def validate_sha40(value: Any, *, allow_null: bool = False, label: str = "sha") -> str | None:
    if value is None and allow_null:
        return None
    if not isinstance(value, str) or not _HEX40_RE.match(value):
        raise ValidationError(f"{label} must be 40 lowercase hex chars, got {value!r}")
    return value


def validate_sha64(value: Any, label: str = "sha256") -> str:
    if not isinstance(value, str) or not _HEX64_RE.match(value):
        raise ValidationError(f"{label} must be 64 lowercase hex chars, got {value!r}")
    return value


def validate_slug(value: Any, label: str = "slug") -> str:
    if not isinstance(value, str) or not _SLUG_RE.match(value):
        raise ValidationError(f"{label} must be a lowercase slug, got {value!r}")
    return value


def validate_source(value: Any, *, allow_null_sha: bool = False) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value.keys()) != {"sha", "at"}:
        raise ValidationError("source must have exact keys {sha, at}")
    sha = validate_sha40(value["sha"], allow_null=allow_null_sha, label="source.sha")
    at = validate_protocol_ts(value["at"], label="source.at")
    return {"sha": sha, "at": at}


def validate_coverage(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ValidationError("coverage must be an object")
    keys = set(value.keys())
    if keys != RECORD_TYPE_SET:
        missing = sorted(RECORD_TYPE_SET - keys)
        extra = sorted(keys - RECORD_TYPE_SET)
        raise ValidationError(
            f"coverage must have all 13 record types (missing={missing}, extra={extra})"
        )
    out: dict[str, str] = {}
    for k in RECORD_TYPES:
        v = value[k]
        if v not in COVERAGE_VALUES:
            raise ValidationError(
                f"coverage[{k!r}] must be one of {sorted(COVERAGE_VALUES)}, got {v!r}"
            )
        out[k] = v
    return out


def default_coverage(value: str = "unavailable") -> dict[str, str]:
    if value not in COVERAGE_VALUES:
        raise ValidationError(f"invalid coverage value: {value!r}")
    return {t: value for t in RECORD_TYPES}


# ---- Record & live keys and collision checks --------------------------------


def _require_str(data: dict[str, Any], field: str, row_type: str) -> str:
    val = data.get(field)
    if not isinstance(val, str) or not val:
        raise ValidationError(f"{row_type}.{field} must be a non-empty string")
    return val


def derive_record_key(row_type: str, data: dict[str, Any], *, attempt: str | None = None) -> str:
    """Compute the canonical record key and reject delimiter collisions."""
    if row_type in ("session", "change", "issue", "job"):
        key = _require_str(data, "id", row_type)
    elif row_type in ("brief", "family", "case"):
        key = _require_str(data, "name", row_type)
    elif row_type == "commit-day":
        key = _require_str(data, "date", row_type)
        if not _DATE_RE.match(key):
            raise ValidationError(f"commit-day.date must match YYYY-MM-DD, got {key!r}")
    elif row_type == "usage-day":
        date = _require_str(data, "date", row_type)
        model = _require_str(data, "model", row_type)
        effort = _require_str(data, "effort", row_type)
        for part_name, part in (("date", date), ("model", model), ("effort", effort)):
            if "|" in part:
                raise CollisionError(
                    f"usage-day.{part_name} contains delimiter '|': {part!r}"
                )
        key = f"{date}|{model}|{effort}"
    elif row_type == "landing":
        run = _require_str(data, "run", row_type)
        att = attempt if attempt is not None else data.get("attempt")
        if not isinstance(att, str) or not att:
            raise ValidationError("landing key requires non-empty attempt identifier")
        if "#" in run or "#" in att:
            raise CollisionError(
                f"landing key parts cannot contain '#': run={run!r}, attempt={att!r}"
            )
        key = f"{run}#{att}"
    elif row_type == "site-copy":
        page = _require_str(data, "page", row_type)
        slot = _require_str(data, "slot", row_type)
        if "." in page:
            raise CollisionError(f"site-copy.page cannot contain '.': {page!r}")
        key = f"{page}.{slot}"
    elif row_type == "trace-archive":
        key = "archive"
    elif row_type == "queue":
        key = "queue"
    else:
        raise ValidationError(f"unknown record type: {row_type!r}")
    if len(key) > 512:
        raise ValidationError(f"key for {row_type} exceeds 512 chars: {len(key)}")
    return key


def public_setting(key: str, value: Any) -> bool:
    """Only named configuration labels cross the queue boundary, even in a seed."""
    if key == "earlySetup":
        return value in ("yes", "no")
    parts = key.split(".")
    if len(parts) > 2 or (len(parts) == 2 and parts[0] not in {"generate", "setup", "domain", "review"}):
        return False
    if parts[-1] not in {
        "client", "model", "effort", "cycles", "proofMode", "kind", "setup", "setupClient", "setupEffort",
        "generate", "generateClient", "generateEffort", "review", "reviewClient", "reviewEffort", "reviewCycles",
    }:
        return False
    return isinstance(value, (str, int)) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,79}", str(value)))


def validate_record_key(row_type: str, key: str, data: dict[str, Any] | None = None) -> None:
    """Validate that a record key conforms to the contract and matches data when given."""
    if not isinstance(key, str) or not (1 <= len(key) <= 512):
        raise ValidationError(f"invalid key length for {row_type}: {key!r}")
    if row_type == "trace-archive":
        if key != "archive":
            raise ValidationError(f"trace-archive key must be 'archive', got {key!r}")
    elif row_type == "queue":
        if key != "queue":
            raise ValidationError(f"queue key must be 'queue', got {key!r}")
    elif row_type == "commit-day":
        if not _DATE_RE.match(key):
            raise ValidationError(f"commit-day key must be YYYY-MM-DD, got {key!r}")
    elif row_type == "usage-day":
        parts = key.split("|")
        if len(parts) != 3 or any(not p for p in parts):
            raise CollisionError(f"usage-day key must be date|model|effort without extra '|': {key!r}")
    elif row_type == "landing":
        parts = key.split("#")
        if len(parts) != 2 or any(not p for p in parts):
            raise CollisionError(f"landing key must be run#attempt without extra '#': {key!r}")
    elif row_type == "site-copy":
        if "." not in key:
            raise CollisionError(f"site-copy key must be page.slot, got {key!r}")
        page, slot = key.split(".", 1)
        if not page or not slot:
            raise CollisionError(f"site-copy key has empty page or slot: {key!r}")
    elif row_type not in RECORD_TYPE_SET:
        raise ValidationError(f"unknown record type: {row_type!r}")

    if data is None:
        return
    if row_type == "landing":
        # attempt may be omitted (x-dev-only), so verify run prefix and attempt if present
        run_part, att_part = key.split("#", 1)
        if data.get("run") != run_part:
            raise ValidationError(
                f"landing key run {run_part!r} disagrees with data.run {data.get('run')!r}"
            )
        if "attempt" in data and data["attempt"] != att_part:
            raise ValidationError(
                f"landing key attempt {att_part!r} disagrees with data.attempt {data['attempt']!r}"
            )
        return
    expected = derive_record_key(row_type, data)
    if key != expected:
        raise ValidationError(f"{row_type} key {key!r} disagrees with derived key {expected!r}")


def validate_live_key(row_type: str, key: str, data: dict[str, Any] | None = None) -> None:
    if row_type == "live-state":
        if key != "live":
            raise ValidationError(f"live-state key must be 'live', got {key!r}")
    elif row_type == "log-event":
        m = _LOG_EVENT_KEY_RE.match(key or "")
        if not m:
            raise ValidationError(
                f"log-event key must be <32hex>#<unpadded-pos-int>, got {key!r}"
            )
        if data is not None:
            expected = f"{data.get('streamId')}#{data.get('seq')}"
            if key != expected:
                raise ValidationError(
                    f"log-event key {key!r} disagrees with data ({expected!r})"
                )
    else:
        raise ValidationError(f"unknown live type: {row_type!r}")


def utf8_row_sort_key(row_type: str, key: str) -> tuple[bytes, bytes]:
    return (row_type.encode("utf-8"), key.encode("utf-8"))


def assert_unique_keys(items: Iterable[tuple[str, str]]) -> None:
    seen: set[tuple[str, str]] = set()
    for pair in items:
        if pair in seen:
            raise CollisionError(f"duplicate record key in batch: {pair[0]}/{pair[1]}")
        seen.add(pair)


# ---- Strict Draft 2020-12 JSON Schema Validator (pinned v2 schemas) ---------


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


class SchemaValidator:
    """Validates envelopes and elements against the pinned in-the-loop@2 JSON Schemas."""

    def __init__(self, schema_dir: Path = SCHEMA_DIR) -> None:
        self.schema_dir = Path(schema_dir)
        self.index = json.loads((self.schema_dir / "index.json").read_text("utf-8"))
        self.envelope_schema = json.loads(
            (self.schema_dir / "envelope.schema.json").read_text("utf-8")
        )
        self.schemas: dict[str, dict[str, Any]] = {}
        self.lanes: dict[str, str] = {}
        for name, entry in self.index["elements"].items():
            self.lanes[name] = entry["lane"]
            self.schemas[name] = json.loads(
                (self.schema_dir / entry["schema"]).read_text("utf-8")
            )
        self._regex_cache: dict[str, re.Pattern[str]] = {}

    def lane_of(self, row_type: str) -> str | None:
        return self.lanes.get(row_type)

    def _compile(self, pattern: str) -> re.Pattern[str]:
        rx = self._regex_cache.get(pattern)
        if rx is None:
            rx = re.compile(pattern)
            self._regex_cache[pattern] = rx
        return rx

    def _validate_node(
        self,
        value: Any,
        schema: dict[str, Any],
        path: str,
        errors: list[str],
        *,
        forbid_dev_only: bool = False,
    ) -> None:
        if len(errors) >= 20:
            return
        if "anyOf" in schema:
            branch_errors: list[list[str]] = []
            for branch in schema["anyOf"]:
                sub: list[str] = []
                self._validate_node(
                    value, branch, path, sub, forbid_dev_only=forbid_dev_only
                )
                if not sub:
                    return
                branch_errors.append(sub)
            errors.append(f"{path}: value does not match any allowed schema ({branch_errors[0][0]})")
            return

        if "const" in schema:
            if value != schema["const"] or type(value) is not type(schema["const"]):
                errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
                return

        if "enum" in schema:
            if not any(value == opt and type(value) is type(opt) for opt in schema["enum"]):
                errors.append(f"{path}: {value!r} not in enum {schema['enum']!r}")
                return

        expected_type = schema.get("type")
        if expected_type is not None:
            if expected_type == "null":
                if value is not None:
                    errors.append(f"{path}: expected null, got {type(value).__name__}")
                return
            elif expected_type == "boolean":
                if not isinstance(value, bool):
                    errors.append(f"{path}: expected boolean, got {type(value).__name__}")
                return
            elif expected_type == "integer":
                if not _is_int(value):
                    errors.append(f"{path}: expected integer, got {type(value).__name__}")
                    return
                if "minimum" in schema and value < schema["minimum"]:
                    errors.append(f"{path}: {value} < minimum {schema['minimum']}")
                if value > MAX_SAFE_INTEGER or value < -MAX_SAFE_INTEGER:
                    errors.append(f"{path}: integer {value} outside safe range")
                return
            elif expected_type == "number":
                if not _is_number(value):
                    errors.append(f"{path}: expected number, got {type(value).__name__}")
                    return
                if "minimum" in schema and value < schema["minimum"]:
                    errors.append(f"{path}: {value} < minimum {schema['minimum']}")
                return
            elif expected_type == "string":
                if not isinstance(value, str):
                    errors.append(f"{path}: expected string, got {type(value).__name__}")
                    return
                if "minLength" in schema and len(value) < schema["minLength"]:
                    errors.append(f"{path}: string length {len(value)} < minLength {schema['minLength']}")
                if "maxLength" in schema and len(value) > schema["maxLength"]:
                    errors.append(f"{path}: string length {len(value)} > maxLength {schema['maxLength']}")
                if "pattern" in schema and not self._compile(schema["pattern"]).search(value):
                    errors.append(f"{path}: string {value!r} does not match pattern {schema['pattern']!r}")
                if schema.get("format") == "date-time" and not is_iso_datetime(value):
                    errors.append(f"{path}: invalid date-time {value!r}")
                return
            elif expected_type == "array":
                if not isinstance(value, list):
                    errors.append(f"{path}: expected array, got {type(value).__name__}")
                    return
                item_schema = schema.get("items")
                if item_schema is not None:
                    for idx, item in enumerate(value):
                        self._validate_node(
                            item,
                            item_schema,
                            f"{path}[{idx}]",
                            errors,
                            forbid_dev_only=forbid_dev_only,
                        )
                return
            elif expected_type == "object":
                if not isinstance(value, dict):
                    errors.append(f"{path}: expected object, got {type(value).__name__}")
                    return
                props = schema.get("properties", {})
                addl = schema.get("additionalProperties", True)
                for req in schema.get("required", ()):
                    if req not in value:
                        errors.append(f"{path}: missing required field {req!r}")
                for k, v in value.items():
                    if k in props:
                        prop_schema = props[k]
                        if forbid_dev_only and prop_schema.get("x-dev-only"):
                            errors.append(f"{path}.{k}: dev-only field must be omitted by default")
                            continue
                        self._validate_node(
                            v,
                            prop_schema,
                            f"{path}.{k}",
                            errors,
                            forbid_dev_only=forbid_dev_only,
                        )
                    elif addl is False:
                        errors.append(f"{path}.{k}: undeclared field rejected")
                    elif isinstance(addl, dict):
                        self._validate_node(
                            v,
                            addl,
                            f"{path}.{k}",
                            errors,
                            forbid_dev_only=forbid_dev_only,
                        )
                return

    def check_element(
        self, row_type: str, data: Any, *, forbid_dev_only: bool = False
    ) -> list[str]:
        schema = self.schemas.get(row_type)
        if schema is None:
            return [f"unknown element type {row_type!r}"]
        errors: list[str] = []
        self._validate_node(data, schema, row_type, errors, forbid_dev_only=forbid_dev_only)
        if not errors and row_type in ("case", "change", "issue") and isinstance(data, dict) and "publication" in data:
            pub = data["publication"]
            if parse_iso_datetime(pub["occurredAt"]) > parse_iso_datetime(pub["publishedAt"]):
                errors.append("publication cannot precede the original event")
        return errors

    def validate_element(
        self, row_type: str, data: Any, *, forbid_dev_only: bool = False
    ) -> None:
        errors = self.check_element(row_type, data, forbid_dev_only=forbid_dev_only)
        if errors:
            raise ValidationError("; ".join(errors[:5]))

    def check_envelope(
        self, envelope: Any, *, lane: str | None = None, forbid_dev_only: bool = False
    ) -> list[str]:
        errors: list[str] = []
        self._validate_node(envelope, self.envelope_schema, "envelope", errors)
        if errors:
            return errors
        assert isinstance(envelope, dict)
        if envelope["stream"] != STREAM:
            errors.append(f"envelope.stream must be {STREAM!r}, got {envelope['stream']!r}")
        if not _PROTOCOL_TS_RE.match(envelope["at"]):
            errors.append(
                f"envelope.at must be UTC ISO 8601 with milliseconds and Z, got {envelope['at']!r}"
            )
        row_type = envelope["type"]
        row_lane = self.lane_of(row_type)
        if lane is not None and row_lane != lane:
            errors.append(f"type {row_type!r} belongs to lane {row_lane!r}, not {lane!r}")
        has_data = "data" in envelope
        is_deleted = envelope.get("deleted") is True
        if is_deleted and has_data:
            errors.append("envelope cannot contain both data and deleted:true")
        elif not is_deleted and not has_data:
            errors.append("envelope must contain either data or deleted:true")
        elif is_deleted and row_lane != "records":
            errors.append("only records lane envelopes may carry deleted:true")
        if errors:
            return errors
        try:
            if row_lane == "records":
                validate_record_key(row_type, envelope["key"], None if is_deleted else envelope["data"])
            else:
                validate_live_key(row_type, envelope["key"], envelope["data"])
        except ValidationError as exc:
            errors.append(str(exc))
            return errors
        if not is_deleted:
            data = envelope["data"]
            errors.extend(self.check_element(row_type, data, forbid_dev_only=forbid_dev_only))
            if not errors and row_type == "live-state" and "activity" in data:
                from . import activity
                neutral = activity.state(envelope["at"], [])
                if (envelope["source"]["sha"] is not None
                        or format_protocol_ts(neutral["asOf"]) != envelope["at"]
                        or data["activity"]["asOf"] != neutral["asOf"]
                        or data != {**neutral, "activity": data["activity"]}):
                    errors.append("activity requires a pooled roster and minute with no source identity")
        return errors

    def strip_dev_only(self, row_type: str, data: Any) -> Any:
        """Return a deep copy of element data with all x-dev-only fields omitted."""
        schema = self.schemas.get(row_type)
        if schema is None:
            raise ValidationError(f"unknown element type {row_type!r}")
        return _strip_node(data, schema)


def _strip_node(value: Any, schema: dict[str, Any] | None) -> Any:
    if schema is None or value is None or not isinstance(value, (dict, list)):
        return value
    branches = schema.get("anyOf", [schema])
    if isinstance(value, list):
        item_schema = next((b["items"] for b in branches if "items" in b), None)
        return [_strip_node(x, item_schema) for x in value]
    # Object
    out: dict[str, Any] = {}
    for k, v in value.items():
        child: dict[str, Any] | None = None
        for b in branches:
            props = b.get("properties")
            if isinstance(props, dict) and k in props:
                child = props[k]
                break
            addl = b.get("additionalProperties")
            if isinstance(addl, dict):
                child = addl
                break
        if child and child.get("x-dev-only"):
            continue
        out[k] = _strip_node(v, child)
    return out


_DEFAULT_VALIDATOR: SchemaValidator | None = None


def validator() -> SchemaValidator:
    global _DEFAULT_VALIDATOR
    if _DEFAULT_VALIDATOR is None:
        _DEFAULT_VALIDATOR = SchemaValidator()
    return _DEFAULT_VALIDATOR


# ---- Local privacy checks and redaction -------------------------------------


@dataclasses.dataclass(frozen=True)
class SecretFinding:
    kind: str
    path: str
    preview: str


_SECRET_RULES: tuple[tuple[str, re.Pattern[str], int, Any], ...] = (
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"), 0, None),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), 0, None),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,255}\b"), 0, None),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{50,255}\b"), 0, None),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), 0, None),
    (
        "openai-key",
        re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
        0,
        lambda m: bool(re.search(r"[A-Za-z]", m) and re.search(r"\d", m)),
    ),
    ("stripe-key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b"), 0, None),
    ("slack-token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"), 0, None),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), 0, None),
    (
        "jwt",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        0,
        None,
    ),
    (
        "assigned-secret",
        re.compile(
            r"""\b(?:api[_-]?key|secret[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|password|passwd)\b["']?\s*[:=]\s*["']?([A-Za-z0-9/+_\-.]{16,})""",
            re.IGNORECASE,
        ),
        1,
        lambda m: (
            not re.fullmatch(r"[0-9a-fA-F]+", m)
            and bool(re.search(r"[A-Za-z]", m))
            and bool(re.search(r"\d", m))
            and not re.fullmatch(r"\$\{?[A-Z_]+\}?", m)
        ),
    ),
    (
        "url-password",
        re.compile(r"https?://[^\s:/@]+:([^\s/@]{6,})@"),
        1,
        None,
    ),
    (
        "bearer",
        re.compile(r"\bBearer\s+([A-Za-z0-9._~+/=-]{20,})\b"),
        1,
        lambda m: not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", m),
    ),
)

_HOST_HOME_RE = re.compile(r"/(?:home|Users)/([A-Za-z0-9._-]+)(?=/|$)")


def find_secrets_in_text(text: str) -> list[tuple[str, str]]:
    """Return list of (kind, safe_preview) for key-shaped substrings in text."""
    if not text or len(text) < 16:
        return []
    found: list[tuple[str, str]] = []
    for kind, rx, group, accept in _SECRET_RULES:
        for m in rx.finditer(text):
            secret = m.group(group) if group else m.group(0)
            if not secret:
                continue
            if accept is not None and not accept(secret):
                continue
            found.append((kind, f"{secret[:4]}… ({len(secret)})"))
    return found


def scan_secrets(value: Any, path: str = "$") -> list[SecretFinding]:
    """Walk a JSON value and report every key-shaped string with its JSON path."""
    out: list[SecretFinding] = []

    def walk(v: Any, p: str) -> None:
        if isinstance(v, str):
            for kind, preview in find_secrets_in_text(v):
                out.append(SecretFinding(kind=kind, path=p, preview=preview))
        elif isinstance(v, list):
            for idx, item in enumerate(v):
                walk(item, f"{p}[{idx}]")
        elif isinstance(v, dict):
            for k, item in v.items():
                walk(item, f"{p}.{k}")

    walk(value, path)
    return out


def _try_factory_query_hash_redact(text: str) -> str:
    try:
        import redaction_rules  # type: ignore[import-not-found]
    except Exception:
        return text
    try:
        return redaction_rules.redact_query_hashes(text)
    except Exception:
        return text


def redact_text(
    text: str,
    *,
    home: str | None = None,
    factory_redactor: Any = None,
) -> tuple[str, int]:
    """Normalize home paths and redact credentials in a single string."""
    if not text:
        return text, 0
    redactions = 0
    result = text
    home_str = home if home is not None else os.path.expanduser("~")
    if home_str and home_str not in ("/", "~"):
        if home_str in result:
            result = result.replace(home_str, "~")
        dashed = home_str.replace("/", "-")
        if dashed and dashed in result:
            result = result.replace(dashed, "-home-user")

    if factory_redactor is not None:
        redacted = factory_redactor.string(result)
        if redacted != result:
            redactions += 1
        result = redacted
    else:
        result = _try_factory_query_hash_redact(result)

    for kind, rx, group, accept in _SECRET_RULES:
        def _repl(match: re.Match[str], _kind: str = kind, _grp: int = group, _acc: Any = accept) -> str:
            nonlocal redactions
            full = match.group(0)
            secret = match.group(_grp) if _grp else full
            if not secret or (_acc is not None and not _acc(secret)):
                return full
            redactions += 1
            return full.replace(secret, f"[redacted:{_kind}]", 1)

        result = rx.sub(_repl, result)

    # Catch any other user's home directory path in live/public strings
    result = _HOST_HOME_RE.sub("~", result)
    return result, redactions


def redact_payload(
    value: Any,
    *,
    home: str | None = None,
    factory_redactor: Any = None,
) -> tuple[Any, int]:
    """Recursively redact a JSON payload, returning (redacted_value, redaction_count)."""
    total = 0

    def walk(v: Any) -> Any:
        nonlocal total
        if isinstance(v, str):
            text, count = redact_text(v, home=home, factory_redactor=factory_redactor)
            total += count
            return text
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v

    return walk(value), total


def assert_no_secrets(value: Any, label: str = "payload") -> None:
    findings = scan_secrets(value)
    if findings:
        summary = ", ".join(f"{f.kind} at {f.path}" for f in findings[:5])
        raise ValidationError(f"{label} failed local privacy check: {summary}")


# ---- Path safety ------------------------------------------------------------


def segment_relpath(lane: str, row_type: str, seq_from: int, seq_to: int) -> str:
    if lane not in LANES:
        raise ValidationError(f"invalid lane: {lane!r}")
    if row_type not in ALL_TYPE_SET:
        raise ValidationError(f"invalid element type: {row_type!r}")
    if not is_safe_int(seq_from, minimum=1) or not is_safe_int(seq_to, minimum=1) or seq_from > seq_to:
        raise ValidationError(f"invalid segment range: {seq_from}..{seq_to}")
    return f"segments/{lane}/{row_type}/{seq_from:09d}-{seq_to:09d}.ndjson"


def safe_relpath(base: Path, rel: str) -> Path:
    """Resolve a relative path inside base, rejecting absolute paths, '..', and symlinks."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
        raise ValidationError(f"invalid relative path: {rel!r}")
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValidationError(f"path traversal rejected: {rel!r}")
    base_resolved = base.resolve()
    cur = base_resolved
    for part in parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValidationError(f"symlink rejected at {cur}")
    try:
        cur.resolve().relative_to(base_resolved)
    except ValueError as exc:
        raise ValidationError(f"path escapes base directory: {rel!r}") from exc
    return cur


# ---- Private seed (C -> A) --------------------------------------------------


@dataclasses.dataclass(frozen=True)
class SeedRow:
    type: str
    key: str
    data: dict[str, Any]
    logical_hash: str


@dataclasses.dataclass(frozen=True)
class SeedData:
    seed_id: str
    seed_json_bytes: bytes
    descriptor: dict[str, Any]
    epoch: str
    source: dict[str, Any]
    coverage: dict[str, str]
    resume: dict[str, Any] | None
    rows: tuple[SeedRow, ...]

    @property
    def incomplete(self) -> bool:
        return any(v != "complete" for v in self.coverage.values())


def load_seed_dir(seed_dir: Path, *, allow_dev_only: bool = False) -> SeedData:
    """Strictly verify and load C's two-file private seed (seed.json + rows.ndjson)."""
    root = Path(seed_dir)
    if not root.exists() or not root.is_dir() or root.is_symlink():
        raise SeedError(f"seed directory not found or invalid: {root}")
    seed_path = safe_relpath(root, "seed.json")
    rows_path = safe_relpath(root, "rows.ndjson")
    if not seed_path.is_file() or not rows_path.is_file():
        raise SeedError(f"seed directory must contain seed.json and rows.ndjson: {root}")

    seed_bytes = seed_path.read_bytes()
    rows_bytes = rows_path.read_bytes()
    desc = parse_json_bytes(seed_bytes, "seed.json")
    if not isinstance(desc, dict) or set(desc.keys()) != _SEED_KEYS:
        raise SeedError(
            f"seed.json must have exact keys {sorted(_SEED_KEYS)}, got {sorted(desc.keys()) if isinstance(desc, dict) else type(desc).__name__}"
        )
    if desc["format"] != SEED_FORMAT:
        raise SeedError(f"seed format must be {SEED_FORMAT!r}, got {desc['format']!r}")
    if desc["stream"] != STREAM:
        raise SeedError(f"seed stream must be {STREAM!r}, got {desc['stream']!r}")
    if desc["schema"] != SCHEMA:
        raise SeedError(f"seed schema must be {SCHEMA!r}, got {desc['schema']!r}")
    epoch = validate_epoch(desc["epoch"])
    source = validate_source(desc["source"], allow_null_sha=False)
    coverage = validate_coverage(desc["coverage"])

    declared_rows = desc["rows"]
    if not is_safe_int(declared_rows, minimum=1):
        raise SeedError(f"seed must not be empty; rows must be positive integer, got {declared_rows!r}")
    declared_sha = validate_sha64(desc["rowsSha256"], label="seed.rowsSha256")
    actual_rows_sha = sha256_hex(rows_bytes)
    if actual_rows_sha != declared_sha:
        raise SeedError(
            f"seed rowsSha256 mismatch: expected {declared_sha}, got {actual_rows_sha}"
        )

    resume = desc["resume"]
    if resume is not None:
        if not isinstance(resume, dict) or set(resume.keys()) != _RESUME_KEYS:
            raise SeedError(f"seed.resume must be null or have exact keys {sorted(_RESUME_KEYS)}")
        for k in ("repository", "baseline", "journal", "eventId"):
            if not isinstance(resume[k], str) or not resume[k]:
                raise SeedError(f"seed.resume.{k} must be a non-empty string")
        if not is_safe_int(resume["eventSeq"], minimum=0):
            raise SeedError("seed.resume.eventSeq must be a non-negative safe integer")

    reject_bom(rows_bytes, "rows.ndjson")
    if not rows_bytes or not rows_bytes.endswith(b"\n"):
        raise SeedError("rows.ndjson must be non-empty and end with LF")
    try:
        rows_text = rows_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SeedError(f"rows.ndjson is not valid UTF-8: {exc}") from exc

    v = validator()
    parsed_rows: list[SeedRow] = []
    prev_sort: tuple[bytes, bytes] | None = None
    for idx, line in enumerate(rows_text.split("\n")[:-1], start=1):
        if not line:
            raise SeedError(f"rows.ndjson line {idx}: empty line not allowed")
        try:
            obj = json.loads(line)
        except ValueError as exc:
            raise SeedError(f"rows.ndjson line {idx}: invalid JSON: {exc}") from exc
        if not isinstance(obj, dict) or set(obj.keys()) != {"type", "key", "data"}:
            raise SeedError(
                f"rows.ndjson line {idx}: row must have exact keys {{type, key, data}}"
            )
        row_type = obj["type"]
        key = obj["key"]
        data = obj["data"]
        if row_type not in RECORD_TYPE_SET:
            raise SeedError(
                f"rows.ndjson line {idx}: type {row_type!r} is not a valid records type"
            )
        if not isinstance(data, dict):
            raise SeedError(f"rows.ndjson line {idx}: data must be an object")
        validate_record_key(row_type, key, data)
        v.validate_element(row_type, data, forbid_dev_only=not allow_dev_only)
        sources = [data] if row_type == "case" else data.get("kinds", {}).values() if row_type == "queue" else ()
        for src in sources:
            if any(not public_setting(k, val) for k, val in src.get("settings", {}).items()):
                raise SeedError(f"rows.ndjson line {idx}: non-public queue setting")
        assert_no_secrets(data, label=f"seed row {idx} ({row_type}/{key})")
        sort_k = utf8_row_sort_key(row_type, key)
        if prev_sort is not None:
            if sort_k == prev_sort:
                raise CollisionError(
                    f"rows.ndjson line {idx}: duplicate key {row_type}/{key}"
                )
            if sort_k < prev_sort:
                raise SeedError(
                    f"rows.ndjson line {idx}: rows must be sorted by (type, key) in UTF-8 byte order"
                )
        prev_sort = sort_k
        parsed_rows.append(
            SeedRow(
                type=row_type,
                key=key,
                data=data,
                logical_hash=logical_hash(data),
            )
        )

    if len(parsed_rows) != declared_rows:
        raise SeedError(
            f"seed row count mismatch: seed.json declares {declared_rows}, found {len(parsed_rows)}"
        )

    return SeedData(
        seed_id=sha256_hex(seed_bytes),
        seed_json_bytes=seed_bytes,
        descriptor=desc,
        epoch=epoch,
        source=source,
        coverage=coverage,
        resume=resume,
        rows=tuple(parsed_rows),
    )


# ---- Batch preparation & validation (A -> B) --------------------------------


@dataclasses.dataclass(frozen=True)
class BatchItem:
    """One unsequenced row (upsert or deletion) entering a batch."""

    type: str
    key: str
    at: str
    data: dict[str, Any] | None = None
    deleted: bool = False


@dataclasses.dataclass(frozen=True)
class PreparedSegment:
    path: str
    type: str
    seq_from: int
    seq_to: int
    count: int
    bytes: int
    sha256: str
    content: bytes

    def ref(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "from": self.seq_from,
            "to": self.seq_to,
            "count": self.count,
            "bytes": self.bytes,
            "sha256": self.sha256,
        }


@dataclasses.dataclass(frozen=True)
class PreparedBatch:
    batch_id: str
    lane: str
    kind: str
    epoch: str
    previous: str | None
    seq_from: int
    seq_to: int
    source: dict[str, Any]
    coverage: dict[str, str] | None
    manifest: dict[str, Any]
    manifest_bytes: bytes
    segments: tuple[PreparedSegment, ...]


def _build_envelope(
    *,
    seq: int,
    item: BatchItem,
    batch_sha: str | None,
) -> dict[str, Any]:
    env: dict[str, Any] = {
        "v": ENVELOPE_VERSION,
        "stream": STREAM,
        "seq": seq,
        "type": item.type,
        "key": item.key,
        "at": item.at,
        "source": {"sha": batch_sha},
    }
    if item.deleted:
        env["deleted"] = True
    else:
        env["data"] = item.data
    return env


def prepare_batch(
    *,
    epoch: str,
    lane: str,
    kind: str,
    source: dict[str, Any],
    coverage: dict[str, str] | None,
    previous: str | None,
    start_seq: int,
    items: Sequence[BatchItem],
    forbid_dev_only: bool = True,
) -> PreparedBatch:
    """
    Validate items, check oversize rows BEFORE allocating sequence numbers,
    pack into <=2000 row / <=524288 byte single-type segments, and produce
    deterministic manifest bytes and batchId.
    """
    validate_epoch(epoch)
    if lane not in LANES:
        raise ValidationError(f"invalid lane: {lane!r}")
    if not is_safe_int(start_seq, minimum=1):
        raise ValidationError(f"start_seq must be positive safe integer, got {start_seq!r}")
    if not items:
        raise ValidationError("cannot prepare an empty batch")

    if lane == "records":
        if kind not in ("snapshot", "changes"):
            raise ValidationError(f"records batch kind must be snapshot|changes, got {kind!r}")
        if kind == "snapshot" and previous is not None:
            raise ValidationError("snapshot batch must have previous=null")
        if kind == "changes" and previous is None:
            raise ValidationError("changes batch must have previous=<prior batchId>")
        if previous is not None:
            validate_sha64(previous, label="previous")
        validated_source = validate_source(source, allow_null_sha=False)
        validated_coverage: dict[str, str] | None = validate_coverage(coverage)
    else:
        if kind != "live":
            raise ValidationError(f"live batch kind must be 'live', got {kind!r}")
        if previous is not None:
            raise ValidationError("live batch must have previous=null")
        if coverage is not None:
            raise ValidationError("live batch must have coverage=null")
        validated_source = validate_source(source, allow_null_sha=True)
        validated_coverage = None

    batch_sha = validated_source["sha"]
    v = validator()

    ordered: list[BatchItem]
    if lane == "records":
        assert_unique_keys((it.type, it.key) for it in items)
        ordered = sorted(items, key=lambda it: utf8_row_sort_key(it.type, it.key))
    else:
        ordered = list(items)

    # Pre-allocation validation & oversize check (BEFORE sequence allocation!)
    max_seq = start_seq + len(ordered) - 1
    if max_seq > MAX_SAFE_INTEGER:
        raise ValidationError("sequence allocation exceeds MAX_SAFE_INTEGER")

    encoded_lines: list[tuple[BatchItem, int, bytes]] = []
    for idx, item in enumerate(ordered):
        seq = start_seq + idx
        validate_protocol_ts(item.at, label="item.at")
        env = _build_envelope(seq=seq, item=item, batch_sha=batch_sha)
        errs = v.check_envelope(env, lane=lane, forbid_dev_only=forbid_dev_only)
        if errs:
            raise ValidationError(f"item {item.type}/{item.key}: {'; '.join(errs[:3])}")
        if not item.deleted:
            assert_no_secrets(item.data, label=f"{item.type}/{item.key}")
        line_bytes = canonical_bytes(env)
        if len(line_bytes) > MAX_SEGMENT_BYTES:
            raise OversizeRowError(
                f"encoded row {item.type}/{item.key} is {len(line_bytes)} bytes, "
                f"exceeding limit {MAX_SEGMENT_BYTES}"
            )
        encoded_lines.append((item, seq, line_bytes))

    # Group into single-type consecutive segments within row & byte limits.
    segments: list[PreparedSegment] = []
    cur_type: str | None = None
    cur_from = 0
    cur_to = 0
    cur_chunks: list[bytes] = []
    cur_bytes = 0

    def flush() -> None:
        nonlocal cur_type, cur_from, cur_to, cur_chunks, cur_bytes
        if not cur_chunks or cur_type is None:
            return
        content = b"".join(cur_chunks)
        rel = segment_relpath(lane, cur_type, cur_from, cur_to)
        segments.append(
            PreparedSegment(
                path=rel,
                type=cur_type,
                seq_from=cur_from,
                seq_to=cur_to,
                count=len(cur_chunks),
                bytes=len(content),
                sha256=sha256_hex(content),
                content=content,
            )
        )
        cur_type = None
        cur_from = 0
        cur_to = 0
        cur_chunks = []
        cur_bytes = 0

    for item, seq, line_bytes in encoded_lines:
        if (
            cur_chunks
            and (
                item.type != cur_type
                or len(cur_chunks) >= MAX_SEGMENT_ROWS
                or cur_bytes + len(line_bytes) > MAX_SEGMENT_BYTES
            )
        ):
            flush()
        if not cur_chunks:
            cur_type = item.type
            cur_from = seq
        cur_to = seq
        cur_chunks.append(line_bytes)
        cur_bytes += len(line_bytes)
    flush()

    manifest: dict[str, Any] = {
        "format": BATCH_FORMAT,
        "stream": STREAM,
        "schema": SCHEMA,
        "epoch": epoch,
        "lane": lane,
        "kind": kind,
        "source": validated_source,
        "coverage": validated_coverage,
        "previous": previous,
        "from": start_seq,
        "to": max_seq,
        "segments": [s.ref() for s in segments],
    }
    manifest_bytes = canonical_bytes(manifest)
    batch_id = sha256_hex(manifest_bytes)
    return PreparedBatch(
        batch_id=batch_id,
        lane=lane,
        kind=kind,
        epoch=epoch,
        previous=previous,
        seq_from=start_seq,
        seq_to=max_seq,
        source=validated_source,
        coverage=validated_coverage,
        manifest=manifest,
        manifest_bytes=manifest_bytes,
        segments=tuple(segments),
    )


def validate_manifest(
    manifest: Any,
    *,
    expected_epoch: str | None = None,
    expected_lane: str | None = None,
) -> dict[str, Any]:
    if not isinstance(manifest, dict) or set(manifest.keys()) != _MANIFEST_KEYS:
        raise ValidationError(
            f"manifest must have exact keys {sorted(_MANIFEST_KEYS)}"
        )
    if manifest["format"] != BATCH_FORMAT:
        raise ValidationError(f"manifest.format must be {BATCH_FORMAT!r}")
    if manifest["stream"] != STREAM:
        raise ValidationError(f"manifest.stream must be {STREAM!r}")
    if manifest["schema"] != SCHEMA:
        raise ValidationError(f"manifest.schema must be {SCHEMA!r}")
    epoch = validate_epoch(manifest["epoch"])
    if expected_epoch is not None and epoch != expected_epoch:
        raise ValidationError(f"manifest.epoch {epoch!r} != expected {expected_epoch!r}")
    lane = manifest["lane"]
    if lane not in LANES:
        raise ValidationError(f"manifest.lane invalid: {lane!r}")
    if expected_lane is not None and lane != expected_lane:
        raise ValidationError(f"manifest.lane {lane!r} != expected {expected_lane!r}")

    kind = manifest["kind"]
    if lane == "records":
        if kind not in ("snapshot", "changes"):
            raise ValidationError(f"records manifest.kind invalid: {kind!r}")
        if kind == "snapshot" and manifest["previous"] is not None:
            raise ValidationError("snapshot manifest must have previous=null")
        if kind == "changes":
            validate_sha64(manifest["previous"], label="manifest.previous")
        validate_source(manifest["source"], allow_null_sha=False)
        validate_coverage(manifest["coverage"])
    else:
        if kind != "live":
            raise ValidationError(f"live manifest.kind must be 'live', got {kind!r}")
        if manifest["previous"] is not None:
            raise ValidationError("live manifest must have previous=null")
        if manifest["coverage"] is not None:
            raise ValidationError("live manifest must have coverage=null")
        validate_source(manifest["source"], allow_null_sha=True)

    seq_from = manifest["from"]
    seq_to = manifest["to"]
    if not is_safe_int(seq_from, minimum=1) or not is_safe_int(seq_to, minimum=1) or seq_from > seq_to:
        raise ValidationError(f"invalid manifest range {seq_from}..{seq_to}")

    segs = manifest["segments"]
    if not isinstance(segs, list) or not segs:
        raise ValidationError("manifest.segments must be a non-empty list")
    cursor = seq_from
    for idx, seg in enumerate(segs):
        if not isinstance(seg, dict) or set(seg.keys()) != _SEGMENT_REF_KEYS:
            raise ValidationError(f"segment[{idx}] must have exact keys {sorted(_SEGMENT_REF_KEYS)}")
        sf, st, cnt, nbytes = seg["from"], seg["to"], seg["count"], seg["bytes"]
        if not is_safe_int(sf, minimum=1) or not is_safe_int(st, minimum=1) or sf > st:
            raise ValidationError(f"segment[{idx}] invalid range {sf}..{st}")
        if sf != cursor:
            raise ValidationError(f"segment[{idx}] gap/overlap: expected from={cursor}, got {sf}")
        if not is_safe_int(cnt, minimum=1) or cnt != (st - sf + 1) or cnt > MAX_SEGMENT_ROWS:
            raise ValidationError(f"segment[{idx}] invalid count {cnt}")
        if not is_safe_int(nbytes, minimum=1) or nbytes > MAX_SEGMENT_BYTES:
            raise ValidationError(f"segment[{idx}] invalid bytes {nbytes}")
        validate_sha64(seg["sha256"], label=f"segment[{idx}].sha256")
        if not isinstance(seg["path"], str) or not seg["path"].startswith(f"segments/{lane}/"):
            raise ValidationError(f"segment[{idx}] invalid path {seg['path']!r}")
        cursor = st + 1
    if cursor - 1 != seq_to:
        raise ValidationError(f"segments end at {cursor - 1}, expected manifest.to={seq_to}")
    return manifest


# ---- Destination receipts (B -> A) ------------------------------------------


def validate_receipt(
    raw: bytes,
    *,
    expected_epoch: str,
    expected_destination: str,
    expected_lane: str,
    expected_batch_id: str,
    expected_through: int,
) -> dict[str, Any]:
    doc = parse_json_bytes(raw, "receipt")
    if not isinstance(doc, dict) or set(doc.keys()) != _RECEIPT_KEYS:
        raise ReceiptError(f"receipt must have exact keys {sorted(_RECEIPT_KEYS)}")
    if doc["format"] != RECEIPT_FORMAT:
        raise ReceiptError(f"receipt.format must be {RECEIPT_FORMAT!r}")
    if doc["stream"] != STREAM:
        raise ReceiptError(f"receipt.stream must be {STREAM!r}")
    if doc["epoch"] != expected_epoch:
        raise ReceiptError(f"receipt.epoch {doc['epoch']!r} != {expected_epoch!r}")
    validate_slug(doc["destination"], label="receipt.destination")
    if doc["destination"] != expected_destination:
        raise ReceiptError(
            f"receipt.destination {doc['destination']!r} != {expected_destination!r}"
        )
    if doc["lane"] != expected_lane:
        raise ReceiptError(f"receipt.lane {doc['lane']!r} != {expected_lane!r}")
    if doc["batchId"] != expected_batch_id:
        raise ReceiptError(f"receipt.batchId {doc['batchId']!r} != {expected_batch_id!r}")
    if not is_safe_int(doc["through"], minimum=1) or doc["through"] != expected_through:
        raise ReceiptError(
            f"receipt.through {doc['through']!r} != expected {expected_through!r}"
        )
    expected_status = "complete" if expected_lane == "records" else "accepted"
    if doc["status"] != expected_status:
        raise ReceiptError(
            f"receipt.status must be {expected_status!r} for {expected_lane}, got {doc['status']!r}"
        )
    validate_protocol_ts(doc["acceptedAt"], label="receipt.acceptedAt")
    return doc
