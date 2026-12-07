"""Execute the original fixed methods for a single actor, with its only shared input supplied at each step."""
from collections import deque
from typing import NamedTuple
import struct

from targets import change_inventory, runtime_jar

R = "tools/jackson/core/util/BufferRecycler"
POOL = "tools/jackson/core/util/RecyclerPool"
LEAF = "Round8LeafPool"
VH = "java/lang/invoke/VarHandle"
OBJECTS = "java/util/Objects"
STR = "java/lang/String"
ERROR = "java/lang/IllegalStateException"
WITH = "L" + POOL + "$WithPool;"
TYPED = "(L" + R + ";)V"
ERASED = "(" + WITH + ")V"
LINK = "(L" + POOL + ";)L" + R + ";"
VALUE = "(Ljava/lang/Object;)Ljava/lang/String;"
NN = "(Ljava/lang/Object;)Ljava/lang/Object;"
CAS = "([Ljava/lang/Object;ILjava/lang/Object;Ljava/lang/Object;)Z"
EXCHANGE = "([Ljava/lang/Object;ILjava/lang/Object;)L" + POOL + ";"
MESSAGE = "BufferRecycler already linked to pool: pool"
METHODS = {"l": (R, "withPool", LINK), "r": (R, "releaseToPool", "()V"),
           "b": (LEAF, "releasePooled", ERASED), "t": (LEAF, "releasePooled", TYPED),
           "f": (LEAF, "toString", "()Ljava/lang/String;"), "n": (OBJECTS, "requireNonNull", NN),
           "v": (STR, "valueOf", VALUE)}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def literal(pool, index):
    tag, value = pool[index]
    need(tag == 8, "expected a String constant")
    return runtime_jar._utf8(pool, value)


def concat(data, pool, offset, index):
    tag, (which, nat) = pool[index]
    name, desc = pool[nat][1]
    need(tag == 18 and (runtime_jar._utf8(pool, name), runtime_jar._utf8(pool, desc))
         == ("makeConcatWithConstants", "(Ljava/lang/String;)Ljava/lang/String;"), "concatenation call site")
    count, = struct.unpack_from(">H", data, offset)
    offset += 2
    for _ in range(count):
        attr, size = struct.unpack_from(">HI", data, offset)
        offset += 6
        if runtime_jar._utf8(pool, attr) == "BootstrapMethods":
            at = offset + 2
            for pos in range(struct.unpack_from(">H", data, offset)[0]):
                method, argc = struct.unpack_from(">HH", data, at)
                args = struct.unpack_from(">" + "H"*argc, data, at+4)
                if pos == which:
                    kind, ref = struct.unpack(">BH", pool[method][1])
                    desc = ("(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/invoke/MethodType;"
                            "Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/invoke/CallSite;")
                    need(pool[method][0] == 15 and kind == 6 and pool[ref][0] == 10
                         and runtime_jar._member_ref(pool, pool[ref][1]) ==
                         ("java/lang/invoke/StringConcatFactory", "makeConcatWithConstants", desc)
                         and len(args) == 1 and literal(pool, args[0]) == "BufferRecycler already linked to pool: \x01",
                         "unexpected concat bootstrap or recipe")
                    return
                at += 4 + 2*argc
        offset += size
    raise ValueError("missing concatenation bootstrap")


