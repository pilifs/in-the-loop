"""Read what `jvmcontract prove --json` and `jvmcontract equivalence --json` print: the Python side of the proof
output contract whose Rust side is lib/src/proof_wire.rs.

Three questions, each with its own function, so that no reader answers one of them by accident while asking another:

1. Can these bytes be decoded?                               decode(stdout, command) -> Decoded
2. Did the process end as the command it was asked to run
   ends, with the rows that command prints?                  completion(command, decoded, exit, ...) -> Completion
3. Does this evidence qualify for this claim?                the consumer's own, with its independent checks. What
                                                             is here for it reads a field as the type the contract
                                                             gives it (boolean, text, at, facts) and nothing more.

The first two have one rule for every consumer. The third has none: a benchmark may score a valid refutation as the
right answer where a proof campaign needs a replayed witness for it.

    decode(stdout, command)     the ordered outcomes of one process, or why there are none: not JSON, not that
                                command's shape, or a wire version this reader does not know (`unsupported-version`)
    completion(...)             completed, or timed-out, killed, tool-error (exit 2 and every code that is not a
                                verdict's), unsupported-version, invalid-output, contradictory-exit
    exit_of(verdicts)           the exit a run with these verdicts ends with: 0 when all are verified, else 1
    mistyped(outcome)           the decision fields an outcome holds with another JSON type than the contract's
    boolean(value)              True or False for a JSON boolean, None (unknown) for anything else, "false" included
    facts(outcome)              the typed facts readers decide by, each None where the outcome does not say

The module imports nothing outside the standard library, and nothing of this repository: a frozen export loads it
by path, and so does a consumer that has no examples/ beside it.
"""

import json
import re
import sys
from typing import NamedTuple, Optional

# The versions this reader decodes. Output from before the field was added carries none and counts as 0.
SUPPORTED_VERSIONS = (0, 1)
COMMANDS = ("prove", "equivalence")
VERDICTS = ("verified", "violation", "unverifiable")
# The exit codes that carry a verdict (lib/src/lib.rs, Verdict::exit_code); 2 is the tool's own failure.
VERDICT_EXITS = (0, 1)
BATCH_RESULT_SCHEMA = "jvmcontract-batch-result/v1"
PREDICATE_REPLAY_SCHEMA = "jvmcontract-predicate-replay/v1"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

DECODED, NOT_JSON, NOT_OUTCOME, UNSUPPORTED_VERSION = "decoded", "not-json", "not-outcome", "unsupported-version"
COMPLETED = "completed"


class Decoded(NamedTuple):
    """What decode found. `outcomes` are the raw objects in the order printed, empty unless `status` is `decoded`;
    `versions` the wire version of each (0 for an untagged one), or the one refused; `raw` the text as given."""
    status: str
    outcomes: tuple
    versions: tuple
    reason: Optional[str]
    raw: str

    @property
    def ok(self):
        return self.status == DECODED


class Completion(NamedTuple):
    """How a process ended, as far as its command's contract goes: `status` is `completed` only for a decoded run
    whose rows and exit agree. `exit` is the code as given (None when there was none)."""
    status: str
    exit: Optional[int]
    reason: Optional[str]

    @property
    def ok(self):
        return self.status == COMPLETED

    def as_execution(self):
        """The same as the `execution` object results keep: {"status", "exitCode", "reason"}."""
        return {"status": self.status, "exitCode": self.exit, "reason": self.reason}


def version_of(value):
    """The wire version of one outcome object: an int, or None for a value that is not a version (a string, a
    boolean, a float). An object without the field is version 0."""
    version = value.get("wire_version", 0) if isinstance(value, dict) else None
    return version if type(version) is int else None


def supported_version(value):
    return isinstance(value, dict) and version_of(value) in SUPPORTED_VERSIONS


def is_outcome(value):
    return supported_version(value) and isinstance(value.get("output"), str)


