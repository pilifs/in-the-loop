"""Validate registered Lean propositions in a fresh module directory on the pinned toolchain."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import immutable
import readiness

PIN = ROOT / "lib/lean/toolchain.json"
INSPECT = ROOT / "lib/lean/Inspect.lean"
POLICY = ROOT / "lib/lean/foundational-v1.json"
IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_']*(?:\.[A-Za-z][A-Za-z0-9_']*)*")
FALSE = re.compile(r"Tactic `decide` proved that the proposition\s+.+?\s+is false\s*$", re.S | re.I)


class Prerequisite(ValueError):
    """A pinned input is absent or differs."""


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def key(value):
    return immutable.digest(immutable.encoded(value))


def checked(path, digest):
    if not path.is_file() or sha(path) != digest:
        raise Prerequisite(f"recover {path.name} at SHA-256 {digest}")
    return path


def inside(root, name):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or not (root / relative).resolve().is_relative_to(root.resolve()):
        raise ValueError(f"invalid registered source path {name}")
    return root / relative


def locked_paths(raw):
    """Expand a locked path under $HOME and, when a job runs with a private $HOME, under the user's real home."""
    text = str(raw)
    candidates = [Path(text).expanduser()]
    if text == "~" or text.startswith("~/"):
        try:
            real_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        except KeyError:
            real_home = None
        if real_home is not None:
            candidates.append(real_home if text == "~" else real_home / text[2:])
    return list(dict.fromkeys(candidates))


def resolve(pin=PIN, supplied=None):
    spec = load(pin)
    lock = load(checked(ROOT / spec["lock"], spec["lockSha256"]))
    entry, = [e for e in lock["entries"] if e["id"] == spec["id"]]
    if lock["state"] != "pinned" or lock["problems"]:
        raise Prerequisite(f"{spec['id']} needs a verified input lock")
    selected = supplied or os.environ.get("ITL_LEAN_ROOT")
    candidates = locked_paths(selected) if selected else locked_paths(entry["path"])
    if not selected and (installed := shutil.which("lean")):
        candidates.append(Path(installed).resolve().parents[1])
    for tree in dict.fromkeys(candidates):
        lean = tree / "bin/lean"
        if not lean.is_file() or sha(lean) != spec["executableSha256"]:
            continue
        digest, files, size = readiness.read_digest(tree)
        if {"sha256": digest, "files": files, "bytes": size} != entry["tree"]:
            continue
        version = subprocess.run([lean, "--version"], capture_output=True, text=True, check=True,
                                 env={"PATH": str(lean.parent) + ":/usr/bin:/bin"}, timeout=15).stdout.strip()
        if version == spec["version"]:
            return lean.resolve(), {"id": spec["id"], "version": version, "tree": entry["tree"],
                                    "executableSha256": spec["executableSha256"]}
    raise Prerequisite(f"{spec['id']}: expose tree {entry['tree']['sha256']} and executable {spec['executableSha256']} read-only")


def registry(recipe_root=ROOT):
    files = sorted(p for base in ("lib", "examples", "verification") for p in
                   (recipe_root / base).glob("**/*.lean-recipe.json"))
    result = {}
    for path in files:
        recipe = load(path)
        if recipe["id"] in result:
            raise ValueError("ambiguous Lean recipe " + recipe["id"])
        result[recipe["id"]] = path
    return result


def validate(recipe):
    if (recipe["schema"] != "lean-kernel-recipe/v1" or recipe["policy"] != "foundational-v1"
            or recipe["tool"] != load(PIN)["id"]):
        raise ValueError("unsupported recipe, trust policy or Lean tool")
    names = [r["name"] for r in recipe["modules"]]
    declarations = [r["name"] for r in recipe["declarations"]]
    if (not names or not declarations or len(names) != len(set(names)) or len(declarations) != len(set(declarations))
            or not all(IDENT.fullmatch(n) for n in names + declarations)
            or any("." not in n for n in declarations) or "Inspect" in names):
        raise ValueError("register distinct fully qualified declarations and module names")
    for i, module in enumerate(recipe["modules"]):
        if set(module["imports"]) - set(names[:i]):
            raise ValueError("declare local imports before their consumer")
        if ("source" in module) == ("generator" in module):
            raise ValueError("register one source or generator for each module")
        if any(not isinstance(u, str) or not IDENT.fullmatch(u) for u in module.get("universes", [])):
            raise ValueError("module universes must be Lean identifiers")
    if any(r["module"] not in names for r in recipe["declarations"]) or recipe["control"]["module"] not in names:
        raise ValueError("unknown module in declaration or control")
    if any(not isinstance(imp, str) or not IDENT.fullmatch(imp) for imp in recipe["control"].get("imports", [])):
        raise ValueError("control imports must be Lean identifiers")


