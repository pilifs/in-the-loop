"""Fault injection on a disposable replicated journal. Run through loop.py rehearse-inbox."""
from base64 import b64decode, b64encode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import statistics
import subprocess
import time

import immutable
import peers
from loop_review import digest, encode, native, outbox


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def elapsed(start):
    return round((time.monotonic() - start) * 1000, 2)


class Client:
    def __init__(self, process):
        self.process = process

    def line(self):
        line = self.process.stdout.readline()
        require(line, "ZooKeeper client stopped without a response")
        return line.rstrip()

    def append(self, event):
        raw = encode(event)
        print("APPEND", event["position"] - 1, event["previous"], digest(raw), b64encode(raw).decode(),
              file=self.process.stdin, flush=True)

    def read(self, after=0, head=None):
        print(f"READ {after} {head}" if after else "READ", file=self.process.stdin, flush=True)
        events = []
        while True:
            line = self.line()
            if line.startswith("END "):
                _, count, pin = line.split()
                require(count == str(after + len(events)), "incomplete journal read")
                return events, (int(count), pin)
            require(line.startswith("EVENT "), f"unexpected journal read · {line}")
            raw = b64decode(line[6:], validate=True)
            event = json.loads(raw)
            require(encode(event) == raw, "journal bytes differ")
            events.append(event)


@contextmanager
def client(nodes, peer=None):
    with open("client.log", "ab") as log, subprocess.Popen(
            peers.java + ["Journal", nodes.addresses if peer is None else f"127.0.0.1:{2180 + peer}",
                          nodes.header], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=log, text=True) as process:
        try:
            connection = Client(process)
            require(connection.line() == "READY", "client could not establish a write fence")
            yield connection
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


def inventory():
    # immutable.publish reserves this prefix for its unpublished staging links.
    return {p.name: digest(p.read_bytes()) for p in Path("inbox").iterdir() if not p.name.startswith(".partial-")}


def publish(requests):
    created, observed = [], {}
    for request in requests:
        effect = request["effect"]
        path = Path("inbox", effect)
        if immutable.publish(path, encode(request) + b"\n"):
            created.append(effect)
        observed[effect] = digest(path.read_bytes())
    return created, observed