def decode(stdout, command):
    """The ordered raw outcomes of one process, without deriving anything from them. `prove` prints an array with
    one object for each property, `equivalence` one object."""
    if command not in COMMANDS:
        raise ValueError(f"not a proof command: {command!r}")
    raw = stdout if isinstance(stdout, str) else ""
    shape = f"the verifier's standard output is not {command}'s --json outcome"
    try:
        value = json.loads(raw)
    except ValueError as error:
        return Decoded(NOT_JSON, (), (), f"the verifier's standard output is not JSON: {error}", raw)
    outcomes = value if command == "prove" else [value]
    if not isinstance(outcomes, list) or not outcomes:
        return Decoded(NOT_OUTCOME, (), (), shape, raw)
    for outcome in outcomes:
        if isinstance(outcome, dict) and not supported_version(outcome):
            refused = outcome.get("wire_version")
            return Decoded(UNSUPPORTED_VERSION, (), (refused,), f"unsupported checker wire version {refused!r}", raw)
        if not is_outcome(outcome):
            return Decoded(NOT_OUTCOME, (), (), shape, raw)
    return Decoded(DECODED, tuple(outcomes), tuple(version_of(o) for o in outcomes), None, raw)


# The fields readers decide by, each with the JSON type the Rust side writes it with (lib/src/equivalence.rs,
# property.rs, statement.rs). An equivalence outcome's `pair` is a property outcome with the same fields.
_TYPED = (
    (("verdict",), str), (("output",), str), (("proof",), str), (("problem",), str),
    (("stated", "bounds", "complete"), bool), (("stated", "vacuity", "status"), str), (("stated", "gap_mode"), str),
    (("replay", "reproduced"), bool), (("replay", "by"), str),
)


def mistyped(outcome):
    """The decision fields `outcome` holds with another JSON type than the contract gives them, as dotted names
    (`stated.bounds.complete`; the pair's under `pair.`). A field that is absent or null is not mistyped: it is
    unknown, which is for whoever needs it to refuse. A string where a boolean belongs is not a legacy spelling of
    anything, so a row with one is not an outcome a decision may rest on."""
    wrong = []
    for path, kind in _TYPED:
        value = at(outcome, *path)
        if value is not None and not (type(value) is bool if kind is bool else isinstance(value, kind)):
            wrong.append(".".join(path))
    pair = outcome.get("pair") if isinstance(outcome, dict) else None
    if isinstance(pair, dict):
        wrong.extend("pair." + name for name in mistyped(pair))
    return wrong


def exit_of(verdicts):
    """The exit of a run whose rows have these verdicts: each row's own (0 verified, 1 a violation or unverifiable),
    and the maximum over them, so one refuted property among verified ones exits with 1."""
    return max((0 if v == "verified" else 1 for v in verdicts), default=0)


def exit_problem(verdicts, exit_code):
    """Why this exit does not belong to rows with these verdicts, or None when it does. A code that carries no
    verdict is the tool's failure whatever was printed; a verdict that is not one of the three is no row."""
    if type(exit_code) is not int or exit_code not in VERDICT_EXITS:
        return "tool-error", f"the verifier failed with exit code {exit_code}"
    unknown = [v for v in verdicts if not isinstance(v, str) or v not in VERDICTS]
    if unknown or not verdicts:
        return "invalid-output", f"the verifier's outcome has the verdict {unknown[0]!r}" if unknown else "the verifier printed no outcome"
    if exit_of(verdicts) != exit_code:
        said = ", ".join(verdicts)
        return "contradictory-exit", f"the verifier exited with code {exit_code}, but its outcome{'s say' if len(verdicts) > 1 else ' says'} {said}"
    return None


