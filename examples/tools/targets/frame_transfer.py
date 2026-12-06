"""Two private JVM frames sharing an exact reference-array element under sequential consistency.

The transfer consumes a bound astore_n or a qualified Object[] VarHandle CAS. A
successful installation carries its own ghost mark. All other values are opaque.
The caller supplies the entry precondition and an independent successor oracle.
"""
from dataclasses import dataclass, replace
import hashlib

from targets import change_inventory, runtime_jar


VH = "java/lang/invoke/VarHandle"
OBJECT_CAS = "([Ljava/lang/Object;ILjava/lang/Object;Ljava/lang/Object;)Z"


@dataclass(frozen=True)
class Instruction:
    owner: str
    method: str
    descriptor: str
    code_sha256: str
    pc: int
    following: int
    opcode: int
    member: tuple | None


def instruction(data, method, descriptor, pc):
    """Bind a real instruction boundary and resolve any field/method operand in that class."""
    pool, methods, _ = runtime_jar._declarations(data, with_code=True)
    body = methods[method, descriptor][1]
    bounds = dict(change_inventory.instructions(body))
    if pc not in bounds:
        raise ValueError(f"{method} PC {pc} is outside its instruction boundaries")
    opcode = bounds[pc]
    member = None
    if 0xb2 <= opcode <= 0xb9:
        tag, ref = pool[int.from_bytes(body[pc+1:pc+3], "big")]
        permitted = (9,) if opcode <= 0xb5 else (10,) if opcode == 0xb6 else (11,) if opcode == 0xb9 else (10, 11)
        if tag not in permitted:
            raise ValueError(f"wrong member reference at {method} PC {pc}")
        member = runtime_jar._member_ref(pool, ref)
    following = next((i for i in bounds if i > pc), len(body))
    return Instruction(runtime_jar.this_class(data), method, descriptor, hashlib.sha256(body).hexdigest(),
                       pc, following, opcode, member)


@dataclass(frozen=True)
class Ref:
    identity: str
    installation: str | None = None


@dataclass(frozen=True)
class Frame:
    pc: int
    locals: tuple
    stack: tuple


@dataclass(frozen=True)
class Pair:
    frames: tuple[Frame, Frame]
    elements: tuple


@dataclass(frozen=True)
class Cell:
    handle: Ref
    array: Ref
    index: int


def put(values, index, value):
    if not 0 <= index < len(values):
        raise ValueError(f"index {index} outside the registered frame or array")
    return values[:index] + (value,) + values[index+1:]


def successors(pair, instructions, cell, fresh):
    """All enabled actor steps up to the two exits. The null Java reference is None."""
    if len(pair.frames) != 2 or len(instructions) != 2:
        raise ValueError("the domain requires two distinct invocation frames")
    after = {}
    for actor, (frame, site) in enumerate(zip(pair.frames, instructions)):
        if frame.pc == site.following:
            continue
        if frame.pc != site.pc:
            raise ValueError(f"unbound PC {frame.pc} in actor {actor}")
        stack = frame.stack
        elements = pair.elements
        if 0x4b <= site.opcode <= 0x4e:
            if not stack or not (stack[-1] is None or isinstance(stack[-1], Ref)):
                raise ValueError("astore_n requires a category-one reference")
            local = site.opcode - 0x4b
            following = Frame(site.following, put(frame.locals, local, stack[-1]), stack[:-1])
        elif site.opcode == 0xb6 and site.member == (VH, "compareAndSet", OBJECT_CAS):
            if len(stack) < 5:
                raise ValueError("the reference CAS has an incomplete operand stack")
            handle, array, index, expected, update = stack[-5:]
            if (handle != cell.handle or array != cell.array or type(index) is not int
                    or index != cell.index or not 0 <= index < len(elements)):
                raise ValueError("the CAS coordinates differ from the qualified handle and cell")
            if expected is not None or not isinstance(update, Ref) or update.installation is not None:
                raise ValueError("the installation requires expected null and an unmarked non-null update")
            success = elements[index] is None
            if success:
                elements = put(elements, index, replace(update, installation=fresh))
            following = replace(frame, pc=site.following, stack=stack[:-5] + (int(success),))
        else:
            raise ValueError(f"unsupported frame transfer at {site.method} PC {site.pc}")
        after[actor] = Pair(put(pair.frames, actor, following), elements)
    return after


def prefixes(initial, instructions, cell, fresh):
    """Keep both paths to a commuting endpoint, including their separate intermediate states."""
    reached = {(): initial}
    pending = [()]
    while pending:
        path = pending.pop()
        for actor, state in successors(reached[path], instructions, cell, fresh).items():
            if actor in path:
                raise ValueError("one actor advanced twice inside its single-instruction boundary")
            child = path + (actor,)
            reached[child] = state
            pending.append(child)
    return reached


def difference(actual, expected):
    """Report the first unequal location, distinguishing Java identity from installation identity."""
    for actor, (left, right) in enumerate(zip(actual.frames, expected.frames, strict=True)):
        if left.pc != right.pc:
            return f"actor {actor} pc: expected {right.pc}, found {left.pc}"
        for name in ("locals", "stack"):
            mismatch = sequence_difference(f"actor {actor} {name}", getattr(left, name), getattr(right, name))
            if mismatch:
                return mismatch
    return sequence_difference("array", actual.elements, expected.elements)


def sequence_difference(name, actual, expected):
    if len(actual) != len(expected):
        return f"{name} length: expected {len(expected)}, found {len(actual)}"
    for i, (left, right) in enumerate(zip(actual, expected)):
        if type(left) is type(right) and left == right:
            continue
        if isinstance(left, Ref) and isinstance(right, Ref) and left.identity == right.identity:
            return f"{name}[{i}].installation: expected {right.installation}, found {left.installation}"
        return f"{name}[{i}]: expected {right!r}, found {left!r}"
    return None


def check_prefixes(actual, expected):
    """Check every rooted actor-labelled edge and full state against a separate specification."""
    if () not in actual or () not in expected:
        raise ValueError("missing initial frame pair")
    for path in sorted(expected.keys() | actual.keys(), key=lambda p: (len(p), p)):
        if path not in actual:
            raise ValueError(f"missing enabled actor {path[-1]} at prefix {path[:-1]}")
        if path not in expected:
            raise ValueError(f"extra actor {path[-1]} at prefix {path[:-1]}")
        if fault := difference(actual[path], expected[path]):
            raise ValueError(f"prefix {path}: {fault}")