def repair(state):
    # A worker may have died immediately after linking a file, even the
    # last one. Sync the directory even if no new link was necessary.
    missing = state.missing(inventory())
    created, _ = publish(missing)
    directory = os.open("inbox", os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    outputs = inventory()
    require(not state.missing(outputs), "unrestored pending output")
    return created, {r["effect"]: outputs[r["effect"]] for r in state.pending}


def interrupted_worker(state, through, *, linked):
    # Project before forking. The child never enters the shared library.
    pending = state.pending[:through]
    target = pending[-1]["effect"]
    pid = os.fork()
    if pid == 0:
        # Exit inside immutable.publish, leaving a complete staging file on
        # either side of the link that makes the last effect visible.
        original = os.link

        def link(src, dest):
            if Path(dest).name != target:
                return original(src, dest)
            if linked:
                original(src, dest)
            os._exit(73)

        os.link = link
        publish(pending)
        os._exit(74)
    require(os.waitpid(pid, 0)[1] == 73 << 8, "unexpected worker exit")


def refresh(connection, state, measurements, attempted=None):
    count, head = state.position
    events, end = connection.read(count, head)
    found = state.resolve(attempted, events, end, inventory())
    measurements["fencedReads"] += 1
    measurements["suffixRecords"] += len(events)
    measurements["prefixRecordsSkipped"] += count
    return found


def audit(connection, plan, expected):
    # After a cold restart read everything, also checking independently
    # against the source implementation before returning any packet.
    events, end = connection.read()
    recovered = outbox.Journal(plan, events)
    require(recovered.position == end, "wrong head on cold restart")
    require(encode(events) == encode(expected), "recovered journal differs")
    visible = inventory()
    observed = recovered.packet(visible)
    reference = outbox.Journal(plan, events, reference=True).packet(visible)
    require(encode(observed) == encode(reference), "recovery differs from offline replay")
    return recovered


def commit(connection, state, observed=None):
    event = state.proposal(observed)
    connection.append(event)
    require(connection.line() == f"COMMITTED {event['position']}", "expected a fresh quorum commit")
    state.apply(event)


def deliver(connection, state):
    start = time.monotonic()
    commit(connection, state)
    fresh, observed = publish(state.pending)
    require(len(fresh) == len(state.pending), "duplicate effect during ordinary delivery")
    commit(connection, state, observed)
    return elapsed(start)


def until_logged(nodes, leader, event):
    # A local append only establishes that the peer received this proposal.
    # It gives no authority to apply it.
    raw = encode(event)
    directory = nodes.folders[leader] / "data/version-2"
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        if any(raw in path.read_bytes() for path in directory.glob("log.*")):
            return
        time.sleep(.002)
    raise RuntimeError("leader did not log the submitted write before the cut")


def lose_leader(nodes, leader, session, event):
    others = [i for i in nodes.running if i != leader]
    for i in others:
        peer = nodes.running[i]
        peer.send_signal(signal.SIGSTOP)
        require(os.WIFSTOPPED(os.waitpid(peer.pid, os.WUNTRACED)[1]), "peer failed to pause")
    session.append(event)
    until_logged(nodes, leader, event)
    nodes.kill(leader)
    # A resumed follower could still drain a proposal queued on its socket.
    # Restart both instead. Neither can have persisted the proposal.
    for i in others:
        nodes.kill(i)
        nodes.start(i)


def rehearse(nodes, plan, cut):
    before = nodes.leader()
    measurements = dict(firstLeader=before, fencedReads=0, suffixRecords=0, prefixRecordsSkipped=0)
    times = []
    state = outbox.Journal(plan)
    with client(nodes, before) as session:
        for _ in range(cut // plan["batch"]):
            times.append(deliver(session, state))
        next_event = state.proposal()
        start = time.monotonic()
        lose_leader(nodes, before, session, next_event)

    leader = nodes.leader()
    measurements.update(secondLeader=leader, electionMs=elapsed(start))
    with client(nodes, leader) as session:
        require(not refresh(session, state, measurements, next_event), "isolated proposal survived")
        measurements.update(recoveredMs=elapsed(start))
        # Now lose the reply after the write commits. Observe it from the
        # other peer through a fence before killing the leader again.
        nodes.start(before)
        nodes.leader()
        with client(nodes, before) as witness:
            session.append(next_event)
            deadline = time.monotonic() + 3
            while True:
                if refresh(witness, state, measurements, next_event):
                    break
                require(time.monotonic() < deadline, "committed request never became visible")
        start = time.monotonic()
        nodes.kill(leader)

    before, leader = leader, nodes.leader()
    measurements.update(thirdLeader=leader)
    with client(nodes, leader) as session:
        refresh(session, state, measurements)
        measurements.update(lostReplyMs=elapsed(start))
        session.append(next_event)
        require(session.line() == f"DUPLICATE {next_event['position']}", "lost duplicate detection")
        session.append(dict(next_event, requests=[]))
        require(session.line() == "CONFLICT", "accepted a competing writer at the same position")
        # Even at the current version, a writer on a different history
        # cannot append. An empty read must check its predecessor too.
        count, _ = state.position
        session.append(dict(next_event, position=count + 1, previous="0" * 64))
        require(session.line() == "CONFLICT", "accepted a different predecessor")
        print("READ", count, "0" * 64, file=session.process.stdin, flush=True)
        require(session.line() == "CONFLICT", "accepted a different read boundary")

        through = cut - state.done + 1
        interrupted_worker(state, through, linked=False)
        refresh(session, state, measurements)
        require(len(inventory()) == cut, "worker published before the cut")
        interrupted_worker(state, through, linked=True)
        refresh(session, state, measurements)
        Path("interrupted.json").write_bytes(encode(state.packet(inventory())) + b"\n")
        fresh, observed = repair(state)
        require(fresh == [r["effect"] for r in state.pending[through:]], "wrong effects after worker restart")
        target = state.pending[through - 1]
        measurements.update(effect=target["effect"], cutJob=target["job"], reused=through, created=len(fresh))
        # Take the other follower away. No acknowledgement may be observed with a lone leader.
        follower, = set(nodes.running) - {leader}
        nodes.kill(follower)
        start = time.monotonic()
        ack = state.proposal(observed)
        session.append(ack)
        until_logged(nodes, leader, ack)
        require(session.line() == "UNCERTAIN", "write succeeded after loss of the majority")
        measurements["pausedMs"] = elapsed(start)

    start = time.monotonic()
    nodes.start(before)
    nodes.leader()
    with client(nodes) as session:
        # Loss of quorum precludes success at the caller. The outstanding
        # transaction can still commit when a majority forms again.
        measurements["uncertainAckFound"] = refresh(session, state, measurements, ack)
        if state.pending:
            outputs = inventory()
            require(not state.missing(outputs), "lost output during majority recovery")
            commit(session, state, {r["effect"]: outputs[r["effect"]] for r in state.pending})
        measurements.update(restoredMs=elapsed(start))
        nodes.start(follower)
        nodes.leader()
        while state.done < len(plan["requests"]):
            times.append(deliver(session, state))

    # Stop every process, then recover from disk including the peer that missed the write.
    for i in peers.IDS:
        nodes.kill(i)
    start = time.monotonic()
    for i in peers.IDS:
        nodes.start(i)
    nodes.leader()
    for peer in peers.IDS:
        with client(nodes, peer) as session:
            recovered = audit(session, plan, state.events)
    measurements.update(restartMs=elapsed(start), ordinaryBatches=len(times), ordinaryMs=round(sum(times), 2))
    if times:
        measurements.update(medianBatchMs=statistics.median(times), p95BatchMs=sorted(times)[int(.95 * len(times))])
    return recovered.packet(inventory()), measurements


def rebuild(nodes, plan, backup):
    """Recreate only the private, deterministic files whose digests the backup reports."""
    start = time.monotonic()
    with client(nodes) as session:
        state = outbox.Journal(plan)
        require(session.read() == ([], state.position), "recovery requires an empty journal")
        observed = None
        for event in backup["events"]:
            require(encode(state.proposal(observed)) == encode(event), "unexpected backup event")
            commit(session, state, observed)
            if state.pending:
                chosen = [r for r in state.pending if r["effect"] in backup["outputs"]]
                created, observed = publish(chosen)
                require(len(created) == len(chosen), "duplicate backup output")
            else:
                observed = None
        state = audit(session, plan, backup["events"])
        require(encode(state.packet(inventory())) == encode(backup), "backup restoration differs")
        metrics = dict(restoredMs=elapsed(start), restoredEvents=len(state.events), restoredOutputs=len(inventory()))
        if state.pending:
            created, observed = repair(state)
            metrics.update(reused=len(observed) - len(created), created=len(created))
            commit(session, state, observed)
        while state.done < len(plan["requests"]):
            deliver(session, state)
        state = audit(session, plan, state.events)
        return state.packet(inventory()), dict(metrics, completedMs=elapsed(start))


def main():
    plan = json.loads(Path("plan.json").read_bytes())
    changed = [i for i, r in enumerate(plan["requests"]) if r["before"] != r["flagged"]]
    cut = changed[0] if changed else len(plan["requests"]) // 2
    Path("inbox").mkdir()
    with peers.cluster() as nodes:
        nodes.header = outbox.Journal(plan).head
        if Path("backup.json").exists():
            packet, measurements = rebuild(nodes, plan, json.loads(Path("backup.json").read_bytes()))
        else:
            packet, measurements = rehearse(nodes, plan, cut)
    Path("journal.json").write_bytes(encode(packet) + b"\n")
    measurements["engine"] = "rust" if native.library() else "python"
    print(json.dumps(measurements, indent=2))


if __name__ == "__main__":
    main()