def completion(command, decoded, exit_code, *, timed_out=None, killed=False, rows=None):
    """Whether the process ended as `command` ends. `timed_out` is the limit in seconds when the runner gave up
    waiting, `killed` whether a signal ended it, and `rows` the number of outcomes the request must have printed
    (1 for a single property; None for a properties file, whose rows the caller counts)."""
    if timed_out is not None and timed_out is not False:
        limit = "" if timed_out is True else f" within {timed_out} s"
        return Completion("timed-out", None, f"the verifier did not finish{limit}")
    if killed or (type(exit_code) is int and exit_code < 0):
        return Completion("killed", exit_code, "the verifier was killed" + (f" by signal {-exit_code}" if type(exit_code) is int and exit_code < 0 else ""))
    if type(exit_code) is not int or exit_code not in VERDICT_EXITS:
        return Completion("tool-error", exit_code if type(exit_code) is int else None, f"the verifier failed with exit code {exit_code}")
    if not decoded.ok:
        status = UNSUPPORTED_VERSION if decoded.status == UNSUPPORTED_VERSION else "invalid-output"
        return Completion(status, exit_code, decoded.reason)
    if command == "equivalence":
        rows = 1
    if rows is not None and len(decoded.outcomes) != rows:
        return Completion("invalid-output", exit_code, f"the verifier printed {len(decoded.outcomes)} outcomes where {command} was asked for {rows}")
    problem = exit_problem([o.get("verdict") for o in decoded.outcomes], exit_code)
    if problem:
        return Completion(problem[0], exit_code, problem[1])
    wrong = [name for o in decoded.outcomes for name in mistyped(o)]
    if wrong:
        return Completion("invalid-output", exit_code, f"the verifier's outcome has {', '.join(sorted(set(wrong)))} of another type than the proof output contract's")
    return Completion(COMPLETED, exit_code, None)


def read(stdout, command, exit_code, *, timed_out=None, killed=False, rows=None):
    """decode and completion together: (Decoded, Completion). The outcomes are to be used only when the completion
    is `completed`."""
    decoded = decode(stdout, command)
    return decoded, completion(command, decoded, exit_code, timed_out=timed_out, killed=killed, rows=rows)


def boolean(value):
    """True or False for a JSON boolean; None, meaning unknown, for anything else: the string "false" is truthy in
    Python, and 1 is not what the contract writes."""
    return value if type(value) is bool else None


def text(value):
    """The string, or None for anything else."""
    return value if isinstance(value, str) else None


def integer(value):
    """The integer, or None for anything else (a boolean is not one)."""
    return value if type(value) is int else None


def at(value, *keys):
    """The value under a path of object keys, or None as soon as a level is missing or is not an object."""
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def facts(outcome):
    """The facts of one outcome that readers decide by, each with the type the contract gives it and None where the
    outcome does not say (an older version, a refusal before a statement was built). None is unknown: a claim that
    needs the fact is not satisfied by it.

        version        0 for untagged output, else its wire_version
        verdict        one of VERDICTS, or None
        complete       stated.bounds.complete: every execution within the bounds was covered
        vacuity        stated.vacuity.status (`non-vacuous`, `vacuous`, `unknown`, ...)
        proof          the proof line, when it is non-empty text
        fresh          True when a checker ran for this outcome (`search`), False when it is an exact hit of the proof
                       cache (`reuse.kind` is `exact`, and there is no search), None when neither is said
        reproduced     replay.reproduced
        replayedBy     replay.by (`jvm`, `interpreter`)
        assumedGaps    the ids of the gaps the checker assumed; contractGaps those a contract answered
    """
    gaps = at(outcome, "search", "gaps")
    gaps = [g for g in gaps if isinstance(g, dict)] if isinstance(gaps, list) else []
    search = at(outcome, "search")
    reuse = text(at(outcome, "reuse", "kind"))
    return {
        "version": version_of(outcome),
        "verdict": text(at(outcome, "verdict")) if at(outcome, "verdict") in VERDICTS else None,
        "complete": boolean(at(outcome, "stated", "bounds", "complete")),
        "vacuity": text(at(outcome, "stated", "vacuity", "status")),
        "proof": text(at(outcome, "proof")) or None,
        "fresh": True if isinstance(search, dict) and search else (False if reuse == "exact" else None),
        "reproduced": boolean(at(outcome, "replay", "reproduced")),
        "replayedBy": text(at(outcome, "replay", "by")),
        "assumedGaps": [g.get("id") for g in gaps if g.get("treatment") == "assumed"],
        "contractGaps": [g.get("id") for g in gaps if g.get("treatment") == "contract"],
    }


# What a regression check did with a changed helper (lib/src/proof_wire.rs, HelperAction).
HELPER_ACTIONS = ("shared", "summary-applied", "stays-as-written", "keeps-body")


