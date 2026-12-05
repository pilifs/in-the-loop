"""Check the registered bytecode rules for positions 14, 15 and 20."""
import argparse
import dataclasses
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import rules

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checksummed_json(data):
    return sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


class RuleMismatch(ValueError):
    pass


def require(condition, detail):
    if not condition:
        raise RuleMismatch(detail)


@dataclasses.dataclass
class Method:
    owner: str
    name: str
    descriptor: str
    declaration: str
    part: str

    def decode(self):
        instructions = []
        catches = []
        for line in self.part.splitlines():
            instruction = re.fullmatch(r"\s*(\d+):\s+([a-z][a-z0-9_]*)(?:\s+(.*))?\s*", line)
            handler = re.fullmatch(r"\s*(\d+)\s+(\d+)\s+(\d+)\s+(?:Class )?(\S+)\s*", line)
            if handler:
                catches.append((*map(int, handler.groups()[:3]), handler[4]))
            if not instruction:
                continue
            pc, op, data = int(instruction[1]), instruction[2], instruction[3] or ""
            arg, _, comment = data.partition("//")
            arg, comment = arg.strip(), comment.strip()
            if op in {"invokestatic", "invokespecial", "invokevirtual", "getfield", "putfield"}:
                kind, _, member = comment.partition(" ")
                require(kind in {"Field", "Method", "InterfaceMethod"}, "Unresolved constant-pool member")
                member = member.replace('"', "")
                if "." not in member.partition(":")[0]:
                    member = self.owner + "." + member
                arg = member
            elif op == "new":
                require(comment.startswith("class "), "Unresolved allocated class")
                arg = comment.removeprefix("class ")
            elif op in {"ldc", "ldc_w"}:
                require(comment.startswith(("String ", "int ")), "Unrecognized loaded constant in selected method")
                op, _, arg = comment.partition(" ")
                op = op.lower()
            elif op == "iinc":
                arg = arg.replace(",", "")
            instructions.append((pc, op, arg))
        indices = {pc: i for i, (pc, _, _) in enumerate(instructions)}
        result = []
        for _, op, arg in instructions:
            if op.startswith("if") or op == "goto":
                require(int(arg) in indices, "Branch target is outside the decoded method")
                arg = "@" + str(indices[int(arg)])
            result.append(op + (" " + arg if arg else ""))
        for start, stop, target, _ in catches:
            require(start in indices and stop in indices and target in indices, "Unsupported handler boundary")
        table = [(indices[start], indices[stop], indices[target], kind) for start, stop, target, kind in catches]
        return result, table


class Inspection:
    def __init__(self, jar, overlay, javap, scratch):
        self.jar = jar
        self.overlay = overlay
        self.javap = javap
        self.scratch = scratch
        self.classes = {}
        self.methods = {}
        self.declarations = {}
        self.checked = []

    def load(self, owner):
        if owner in self.classes:
            return
        member = owner + ".class"
        require(member in self.jar.namelist(), "Missing class " + member)
        require(not any(n.startswith("META-INF/versions/") and n.endswith("/" + member)
                        for n in self.jar.namelist()), "Versioned class requires a deployment-specific rule")
        data = self.jar.read(member)
        origin = "bound-jar"
        if self.overlay and (self.overlay / member).is_file():
            data = (self.overlay / member).read_bytes()
            origin = "evaluator-overlay"
        # Inspect exactly these bytes; no class named by its binary name is searched on a classpath.
        file = self.scratch / member
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        listing = subprocess.run([self.javap, "-J-XX:-UsePerfData", "-J-Duser.language=en", "-J-Duser.country=US",
                                  "-p", "-s", "-c", str(file)], capture_output=True, check=True, text=True).stdout
        declarations = [s for s in listing.splitlines() if s.endswith("{") and s[:1].isalpha()]
        require(len(declarations) == 1 and owner.replace("/", ".") in declarations[0],
                "Class identity differs in javap output for " + owner)
        self.declarations[owner] = declarations[0]
        self.classes[owner] = {"sha256": sha(data), "bytes": len(data), "origin": origin}
        for part in re.split(r"(?m)(?=^  \S)", listing)[1:]:
            header = part.splitlines()[0].strip()
            if "(" not in header or not header.endswith(";"):
                continue
            desc = re.search(r"(?m)^    descriptor: (\S+)$", part)
            require(desc is not None, "Missing method descriptor in " + header)
            name = header.partition("(")[0].split()[-1]
            if name == owner.replace("/", "."):
                name = "<init>"
            key = owner, name, desc[1]
            require(key not in self.methods, "Duplicate method " + repr(key))
            self.methods[key] = Method(*key, header, part)

    def method(self, owner, name, desc):
        self.load(owner)
        key = (owner, name, desc)
        require(key in self.methods, "Missing exact descriptor " + repr(key))
        return self.methods[key]

    def matches(self, owner, name, desc, spec, *, flags=(), handlers=(), prefix=False):
        method = self.method(owner, name, desc)
        actual, observed_handlers = method.decode()
        flags_present = set(method.declaration.partition("(")[0].split())
        require(set(flags).issubset(flags_present) and not flags_present.intersection({"native", "synchronized", "abstract"}),
                "Incompatible method modifiers: " + method.declaration)
        expected, labels = pattern(spec)
        compare(actual, expected, prefix)
        required_handlers = [(labels[a], labels[b], labels[c], kind) for a, b, c, kind in handlers]
        require(observed_handlers == required_handlers, "Exception table differs in " + method.declaration)
        self.checked.append({"method": owner + "." + name + ":" + desc,
                             "extent": "entry prefix" if prefix else "whole code and exception table",
                             "instructionCountChecked": len(expected), "normalizedCodeSha256": checksummed_json(
                                 [actual, observed_handlers, method.declaration])})
        return actual, labels

    def absent(self, owner, name, desc):
        self.load(owner)
        require((owner, name, desc) not in self.methods, "Descriptor appears on declared-absent side")
        self.checked.append({"method": owner + "." + name + ":" + desc, "extent": "absent from declaration table"})


