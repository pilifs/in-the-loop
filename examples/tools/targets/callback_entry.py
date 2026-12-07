"""Bind a null-guarded interface call and its compiler bridge on an exact, linked deployment."""
from dataclasses import dataclass
import hashlib

from targets import change_inventory, frame_transfer, runtime_jar


PUBLIC, STATIC, SYNCHRONIZED = 0x0001, 0x0008, 0x0020
BRIDGE, NATIVE, INTERFACE, ABSTRACT = 0x0040, 0x0100, 0x0200, 0x0400


@dataclass(frozen=True)
class Delivery:
    caller: tuple
    saved_local: int
    null_path: tuple
    call_path: tuple
    bridge: tuple
    bridge_path: tuple
    target: tuple
    class_digests: dict

    def endpoint(self, frame, owner, pool_identities):
        """Project one prepared invocation up to normal return or entry into the typed callback."""
        if (not isinstance(pool_identities, frozenset) or not pool_identities
                or any(not isinstance(i, str) or not i for i in pool_identities)):
            raise ValueError("bind a finite set of exact runtime pool identities")
        if (type(frame.pc) is not int or frame.pc != self.null_path[0] or frame.stack or len(frame.locals) <= self.saved_local
                or not isinstance(owner, frame_transfer.Ref) or owner.installation is not None
                or not isinstance(owner.identity, str) or not owner.identity
                or frame.locals[0] != owner or owner.identity in pool_identities):
            raise ValueError("the initiating receiver, stack or saved local differs at the guard")
        saved = frame.locals[self.saved_local]
        if saved is None:
            return {"outcome": "normal return", "entries": 0}
        if (not isinstance(saved, frame_transfer.Ref) or saved.identity not in pool_identities
                or not isinstance(saved.installation, str) or not saved.installation):
            raise ValueError("the saved local lacks a bound pool identity or installation")
        return {"outcome": "typed callback entry", "entries": 1, "pc": 0,
                "receiver": saved.identity, "installation": saved.installation, "argument": owner.identity}


def concrete_method(data, name, descriptor):
    pool, methods, _ = runtime_jar._declarations(data, with_code=True)
    method = methods.get((name, descriptor))
    owner = runtime_jar.this_class(data)
    if method is None:
        raise ValueError(f"no exact declaration of {owner}.{name}{descriptor}")
    flags, body, handlers = method
    if not flags & PUBLIC or flags & (STATIC | SYNCHRONIZED | NATIVE | ABSTRACT) or not body:
        raise ValueError(f"{owner}.{name}{descriptor} needs a public, concrete, unsynchronized instance method")
    return pool, flags, body, handlers


def expect_path(body, entry, ops, method):
    sites = [(pc, op) for pc, op in change_inventory.instructions(body) if pc >= entry]
    for index, expected in enumerate(ops):
        if index >= len(sites):
            raise ValueError(f"{method} ends before its registered path")
        pc, op = sites[index]
        if op != expected or (index == 0 and pc != entry):
            raise ValueError(f"unsupported {method} instruction at PC {pc}")
    if len(sites) != len(ops):
        raise ValueError(f"unexpected {method} continuation at PC {sites[len(ops)][0]}")
    return tuple(pc for pc, _ in sites)


def bind(classes, *, owner, interface, implementation, argument, method, descriptor,
         entry, saved_local, callback):
    """Check the branch, selected interface implementation and forwarding bridge from original class bytes.

    The caller must establish these exact runtime classes in one loader, successful linkage, sufficient
    frame space, and a non-null exact owner. The typed callee body is outside the interval.
    """
    names = (owner, interface, implementation, argument)
    if (len(set(names)) != len(names)
            or any(n not in classes or runtime_jar.this_class(classes[n]) != n for n in names)):
        raise ValueError("each registered type needs its own class bytes")
    owner_class, api, pool_class, parameter = (classes[n] for n in names)
    if (runtime_jar.class_flags(owner_class) & (ABSTRACT | INTERFACE)
            or runtime_jar.class_flags(pool_class) & (ABSTRACT | INTERFACE)
            or not runtime_jar.class_flags(api) & INTERFACE or not runtime_jar.class_flags(parameter) & INTERFACE
            or interface not in runtime_jar.interfaces(pool_class) or argument not in runtime_jar.interfaces(owner_class)):
        raise ValueError("the exact pool and initiating receiver must directly implement the registered interfaces")
    erased = "(L" + argument + ";)V"
    typed = "(L" + owner + ";)V"
    api_flags = runtime_jar.method_flags(api, callback, erased)
    if api_flags is None or not api_flags & PUBLIC or api_flags & STATIC:
        raise ValueError("the callback interface lacks the public instance declaration")
    if type(saved_local) is not int or not 1 <= saved_local <= 3 or type(entry) is not int or entry < 0:
        raise ValueError("the guard needs a bound PC and a private reference local from 1 through 3")
    if not descriptor.endswith(")V"):
        raise ValueError("the guarded caller must return void")
    _, _, body, handlers = concrete_method(owner_class, method, descriptor)
    bridge_pool, bridge_flags, forward, bridge_handlers = concrete_method(pool_class, callback, erased)
    if handlers or bridge_handlers or not bridge_flags & BRIDGE:
        raise ValueError("the guarded caller and forwarding bridge need handler-free paths and an actual bridge")
    load = 0x2a + saved_local
    caller = expect_path(body, entry, (load, 0xc6, load, 0x2a, 0xb9, 0xb1), method)
    guard, invoke, ret = caller[1], caller[4], caller[5]
    null_target = guard + int.from_bytes(body[guard+1:guard+3], "big", signed=True)
    if null_target != ret:
        raise ValueError(f"null branch at {method} PC {guard} must go directly to the return")
    site = frame_transfer.instruction(owner_class, method, descriptor, invoke)
    if site.member != (interface, callback, erased) or body[invoke+3:invoke+5] != bytes((2, 0)):
        raise ValueError(f"unbound interface receiver, argument or descriptor at {method} PC {invoke}")
    bridge = expect_path(forward, 0, (0x2a, 0x2b, 0xc0, 0xb6, 0xb1), callback + erased)
    cast_index = int.from_bytes(forward[bridge[2]+1:bridge[2]+3], "big")
    if bridge_pool[cast_index][0] != 7 or runtime_jar._class_name(bridge_pool, cast_index) != owner:
        raise ValueError(f"unbound argument cast at {callback}{erased} PC {bridge[2]}")
    target = (implementation, callback, typed)
    if frame_transfer.instruction(pool_class, callback, erased, bridge[3]).member != target:
        raise ValueError(f"unbound typed target at {callback}{erased} PC {bridge[3]}")
    concrete_method(pool_class, callback, typed)
    return Delivery((owner, method, descriptor), saved_local, (caller[0], guard, ret), caller[:5],
                    (implementation, callback, erased), bridge[:4], target,
                    {n: hashlib.sha256(classes[n]).hexdigest() for n in names})