def helper_decisions(outcome):
    """The typed helper decisions of an equivalence outcome (its `helpers`), or None for an outcome from before the
    field, whose notes are all there is. Each is {"callee", "class", "method", "descriptor", "action", "key",
    "source", "reason", "reasonText", "summary", "seconds"}; `callee` is `Class.method`, as results name a helper.
    A decision whose action or callee is not what the contract writes raises ValueError: nothing is guessed."""
    rows = outcome.get("helpers") if isinstance(outcome, dict) else None
    if rows is None:
        return None
    if not isinstance(rows, list):
        raise ValueError("the outcome's helpers are not a list")
    out = []
    for row in rows:
        cls, method, descriptor = (text(at(row, "callee", k)) for k in ("class", "method", "descriptor"))
        action = text(at(row, "action"))
        if not cls or not method or descriptor is None or action not in HELPER_ACTIONS:
            raise ValueError(f"not a helper decision: {json.dumps(row, sort_keys=True)[:200]}")
        summary = at(row, "summary")
        out.append({
            "callee": cls.rsplit(".", 1)[-1] + "." + method, "class": cls, "method": method, "descriptor": descriptor,
            "action": action, "key": text(at(row, "key")), "source": text(at(row, "source")),
            "reason": text(at(row, "reason", "code")), "reasonText": text(at(row, "reason", "text")),
            "summary": ({"reads": list(summary.get("reads") or []), "facts": list(summary.get("facts") or [])}
                        if isinstance(summary, dict) else None),
            "seconds": row.get("seconds") if type(row.get("seconds")) in (int, float) else None,
        })
    return out


class BatchItem(NamedTuple):
    """One verified envelope row inside a `jvmcontract-batch-result/v1` document."""
    id: str
    exit: int
    seconds: float
    version: int
    outcome: dict


class BatchDecoded(NamedTuple):
    """Decoded `jvmcontract-batch-result/v1` envelope before aggregate-exit and claim matching."""
    status: str
    envelope: Optional[dict]
    items: tuple
    reason: Optional[str]
    raw: str

    @property
    def ok(self):
        return self.status == DECODED


def decode_batch(stdout):
    """Decode a `jvmcontract-batch-result/v1` JSON document and validate each item's versioned `prove` outcome."""
    raw = stdout if isinstance(stdout, str) else ""
    try:
        doc = json.loads(raw)
    except ValueError as error:
        return BatchDecoded(NOT_JSON, None, (), f"batch standard output is not JSON: {error}", raw)
    if not isinstance(doc, dict) or doc.get("schema") != BATCH_RESULT_SCHEMA:
        return BatchDecoded(NOT_OUTCOME, None, (), f"expected {BATCH_RESULT_SCHEMA}", raw)
    deployment = doc.get("deployment")
    workers = doc.get("workers")
    raw_items = doc.get("items")
    if (not isinstance(deployment, str) or not deployment or type(workers) is not int
            or not (0 <= workers <= 64) or not isinstance(raw_items, list)
            or (raw_items and workers < 1)):
        return BatchDecoded(NOT_OUTCOME, None, (), "invalid batch deployment, worker count or items list", raw)
    seen = set()
    items = []
    for idx, row in enumerate(raw_items):
        if not isinstance(row, dict):
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {idx} is not an object", raw)
        ident = row.get("id")
        if not isinstance(ident, str) or not ident:
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {idx} lacks a non-empty string id", raw)
        if ident in seen:
            return BatchDecoded(NOT_OUTCOME, None, (), f"duplicate batch item id {ident!r}", raw)
        seen.add(ident)
        item_exit = row.get("exit")
        seconds = row.get("seconds")
        outcome = row.get("outcome")
        if type(seconds) not in (int, float) or not 0 <= seconds <= sys.float_info.max:
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {ident!r} has invalid elapsed seconds", raw)
        if not isinstance(outcome, dict):
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {ident!r} lacks an outcome object", raw)
        if not supported_version(outcome) or version_of(outcome) == 0:
            refused = outcome.get("wire_version")
            return BatchDecoded(UNSUPPORTED_VERSION, None, (), f"unsupported checker wire version {refused!r} in item {ident!r}", raw)
        if not is_outcome(outcome):
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {ident!r} outcome is not a prove outcome", raw)
        ver = version_of(outcome)
        item_decoded = Decoded(DECODED, (outcome,), (ver,), None, "")
        item_ended = completion("prove", item_decoded, item_exit, rows=1)
        if not item_ended.ok:
            return BatchDecoded(NOT_OUTCOME, None, (), f"batch item {ident!r}: {item_ended.reason}", raw)
        items.append(BatchItem(ident, item_exit, float(seconds), ver, outcome))
    return BatchDecoded(DECODED, doc, tuple(items), None, raw)


