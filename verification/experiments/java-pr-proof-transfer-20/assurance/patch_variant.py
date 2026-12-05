"""Apply one registered evaluator change to an exact landed source file."""
import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def patch(variant_id, source):
    variants = {r["id"]: r for r in json.loads((HERE / "variants.json").read_text())}
    recipe = variants[variant_id]
    pin = json.loads((HERE / "pins.json").read_text())[str(recipe["position"])]["fix"]
    if hashlib.sha256(source).hexdigest() != pin["sourceSha256"]:
        raise ValueError("The source differs from the registered landed Git blob")
    original = source.decode("utf-8")
    header = recipe["method"]
    if original.count(header) != 1:
        raise ValueError("The method declaration must appear exactly once")
    start = original.index(header)
    indent = header[:len(header) - len(header.lstrip())]
    end = re.search("^" + indent + r"\}$", original[start:], re.MULTILINE)
    if end is None:
        raise ValueError("No closing brace at the method's indentation")
    body = original[start:start + end.end()]
    if body.count(recipe["before"]) != 1:
        raise ValueError("The replacement anchor must occur once in the named method")
    changed = body.replace(recipe["before"], recipe["after"], 1)
    return (original[:start] + changed + original[start + end.end():]).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.out.resolve():
        parser.error("Give the variant its own output path")
    result = patch(args.variant, args.source.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(result)
    print(json.dumps({"variant": args.variant, "sourceSha256": hashlib.sha256(result).hexdigest()}))


if __name__ == "__main__":
    main()
