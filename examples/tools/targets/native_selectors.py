"""Check a finite int selector by exhaustive native execution of its constant call sites."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import sys
import tempfile
import time

import checker_output
from targets import case_pack, class_binding, executions, finite_check, interfaces, qualification, recipes
from targets import replay_candidate, route, runtime, runtime_jar, sidecar, workflow, workflow_ingest

PACKAGE = "verificationselectors"
_SPECIALIZED = {
    "(I)I": ("()I", "result == 1"),
    "(I)Z": ("()Z", "result"),
}
_I32_MIN = -(1 << 31)
_I32_MAX = (1 << 31) - 1
_I32_MASK = 0xFFFF_FFFF
_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(>>>|<<|>>|<=|>=|==|!=|&&|\|\|)"
    r"|([+\-*/%&^|~?:!()<>])"
    r"|(0[xX][0-9a-fA-F][0-9a-fA-F_]*|0[bB][01][01_]*|[0-9][0-9_]*)"
    r"|([A-Za-z_$][\w$]*)"
    r")"
)


def _to_i32(val):
    return ((val + (1 << 31)) & _I32_MASK) - (1 << 31)


def _java_div(a, b):
    if b == 0:
        raise ValueError("division by zero in selector guard")
    q = abs(a) // abs(b)
    return _to_i32(-q if (a < 0) ^ (b < 0) else q)


def _java_rem(a, b):
    if b == 0:
        raise ValueError("remainder by zero in selector guard")
    q = _java_div(a, b)
    return _to_i32(a - q * b)


def _tokenize_guard(guard):
    tokens = []
    pos = 0
    while pos < len(guard):
        if guard[pos].isspace():
            pos += 1
            continue
        m = _TOKEN_RE.match(guard, pos)
        if not m:
            raise ValueError(f"unsupported Java guard token near {guard[pos:pos + 16]!r}")
        multi, single, number, ident = m.groups()
        if multi:
            tokens.append(("OP", multi))
        elif single:
            tokens.append(("OP", single))
        elif number:
            tokens.append(("NUM", number.replace("_", "")))
        else:
            tokens.append(("ID", ident))
        pos = m.end()
    return tokens


def _parse_int_guard(guard, parameter):
    tokens = _tokenize_guard(guard)
    if not tokens:
        raise ValueError("empty selector guard")
    idx = 0

    def peek():
        return tokens[idx] if idx < len(tokens) else (None, None)

    def take(expected_val=None):
        nonlocal idx
        tok = peek()
        if expected_val is not None and tok != ("OP", expected_val):
            raise ValueError(f"expected {expected_val!r} in selector guard, found {tok[1]!r}")
        idx += 1
        return tok

    def parse_cond():
        node = parse_or()
        if peek() == ("OP", "?"):
            take("?")
            when_true = parse_cond()
            take(":")
            when_false = parse_cond()
            return ("?:", node, when_true, when_false)
        return node

    def parse_or():
        node = parse_and()
        while peek() == ("OP", "||"):
            take("||")
            node = ("||", node, parse_and())
        return node

    def parse_and():
        node = parse_bitor()
        while peek() == ("OP", "&&"):
            take("&&")
            node = ("&&", node, parse_bitor())
        return node

    def parse_bitor():
        node = parse_bitxor()
        while peek() == ("OP", "|"):
            take("|")
            node = ("|", node, parse_bitxor())
        return node

    def parse_bitxor():
        node = parse_bitand()
        while peek() == ("OP", "^"):
            take("^")
            node = ("^", node, parse_bitand())
        return node

    def parse_bitand():
        node = parse_eq()
        while peek() == ("OP", "&"):
            take("&")
            node = ("&", node, parse_eq())
        return node

    def parse_eq():
        node = parse_rel()
        while peek()[0] == "OP" and peek()[1] in ("==", "!="):
            op = take()[1]
            node = (op, node, parse_rel())
        return node

    def parse_rel():
        node = parse_shift()
        while peek()[0] == "OP" and peek()[1] in ("<", "<=", ">", ">="):
            op = take()[1]
            node = (op, node, parse_shift())
        return node

    def parse_shift():
        node = parse_add()
        while peek()[0] == "OP" and peek()[1] in ("<<", ">>", ">>>"):
            op = take()[1]
            node = (op, node, parse_add())
        return node

    def parse_add():
        node = parse_mul()
        while peek()[0] == "OP" and peek()[1] in ("+", "-"):
            op = take()[1]
            node = (op, node, parse_mul())
        return node

    def parse_mul():
        node = parse_unary()
        while peek()[0] == "OP" and peek()[1] in ("*", "/", "%"):
            op = take()[1]
            node = (op, node, parse_unary())
        return node

    def parse_unary():
        kind, val = peek()
        if kind == "OP" and val in ("+", "-", "~", "!"):
            take()
            if val == "-" and peek()[0] == "NUM" and peek()[1] == "2147483648":
                take()
                return ("LIT", _I32_MIN)
            return ("UNARY", val, parse_unary())
        return parse_primary()

    def parse_primary():
        kind, val = peek()
        if kind == "OP" and val == "(":
            take("(")
            node = parse_cond()
            take(")")
            return node
        if kind == "NUM":
            take()
            low = val.lower()
            if low.startswith("0x"):
                raw = int(low[2:], 16)
                if raw > _I32_MASK:
                    raise ValueError(f"hex int literal out of 32-bit range: {val}")
                return ("LIT", _to_i32(raw))
            if low.startswith("0b"):
                raw = int(low[2:], 2)
                if raw > _I32_MASK:
                    raise ValueError(f"binary int literal out of 32-bit range: {val}")
                return ("LIT", _to_i32(raw))
            if len(val) > 1 and val.startswith("0"):
                # Java reads 010 as eight, but the native expression parser reads ten.
                # Narrowing the interval first could silently omit the second selector.
                raise ValueError(f"ambiguous leading zero in selector guard: {val}")
            raw = int(val, 10)
            if raw > (1 << 31) - 1:
                raise ValueError(f"decimal int literal out of 32-bit range: {val}")
            return ("LIT", raw)
        if kind == "ID":
            take()
            if val == "true":
                return ("LIT", True)
            if val == "false":
                return ("LIT", False)
            if val == parameter:
                return ("PARAM",)
            raise ValueError(f"selector guard references unknown identifier {val!r}")
        raise ValueError(f"unexpected token {val!r} in selector guard")

    ast = parse_cond()
    if idx != len(tokens):
        raise ValueError(f"unexpected trailing token {tokens[idx][1]!r} in selector guard")
    return ast


def _eval_ast(node, param_val):
    tag = node[0]
    if tag == "LIT":
        return node[1]
    if tag == "PARAM":
        return param_val
    if tag == "UNARY":
        op, sub = node[1], _eval_ast(node[2], param_val)
        if op == "!":
            if type(sub) is not bool:
                raise ValueError("unary ! expects boolean")
            return not sub
        if type(sub) is not int:
            raise ValueError(f"unary {op} expects int")
        if op == "+":
            return sub
        if op == "-":
            return _to_i32(-sub)
        return _to_i32(~sub)
    if tag == "?:":
        cond = _eval_ast(node[1], param_val)
        if type(cond) is not bool:
            raise ValueError("ternary condition must be boolean")
        chosen = _eval_ast(node[2] if cond else node[3], param_val)
        return chosen
    if tag == "||":
        left = _eval_ast(node[1], param_val)
        if type(left) is not bool:
            raise ValueError("|| expects boolean")
        if left:
            return True
        right = _eval_ast(node[2], param_val)
        if type(right) is not bool:
            raise ValueError("|| expects boolean")
        return right
    if tag == "&&":
        left = _eval_ast(node[1], param_val)
        if type(left) is not bool:
            raise ValueError("&& expects boolean")
        if not left:
            return False
        right = _eval_ast(node[2], param_val)
        if type(right) is not bool:
            raise ValueError("&& expects boolean")
        return right
    left = _eval_ast(node[1], param_val)
    right = _eval_ast(node[2], param_val)
    if tag in ("==", "!="):
        if type(left) is not type(right) or type(left) not in (int, bool):
            raise ValueError(f"{tag} requires matching int or boolean operands")
        return (left == right) if tag == "==" else (left != right)
    if tag in ("&", "^", "|") and type(left) is bool and type(right) is bool:
        if tag == "&":
            return left and right
        if tag == "^":
            return left != right
        return left or right
    if type(left) is not int or type(right) is not int:
        raise ValueError(f"operator {tag} expects int operands")
    if tag == "+":
        return _to_i32(left + right)
    if tag == "-":
        return _to_i32(left - right)
    if tag == "*":
        return _to_i32(left * right)
    if tag == "/":
        return _java_div(left, right)
    if tag == "%":
        return _java_rem(left, right)
    if tag == "<<":
        return _to_i32(left << (right & 0x1F))
    if tag == ">>":
        return left >> (right & 0x1F)
    if tag == ">>>":
        return _to_i32((left & _I32_MASK) >> (right & 0x1F))
    if tag == "&":
        return _to_i32(left & right)
    if tag == "^":
        return _to_i32(left ^ right)
    if tag == "|":
        return _to_i32(left | right)
    if tag == "<":
        return left < right
    if tag == "<=":
        return left <= right
    if tag == ">":
        return left > right
    if tag == ">=":
        return left >= right
    raise ValueError(f"unknown AST operator {tag}")


def eval_int_guard(guard, parameter, value):
    """Independently evaluate a Java int selector guard under exact 32-bit signed Java semantics."""
    if type(value) is not int or not (_I32_MIN <= value < (1 << 31)):
        raise ValueError("selector value outside signed 32-bit int")
    ast = _parse_int_guard(guard, parameter)
    res = _eval_ast(ast, value)
    if type(res) is not bool:
        raise ValueError("selector guard did not evaluate to a boolean")
    return res


def _has_param(node):
    if not isinstance(node, tuple):
        return False
    if node[0] == "PARAM":
        return True
    return any(_has_param(child) for child in node[1:])


def _const_int(node):
    if _has_param(node):
        return None
    val = _eval_ast(node, 0)
    return val if type(val) is int else None


_FLIP_REL = {"==": "==", "<=": ">=", "<": ">", ">=": "<=", ">": "<"}


def _rel_bounds(op, c):
    if op == "==":
        return (c, c)
    if op == "<=":
        return (_I32_MIN, c)
    if op == "<":
        return (1, 0) if c == _I32_MIN else (_I32_MIN, c - 1)
    if op == ">=":
        return (c, _I32_MAX)
    if op == ">":
        return (1, 0) if c == _I32_MAX else (c + 1, _I32_MAX)
    return (_I32_MIN, _I32_MAX)


def _ast_bounds(node):
    tag = node[0]
    if tag == "&&":
        lo1, hi1 = _ast_bounds(node[1])
        lo2, hi2 = _ast_bounds(node[2])
        return (max(lo1, lo2), min(hi1, hi2))
    if tag == "||":
        lo1, hi1 = _ast_bounds(node[1])
        lo2, hi2 = _ast_bounds(node[2])
        if lo1 > hi1:
            return (lo2, hi2)
        if lo2 > hi2:
            return (lo1, hi1)
        return (min(lo1, lo2), max(hi1, hi2))
    if tag in _FLIP_REL:
        if node[1] == ("PARAM",) and (c := _const_int(node[2])) is not None:
            return _rel_bounds(tag, c)
        if node[2] == ("PARAM",) and (c := _const_int(node[1])) is not None:
            return _rel_bounds(_FLIP_REL[tag], c)
    return (_I32_MIN, _I32_MAX)


def selector_envelope(guard, parameter, limit=finite_check.LIMIT):
    """Certify a bounded signed-32-bit superset interval [low, high] for conjunctive or disjunctive selector guards."""
    if type(limit) is not int or limit < 1:
        raise ValueError(f"no nonempty certified interval of at most {limit} values")
    if not isinstance(guard, str) or not guard.strip() or "//" in guard or "/*" in guard:
        raise ValueError("the selector checker cannot certify the Java guard syntax")
    ast = _parse_int_guard(guard, parameter)
    low, high = _ast_bounds(ast)
    if low > high or high - low + 1 > limit:
        raise ValueError(f"no nonempty certified interval of at most {limit} values")
    return low, high


def expected_admitted(guard, parameter, low, high):
    """Independently compute the exact ordered admitted signed-32-bit selectors in [low, high]."""
    if type(low) is not int or type(high) is not int or low > high or low < _I32_MIN or high >= (1 << 31):
        raise ValueError("invalid signed 32-bit selector range")
    ast = _parse_int_guard(guard, parameter)
    out = []
    for n in range(low, high + 1):
        res = _eval_ast(ast, n)
        if type(res) is not bool:
            raise ValueError("selector guard did not evaluate to a boolean")
        if res:
            out.append(n)
    return out


def rule_files():
    """{repository path: sha256} of the files a row's status is decided by: this module's `disposition` and the
    proof output reader it reads the row through."""
    root = Path(__file__).resolve().parents[3]
    files = (Path(__file__).resolve(), Path(checker_output.wire.__file__).resolve())
    return {f.relative_to(root).as_posix(): runtime.sha256(f) for f in files}


def read(path):
    return json.loads(path.read_text())


def case_name(value):
    return f"m{-value}" if value < 0 else f"p{value}"


def bytecode_selectors(data, owner, low, high, entry=None, *, interface=None):
    """Read every authorized method from the class itself, including its constant and call target."""
    if (
        runtime_jar.this_class(data) != PACKAGE + "/" + owner
        or runtime_jar.super_class(data) != "java/lang/Object"
        or runtime_jar.interfaces(data)
    ):
        raise ValueError("unexpected selector class identity or hierarchy")
    call_desc = "()I"
    if entry is not None:
        if entry[2] not in _SPECIALIZED:
            raise ValueError(f"unsupported specialized target descriptor {entry[2]!r}")
        call_desc = _SPECIALIZED[entry[2]][0]
    pool, methods, _ = runtime_jar._declarations(data, with_code=True)
    if (type(low) is not int or type(high) is not int or not _I32_MIN <= low <= high <= _I32_MAX
            or len(methods) != high - low + 2):
        raise ValueError("the selector methods do not cover the signed range")
    expected = {(case_name(n), call_desc) for n in range(low, high + 1)}
    if set(methods) != expected | {("<init>", "()V")}:
        raise ValueError("the selector class has unexpected methods or a static initializer")
    admitted = []
    for n in range(low, high + 1):
        flags, instructions, handlers = methods[case_name(n), call_desc]
        if flags != 0x0009 or handlers or not instructions:
            raise ValueError("each selector must be public static with one normal return")
        op = instructions[0]
        if 2 <= op <= 8:
            value, stop = op - 3, 1
        elif op in (0x10, 0x11):
            stop = 2 if op == 0x10 else 3
            value = int.from_bytes(instructions[1:stop], "big", signed=True)
        elif op in (0x12, 0x13):
            stop = 2 if op == 0x12 else 3
            tag, encoded = pool[int.from_bytes(instructions[1:stop], "big")]
            if tag != 3:
                raise ValueError("a selector does not load an integer")
            value = int.from_bytes(encoded, "big", signed=True)
        else:
            raise ValueError("the emitted selector is not a constant")
        tail = instructions[stop:]
        if entry is None:
            if value not in (0, 1) or tail != bytes([0xAC]):
                raise ValueError("the complete guard did not fold to a Boolean")
            if value:
                admitted.append(n)
        else:
            if value != n or len(tail) != 4 or tail[0] != 0xB8 or tail[-1] != 0xAC:
                raise ValueError("the specialization is not exactly a constant, static call and primitive return")
            tag, (cls, nt) = pool[int.from_bytes(tail[1:3], "big")]
            typ, (method, descriptor) = pool[nt]
            member = (
                runtime_jar._class_name(pool, cls).replace("/", "."),
                runtime_jar._utf8(pool, method),
                runtime_jar._utf8(pool, descriptor),
            )
            allowed_tags = (11,) if interface is True else (10,) if interface is False else (10, 11)
            if tag not in allowed_tags or typ != 12 or member != entry:
                raise ValueError("the constant call does not reach the frozen class, interface kind and descriptor")
    return admitted


def java_source(name, bodies):
    return "package " + PACKAGE + ";\npublic final class " + name + " {\n" + "\n".join(bodies) + "\n}\n"


def compile_methods(home, work, name, bodies, cp, classes):
    work.mkdir(parents=True, exist_ok=True)
    classes.mkdir(parents=True, exist_ok=True)
    src = work / (name + ".java")
    src.write_text(java_source(name, bodies))
    run = subprocess.run(
        [
            home / "bin/javac",
            "-J-XX:-UsePerfData",
            "-proc:none",
            "-g:none",
            "-cp",
            os.pathsep.join(map(str, cp)),
            "-d",
            classes,
            src,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if run.returncode:
        raise ValueError(run.stderr[-1200:])
    file = classes / PACKAGE / (name + ".class")
    # The repository ignores .class files. Retain identical bytes under a portable name.
    archived = work / (name + ".jvm-bytecode")
    archived.write_bytes(file.read_bytes())
    return archived


def compiled_calls(home, dest, owner, method, low, high, cp, classes):
    bodies = [
        f"public static int {case_name(v)}() throws Throwable {{ return {owner}.{method}({v}); }}"
        for v in range(low, high + 1)
    ]
    file = compile_methods(home, dest, "Calls", bodies, cp, classes)
    bytecode_selectors(file.read_bytes(), "Calls", low, high, (owner, method, "(I)I"))
    return file


def admission_methods(guard, parameter, low, high):
    if set(re.findall(r"[A-Za-z_$][\w$]*", guard)) != {parameter}:
        raise ValueError("admission must depend only on the int selector")
    bodies = []
    for v in range(low, high + 1):
        ground = re.sub(r"\b" + re.escape(parameter) + r"\b", f"({v})", guard)
        bodies.append(f"public static int {case_name(v)}() {{ return ({ground}) ? 1 : 0; }}")
    return bodies


def admitted_selectors(home, dest, guard, parameter, low, high):
    with tempfile.TemporaryDirectory(prefix="native-selector-guard-") as compiled:
        file = compile_methods(
            home, dest, "Admission", admission_methods(guard, parameter, low, high), [], Path(compiled)
        )
    admitted = bytecode_selectors(file.read_bytes(), "Admission", low, high)
    if not admitted:
        raise ValueError("no admitted selector")
    return admitted, file


def native_case(exe, jdk, cp, compiled, value, bounds, seconds, work, dest):
    method = PACKAGE + ".Calls#" + case_name(value) + "()"
    args = [exe, "prove", method, "--classes", str(compiled)]
    for jar in cp:
        args += ["--classpath", str(jar)]
    args += [
        "--assert",
        "result == 1",
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        str(bounds["unwind"]),
        "--max-array-length",
        str(bounds["maxArrayLength"]),
        "--timeout",
        str(seconds),
        "--work",
        str(work),
        "--json",
    ]
    dest.mkdir(parents=True)
    usage = {}
    status, rc, elapsed = runtime._run_one(
        args,
        work.parent,
        dest / "native.json",
        dest / "stderr",
        seconds + 15,
        env=runtime._verifier_env(jdk),
        usage=usage,
    )
    row = {
        "selector": value,
        "status": "open",
        "target": method,
        "exit": rc,
        "wallSeconds": elapsed,
        "usage": usage,
        "rawSha256": runtime.sha256(dest / "native.json"),
    }
    if status != "exited":
        row["firstBlocker"] = status
        return row
    # Whether the bytes decode and the process ended as `prove` ends are the shared reader's two questions
    # (lib/python/jvmcontract_io.py); whether the one row answers this selector's claim is `disposition`'s.
    decoded, ended = checker_output.wire.read((dest / "native.json").read_text(errors="replace"), "prove", rc, rows=1)
    if not ended.ok:
        row["firstBlocker"] = ("checker returned incomplete JSON" if ended.status == "invalid-output" and not decoded.ok
                               else ended.reason)
        return row
    (answer,) = decoded.outcomes
    row["wireVersion"] = decoded.versions[0]
    row["status"], reason = disposition(answer, method, bounds, rc)
    row["assumptions"] = (answer.get("stated") or {}).get("assumptions", [])
    if reason:
        row["firstBlocker"] = reason
    return row


def _is(value, expected):
    """Equal and of the same JSON type: in Python True == 1, and a statement is not compared that loosely."""
    return type(value) is type(expected) and value == expected


def disposition(answer, method, bounds, rc, expected_assert="result == 1"):
    """(status, first blocker) of one decoded row for one selector's claim: `established`, `refuted`,
    `needs-jvm-replay` or `open`. Every field a status rests on is read as the type the contract gives it
    (jvmcontract_io.facts): a missing or mistyped one is unknown, and unknown establishes nothing."""
    wire = checker_output.wire
    if not wire.supported_version(answer):
        return "open", f"unsupported checker wire version {answer.get('wire_version')!r}"
    facts = wire.facts(answer)
    if (
        not _is(answer.get("target"), method)
        or answer.get("assume") is not None
        or not _is(answer.get("assert"), expected_assert)
        or not _is(wire.at(answer, "stated", "gap_mode"), "strict")
        or not _is(wire.at(answer, "stated", "checker", "engine"), "native")
        or not _is(wire.at(answer, "stated", "bounds", "unwind"), bounds["unwind"])
        or not _is(wire.at(answer, "stated", "domain", "parameters"), [])
        or not _is(wire.at(answer, "stated", "observations", "exceptions"), "none may be thrown")
        or not _is(wire.at(answer, "search", "properties"), 1)
        or not _is(wire.at(answer, "search", "max_array_length"), bounds["maxArrayLength"])
    ):
        return "open", "the native checker returned a different statement"
    if facts["assumedGaps"] or facts["contractGaps"]:
        return "open", "the strict selector result relied on an assumption or contract for a gap"
    if (
        facts["verdict"] == "verified"
        and facts["complete"] is True
        and facts["vacuity"] == "non-vacuous"
        and facts["proof"]
        and rc == 0
    ):
        return "established", None
    elif (
        facts["verdict"] == "violation"
        and rc == 1
        and answer.get("counterexample")
        and facts["reproduced"] is True
    ):
        if facts["replayedBy"] == "jvm":
            return "refuted", None
        if facts["replayedBy"] == "interpreter":
            return "needs-jvm-replay", None
    return "open", wire.text(answer.get("problem")) or wire.text(answer.get("output")) or str(answer.get("verdict"))


def retained_case(raw, row, bounds, expected_assert, *, batched):
    """Recheck one saved specialization against its selector, linked metadata and native outcome."""
    decoded, completed = checker_output.wire.read(raw.decode(errors="replace"), "prove", row.get("exit"), rows=1)
    if not decoded.ok or len(decoded.outcomes) != 1:
        raise ValueError(decoded.reason or "the retained checker record is not one outcome")
    if not completed.ok:
        raise ValueError(f"native status does not follow from the retained checker record: {completed.reason}")
    (answer,) = decoded.outcomes
    (version,) = decoded.versions
    if batched and (not version or not _is(row.get("wireVersion"), version)):
        raise ValueError("the retained selector batch item lacks a matching wire version")
    name = f"{PACKAGE}.Calls#{case_name(row['selector'])}()"
    status, reason = disposition(answer, name, bounds, row["exit"], expected_assert)
    if (row.get("target") != name or status != row.get("status")
            or row.get("assumptions", []) != (answer.get("stated") or {}).get("assumptions", [])):
        raise ValueError("native status does not follow from the retained checker record")
    return status, reason, answer


def direct_boolean_replay(exe, jdk, cp, owner, method, selector_value, work):
    """Run `jvmcontract replay` directly on an `(I)Z` predicate without compiling a launcher."""
    work.mkdir(parents=True, exist_ok=True)
    target = f"{owner}#{method}(int)"
    argv = [exe, "replay", target, "--classes", str(cp[0])]
    for jar in cp[1:]:
        argv += ["--classpath", str(jar)]
    argv += ["--input", str(selector_value), "--work", str(work / "jvm"), "--json"]
    stdout, stderr = work / "replay.json", work / "stderr"
    usage = {}
    status, rc, elapsed = runtime._run_one(argv, work, stdout, stderr, 60, env=runtime._verifier_env(jdk), usage=usage)
    if status != "exited":
        return {"reproduced": False, "reason": f"direct replay {status} (exit {rc})", "wallSeconds": elapsed}
    decoded, completed = checker_output.wire.read_replay(
        stdout.read_text(errors="replace"), rc, target=target, expected_inputs=[selector_value]
    )
    if not completed.ok:
        return {
            "reproduced": False,
            "reason": completed.reason,
            "wallSeconds": elapsed,
            "replay": decoded.replay,
        }
    (call,) = decoded.calls
    return {
        "schema": checker_output.wire.PREDICATE_REPLAY_SCHEMA,
        "reproduced": call["returned"] is False,
        "returned": call["returned"],
        "wallSeconds": elapsed,
        "rawSha256": runtime.sha256(stdout),
        "replay": decoded.replay,
    }


def _check_boolean_replay(replay, entry, selector, record):
    owner, method, descriptor = entry
    if descriptor != "(I)Z" or replay.get("schema") != checker_output.wire.PREDICATE_REPLAY_SCHEMA:
        raise ValueError("the violation lacks a direct boolean replay")
    decoded, ended = checker_output.wire.read_replay(
        json.dumps(replay.get("replay")), 0, target=f"{owner}#{method}(int)", expected_inputs=[selector]
    )
    if not ended.ok:
        raise ValueError(ended.reason)
    doc = decoded.replay
    jdk = record["JDK"]
    if (decoded.calls[0]["returned"] is not False or replay.get("returned") is not False
            or doc["interfaceMethod"] is not record.get("interface")
            or doc["callerClasses"][runtime_jar.internal(owner) + ".class"] != record.get("entryClassSha256")
            or doc["jdk"]["release"] != (jdk.get("JAVA_VERSION") if isinstance(jdk, dict) else jdk)
            or [a["sha256"] for a in doc["orderedArchives"]] != [a["sha256"] for a in record["classpath"][1:]]):
        raise ValueError("different direct replay binding or input")


def selector_batch(exe, jdk, cp, owner, method, parameter, guard, lo, hi, bounds, seconds, root,
                   task_dir, shared_dir, cases, workers, *, descriptor="(I)I", interface=None):
    """Ask the Rust emitter for a complete constant call set. Trust a row only after the
    existing bytecode and proof readers independently check the generated files and verdict."""
    if descriptor not in _SPECIALIZED:
        raise ValueError(f"unsupported selector target descriptor {descriptor!r}")
    _, expected_assert = _SPECIALIZED[descriptor]
    independent_admitted = expected_admitted(guard, parameter, lo, hi)
    if not independent_admitted:
        raise ValueError("empty selector domain")
    task_dir.mkdir(parents=True, exist_ok=True)
    shared_dir.mkdir(parents=True, exist_ok=True)
    def invoke(emit_only):
        scratch = root / ("emit" if emit_only else "prove")
        scratch.mkdir(parents=True)
        request = scratch / "request.json"
        request.write_text(json.dumps(dict(schema="jvmcontract-batch/v1", kind="selectors", lo=lo, hi=hi, emit_only=emit_only)))
        argv = [exe, "prove", f"{owner}#{method}(int)", "--classes", str(cp[0])]
        for jar in cp[1:]:
            argv += ["--classpath", str(jar)]
        argv += ["--engine", "native", "--gaps", "strict", "--assume", guard, "--assert", expected_assert,
                 "--unwind", str(bounds["unwind"]), "--max-array-length", str(bounds["maxArrayLength"]),
                 "--batch-json", str(request), "--batch-jobs", str(workers), "--timeout", str(seconds),
                 "--work", str(scratch / "work"), "--json"]
        usage = {}
        stdout, stderr = scratch / "batch.json", scratch / "stderr"
        status, rc, elapsed = runtime._run_one(argv, scratch, stdout, stderr, (hi - lo + 1) * seconds + 30,
                                                 env=runtime._verifier_env(jdk), usage=usage)
        if status != "exited":
            raise ValueError(f"selector batch {status}, exit {rc}: {stderr.read_text()[-400:]}")
        expected_claims = [] if emit_only else [
            {"id": str(n), "target": f"{PACKAGE}.Calls#{case_name(n)}()", "assume": None, "assert": expected_assert}
            for n in independent_admitted
        ]
        batch_decoded, batch_completed = checker_output.wire.read_batch(
            stdout.read_text(errors="replace"),
            rc,
            expected_count=len(expected_claims),
            expected_claims=expected_claims,
        )
        if not batch_completed.ok:
            raise ValueError(batch_completed.reason)
        answer = batch_decoded.envelope
        info = answer.get("partition")
        if (not isinstance(info, dict) or not _is(info.get("lo"), lo) or not _is(info.get("hi"), hi)
                or info.get("emitOnly") is not emit_only or info.get("parameter") != parameter
                or info.get("guard") != guard or info.get("entry") != f"{owner}#{method}(int)"):
            raise ValueError("the requested selector partition changed")
        # Only the original integer emitter predates descriptor and interface metadata.
        if info.get("descriptor", "(I)I") != descriptor:
            raise ValueError("the requested selector target descriptor changed")
        if ((descriptor == "(I)Z" and type(info.get("interface")) is not bool)
                or (interface is not None and "interface" in info and info["interface"] is not interface)):
            raise ValueError("the requested selector interface flag changed")
        if info.get("admitted") != independent_admitted or any(type(n) is not int for n in info["admitted"]):
            raise ValueError("the requested selector admission changed")
        generated = scratch / "work/specialization" / PACKAGE
        gate = task_dir / "Admission.jvm-bytecode"
        file = shared_dir / "Calls.jvm-bytecode"
        for label, target in [("Admission", gate), ("Calls", file)]:
            raw = (generated / (label + ".class")).read_bytes()
            if hashlib.sha256(raw).hexdigest() != info[label.lower() + "Sha256"] or (target.exists() and target.read_bytes() != raw):
                raise ValueError("changed selector bytecode")
            target.write_bytes(raw)
        digest = hashlib.sha256(f"{parameter}\n{guard}".encode()).hexdigest()
        if runtime_jar.source_file(gate.read_bytes()) != "guard-" + digest:
            raise ValueError("different selector admission guard")
        bytecode_selectors(file.read_bytes(), "Calls", lo, hi, (owner, method, descriptor), interface=interface)
        admitted = bytecode_selectors(gate.read_bytes(), "Admission", lo, hi)
        if admitted != independent_admitted:
            raise ValueError("different or empty selector admission")
        for item in batch_decoded.items:
            n = int(item.id)
            name = PACKAGE + ".Calls#" + case_name(n) + "()"
            raw = json.dumps([item.outcome], ensure_ascii=False).encode()
            disposition_name, reason = disposition(item.outcome, name, bounds, item.exit, expected_assert)
            if n in cases:
                if cases[n]["status"] != disposition_name:
                    raise ValueError("selector result differs between overlapping guards")
                continue
            dest = shared_dir / "cases" / case_name(n)
            dest.mkdir(parents=True)
            (dest / "native.json").write_bytes(raw)
            (dest / "stderr").write_bytes(b"")
            cases[n] = dict(selector=n, status=disposition_name, target=name, exit=item.exit,
                            wallSeconds=item.seconds, usage={}, rawSha256=hashlib.sha256(raw).hexdigest(),
                            wireVersion=item.version, assumptions=(item.outcome.get("stated") or {}).get("assumptions", []))
            if reason:
                cases[n]["firstBlocker"] = reason
        return admitted, gate, file, dict(wall=elapsed, workers=answer["workers"], **usage)

    admitted, gate, file, cost = invoke(bool(cases))
    if any(n not in cases for n in admitted):
        admitted, gate, file, cost = invoke(False)
    return admitted, gate, file, cost


def check(plan, prepared, shared, work, out, exe, seconds, first, max_cases, task_start, workers=1, *, sample=None):
    claim = plan.claim
    recipe = recipes.translate(plan)
    if (
        isinstance(recipe, interfaces.Unsupported)
        or plan.kind != "prove"
        or plan.engine != "native"
        or plan.gaps != "strict"
        or claim.get("observations") != ["result", "exception"]
        or any(
            claim.get(k)
            for k in (
                "models",
                "namedModels",
                "observedInitializers",
                "boundEnvironment",
                "assumptions",
                "allowedChange",
                "contracts",
                "plan",
                "throws",
                "nullable",
                "mayAlias",
            )
        )
        or plan.checkedLemmas
    ):
        raise ValueError("this specialization requires an ordinary strict selector property")
    (rev,) = plan.revisions
    owner, method, desc = runtime_jar.parse_target(recipe.entry)
    if desc not in _SPECIALIZED:
        raise ValueError("a single int selector and an int or boolean return are required")
    _, expected_assert = _SPECIALIZED[desc]
    if (claim.get("assert") or "").strip() != expected_assert:
        raise ValueError(f"this specialization for {desc} requires assert {expected_assert!r}")
    p = prepared[rev]
    where = runtime._preparation_dir(p)
    built = {rev: (where, p, runtime._checked(where, p))}
    invocation = recipe.bind(plan, exe, built, "native-selectors", seconds)
    cp_info = invocation.classpaths[rev]
    cp = [where / x["path"] for x in cp_info]
    data = runtime.bound_class(where, p, cp_info[0]["path"], owner)
    if not data or (runtime_jar.method_flags(data, method, desc) or 0) & 0x0009 != 0x0009:
        raise ValueError("the selected entry is not the prepared public static method")
    is_iface = runtime_jar.is_interface(data)
    if any(runtime_jar.read_class(j, PACKAGE + "/Calls") is not None for j in cp):
        raise ValueError("the added call-site class would shadow an existing class")
    [parameter], _ = runtime_jar.parameter_names(data, method, desc)
    low, high = selector_envelope(claim["assume"], parameter, max_cases)
    jdk = runtime._verifier_jdk(plan, prepared)
    # The class file the checker itself binds for the entry must be the prepared one (class_binding.py): asked once
    # for the task, under the environment every case of it runs in, whatever the number of selectors.
    answer, _ = class_binding.ask(exe, runtime._verifier_env(jdk), where, {
        rev: {"classpath": [str(x) for x in cp], "classes": [{"class": owner, "method": method, "descriptor": desc}]}})
    differs = class_binding.disagreement(owner, answer[rev]["bindings"][0], str(cp[0]), hashlib.sha256(data).hexdigest())
    if differs:
        raise ValueError("the checker binds another class file than the prepared entry: " + differs)
    bindings = workflow_ingest.bound_revisions(plan, prepared)
    if "controls" not in shared:
        shared["controls"] = runtime.run_controls(plan, prepared, work / "controls")
    controls = shared["controls"]
    if isinstance(controls, interfaces.Unsupported) or any(
        workflow_ingest.record_problem(r, bindings) for r in controls
    ):
        raise ValueError("the original JVM controls do not match the selected bytes")
    correspondence, problem = (
        qualification.correspondence(plan, prepared, controls) if claim.get("adapter") else ([], None)
    )
    if problem:
        raise ValueError(str(problem))
    task_dir = out / "tasks" / plan.task
    key = workflow.canonical_digest(
        {"entry": recipe.entry, "classpath": cp_info, "bounds": claim["bounds"], "envelope": [low, high]}
    )
    shared_dir = out / "calls" / key[:20]
    start = time.monotonic()
    cases = shared["calls"].setdefault(key, {})
    reused_values = set(cases)
    admitted, gate, file, batch_cost = selector_batch(
        exe, jdk, cp, owner, method, parameter, claim["assume"], low, high, claim["bounds"], seconds,
        work / "specializations" / plan.task, task_dir, shared_dir, cases, workers,
        descriptor=desc, interface=is_iface)
    order = list(admitted)
    for reference in reversed(finite_check.evidence(Path(plan.folder), plan)):
        if reference.get("status") == "refuted":
            replay = read(Path(plan.folder) / reference["receipt"]).get("replay") or {}
            inputs = replay.get("inputs") or []
            if len(inputs) == 1 and inputs[0]["value"] in order:
                v = inputs[0]["value"]
                order.remove(v)
                order.insert(0, v)
            break
    if first in order:
        order.remove(first)
        order.insert(0, first)
    if sample is not None:
        if type(sample) is not int or sample < 1:
            raise ValueError("sample count must be a positive integer")
        order = order[:sample]
    record = {
        "schema": "native-selector-proof/v1",
        "identity": finite_check.claim_identity(plan),
        "task": plan.task,
        "revision": rev,
        "entry": recipe.entry,
        "interface": is_iface,
        "guard": claim["assume"],
        "parameter": parameter,
        "assertion": claim["assert"],
        "bounds": claim["bounds"],
        "envelope": [low, high],
        "maxCases": max_cases,
        "admitted": admitted,
        "JDK": jdk["release"],
        "checker": {**runtime._verifier_build(exe), "sha256": runtime.sha256(exe)},
        "classpath": cp_info,
        "correspondence": correspondence,
        "ruleSha256": runtime.sha256(Path(__file__)),
        "emitter": "jvmcontract-batch-result/v1",
        "batch": batch_cost,
        # The rule now reads a row through the shared reader, so a new record names both files it was decided by;
        # `ruleSha256` keeps its meaning, this file's digest, for records from before.
        "ruleFiles": rule_files(),
        "admissionClass": str(gate.relative_to(out)),
        "admissionSha256": runtime.sha256(gate),
        "callsClass": str(file.relative_to(out)),
        "callsSha256": runtime.sha256(file),
        "checked": [],
        "status": "open",
    }
    if desc == "(I)Z":
        record["entryClassSha256"] = hashlib.sha256(data).hexdigest()
    replay_seconds = 0.0
    for v in order:
        dest = shared_dir / "cases" / case_name(v)
        reused = v in reused_values
        verified = {**cases[v], "raw": str((dest / "native.json").relative_to(out)), "reusedInBatch": reused}
        record["checked"].append(verified)
        if verified["status"] in ("refuted", "needs-jvm-replay"):
            replay_start = time.monotonic()
            if desc == "(I)Z":
                replay = direct_boolean_replay(exe, jdk, cp, owner, method, v, work / (plan.task + "-replay"))
            else:
                inputs = [{"name": parameter, "type": "int", "value": v}]
                replay = replay_candidate.check(
                    plan, prepared, inputs, work / (plan.task + "-replay"), entry=recipe.entry
                )
            replay_seconds = time.monotonic() - replay_start
            record["originalJVMReplay"] = replay
            if replay.get("reproduced"):
                if desc == "(I)Z":
                    _check_boolean_replay(replay, (owner, method, desc), v, record)
                record["status"] = "refuted"
            else:
                record["firstBlocker"] = (
                    replay.get("reason") or "the original JVM disagrees with the native case"
                )
            break
        if verified["status"] != "established":
            record["firstBlocker"] = verified["firstBlocker"]
            break
    else:
        if len(record["checked"]) < len(admitted):
            record["status"] = "sampled"
            record["firstBlocker"] = (
                f"sampled {len(record['checked'])}/{len(admitted)} admitted selectors; full coverage requires all {len(admitted)}"
            )
        else:
            record["status"] = "established"
    record["wallSeconds"] = round(time.monotonic() - start, 5)
    record["cost"] = {
        "preparationAndCorrespondenceSeconds": round(start - task_start, 5),
        "checkerWallSeconds": batch_cost["wall"],
        "originalWitnessReplaySeconds": round(replay_seconds, 5),
        "endToEndSeconds": round(time.monotonic() - task_start, 5),
        "peakNativeRssBytes": batch_cost["peakRssBytes"],
    }
    executions.save(task_dir / "result.json", record)
    print(
        f"{plan.task} {record['status']}, {len(record['checked'])}/{len(admitted)} admitted selectors",
        flush=True,
    )
    return record["status"] == plan.expected


def archived_bytes(out, name):
    path = out / name
    if not path.is_file() and path.suffix == ".class":
        path = path.parent.parent / (path.stem + ".jvm-bytecode")
    return workflow.inside(out, path.relative_to(out))


def validate_result(folder, plan, path):
    doc = read(path)
    if (
        doc["identity"] != finite_check.claim_identity(plan)
        or doc["task"] != plan.task
        or [doc["revision"]] != list(plan.revisions)
        or not doc["classpath"]
    ):
        raise ValueError("different frozen inputs")
    out = path.parents[2]
    calls = archived_bytes(out, doc["callsClass"])
    gate = archived_bytes(out, doc["admissionClass"])
    if runtime.sha256(calls) != doc["callsSha256"] or runtime.sha256(gate) != doc["admissionSha256"]:
        raise ValueError("different specialization bytecode")
    entry = recipes.translate(plan).entry
    parsed_entry = runtime_jar.parse_target(entry)
    if parsed_entry[2] not in _SPECIALIZED:
        raise ValueError(f"unsupported specialized target descriptor {parsed_entry[2]!r}")
    _, expected_assert = _SPECIALIZED[parsed_entry[2]]
    if (
        doc["entry"] != entry
        or doc["guard"] != plan.claim["assume"]
        or doc["assertion"] != plan.claim["assert"]
        or (doc["assertion"] or "").strip() != expected_assert
        or doc["bounds"] != plan.claim["bounds"]
    ):
        raise ValueError("different statement")
    parameter = doc.get("parameter", "code")
    low, high = selector_envelope(doc["guard"], parameter, doc.get("maxCases", finite_check.LIMIT))
    if doc["envelope"] != [low, high] or any(type(n) is not int for n in doc["envelope"]):
        raise ValueError("different proved envelope")
    batched = doc.get("emitter") == checker_output.wire.BATCH_RESULT_SCHEMA
    if parsed_entry[2] == "(I)Z" and not batched:
        raise ValueError("a Boolean selector requires a versioned batch")
    if not batched:
        source = workflow.inside(out, (path.parent / "Admission.java").relative_to(out))
        if source.read_text() != java_source(
            "Admission", admission_methods(plan.claim["assume"], parameter, low, high)
        ):
            raise ValueError("the compiled admission source differs from the frozen full guard")
    else:
        digest = hashlib.sha256(f'{parameter}\n{doc["guard"]}'.encode()).hexdigest()
        if runtime_jar.source_file(gate.read_bytes()) != "guard-" + digest:
            raise ValueError("different selector admission guard")
    recorded_iface = doc.get("interface")
    if (parsed_entry[2] == "(I)Z" or recorded_iface is not None) and type(recorded_iface) is not bool:
        raise ValueError("invalid selector interface flag")
    bytecode_selectors(calls.read_bytes(), "Calls", low, high, parsed_entry, interface=recorded_iface)
    admitted = bytecode_selectors(gate.read_bytes(), "Admission", low, high)
    independent_admitted = expected_admitted(doc["guard"], parameter, low, high)
    checked = doc["checked"]
    ids = [r["selector"] for r in checked]
    if (
        not admitted
        or admitted != doc["admitted"]
        or any(type(n) is not int for n in doc["admitted"] + ids)
        or admitted != independent_admitted
        or not set(ids) <= set(admitted)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("inconsistent admitted cases")
    for r in checked:
        raw = case_pack.read(out, r["raw"])  # the file, or its member of the pack its cases are kept in
        if hashlib.sha256(raw).hexdigest() != r["rawSha256"]:
            raise ValueError("different raw checker output")
        if batched or r["status"] != "open":
            retained_case(raw, r, doc["bounds"], expected_assert, batched=batched)
    status = doc["status"]
    if status not in {"established", "refuted", "sampled", "open"}:
        raise ValueError("unknown native selector disposition")
    if status == "sampled":
        if not ids or set(ids) >= set(admitted):
            raise ValueError("sampled disposition requires a proper nonempty subset of admitted selectors")
    if status == "established":
        if (
            set(ids) != set(admitted)
            or len(ids) != len(admitted)
            or any(r["status"] != "established" for r in checked)
        ):
            raise ValueError("incomplete native coverage")
        if adapter := plan.claim.get("adapter"):
            corr = doc.get("correspondence") or []
            if not any(
                isinstance(c, dict)
                and c.get("revision") == doc["revision"]
                and c.get("entry") == adapter.get("entry")
                and c.get("cases") == adapter.get("cases")
                and not c.get("disagreements")
                for c in corr
            ):
                raise ValueError("missing required adapter correspondence control")
    if status == "refuted":
        replay = doc.get("originalJVMReplay", {})
        if (
            not checked
            or checked[-1]["status"] not in ("refuted", "needs-jvm-replay")
            or replay.get("reproduced") is not True
        ):
            raise ValueError("the violation lacks an original JVM replay")
        if parsed_entry[2] == "(I)Z" or replay.get("schema") == checker_output.wire.PREDICATE_REPLAY_SCHEMA:
            _check_boolean_replay(replay, parsed_entry, checked[-1]["selector"], doc)
        else:
            if replay.get("entry") != entry:
                raise ValueError("the violation lacks an original JVM replay")
            side = replay["sides"][doc["revision"]]
            inputs = [{"name": parameter, "type": "int", "value": checked[-1]["selector"]}]
            if (
                replay.get("claimKey") != plan.claim["key"]
                or replay.get("jdkRelease") != doc["JDK"]
                or not side.get("admitted")
                or side.get("satisfies") is not False
                or side["classpath"] != [x["sha256"] for x in doc["classpath"]]
                or replay["inputs"] != inputs
                or side.get("program") != replay_candidate.source(entry, plan.claim, inputs, [parameter])
            ):
                raise ValueError("different replay binding or input")
    return {
        "status": status,
        "record": os.path.relpath(path, folder),
        "admitted": len(admitted),
        "checked": len(ids),
        "firstBlocker": doc.get("firstBlocker"),
    }


def evidence_roots(folder):
    from targets.claim_history import evidence_folders

    folder = Path(folder).resolve()
    return [
        (directory, manifest)
        for directory, manifest in evidence_folders(folder.parent.parent, folder)
        if (directory / "records/native-selectors").is_dir()
    ]


def evidence(folder, plan, roots=None):
    from targets.claim_history import has_evidence

    folder = Path(folder).resolve()
    accepted = []
    seen = set()
    for directory, manifest in evidence_roots(folder) if roots is None else roots:
        for path in sorted(
            (directory / "records/native-selectors").glob(f"*/*/tasks/{plan.task}/result.json")
        ):
            if not has_evidence(directory, manifest, folder.relative_to(folder.parent.parent), path):
                continue
            signature = (path.parents[2].name, runtime.sha256(path))
            if signature in seen:
                continue
            seen.add(signature)
            try:
                accepted.append(validate_result(folder, plan, path))
            except (OSError, IndexError, ValueError, KeyError, TypeError, struct.error) as exc:
                accepted.append(
                    {
                        "status": "ineligible",
                        "record": os.path.relpath(path, folder),
                        "firstBlocker": str(exc),
                    }
                )
    return sorted(accepted, key=lambda record: Path(record["record"]).parents[2].name)


def _default_batch_jobs():
    raw = (os.environ.get("VERIFY_CPUS") or "").strip()
    try:
        return max(1, min(64, int(float(raw)))) if raw else 1
    except ValueError:
        return 1


def main(argv):
    import example_build as build

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example")
    parser.add_argument("tasks")
    parser.add_argument("--checker-seconds", type=int, default=90)
    parser.add_argument("--first", type=int, help="check this selector first when the full guard admits it")
    parser.add_argument("--max-cases", type=int, default=finite_check.LIMIT)
    parser.add_argument("--batch-jobs", type=int, default=_default_batch_jobs())
    a = parser.parse_args(argv)
    (folder,) = build.EXAMPLES.glob(a.example + "-*")
    example = build.load_example(folder)
    target = sidecar.load(folder, example)
    try:
        names = a.tasks.split(",")
        plans = [route.resolve(folder, example, target, t) for t in names]
        if (
            len(names) != len(set(names))
            or any(not isinstance(p, interfaces.TaskPlan) or len(p.revisions) != 1 for p in plans)
            or len({tuple(p.revisions) for p in plans}) != 1
            or a.checker_seconds <= 0
            or not 1 <= a.max_cases <= 65534
        ):
            raise ValueError("select distinct tasks on one original revision")
        exe = runtime.jvmcontract()
        if not exe:
            raise ValueError("no built native checker")
        exe = str(Path(exe).resolve())
        (rev,) = plans[0].revisions
        out = folder / "records/native-selectors" / rev / executions.new_id(executions.now())
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix="native-selectors-") as tmp:
            work = Path(tmp)
            shared = {"prepared": {}, "calls": {}}
            passed = True
            for plan in plans:
                task_start = time.monotonic()
                p = route.prepare_revision(plan, rev, work / "prepare" / plan.task, shared["prepared"])
                if isinstance(p, interfaces.Unsupported) or p.stage != "artifacts-ready":
                    raise ValueError("preparation failed for " + rev)
                passed = (
                    check(
                        plan,
                        {rev: p},
                        shared,
                        work,
                        out,
                        exe,
                        a.checker_seconds,
                        a.first,
                        a.max_cases,
                        task_start,
                        a.batch_jobs,
                    )
                    and passed
                )
            try:  # the run's per-case output, one file a folder from here on: the validator reads it there
                case_pack.pack(out)
            except (OSError, ValueError, SystemExit) as exc:
                print(f"the per-case output was left loose ({exc}): python3 examples/tools/targets/case_pack.py "
                      f"pack {a.example} before a commit", file=sys.stderr)
            return 0 if passed else 1
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RuntimeError) as exc:
        parser.exit(1, f"native selector checks unresolved: {exc}\n")
