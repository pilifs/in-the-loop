"""The result schema and the checker must agree even on fields absent from saved proofs."""
import json
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "examples/tools"))
sys.path.append(str(ROOT / "lib/tools"))
from checker_output import camel, search_record  # noqa: E402
from cost_inventory import blank  # noqa: E402

RESULT = json.loads((ROOT / "examples/schema/result.schema.json").read_text())
SEARCH = RESULT["properties"]["search"]
VALIDATE = jsonschema.Draft202012Validator(SEARCH)
EQUIVALENCE = "lib/src/equivalence.rs"
PROPERTY = "lib/src/property.rs"
HELPERS = "lib/src/proof_wire.rs"
DEADLINE = "lib/src/deadline.rs"
PHASES = "lib/src/phases.rs"
GAPS = "lib/src/bmc/gaps.rs"
CONTRACTS = "lib/src/gap_contracts.rs"
SAT = "lib/src/bmc/sat.rs"
STATEMENT = "lib/src/statement.rs"
ADVICE = "lib/src/advice.rs"
WITNESS = "lib/src/witness.rs"
ATTEMPTS = "lib/src/attempts.rs"
ENUMS = {
    "Staging": DEADLINE, "Ending": "lib/src/jbmc.rs", "Confirmed": EQUIVALENCE,
    "GapMode": GAPS, "GapKind": GAPS, "GapTreatment": GAPS, "Evidence": CONTRACTS,
    "VacuityStatus": STATEMENT, "VacuityBasis": STATEMENT, "ParameterKind": STATEMENT,
    "AssumptionKind": STATEMENT, "Basis": STATEMENT, "EvidenceLevel": "lib/src/spec/plans.rs",
    "Part": ADVICE, "HelperAction": HELPERS, "ProofSource": HELPERS, "ReasonCode": HELPERS,
}
SCALARS = {"bool": "boolean", "f64": "number", "String": "string", "PathBuf": "string", "&'static str": "string",
           "i32": "integer", "i64": "integer", "u16": "integer", "u32": "integer", "u64": "integer", "usize": "integer"}


def rust(source):
    return blank((ROOT / source).read_text(), strings=False)


def variants(name):
    """The fieldless enums in these records use either of two Serde spellings."""
    match = re.search(r'#\[serde\(rename_all\s*=\s*"(kebab-case|lowercase)"\)\]\s*'
                      rf'pub enum {name}\s*\{{([^{{}}]+)\}}', rust(ENUMS[name]))
    if not match:
        raise AssertionError(f"Review how {name} is serialized")
    members = match[2].replace("#[default]", "").strip().rstrip(",").split(",")
    if not all(m.strip().isidentifier() for m in members):
        raise AssertionError(f"Review variants of {name}")
    if match[1] == "kebab-case":
        return {re.sub(r"(?<!^)([A-Z])", r"-\1", m.strip()).lower() for m in members}
    return {m.strip().lower() for m in members}


def fields(source, name):
    """Read the checker's named Serde fields, including every optional one. Fail on
    unfamiliar declarations so that a syntax change cannot silently shorten the list."""
    code = rust(source)
    body = re.search(rf"\bpub struct {name}\s*\{{([^{{}}]*)\}}", code)[1].strip()
    result = {}
    while body:
        # A comma ends a field only at the next declaration or the end of the
        # body. Types can themselves contain commas, e.g. a tuple or a map.
        field = re.match(r"((?:#\[[^]]+\]\s*)*)(?:pub\s+)?(\w+)\s*:\s*(.+?)"
                         r"(?:,\s*(?=#|pub\b|\w+\s*:(?!:)|$)|$)", body, re.S)
        if not field:
            raise AssertionError(f"Review {source} {name} at {body[:80]}")
        attrs, key, kind = field.groups()
        body = body[field.end():]
        if re.search(r"\b(skip|skip_serializing)\b", attrs):
            continue
        if "flatten" in attrs:
            if kind != "crate::phases::Profile":
                raise AssertionError(f"Review flattened {kind} on {name}")
            result.update(fields(PHASES, "Profile"))
            continue
        rename = re.search(r'\brename\s*=\s*"(\w+)"', attrs)
        nullable = kind.startswith("Option<") and "skip_serializing_if" not in attrs
        if kind.startswith("Option<"):
            kind = kind[7:-1]
        result[rename[1] if rename else key] = kind, nullable
    return camel(result)