def pattern(text):
    instructions, labels = [], {}
    for line in text.splitlines():
        for clause in line.split("|"):
            token = clause.strip()
            if not token:
                continue
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*:", token):
                label = token[:-1]
                require(label not in labels, "Duplicate rule label " + label)
                labels[label] = len(instructions)
            else:
                instructions.append(token)
    return [re.sub(r"@([A-Za-z][A-Za-z0-9_]*)", lambda m: "@" + str(labels[m[1]]), op)
            for op in instructions], labels


def compare(actual, expected, prefix=False):
    for i, op in enumerate(expected):
        got = actual[i] if i < len(actual) else "<end>"
        if got != op:
            raise RuleMismatch(f"instruction {i}: expected {op}, decoded {got}")
    if not prefix and len(actual) != len(expected):
        raise RuleMismatch(f"expected {len(expected)} instructions, decoded {len(actual)}")


def rejection(actual, expected):
    try:
        compare(actual, expected)
    except RuleMismatch as e:
        return {"rejected": True, "firstDifference": str(e)}
    raise RuleMismatch("A required false certificate was accepted")


def bind(archive, raw, pin):
    names = archive.namelist()
    require(len(names) == len(set(names)), "Duplicate archive members")
    digest = sha(raw)
    if digest == pin["jarSha256"]:
        return {"level": "archive", "sha256": digest}
    # Match the setup service's canonical sorted sequence, including directory entries.
    entries = sorted((name, sha(archive.read(name))) for name in names)
    identity = {"count": len(entries), "sha256": sha(json.dumps(entries, separators=(",", ":")).encode())}
    require(identity == pin["entries"], "Archive bytes and entry identities both differ from its side's receipt")
    return {"level": "entries", "sha256": digest, "entries": identity}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", dest="position", required=True, choices=["14", "15", "20"])
    parser.add_argument("--side", required=True, choices=["parent", "fix"])
    parser.add_argument("--jar", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--javap", default=shutil.which("javap"))
    parser.add_argument("--seed", help="Registered evaluator variant, with a compiled --classes overlay")
    parser.add_argument("--classes", type=Path)
    args = parser.parse_args()
    if bool(args.seed) != bool(args.classes):
        parser.error("--seed and --classes are used together")
    seeds = {v["id"]: v for v in json.loads((HERE / "variants.json").read_text())}
    if args.seed and (args.seed not in seeds or str(seeds[args.seed]["position"]) != args.position or args.side != "fix"):
        parser.error("The evaluator variant must match its registered landed side")
    pin = json.loads((HERE / "pins.json").read_text())[args.position]
    out = {"case": int(args.position), "side": args.side, "revision": pin[args.side]["revision"],
           "receipt": pin["receipt"], "status": "open", "seed": args.seed,
           "condition": "Single thread, no external mutation, redefinition or instrumentation. VM classes initialized and linked."}
    try:
        if not args.javap:
            raise ValueError("javap unavailable")
        out["checker"] = {p: sha((HERE / p).read_bytes()) for p in ("assure.py", "rules.py", "pins.json", "variants.json")}
        out["javap"] = {"binarySha256": sha(Path(shutil.which(args.javap) or args.javap).read_bytes()),
                        "version": subprocess.check_output([args.javap, "-version"], text=True).strip()}
        raw = args.jar.read_bytes()
        with zipfile.ZipFile(io.BytesIO(raw)) as jar, tempfile.TemporaryDirectory() as temp:
            out["jar"] = bind(jar, raw, pin[args.side])
            check = Inspection(jar, None, args.javap, Path(temp))
            out["classes"], out["methodEvidence"] = check.classes, check.checked
            rule = {"14": rules.tree, "15": rules.concat, "20": rules.search}[args.position]
            out.update(rule(check, args.side, rejection))
            require(out.get("status") != "open", "Rule gave no disposition")
            if args.seed:
                primary = rules.OWNERS[args.position]
                require((args.classes / (primary + ".class")).is_file(), "Missing mutant class in overlay")
                overlay = Inspection(jar, args.classes, args.javap, Path(temp) / "seed")
                out["seedClasses"], out["seedMethodEvidence"] = overlay.classes, overlay.checked
                out["originalStatus"] = out["status"]
                baseline = check.classes[primary]["sha256"]
                overlay.load(primary)
                require(overlay.classes[primary]["sha256"] != baseline, "Mutant class bytes equal baseline")
                out["registeredSeedShape"] = rules.seed_delta(overlay, args.seed)
                try:
                    rule(overlay, args.side, rejection)
                except RuleMismatch as e:
                    out.update(status="seeded class rejected by original bytecode rule", ruleMismatch=str(e))
                else:
                    raise RuleMismatch("Mutant class was accepted by original bytecode rule")
        code = 0
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError, KeyError) as e:
        out.update(status="open", reason=str(e))
        code = 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"case": out["case"], "side": args.side, "status": out["status"], "out": str(args.out)}))
    return code


if __name__ == "__main__":
    sys.exit(main())