def read_batch(stdout, exit_code, *, expected_ids=None, expected_count=None, expected_claims=None,
               timed_out=None, killed=False):
    """Validate a `jvmcontract-batch-result/v1` envelope, its item order/count/guards, per-item exits and aggregate exit."""
    if timed_out is not None and timed_out is not False:
        limit = "" if timed_out is True else f" within {timed_out} s"
        return BatchDecoded(NOT_OUTCOME, None, (), None, stdout if isinstance(stdout, str) else ""), Completion(
            "timed-out", None, f"the batch verifier did not finish{limit}")
    if killed or (type(exit_code) is int and exit_code < 0):
        return BatchDecoded(NOT_OUTCOME, None, (), None, stdout if isinstance(stdout, str) else ""), Completion(
            "killed", exit_code, "the batch verifier was killed" + (f" by signal {-exit_code}" if type(exit_code) is int and exit_code < 0 else ""))
    if type(exit_code) is not int or exit_code not in VERDICT_EXITS:
        return BatchDecoded(NOT_OUTCOME, None, (), None, stdout if isinstance(stdout, str) else ""), Completion(
            "tool-error", exit_code if type(exit_code) is int else None, f"the batch verifier failed with exit code {exit_code}")
    decoded = decode_batch(stdout)
    if not decoded.ok:
        status = UNSUPPORTED_VERSION if decoded.status == UNSUPPORTED_VERSION else "invalid-output"
        return decoded, Completion(status, exit_code, decoded.reason)
    claims_list = None
    if expected_claims is not None:
        claims_list = list(expected_claims)
        claim_ids = [c["id"] for c in claims_list]
        if expected_ids is not None and list(expected_ids) != claim_ids:
            raise ValueError("expected_ids disagrees with expected_claims")
        expected_ids = claim_ids
    if expected_count is not None and len(decoded.items) != expected_count:
        return decoded, Completion("invalid-output", exit_code,
                                   f"batch returned {len(decoded.items)} item(s), expected {expected_count}")
    if expected_ids is not None:
        want = list(expected_ids)
        got = [item.id for item in decoded.items]
        if got != want:
            return decoded, Completion("invalid-output", exit_code,
                                       f"batch item IDs {got!r} differ from expected {want!r}")
    aggregate_exit = max((item.exit for item in decoded.items), default=0)
    if exit_code != aggregate_exit:
        return decoded, Completion("contradictory-exit", exit_code,
                                   f"batch exited with code {exit_code}, but item exits require {aggregate_exit}")
    if claims_list is not None:
        for item, claim in zip(decoded.items, claims_list):
            if "target" in claim and item.outcome.get("target") != claim["target"]:
                return decoded, Completion("invalid-output", exit_code,
                                           f"batch item {item.id!r} checked target {item.outcome.get('target')!r}, expected {claim['target']!r}")
            if "assume" in claim and item.outcome.get("assume") != claim["assume"]:
                return decoded, Completion("invalid-output", exit_code,
                                           f"batch item {item.id!r} checked guard {item.outcome.get('assume')!r}, expected {claim['assume']!r}")
            if "assert" in claim and item.outcome.get("assert") != claim["assert"]:
                return decoded, Completion("invalid-output", exit_code,
                                           f"batch item {item.id!r} checked assertion {item.outcome.get('assert')!r}, expected {claim['assert']!r}")
    return decoded, Completion(COMPLETED, exit_code, None)