def ident_inputs(recipe, tool):
    return {"schema": "lean-model-input/v1", "recipe": recipe["id"], "algorithm": recipe["algorithm"],
            "modules": [{k: v for k, v in m.items() if k != "source"} for m in recipe["modules"]],
            "declarations": recipe["declarations"], "control": recipe["control"],
            "parameters": recipe["parameters"], "options": ["-j1"], "tool": tool,
            "policy": load(POLICY), "validatorSha256": sha(Path(__file__)), "inspectorSha256": sha(INSPECT)}


def dependency(name, policy):
    if name in policy["allowed"]:
        return "foundational"
    if name == "sorryAx":
        return "proof hole"
    if "_native" in name.split(".") or name in {"Lean.trustCompiler", "Lean.ofReduceBool", "Lean.ofReduceNat"}:
        return "native evaluation"
    return "unregistered axiom"


def module_bytes(root, module):
    if "olean" in module:
        raise Prerequisite(f"{module['name']}: supplied .olean has no source/import/compiler attestation; rebuild from the pinned source")
    if "source" in module:
        return checked(inside(root, module["source"]), module["sha256"]).read_bytes()
    gen = module["generator"]
    for path, digest in gen["inputs"].items():
        checked(inside(root, path), digest)
    program = inside(root, gen["program"])
    if gen["program"] not in gen["inputs"]:
        raise ValueError("the generator program needs its own pin")
    done = subprocess.run([sys.executable, program, *gen["arguments"]], cwd=root, capture_output=True,
                          env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}, timeout=60)
    if done.returncode or immutable.digest(done.stdout) != module["sha256"]:
        raise Prerequisite(f"{module['name']}: regenerate source {module['sha256']} with the registered template and parameters")
    return done.stdout


