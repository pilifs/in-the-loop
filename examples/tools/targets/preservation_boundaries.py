"""Select external readbacks from a changed public operation or a virtual self-call on its concrete receiver."""
from targets import entry_discovery, jvm_inspect as runtime_jar
from targets.change_inventory import digest, entry_name, instructions

POLICY = "original external boundary/v1"


def reachable(view, public_entry):
    owner, name, desc = runtime_jar.parse_target(public_entry)
    owner = runtime_jar.internal(owner)
    def look(internal):
        winner = view.winners.get(internal) if internal not in view.unreadable else None
        return winner[1].data if winner else None
    declaring = runtime_jar.resolve_method(owner, name, desc, look)
    if declaring is None:
        return {}
    declaration = look(declaring)
    pool, methods, _ = runtime_jar._declarations(declaration, with_code=True)
    flags, body, _ = methods[name, desc]
    if not flags & 1 or not body:
        return {}
    found = {(declaring,name,desc)}
    decoded = list(instructions(body))
    # Resolve an inherited public method's no-argument virtual call on this very receiver.
    for (_, previous), (pc, op) in zip(decoded, decoded[1:]):
        if previous != 0x2a or op != 0xb6:
            continue
        ref = int.from_bytes(body[pc+1:pc+3], "big")
        _, method, signature = runtime_jar._member_ref(pool,pool[ref][1])
        if signature.startswith("()"):
            target = runtime_jar.resolve_method(owner,method,signature,look)
            if target:
                found.add((target,method,signature))
    records = {}
    for member in sorted(found):
        definition = view.winners[member[0]][1]
        cp, methods, _ = runtime_jar._declarations(definition.data,with_code=True)
        _, bytecode, handlers = methods[member[1:]]
        calls = []
        for pc, op in instructions(bytecode or b""):
            if 0xb6 <= op <= 0xb9:
                index = int.from_bytes(bytecode[pc+1:pc+3],"big")
                target = runtime_jar._member_ref(cp,cp[index][1])
                calls.append({"pc":pc,"entry":entry_name(target)})
        records[entry_name(member)] = {"calls":calls,"handlers":handlers,
            "methodDigest":entry_discovery.fingerprints(definition)[member[1:]][0],"classSha256":definition.sha}
    return records


def nominate(views, entries):
    rows = []
    for entry in sorted(set(entries)):
        if "#" not in entry:
            continue
        sides = {s:reachable(v,entry) for s,v in views.items()}
        for member in sorted(sides["old"].keys() & sides["new"].keys()):
            records = {s:r[member] for s,r in sides.items()}
            if records["old"]["methodDigest"] == records["new"]["methodDigest"]:
                continue
            calls = [c["entry"] for r in records.values() for c in r["calls"]]
            writes = any(c.startswith(("java.sql.Statement#executeUpdate","java.sql.PreparedStatement#executeUpdate",
                                       "java.sql.Statement#executeBatch")) for c in calls)
            transaction = any(c.startswith(("java.sql.Connection#commit(","java.sql.Connection#rollback(")) for c in calls)
            if writes and transaction:
                observable = "durable rows and subsequent legal operation"
                site = lambda c:c["entry"].startswith(("java.sql.Connection#","java.sql.Statement#","java.sql.PreparedStatement#"))
                oracle = "read the committed rows from a separate physical connection after each transaction outcome"
                control = "ordinary committed update on the same isolated database engine"
            elif any(c.startswith("org.springframework.kafka.core.KafkaTemplate#send(") for c in calls):
                observable = "attempted sends in call order with topic and payload"
                site = lambda c:c["entry"].startswith("org.springframework.kafka.core.KafkaTemplate#send(")
                oracle = "record each call at the sending boundary with its arguments"
                control = "ordinary input through the same boundary recorder"
            else:
                continue
            rows.append({"id":digest([POLICY,entry,member,observable]),"method":member,"observation":observable,
                         "oracle":oracle,"publicEntries":[entry],"registeredEntries":[entry],
                         "sites":{s:[c for c in r["calls"] if site(c)] for s,r in records.items()},
                         "classes":{s:r["classSha256"] for s,r in records.items()},"costRank":1,"control":control,
                         "status":"candidate","firstBlocker":"bind the external readback to the original public history"})
    return rows


def extend(views, entries, ranked):
    boundaries = nominate(views,entries)
    if not boundaries:
        return ranked
    rows = boundaries + [dict(r) for r in ranked["candidates"]]
    selected = 0
    for row in rows:
        row["selected"] = bool(row["publicEntries"]) and selected < ranked["budget"]
        selected += int(row["selected"])
        row["reason"] = ("changed operation on an admitted public path" if row["selected"] else
                         "additional-obligation budget exhausted" if row["publicEntries"] else "no public invocation path")
    return {**ranked,"externalPolicy":POLICY,"candidates":rows}
