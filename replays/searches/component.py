"""Can a checker's search be kept in an example? A published receipt shows that it passed.
Keep the projected fields in saved answers too, so dropping a field cannot fix a refusal.
"""
import json
from pathlib import Path

from jsonschema.validators import validator_for

import checker_output
import result_format

WATCH = [checker_output]
ROOT = Path(__file__).resolve().parents[2]
code: Path  # the revision selected by replay.components
schema = json.loads((code / "examples/schema/result.schema.json").read_text())  # noqa: F821  The replay runner sets it.
validator = validator_for(schema)(schema["properties"]["search"])


def history():
    from replay_inputs import Tree

    tree = Tree(ROOT, "examples")
    pairs = []
    for path in tree.files:
        if "/executions/" in path and path.endswith("/checker.json"):
            receipt = path.replace("/executions/", "/").removesuffix("checker.json") + "result.json"
            if receipt in tree.files:
                pairs.append((path, receipt))
    for (path, receipt), records in zip(pairs, tree.groups(pairs), strict=True):
        result = result_format.view(records[receipt])
        searches = [q["search"] for q in [result, *(result.get("properties") or [])] if q.get("search")]
        raw = [o["search"] for o in records[path].get("outcomes") or [] if o.get("search")]
        if len(searches) == len(raw) == 1:  # Some receipts only record a refusal.
            yield path, raw[0], {"valid": True}


def answer(search):
    record = checker_output.search_record({"search": search})
    return {"valid": validator.is_valid(record), "search": record}