class ReplayDecoded(NamedTuple):
    """Decoded `jvmcontract-predicate-replay/v1` document."""
    status: str
    replay: Optional[dict]
    calls: tuple
    version: Optional[int]
    reason: Optional[str]
    raw: str

    @property
    def ok(self):
        return self.status == DECODED


def _is_i32(value):
    return type(value) is int and -(1 << 31) <= value < (1 << 31)


def _is_sha256(value):
    return isinstance(value, str) and bool(_HEX64.fullmatch(value))


def decode_replay(stdout):
    """Decode a `jvmcontract-predicate-replay/v1` JSON document produced by `jvmcontract replay --json`."""
    raw = stdout if isinstance(stdout, str) else ""
    try:
        doc = json.loads(raw)
    except ValueError as error:
        return ReplayDecoded(NOT_JSON, None, (), None, f"replay standard output is not JSON: {error}", raw)
    if not isinstance(doc, dict) or doc.get("schema") != PREDICATE_REPLAY_SCHEMA:
        return ReplayDecoded(NOT_OUTCOME, None, (), None, f"expected {PREDICATE_REPLAY_SCHEMA}", raw)
    if "wire_version" not in doc or not supported_version(doc) or version_of(doc) == 0:
        refused = doc.get("wire_version")
        return ReplayDecoded(UNSUPPORTED_VERSION, None, (), refused if type(refused) is int else None,
                             f"unsupported replay wire version {refused!r}", raw)
    ver = version_of(doc)
    if (doc.get("status") not in ("completed", "failed")
            or not text(doc.get("target"))
            or not text(doc.get("class"))
            or not text(doc.get("method"))
            or doc.get("descriptor") != "(I)Z"
            or type(doc.get("interfaceMethod")) is not bool):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "invalid replay target or descriptor metadata", raw)
    owner, _, signature = doc["target"].strip().partition("#")
    signature = "".join(signature.split())
    method = doc["method"]
    if (owner.replace("/", ".") != doc["class"]
            or signature not in (method, method + "(int)", method + "(I)Z")):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "replay target differs from class or method", raw)
    jdk = doc.get("jdk")
    if (not isinstance(jdk, dict) or not text(jdk.get("release"))
            or not _is_sha256(jdk.get("javaHomeReleaseSha256"))):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "invalid replay JDK identity", raw)
    caller_classes = doc.get("callerClasses")
    if (not isinstance(caller_classes, dict) or not caller_classes
            or any(not isinstance(k, str) or not k.endswith(".class") or not _is_sha256(v)
                   for k, v in caller_classes.items())):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "invalid replay caller class digests", raw)
    if doc["class"].replace(".", "/") + ".class" not in caller_classes:
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "replay predicate is absent from caller classes", raw)
    archives = doc.get("orderedArchives")
    if (not isinstance(archives, list)
            or any(not isinstance(a, dict) or not text(a.get("file")) or not _is_sha256(a.get("sha256"))
                   for a in archives)):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "invalid replay ordered archive digests", raw)
    raw_calls = doc.get("calls")
    if not isinstance(raw_calls, list) or not raw_calls:
        return ReplayDecoded(NOT_OUTCOME, None, (), ver, "replay contains no calls", raw)
    calls = []
    for idx, call in enumerate(raw_calls):
        if not isinstance(call, dict) or not _is_i32(call.get("argument")):
            return ReplayDecoded(NOT_OUTCOME, None, (), ver, f"replay call {idx} lacks a signed 32-bit argument", raw)
        cstatus = call.get("status")
        origins = call.get("loadedOrigins")
        if origins is not None and (
            not isinstance(origins, dict)
            or any(not isinstance(k, str) or not isinstance(v, list) or any(not text(p) for p in v)
                   for k, v in origins.items())
        ):
            return ReplayDecoded(NOT_OUTCOME, None, (), ver, f"replay call {idx} has invalid loadedOrigins", raw)
        if cstatus == "returned":
            if (type(call.get("returned")) is not bool
                    or call.get("exception") is not None
                    or call.get("problem") is not None
                    or not text(call.get("loadedClassOrigin"))
                    or (origins or {}).get(doc["class"]) != [call["loadedClassOrigin"]]):
                return ReplayDecoded(NOT_OUTCOME, None, (), ver,
                                     f"replay call {idx} lacks a clean boolean return and class origin", raw)
        elif cstatus == "threw":
            exc = call.get("exception")
            if (call.get("returned") is not None
                    or not isinstance(exc, dict)
                    or not text(exc.get("class"))
                    or (exc.get("message") is not None and not isinstance(exc.get("message"), str))):
                return ReplayDecoded(NOT_OUTCOME, None, (), ver,
                                     f"replay call {idx} threw without a valid exception record", raw)
        elif cstatus == "failed":
            if call.get("returned") is not None or not text(call.get("problem")):
                return ReplayDecoded(NOT_OUTCOME, None, (), ver,
                                     f"replay call {idx} failed without clearing returned value", raw)
        else:
            return ReplayDecoded(NOT_OUTCOME, None, (), ver, f"unknown replay call status {cstatus!r}", raw)
        calls.append(call)
    all_returned = all(c["status"] == "returned" for c in calls)
    if (doc["status"] == "completed") != all_returned or (all_returned and doc.get("problem") is not None):
        return ReplayDecoded(NOT_OUTCOME, None, (), ver,
                             "replay aggregate status contradicts per-call outcomes", raw)
    return ReplayDecoded(DECODED, doc, tuple(calls), ver, None, raw)


