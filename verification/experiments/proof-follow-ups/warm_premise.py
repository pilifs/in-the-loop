"""Every JVM state a successful `XXHashFactory.safeInstance()` can leave, read from the released bytecode.

The factory finds its implementations by name through reflection and then checks them on random
input. The machine runs that code from the classes' initial state. What the JDK does for it is
taken from the environment stated in ENVIRONMENT: one application loader over the ordered class
path, reflection that reads a public static field, a string builder and a random generator whose
output is unknown. A branch on two different unknown words is followed both ways, so a self-check
that could throw is a path that throws, and the premise is what the returning paths have in common.
"""
from stream_machine import Arr, J, Machine, Obj, Refuse, Str, Thrown, Token

FACTORY = "net/jpountz/xxhash/XXHashFactory"
ENTRY = (FACTORY, "safeInstance", "()Lnet/jpountz/xxhash/XXHashFactory;")
ENVIRONMENT = [
    "one thread runs the entry method, so a monitor is free and no other write reaches the factory's fields",
    "the classes of the ordered class path are defined by one application loader, which Class.getClassLoader returns",
    "ClassLoader.loadClass(name) returns the first class of that name on the ordered class path, "
    "or throws ClassNotFoundException",
    "Class.getField(name).get(null) initialises the class and returns its public static field",
    "java.util.Random returns unknown bytes and an unknown int",
    "no agent, reflection or native code writes the library's private state",
]


def _loader(machine, args, site):
    return Token("java/lang/ClassLoader", "application")


def _load(machine, args, site):
    name = args[1]
    if not isinstance(name, Str):
        raise Refuse(f"{site}: loadClass of a name that is not a known string")
    internal = name.text.replace(".", "/")
    if internal.startswith("java/") or not machine.deployment.has(internal):
        machine.throw("java/lang/ClassNotFoundException", site)
    machine.lookups.append({"name": name.text, "sha256": machine.deployment.find(internal).sha256,
                            "origin": machine.deployment.find(internal).origin})
    return Token("java/lang/Class", internal)


def _field(machine, args, site):
    cls, name = machine.deployment.find(args[0].value), args[1].text
    flags = cls.fields.get(name, (0,))[0]
    if flags & 9 != 9:
        machine.throw("java/lang/NoSuchFieldException", site)
    return Token("java/lang/reflect/Field", (cls.name, name))


def _get(machine, args, site):
    cls, name = args[0].value
    if args[1] is not None:
        raise Refuse(f"{site}: Field.get on an instance")
    saved, machine.frames = machine.frames, []
    try:
        while machine.initialise(cls):
            if machine.run()[0] != "return":
                raise Refuse(f"{site}: the initialiser of {cls} did not return")
    finally:
        machine.frames = saved
    return machine.statics[cls, name]


def _append(machine, args, site):
    if not isinstance(args[1], Str):
        raise Refuse(f"{site}: StringBuilder.append of a value that is not a known string")
    args[0].value.append(args[1].text)
    return args[0]


def _random_bytes(machine, args, site):
    array = args[1]
    for i in range(len(array.cells)):
        array.cells[i] = machine.words.var(f"random{machine.work['random']}", 8)
        machine.work["random"] += 1


def _random_int(machine, args, site):
    machine.work["random"] += 1
    return machine.words.var(f"random{machine.work['random'] - 1}", 32)


OPERATIONS = {
    ("java/lang/Class", "getClassLoader", "()Ljava/lang/ClassLoader;"): _loader,
    ("java/lang/ClassLoader", "loadClass", "(Ljava/lang/String;)Ljava/lang/Class;"): _load,
    ("java/lang/Class", "getField", "(Ljava/lang/String;)Ljava/lang/reflect/Field;"): _field,
    ("java/lang/reflect/Field", "get", "(Ljava/lang/Object;)Ljava/lang/Object;"): _get,
    ("java/lang/StringBuilder", "<init>", "()V"): lambda machine, args, site: None,
    ("java/lang/StringBuilder", "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;"): _append,
    ("java/lang/StringBuilder", "toString", "()Ljava/lang/String;"): lambda machine, args, site: Str("".join(args[0].value)),
    ("java/util/Random", "<init>", "()V"): lambda machine, args, site: None,
    ("java/util/Random", "nextBytes", "([B)V"): _random_bytes,
    ("java/util/Random", "nextInt", "()I"): _random_int,
}


def machine_for(deployment, words=None):
    machine = Machine(deployment, words)
    machine.trusted.update(OPERATIONS)
    machine.tokens.update({"java/lang/StringBuilder": list, "java/util/Random": lambda: None})
    machine.lookups = []
    return machine


def paths(machine, entry=ENTRY, args=()):
    """Run the entry method along every side of each branch its values leave open."""
    machine.start(*entry, list(args))
    done, todo = [], [machine]
    while todo:
        m = todo.pop()
        try:
            event = m.run()
        except Thrown as thrown:
            done.append(("throws", thrown.cls, thrown.site, m))
            continue
        if event[0] == "return":
            done.append(("returns", event[1], None, m))
            continue
        if event[0] != "fork" or event[1][0] != "opaque":
            raise Refuse(f"{entry[1]}: stopped at {event[:2]}")
        (target, fall), operands = event[2], event[3]
        for pc in (target, fall):
            side = m.clone()
            side.take(operands, pc)
            todo.append(side)
    return done


def describe(machine, value, depth=2):
    """The classes a value's fields hold: what a later call can depend on."""
    if isinstance(value, Obj):
        cls = machine.deployment.find(value.cls)
        out = {"class": value.cls, "sha256": cls.sha256, "origin": cls.origin}
        if depth:
            out["fields"] = {k: describe(machine, v, depth - 1) for k, v in sorted(value.fields.items())}
        return out
    if isinstance(value, Str):
        return {"string": value.text}
    if isinstance(value, Arr):
        return {"array": value.kind, "length": len(value.cells)}
    if isinstance(value, J):
        return {"long": value.v if type(value.v) is int else "unknown"}
    return value if value is None or type(value) is int else {"unknown": type(value).__name__}


def derive(deployment, words=None):
    """The warm premise: each returning path's state, and why the others did not return."""
    machine = machine_for(deployment, words)
    found = paths(machine)
    returning = [p for p in found if p[0] == "returns"]
    record = {"entry": ".".join(ENTRY[:2]) + ENTRY[2], "environment": ENVIRONMENT,
              "paths": [{"outcome": p[0], "class": p[1] if p[0] == "throws" else None, "site": p[2]} for p in found],
              "lookups": machine.lookups, "states": []}
    for _, value, _, m in returning:
        if not isinstance(value, Obj) or m.statics.get((FACTORY, "JAVA_SAFE_INSTANCE")) is not value:
            raise Refuse("safeInstance returned a value other than its stored singleton")
        record["states"].append({"singleton": describe(m, value), "initialised": sorted(
            c for c in m.ready if not m.deployment.find(c).origin.startswith("jdk:"))})
    if any(s != record["states"][0] for s in record["states"][1:]):
        raise Refuse("the returning paths of safeInstance leave different singletons")
    return record, [p[3] for p in returning]