def bind(classes):
    need(runtime_jar.class_flags(classes[LEAF]) & 0x10 and POOL in runtime_jar.interfaces(classes[LEAF])
         and runtime_jar.super_class(classes[LEAF]) == "java/lang/Object"
         and (POOL + "$WithPool") in runtime_jar.interfaces(classes[R])
         and runtime_jar.method_flags(classes[POOL], "releasePooled", ERASED) == 0x0401,
         "original erased interface or final leaf class")
    code = {}
    for name, (owner, method, desc) in METHODS.items():
        raw = classes[owner]
        pool, decl, offset = runtime_jar._declarations(raw, with_code=True)
        flags, body, handlers = decl[method, desc]
        need(not handlers and flags & 1 and not flags & (0x20 | 0x100 | 0x400)
             and bool(flags & 8) == (name in ("n", "v")) and bool(flags & 0x40) == (name == "b"),
             f"method access or handlers at {owner}.{method}")
        bounds = list(change_inventory.instructions(body))
        for i, (pc, op) in enumerate(bounds):
            nxt = bounds[i+1][0] if i+1 < len(bounds) else len(body)
            arg = None
            index = int.from_bytes(body[pc+1:pc+3], "big")
            if 0xb2 <= op <= 0xb9:
                arg = runtime_jar._member_ref(pool, pool[index][1])
            elif op in (0xbb, 0xc0):
                arg = runtime_jar._class_name(pool, index)
            elif op in (0xc6, 0xc7, 0xa7, 0x9a):
                arg = pc + int.from_bytes(body[pc+1:pc+3], "big", signed=True)
            elif op in (0x12, 0x13):
                arg = literal(pool, body[pc+1] if op == 0x12 else index)
            elif op == 0xba:
                concat(raw, pool, offset, index)
            code[name, pc] = op, arg, nxt
    return code


class Frame(NamedTuple):
    method: str
    pc: int
    locals: tuple
    stack: tuple = ()


def entry(kind, candidate=0):
    return (Frame(kind, 0, ("r", candidate if kind == "l" else "unassigned")),)


def view(frames):
    if not frames:
        return ("idle", 0)
    root = frames[0]
    top = frames[-1]
    site = top.method + str(top.pc)
    if root.method == "l":
        word = root.locals[1]
        if site == "l21":
            site += "+" if top.stack == (True,) else "-"
    elif root.pc == 15:
        word = root.stack[-1] or 0
    else:
        word = 0 if root.locals[1] == "unassigned" else (root.locals[1] or 0)
    return site, word