class SearchFormat(unittest.TestCase):
    def check_type(self, field, schema, kind, nullable=False):
        if kind == "serde_json::Value":  # The concrete value depends on the Java type.
            return
        if "$ref" in schema:
            ref = schema["$ref"]
            schema = (SEARCH["properties"]["runs"]["items"]["properties"]["nativePass"] if ref == "#nativePass"
                      else RESULT["$defs"][ref.removeprefix("#/$defs/")])
        types = schema.get("type", [])
        types = {types} if isinstance(types, str) else set(types)
        if "enum" in schema or "const" in schema:
            types.add("string")
            if None in schema.get("enum", []):
                types.add("null")
        if kind.startswith("Vec<"):
            expected = "array"
            self.check_type(field, schema["items"], kind[4:-1])
        elif kind.startswith("("):
            expected = "array"
            for member, node in zip(kind[1:-1].split(", "), schema["prefixItems"], strict=True):
                self.check_type(field, node, member)
        elif (name := kind.split("::")[-1]) in ENUMS:
            expected = "string"
            if "enum" in schema:
                self.assertFalse(variants(name) - set(schema["enum"]), field)
        else:
            expected = SCALARS.get(kind, "object")
        self.assertEqual(types, {expected, "null"} if nullable else {expected}, field)

    def check_record(self, name, declared, schema, *, extra=(), omit=()):
        self.assertEqual(set(schema["properties"]), (set(declared) - set(omit)) | set(extra), name)
        self.assertIs(schema["additionalProperties"], False)
        for key, (kind, nullable) in declared.items():
            if key not in omit:
                self.check_type(f"{name}.{key}", schema["properties"][key], kind, nullable)

    # guards: esc-0edc99d8a0ff44ff80928d951fc201fc
    def test_every_serialized_search_field_has_a_place(self):
        search = SEARCH["properties"]
        self.check_record("Search", fields(EQUIVALENCE, "Search"), SEARCH,
                          extra=("sharedCallees", "loopsCoveredByInvariants", "modelsAssume"))
        run = search["runs"]["items"]["properties"]
        native = search["native"]["properties"]
        finite = native["finiteQueries"]["properties"]
        gap = search["gaps"]["items"]["properties"]
        contract = gap["contract"]["properties"]
        testing = contract["testing"]["properties"]
        for source, name, node in (
            (EQUIVALENCE, "Confirmation", search["confirmation"]),
            (PHASES, "Check", search["phases"]),
            (DEADLINE, "Run", search["runs"]["items"]),
            (DEADLINE, "Attempt", run["attempt"]),
            (PHASES, "Phases", run["phases"]),
            (PHASES, "Formula", run["formula"]),
            ("lib/src/bmc/lrat.rs", "Pass", run["nativePass"]),
            ("lib/src/bmc/mod.rs", "Stats", search["native"]),
            ("lib/src/bmc/loops.rs", "Exhausted", native["exhaustedUnwinding"]["items"]),
            (SAT, "FiniteQueries", native["finiteQueries"]),
            (SAT, "DiagramLimits", finite["limits"]),
            (GAPS, "GapRecord", search["gaps"]["items"]),
            (GAPS, "ContractUse", gap["contract"]),
            (CONTRACTS, "Testing", contract["testing"]),
            (CONTRACTS, "Counterexample", testing["counterexamples"]["items"]),
            (CONTRACTS, "Proof", contract["proof"]),
        ):
            with self.subTest(struct=name):
                self.check_record(name, fields(source, name), node, omit=("loops", "assumed") if name == "Stats" else ())

        # These two vocabularies are string literals rather than Rust enums.
        purposes = set()
        for source in (PROPERTY, EQUIVALENCE, ATTEMPTS):
            code = rust(source)
            purposes.update(re.findall(r'Run::of\([^,]+,\s*"([^"]+)"', code))
            purposes.update(re.findall(r'run_stages\([^;]*?,\s*"([^"]+)",\s*&mut runs', code))
            for choice in re.findall(r"let purpose = ([^;]*);", code):
                purposes.update(re.findall(r'"([^"]+)"', choice))
        self.assertEqual(set(run["purpose"]["enum"]), purposes)
        loops = re.search(r"let loops = match past \{([^}]+)\}", rust(ATTEMPTS))[1]
        self.assertEqual(set(run["attempt"]["properties"]["loops"]["enum"]), set(re.findall(r'=> "([^"]+)"', loops)))

    def test_other_structured_checker_records_match_the_example_fields(self):
        # The receipt is a projection of each kind of outcome. Make a new
        # field require a decision here even if the reader would ignore it.
        common = {"verdict", "target", "domain", "counterexample", "proof", "problem", "statement", "findings",
                  "output", "work", "vacuous", "search", "replay", "stated", "advice", "reuse"}
        self.assertEqual(set(fields(PROPERTY, "Outcome")), common |
                         {"startupEvidence", "assume", "assert", "throws", "throwsChecked", "refused"})
        self.assertEqual(set(fields(EQUIVALENCE, "Outcome")), common |
                         {"shared", "helpers", "previous", "relation", "pair"})
        witness = {"input", "values", "found", "shrinkRuns", "inputs", "foundInputs", "call"}
        self.assertEqual(set(fields(PROPERTY, "Counterexample")), witness | {"outcome", "expected"})
        self.assertEqual(set(fields(EQUIVALENCE, "Counterexample")), witness |
                         {"before", "after", "previousCall", "differs", "replayObservations", "jvm"})
        helper = RESULT["properties"]["helpers"]["items"]["properties"]
        self.assertEqual(set(fields(HELPERS, "HelperDecision")) - {"seconds"},
                         set(helper) - {"shared", "note", "class", "descriptor"})
        self.assertEqual(set(fields(HELPERS, "HelperCallee")), {"class", "method", "descriptor"})
        self.assertEqual(set(fields(HELPERS, "HelperReason")), {"code", "text"})

        definitions = RESULT["$defs"]
        stated = definitions["statement"]["properties"]
        advice = definitions["advice"]["properties"]
        gap = advice["gaps"]["items"]["properties"]
        for source, name, node in (
            (STATEMENT, "Statement", definitions["statement"]),
            (STATEMENT, "Domain", stated["domain"]),
            (STATEMENT, "Parameter", stated["domain"]["properties"]["parameters"]["items"]),
            (STATEMENT, "Assumption", stated["assumptions"]["items"]),
            (STATEMENT, "Observations", stated["observations"]),
            (STATEMENT, "Bounds", stated["bounds"]),
            (STATEMENT, "Models", stated["models"]),
            ("lib/src/spec/plans.rs", "ModelEvidence", stated["models"]["properties"]["values"]["items"]),
            (STATEMENT, "Checker", stated["checker"]),
            (STATEMENT, "Sat", stated["checker"]["properties"]["sat"]),
            (STATEMENT, "Vacuity", stated["vacuity"]),
            (ADVICE, "Advice", definitions["advice"]),
            (ADVICE, "Claim", advice["claim"]),
            (ADVICE, "GapAdvice", advice["gaps"]["items"]),
            (ADVICE, "Parameter", gap["parameters"]["items"]),
            (ADVICE, "Obligation", gap["mustState"]["items"]),
            (GAPS, "Refusal", advice["outside"]["additionalProperties"]),
            (CONTRACTS, "Counterexample", gap["counterexamples"]["items"]),
            (WITNESS, "Typed", definitions["typedValue"]),
            (WITNESS, "Call", definitions["typedCall"]),
            (WITNESS, "SetupCall", definitions["typedCall"]["properties"]["setup"]["items"]),
            (EQUIVALENCE, "Replay", RESULT["properties"]["replay"]),
            (HELPERS, "AppliedSummary", RESULT["properties"]["helpers"]["items"]["properties"]["summary"]),
        ):
            with self.subTest(source=source, struct=name):
                # Advice stores the template as a file. Calls add the example's
                # class digest and (on a target) the name of its revision.
                omit = {"Advice": ("template",), "Claim": ("harness",)}.get(name, ())
                extra = ("classFileSha256", "revision") if name == "Call" else ()
                self.check_record(name, fields(source, name), node, extra=extra, omit=omit)
        for key, name in (("action", "HelperAction"), ("source", "ProofSource"), ("reason", "ReasonCode")):
            self.assertEqual(set(helper[key]["enum"]), variants(name))

    # guards: esc-0edc99d8a0ff44ff80928d951fc201fc
    def test_optional_evidence_survives_and_invalid_neighbors_fail(self):
        evidence = {"schema": "jvmcontract-native-pass/v1", "calls": "SUF?", "clauses": 1,
                    "ending": "unverifiable", "nativeLog": "native.log", "nativeLogSha256": "a" * 64,
                    "transcript": "pass", "transcriptSha256": "b" * 64}
        run = {"nativePass": evidence, "checker": "native", "purpose": "startup witness", "stage": None,
               "budget_seconds": 1, "seconds": 0.1, "ended": "no-verdict",
               "attempt": {"loops": "covered from their entry", "unwind": 8, "answered": False}}
        exhausted = {"class": "C", "method": "f", "pc": 2, "unwind": 8, "trips": 10, "covering_unwind": 10}
        native = {"pass": dict(evidence), "paths": 3, "cycles": [2], "calls_as_written": True, "needs_jvm": True,
                  "large_arrays": ["C.f"], "relations": ["i < n"], "exhausted_unwinding": [exhausted]}
        search = {"engine": "native", "checker": "native", "seconds": 0.1, "properties": 1, "unwind": 8,
                  "max_array_length": 2, "stage": None, "deadline_seconds": 1, "runs": [run], "native": native,
                  "phases": dict.fromkeys("seconds setup harness gaps contracts runs replay jvm other".split(), 0.0),
                  "confirmation": {"status": "not-asked", "seconds": 0.0, "reason": "assumed gap"}}
        projected = search_record({"search": search})
        self.assertEqual(projected, camel(search))
        VALIDATE.validate(projected)
        jbmc = {"engine": "jbmc", "checker": "JBMC", "staging": "full-range", "seconds": 1, "properties": 2,
                "unwind": 8, "max_array_length": 2, "stage": None, "gaps": [{"kind": "invoke-dynamic", "id": "id",
                "call": "f", "sites": [], "approximation": "zero", "treatment": "assumed", "checker": "jbmc"}]}
        VALIDATE.validate(search_record({"search": jbmc}))
        legacy = {**jbmc, "native": None, "confirmation": None, "fallback": None,
                  "gaps": [{**jbmc["gaps"][0], "contract": None}]}
        self.assertEqual(search_record({"search": legacy}), camel(jbmc))
        empty = search_record({"search": {**search, "native": {"loops": [], "assumed": [], "paths": 1}}})
        VALIDATE.validate(empty)
        self.assertEqual(empty["native"], {"paths": 1})
        for obj, field, bad in (
            (search, "unknown", 1), (search, "seconds", False), (search, "native", 0),
            (search["phases"], "unknown", 1), (search["confirmation"], "status", "OK"),
            (run, "unknown", 1), (run["attempt"], "answered", 1), (run["attempt"], "loops", "other"),
            (run["attempt"], "unwind", True), (run["attempt"], "unknown", False),
            (evidence, "unknown", 1), (evidence, "clauses", False), (evidence, "nativeLogSha256", "x"),
            (native["pass"], "unknown", 0), (native["pass"], "calls", False),
            (native, "unknown", 1), (native, "unknown", []), (native, "paths", 1.5), (native, "paths", False),
            (native, "needs_jvm", 1), (native, "calls_as_written", 0), (native, "cycles", ["2"]),
            (exhausted, "unknown", 0), (exhausted, "covering_unwind", "10"),
        ):
            with self.subTest(field=field, bad=bad), mock.patch.dict(obj, {field: bad}):
                self.assertFalse(VALIDATE.is_valid(search_record({"search": search})))