def check(recipe, dest, *, root=ROOT, installation=None):
    """Produce one attempt. Only complete, independently falsified, type-matched facts can qualify."""
    validate(recipe)
    dest.mkdir(parents=True, exist_ok=True)
    policy = load(POLICY)
    rows = [{**r, "status": "unresolved proof", "dependencies": None} for r in recipe["declarations"]]
    record = {"schema": "lean-model-attempt/v1", "recipe": recipe["id"], "run": "completed", "declarations": rows,
              "control": {"status": "unreached"}, "logs": {}, "job": os.environ.get("VERIFY_JOB_ID"),
              "attempt": os.environ.get("VERIFY_ATTEMPT_ID"), "registrationSha256": key(recipe), "firstBlocker": None}
    try:
        lean, tool = installation or resolve()
        inputs = ident_inputs(recipe, tool)
        record.update(inputs=inputs, modelId=key(inputs))
        with tempfile.TemporaryDirectory(prefix="lean-kernel-") as tmp:
            work = Path(tmp)
            home = work / "home"
            home.mkdir()
            env = {"HOME": str(home), "PATH": f"{lean.parent}:/usr/bin:/bin", "LEAN_PATH": str(work),
                   "LEAN_SYSROOT": str(lean.parents[1]), "LC_ALL": "C.UTF-8"}
            def run(label, args):
                argv = [str(lean), "-j1", *args]
                proc = subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=180)
                log = {"command": ["<pinned-lean>", *argv[1:]], "exit": proc.returncode}
                for name, raw in (("stdout", proc.stdout), ("stderr", proc.stderr)):
                    f = dest / f"{label}.{name}"
                    f.write_bytes(raw)
                    log[name] = {"file": f.name, "sha256": immutable.digest(raw)}
                record["logs"][label] = log
                return proc.returncode, (proc.stdout + proc.stderr).decode(errors="replace")
            shutil.copyfile(INSPECT, work / "Inspect.lean")
            if run("inspector", ["-o", "Inspect.olean", "Inspect.lean"])[0]:
                raise ValueError("trusted inspector did not compile; see inspector.stdout")
            for m in recipe["modules"]:
                local = Path(*m["name"].split(".")).with_suffix(".lean")
                (work / local).parent.mkdir(exist_ok=True, parents=True)
                raw = module_bytes(root, m)
                (work / local).write_bytes(raw)
                (dest / (m["name"] + ".lean")).write_bytes(raw)
                rc, message = run("compile-" + m["name"], ["-o", str(local.with_suffix(".olean")), str(local)])
                if rc:
                    kind = ("missing import" if "unknown module" in message.lower() or "object file" in message.lower()
                            else "syntax error" if "unexpected token" in message or "unexpected identifier" in message
                            else "proof did not elaborate")
                    raise ValueError(f"{m['name']}: {kind}; see compile-{m['name']}.stdout")
            for module in recipe["modules"]:
                name = module["name"]
                selected = [r for r in rows if r["module"] == name]
                if not selected:
                    continue
                univ = ("universe " + " ".join(module["universes"]) + "\n") if module.get("universes") else ""
                prefix = f'import Inspect\nimport {name}\n' + ''.join(f'open {n}\n' for n in module.get("open", [])) + univ
                source = prefix + "\n".join(f'#registered_theorem {r["name"]} : ({r["type"]})' for r in selected) + "\n"
                (work / "Query.lean").write_text(source)
                (dest / f"query-{name}.lean").write_text(source)
                rc, message = run("inspect-" + name, ["Query.lean"])
                facts = [json.loads(line.removeprefix("ITL_THEOREM ")) for line in message.splitlines() if line.startswith("ITL_THEOREM ")]
                if rc or [r["name"] for r in facts] != [r["name"] for r in selected]:
                    raise ValueError(f"{name}: registered proposition did not elaborate; see inspect-{name}.stdout")
                for row, fact in zip(selected, facts):
                    row["status"] = fact["statement"]
                    if fact["statement"] == "matched":
                        deps = {n: dependency(n, policy) for n in sorted(set(fact["axioms"]))}
                        row["dependencies"] = deps
                        row["status"] = "additional dependency" if set(deps.values()) - {"foundational"} else "checked"
            control = recipe["control"]
            extra_imports = "".join(f"import {imp}\n" for imp in control.get("imports", []))
            (work / "Control.lean").write_text(f'{extra_imports}import {control["module"]}\nexample : {control["proposition"]} := by decide\n')
            rc, msg = run("control", ["Control.lean"])
            errors = [ln for ln in msg.splitlines() if ": error" in ln]
            missing_imp = rc != 0 and ("unknown module" in msg.lower() or "object file" in msg.lower())
            rejected = rc == 1 and len(errors) == 1 and not missing_imp and FALSE.search(msg) is not None
            c_status = "false proposition rejected" if rejected else ("missing import" if missing_imp else "unresolved")
            record["control"] = {**control, "status": c_status}
            if missing_imp:
                raise ValueError("negative control failed on missing import, not falsification; see control.stdout")
            if not rejected:
                raise ValueError("negative control did not decide its registered proposition false; see control.stdout")
    except (FileNotFoundError, Prerequisite) as exc:
        record.update(run="missing inputs", firstBlocker=str(exc))
    except subprocess.TimeoutExpired as exc:
        record.update(run="timeout", firstBlocker=f"{Path(exc.cmd[0]).name}: exceeded {exc.timeout}s")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        record["firstBlocker"] = str(exc)
    if record["firstBlocker"] or record["control"]["status"] != "false proposition rejected":
        for row in rows:
            if row["status"] == "checked":
                row["status"] = "unresolved proof"
            if row["status"] == "unresolved proof":
                row["diagnosis"] = record["firstBlocker"]
    if not record["firstBlocker"]:
        record["firstBlocker"] = next((r["name"] + ": " + r["status"] for r in rows if r["status"] != "checked"), None)
    (dest / "model.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return record