def advance(code, frames, cell, select):
    """One original instruction. Trusted JDK summaries have no actions on the enrolled shared state."""
    top = frames[-1]
    stack = list(top.stack)
    local = list(top.locals)
    op, arg, nxt = code[top.method, top.pc]
    following = frames[:-1]
    event, payload = "private", 0
    child = None
    def popn(n):
        args = tuple(stack[-n:])
        need(len(args) == n, "operand underflow")
        del stack[-n:]
        return args

    if op in (0x2a, 0x2b):
        value = local[op-0x2a]
        need(value != "unassigned", "load from unassigned local")
        stack.append(value)
    elif op == 0x01:
        stack.append(None)
    elif op == 0x4c:
        local[1] = stack.pop()
    elif op == 0x57:
        stack.pop()
    elif op == 0x59:
        stack.append(stack[-1])
    elif op == 0xb2:
        need(arg == (R, "SLOTS", "Ljava/lang/invoke/VarHandle;"), "static handle")
        stack.append("handle")
    elif op == 0xb4:
        need(stack.pop() == "r", "receiver of coordinate load")
        stack.append({(R, "_slots", "[Ljava/lang/Object;"): "r.array", (R, "_poolSlot", "I"): 32}[arg])
    elif op in (0xc6, 0xc7):
        if (stack.pop() is None) == (op == 0xc6):
            nxt = arg
    elif op == 0x9a:
        value = stack.pop()
        need(type(value) is bool, "CAS branch input")
        if value:
            nxt = arg
    elif op == 0xc0:
        need(arg == R and stack[-1] == "r", "bridge cast of the original recycler")
    elif op == 0xbb:
        need(arg == ERROR, "unexpected allocation")
        stack.append("uninitialized-exception")
    elif op in (0x12, 0x13):
        need(top.method == "f" and arg == "pool", "formatting returned another literal")
        stack.append("pool")
    elif op == 0xba:
        need(popn(1) == ("pool",), "wrong concatenation operand")
        stack.append(MESSAGE)
    elif op == 0xb6 and arg == (VH, "compareAndSet", CAS):
        handle, array, index, expected, candidate = popn(5)
        need((handle, array, index, expected) == ("handle", "r.array", 32, None)
             and candidate in (1, 2) and candidate == local[1], "strong CAS operands")
        empty = cell == 0
        need(not select or empty, "marked unsuccessful CAS")
        stack.append(empty)
        event, payload = ("install" if empty else "reject"), candidate
        if empty:
            cell = -candidate if select else candidate
    elif op == 0xb6 and arg == (VH, "getAndSet", EXCHANGE):
        need(popn(4) == ("handle", "r.array", 32, None) and abs(cell) in (0, 1, 2), "exchange or return adaptation")
        event, payload = "exchange", cell
        stack.append(cell or None)
        cell = 0
    elif op == 0xb8 and arg in ((OBJECTS, "requireNonNull", NN), (STR, "valueOf", VALUE)):
        args = popn(1)
        need(args == (frames[0].locals[1],), "incoming non-null attempted pool")
        child = Frame("n" if arg[0] == OBJECTS else "v", 0, args)
    elif op == 0xb6 and arg == ("java/lang/Object", "toString", "()Ljava/lang/String;"):
        args = popn(1)
        need(args == (frames[0].locals[1],), "formatting substituted the incumbent")
        child = Frame("f", 0, args)
        event, payload = "format", args[0]
    elif op == 0xb7 and arg == (ERROR, "<init>", "(Ljava/lang/String;)V"):
        need(popn(2) == ("uninitialized-exception", MESSAGE) and stack == ["uninitialized-exception"],
             "occupied exception construction")
        stack[-1] = "initialized-exception"
    elif op == 0xb9 and arg == (POOL, "releasePooled", ERASED):
        args = popn(2)
        need(args == (local[1], "r") and args[0] in (-2, -1, 1, 2), "interface receiver or argument")
        child = Frame("b", 0, args)
    elif op == 0xb6 and arg == (LEAF, "releasePooled", TYPED):
        args = popn(2)
        need(args == tuple(local) == (frames[0].locals[1], "r"), "typed receiver or argument")
        child = Frame("t", 0, args)
        event, payload = "entry", args[0]
    elif op == 0xbf:
        need(top.method == "l" and len(frames) == 1 and popn(1) == ("initialized-exception",) and not stack,
             "occupied exception must leave this invocation")
        return (), cell, "exception-exit", local[1]
    elif op in (0xb0, 0xb1):
        result = popn(1) if op == 0xb0 else ()
        need(not stack, "unbalanced return")
        if following:
            parent = following[-1]
            if top.method == "t":
                event, payload = "leaf-return", local[0]
            return following[:-1] + (parent._replace(stack=parent.stack + result),), cell, event, payload
        need((top.method == "l" and result == ("r",)) or (top.method == "r" and not result), "public normal return")
        return (), cell, ("link-exit" if result else "release-exit"), local[1] or 0
    else:
        raise ValueError(f"first unsupported operation at {top.method} PC {top.pc}, opcode {op:#x}, {arg}")
    need(not select or event == "install", "selection away from a successful CAS")
    frame = Frame(top.method, nxt, tuple(local), tuple(stack))
    return following + (frame,) + ((child,) if child else ()), cell, event, payload


def transfers(classes, *, waves=False):
    """Factor the product by actor. A key names exactly one complete private stack, including suspended frames."""
    code = bind(classes)
    frames = {view(fs): fs for fs in (entry("l", 1), entry("l", 2), entry("r"))}
    todo = deque(frames)
    table = {}
    while todo:
        key = todo.popleft()
        stack = frames[key]
        for cell in range(-2, 3):
            if waves and key[0] == "l18" and cell:
                continue
            options = (False, True) if key[0] == "l18" and not cell else (False,)
            for select in options:
                nxt, slot, event, payload = advance(code, stack, cell, select)
                target = view(nxt)
                if nxt:
                    if target not in frames:
                        frames[target] = nxt
                        todo.append(target)
                    need(frames[target] == nxt, f"distinct complete frames merged at {target}")
                table[key, cell, select] = target, slot, event, payload
    return frames, table
