"""Two private JVM frames sharing an exact reference-array element under sequential consistency.

The transfer admits a bound astore_n, a clearing Object[] VarHandle exchange and
one strong installing CAS. An occupied element carries its installation mark.
The caller supplies the entry precondition and an independent successor oracle.
"""
from dataclasses import dataclass, replace
import hashlib
from itertools import chain
import re

from targets import change_inventory, runtime_jar


VH = "java/lang/invoke/VarHandle"
OBJECT_CAS = "([Ljava/lang/Object;ILjava/lang/Object;Ljava/lang/Object;)Z"
EXCHANGE_ARGS = "([Ljava/lang/Object;ILjava/lang/Object;)"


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
    class_sha256: str | None = None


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
                       pc, following, opcode, member, hashlib.sha256(data).hexdigest())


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


@dataclass(frozen=True)
class ReturnCast:
    """Entry premise: these Java identities satisfy this return type in the defining loader."""
    descriptor: str
    compatible: frozenset[str]

    def __post_init__(self):
        if (not re.fullmatch(r"L(?:[\w$]+/)*[\w$]+;", self.descriptor)
                or not isinstance(self.compatible, frozenset) or not all(isinstance(x, str) for x in self.compatible)):
            raise ValueError("a narrowed return needs one named reference type and a set of compatible identities")


def put(values, index, value):
    if not 0 <= index < len(values):
        raise ValueError(f"index {index} outside the registered frame or array")
    return values[:index] + (value,) + values[index+1:]


def _programs(instructions):
    """Bind one straight-line interval per actor; a single instruction is the original interface."""
    if len(instructions) != 2:
        raise ValueError("the domain requires two distinct invocation frames")
    intervals = []
    for raw in instructions:
        sites = (raw,) if isinstance(raw, Instruction) else tuple(raw)
        if not sites or any(site.following <= site.pc for site in sites):
            raise ValueError("a frame interval requires forward instruction boundaries")
        for first, second in zip(sites, sites[1:]):
            if (not first.class_sha256 or first.class_sha256 != second.class_sha256
                    or first.following != second.pc or (first.owner, first.method, first.descriptor, first.code_sha256)
                    != (second.owner, second.method, second.descriptor, second.code_sha256)):
                raise ValueError("an interval must use consecutive instructions of the same bound method")
        intervals.append(sites)
    installs = sum(site.member == (VH, "compareAndSet", OBJECT_CAS) for sites in intervals for site in sites)
    if installs > 1:
        raise ValueError("one fresh installation name covers only one installing CAS per interval")
    return intervals


def _coordinate(cell, operands, elements):
    handle, array, index = operands
    if (not isinstance(cell.handle, Ref) or not isinstance(cell.array, Ref) or cell.handle.identity == cell.array.identity
            or handle != cell.handle or array != cell.array or type(index) is not int or type(cell.index) is not int
            or index != cell.index or not 0 <= index < len(elements)):
        raise ValueError("the atomic coordinates differ from the qualified handle and cell")
    return index


def _step(pair, actor, site, cell, fresh, cast):
    frame = pair.frames[actor]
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
        index = _coordinate(cell, stack[-5:-2], elements)
        expected, update = stack[-2:]
        if expected is not None or not isinstance(update, Ref) or update.installation is not None:
            raise ValueError("the installation requires expected null and an unmarked non-null update")
        success = elements[index] is None
        if success:
            values = chain(elements, *(frame.locals for frame in pair.frames), *(frame.stack for frame in pair.frames))
            if not isinstance(fresh, str) or not fresh or any(isinstance(v, Ref) and v.installation == fresh for v in values):
                raise ValueError("the new installation mark is missing or already in use")
            elements = put(elements, index, replace(update, installation=fresh))
        following = replace(frame, pc=site.following, stack=stack[:-5] + (int(success),))
    elif site.opcode == 0xb6 and site.member and site.member[:2] == (VH, "getAndSet"):
        descriptor = site.member[2]
        if descriptor != EXCHANGE_ARGS + "Ljava/lang/Object;":
            if not isinstance(cast, ReturnCast) or descriptor != EXCHANGE_ARGS + cast.descriptor:
                raise ValueError("the reference exchange needs a bound return cast for its exact descriptor")
        if len(stack) < 4 or stack[-1] is not None:
            raise ValueError("the clearing exchange requires its three coordinates and a null update")
        index = _coordinate(cell, stack[-4:-1], elements)
        previous = elements[index]
        if previous is not None:
            if not isinstance(previous, Ref) or not previous.installation:
                raise ValueError("the occupied element has no registered installation")
            if descriptor != EXCHANGE_ARGS + "Ljava/lang/Object;" and previous.identity not in cast.compatible:
                raise ValueError("the narrowed return can throw after the exchange writes; its exceptional path is open")
        elements = put(elements, index, None)
        following = replace(frame, pc=site.following, stack=stack[:-4] + (previous,))
    else:
        raise ValueError(f"unsupported frame transfer at {site.method} PC {site.pc}")
    return Pair(put(pair.frames, actor, following), elements)


def _enabled_steps(pair, intervals, cell, fresh, cast):
    if len(pair.frames) != 2:
        raise ValueError("the domain requires two distinct invocation frames")
    after = {}
    for actor, (frame, sites) in enumerate(zip(pair.frames, intervals)):
        if frame.pc == sites[-1].following:
            continue
        site = next((s for s in sites if s.pc == frame.pc), None)
        if site is None:
            raise ValueError(f"unbound PC {frame.pc} in actor {actor}")
        after[actor] = _step(pair, actor, site, cell, fresh, cast)
    return after


def successors(pair, instructions, cell, fresh, *, cast=None):
    """All enabled actor steps up to their interval exits. The null Java reference is None."""
    return _enabled_steps(pair, _programs(instructions), cell, fresh, cast)


def prefixes(initial, instructions, cell, fresh, *, cast=None):
    """Retain each labelled path and private frame, including paths with equal endpoints."""
    intervals = _programs(instructions)
    if len(initial.frames) != 2 or any(frame.pc != sites[0].pc for frame, sites in zip(initial.frames, intervals)):
        raise ValueError("each actor must start at its registered first instruction")
    reached = {(): initial}
    pending = [()]
    while pending:
        path = pending.pop()
        for actor, state in _enabled_steps(reached[path], intervals, cell, fresh, cast).items():
            child = path + (actor,)
            reached[child] = state
            pending.append(child)
    return reached


def difference(actual, expected):
    """Report the first unequal location, distinguishing Java identity from installation identity."""
    for actor, (left, right) in enumerate(zip(actual.frames, expected.frames, strict=True)):
        if type(left.pc) is not int or type(right.pc) is not int or left.pc != right.pc:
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
    for relation in (actual, expected):
        if any(type(actor) is not int or actor not in (0, 1) for path in relation for actor in path):
            raise ValueError("a two-frame path needs integer actor labels 0 and 1")
    for path in sorted(expected.keys() | actual.keys(), key=lambda p: (len(p), p)):
        if path not in actual:
            raise ValueError(f"missing enabled actor {path[-1]} at prefix {path[:-1]}")
        if path not in expected:
            raise ValueError(f"extra actor {path[-1]} at prefix {path[:-1]}")
        if fault := difference(actual[path], expected[path]):
            raise ValueError(f"prefix {path}: {fault}")