def read_replay(stdout, exit_code, *, target=None, expected_inputs=None, timed_out=None, killed=False):
    """Decode and verify a `jvmcontract replay --json` execution.

    `Completion.ok` is True ONLY when every requested signed selector returned an authentic boolean in a fresh
    original JVM with zero stdout noise, zero exceptions, verified class origin and exit code 0.
    """
    if timed_out is not None and timed_out is not False:
        limit = "" if timed_out is True else f" within {timed_out} s"
        return ReplayDecoded(NOT_OUTCOME, None, (), None, None, stdout if isinstance(stdout, str) else ""), Completion(
            "timed-out", None, f"the replay JVM did not finish{limit}")
    if killed or (type(exit_code) is int and exit_code < 0):
        return ReplayDecoded(NOT_OUTCOME, None, (), None, None, stdout if isinstance(stdout, str) else ""), Completion(
            "killed", exit_code, "the replay process was killed" + (f" by signal {-exit_code}" if type(exit_code) is int and exit_code < 0 else ""))
    if type(exit_code) is not int or exit_code not in VERDICT_EXITS:
        return ReplayDecoded(NOT_OUTCOME, None, (), None, None, stdout if isinstance(stdout, str) else ""), Completion(
            "tool-error", exit_code if type(exit_code) is int else None, f"the replay command failed with exit code {exit_code}")
    decoded = decode_replay(stdout)
    if not decoded.ok:
        status = UNSUPPORTED_VERSION if decoded.status == UNSUPPORTED_VERSION else "invalid-output"
        return decoded, Completion(status, exit_code, decoded.reason)
    doc = decoded.replay
    expected_exit = 0 if doc["status"] == "completed" else 1
    if exit_code != expected_exit:
        return decoded, Completion("contradictory-exit", exit_code,
                                   f"replay exited with code {exit_code} for status {doc['status']!r}")
    if target is not None and doc["target"] != target:
        return decoded, Completion("invalid-output", exit_code,
                                   f"replay target {doc['target']!r} differs from requested {target!r}")
    if expected_inputs is not None:
        want = list(expected_inputs)
        if any(not _is_i32(v) for v in want):
            raise ValueError("expected_inputs must be signed 32-bit integers")
        got = [c["argument"] for c in decoded.calls]
        if got != want:
            return decoded, Completion("invalid-output", exit_code,
                                       f"replayed inputs {got!r} differ from requested {want!r}")
    if doc["status"] != "completed":
        reason = text(doc.get("problem")) or "one or more predicate replay calls threw or failed"
        return decoded, Completion("replay-failed", exit_code, reason)
    return decoded, Completion(COMPLETED, exit_code, None)
