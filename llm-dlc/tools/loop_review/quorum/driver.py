"""Fault injection on a disposable replicated journal. Run through loop.py rehearse-inbox."""
from base64 import b64decode, b64encode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import statistics
import subprocess
import sys
import time

import immutable
import ownership
import peers
from loop_review import digest, encode, native, outbox
from partition import Partition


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
        position, previous, raw = event
        print("APPEND", position - 1, previous, digest(raw), b64encode(raw).decode(),
              file=self.process.stdin, flush=True)

    def read(self, after=0, head=None):
        events = []
        end = self.stream(after, head, events.append)
        return events, end

    def stream(self, after, head, accept):
        print(f"READ {after} {head}" if after else "READ", file=self.process.stdin, flush=True)
        position = after
        while True:
            line = self.line()
            if line.startswith("END "):
                _, count, pin = line.split()
                require(count == str(position), "incomplete journal read")
                return position, pin
            require(line.startswith("EVENT "), f"unexpected journal read · {line}")
            accept(b64decode(line[6:], validate=True))
            position += 1


def address(peer):
    require(peer in peers.IDS, "unknown rehearsal peer")
    return f"127.0.0.1:{2180 + peer}"


WRITER = Path("supervisor")


@contextmanager
def connect(endpoint, header, role=None, *, refusal=None):
    args = [] if role is None else [role]
    with open("client.log", "ab") as log, subprocess.Popen(
            peers.java + ["Journal", endpoint, header, *args], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=log, text=True) as process:
        try:
            connection = Client(process)
            require(connection.line() == (refusal or "READY"), "unexpected journal registration")
            yield connection
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


def supervise(header, sender, receiver, cut):
    """One supervisor process. Its sole persistent input is the local record."""
    peers.require_isolation()
    with os.fdopen(int(sender), "w") as send, os.fdopen(int(receiver)) as receive:
        def observe():
            print("OWNER", file=send, flush=True)
            return grant(receive.readline(), "OWNER")

        def swap(previous, requested):
            if cut == "prepared":
                os._exit(73)
            print("ACQUIRE", *previous, requested[1], file=send, flush=True)
            if cut == "sent":
                os._exit(73)  # Leave the reply on the connection.
            return grant(receive.readline(), "GRANTED")

        source, applied = ownership.acquire(WRITER, header, observe, swap)
        print(json.dumps([source, applied]))


def grant(line, kind):
    status, version, stamp = line.split()
    require(status == kind and version.isascii() and version.isdecimal() and str(int(version)) == version
            and len(stamp) == 64 and all(c in "0123456789abcdef" for c in stamp),
            "unexpected ownership reply")
    return int(version), stamp


def handoff(session, header, cut="complete"):
    # Keep the connection alive even if its supervisor disappears.
    pipes = session.process.stdin.fileno(), session.process.stdout.fileno()
    command = [sys.executable, "-BS", __file__, "supervise", header, *map(str, pipes), cut]
    result = subprocess.run(command, pass_fds=pipes, stdout=subprocess.PIPE, timeout=12)
    if cut != "complete":
        require(result.returncode == 73, "supervisor failed outside requested cut")
        return
    result.check_returncode()
    session.source, session.grant = json.loads(result.stdout)


@contextmanager
def client(nodes, peer=None, *, writer=False):
    endpoint = nodes.addresses if peer is None else address(peer)
    with connect(endpoint, nodes.header, "writer" if writer else None) as session:
        if writer:
            handoff(session, nodes.header)
        yield session


def observed(session):
    print("OWNER", file=session.process.stdin, flush=True)
    return grant(session.line(), "OWNER")


def refuse(session, previous, successor, expected):
    print("ACQUIRE", *previous, successor, file=session.process.stdin, flush=True)
    require(session.line() == expected, "unexpected grant on an ineligible connection or predecessor")


def interrupt_supervisors(prior, uncertain, header, endpoint):
    with connect(endpoint, header, "writer") as delayed:
        handoff(delayed, header, "prepared")
        saved = (WRITER / "owner").read_bytes()
        previous = observed(prior)
        require(previous == tuple(prior.grant), "unsent transfer changed ownership")
        handoff(uncertain, header, "sent")
        # The second supervisor has exited. Only the test harness reads
        # its reply. Recovery must not be told who won the race.
        applied = grant(uncertain.line(), "GRANTED")
        require(saved == (WRITER / "owner").read_bytes(), "retry replaced the prepared transfer")
        require(observed(prior) == applied, "unacknowledged grant absent")
        refuse(delayed, previous, applied[1], "FENCED")
        refuse(prior, applied, previous[1], "READ_ONLY")
    # The right version on the wrong lineage still cannot take over.
    with connect(endpoint, header, "writer") as foreign:
        refuse(foreign, (-1, applied[1]), previous[1], "CONFLICT")
        refuse(foreign, (applied[0], previous[1]), applied[1], "FENCED")
    return applied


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


def stop_at_link(pending, *, linked):
    # Process-local hook in a disposable worker. Leave the staging file
    # on either side of the link that makes the last effect visible.
    target = pending[-1]["effect"]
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


def interrupted_worker(state, through, *, linked):
    # Project before forking. The child never enters the shared library.
    pending = state.pending[:through]
    pid = os.fork()
    if pid == 0:
        stop_at_link(pending, linked=linked)
    require(os.waitpid(pid, 0)[1] == 73 << 8, "unexpected worker exit")


def replacement(plan, pin, peer, *, interrupt):
    """A fresh interpreter has no copy of the old writer or its pending list."""
    peers.require_isolation()
    header = digest(outbox.header(plan))
    start = time.monotonic()
    with connect(address(peer), header) as session:
        state = Partition.restart(plan, session.stream, inventory,
                                  checkpoint=Path("pending.itl").read_bytes(), pin=pin)
    # No other writer runs during repair. Do not publish against a newer
    # position even if the intervening frames are individually valid.
    require(digest(state.checkpoint()) == pin, "delivery advanced before repair")
    if interrupt:
        missing = state.missing(inventory())
        if missing:
            stop_at_link(missing[:1], linked=True)
        os._exit(73)  # All visible, still no acknowledgement.
    ready = elapsed(start)
    fresh, observed = repair(state)
    print(json.dumps([ready, fresh, observed]))


def refresh(connection, state, measurements, attempted=None):
    count, head = state.position
    events, end = connection.read(count, head)
    found = state.resolve(attempted, events, end, inventory())
    measurements["fencedReads"] += 1
    measurements["suffixRecords"] += len(events)
    measurements["prefixRecordsSkipped"] += count
    return found


def audit(connection, plan, expected):
    # The independent reader regenerates every expected frame from the
    # reviewed plan. Check the peers against it while streaming the export.
    path = Path("delivery.itl")
    with Path("audit.itl").open("w+b") as copy:
        copy.write(outbox.header(plan))

        def stream(after, head, accept):
            def record(raw):
                accept(raw)
                copy.write(raw)
            end = connection.stream(after, head, record)
            require(end == expected, "wrong head on cold restart")
            return end

        recovered = Partition.restart(plan, stream, inventory)
        packet = recovered.packet(inventory())
        copy.seek(0)
        outbox.check_frames(copy, plan, packet["events"])
    if path.exists():
        with path.open("rb") as previous:
            outbox.check_frames(previous, plan, packet["events"])
    elif recovered.done == len(plan["requests"]):
        Path("audit.itl").rename(path)
    return recovered


def retry(connection, state, event, measurements):
    # The original write may commit between the empty read and this
    # retry. Reconcile the fenced bytes in either case before advancing.
    connection.append(event)
    reply = connection.line()
    require(reply in (f"COMMITTED {event.position}", f"DUPLICATE {event.position}"), "retry was not confirmed")
    require(refresh(connection, state, measurements, event), "retry missing from the fenced read")
    return reply


def commit(connection, state, observed=None):
    event = state.proposal(observed)
    connection.append(event)
    require(connection.line() == f"COMMITTED {event.position}", "expected a fresh quorum commit")
    state.confirm(event)


def deliver(connection, state):
    start = time.monotonic()
    commit(connection, state)
    fresh, observed = publish(state.pending)
    require(len(fresh) == len(state.pending), "duplicate effect during ordinary delivery")
    commit(connection, state, observed)
    return elapsed(start)


def submit_isolated(nodes, leader, session, event):
    # A local append only establishes that the peer received this proposal.
    # It gives no authority to apply it.
    raw = event.frame
    directory = nodes.folders[leader] / "data/version-2"

    def logged():
        return any(raw in path.read_bytes() for path in directory.glob("log.*"))

    require(not logged(), "proposal already in an earlier transaction log")
    session.append(event)
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        if logged():
            return
        time.sleep(.002)
    raise RuntimeError("leader did not log the submitted write before the cut")


def lose_leader(nodes, leader, session, event):
    others = [i for i in nodes.running if i != leader]
    for i in others:
        peer = nodes.running[i]
        peer.send_signal(signal.SIGSTOP)
        require(os.WIFSTOPPED(os.waitpid(peer.pid, os.WUNTRACED)[1]), "peer failed to pause")
    submit_isolated(nodes, leader, session, event)
    nodes.kill(leader)
    # A resumed follower could still drain a proposal queued on its socket.
    # Restart both instead. Neither can have persisted the proposal.
    for i in others:
        nodes.kill(i)
        nodes.start(i)
    require(session.line() == "UNCERTAIN", "isolated leader confirmed the interrupted issue")


def rehearse(nodes, plan, cut):
    before = nodes.leader()
    measurements = dict(firstLeader=before, fencedReads=0, suffixRecords=0, prefixRecordsSkipped=0)
    times = []
    state = Partition(plan)
    with client(nodes, before, writer=True) as prior:
        for _ in range(cut // plan["batch"]):
            times.append(deliver(prior, state))
        next_event = state.proposal()
        with connect(address(before), nodes.header, "writer") as uncertain:
            lost = interrupt_supervisors(prior, uncertain, nodes.header, address(before))
            start = time.monotonic()
            with client(nodes, before, writer=True) as session:
                require(session.source == "LostReply" and session.grant[0] == lost[0] + 1,
                        "replacement adopted the unacknowledged grant")
                # Discard the writer. Recover the contested proposal from
                # the store after fencing both former connections.
                state = Partition.restart(plan, session.stream, inventory)
                proposed = state.proposal()
                require(proposed == next_event, "new writer proposed a different issue")
                next_event = proposed
                measurements.update(supervisorMs=elapsed(start), lostGeneration=lost[0],
                                    replacementGeneration=session.grant[0], fencedWriterAt=state.position[0])
                for old in (prior, uncertain):
                    require(old.read(*state.position) == ([], state.position), "handoff changed journal")
                    old.append(next_event)
                    require(old.line() == "FENCED", "retired writer committed at current position")
                require(session.read(*state.position) == ([], state.position), "fenced proposal became visible")
                start = time.monotonic()
                lose_leader(nodes, before, session, next_event)

    leader = nodes.leader()
    measurements.update(secondLeader=leader, electionMs=elapsed(start))
    with client(nodes, leader, writer=True) as session:
        require(not refresh(session, state, measurements, next_event), "isolated proposal survived")
        measurements.update(recoveredMs=elapsed(start))
        # Now lose the reply after the write commits. Observe it from the
        # other peer through a fence before killing the leader again.
        nodes.start(before)
        nodes.leader()
        with client(nodes, before) as witness:
            # Another reader saw no new record. Retain that cut to
            # exercise a retry which loses the race to the first write.
            lagging = Partition.restart(plan, witness.stream, inventory)
            delayed = lagging.proposal()
            require(delayed == next_event, "restart proposed different bytes")
            witness.append(next_event)
            require(witness.line() == "READ_ONLY", "reader could append")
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
    with client(nodes, leader, writer=True) as session:
        refresh(session, state, measurements)
        measurements.update(lostReplyMs=elapsed(start))
        response = retry(session, lagging, delayed, measurements)
        require(response == f"DUPLICATE {next_event.position}", "lost duplicate detection")
        require(lagging.position == state.position and lagging.pending == state.pending, "retried view diverged")
        session.append(next_event._replace(frame=next_event.frame + b"!"))
        require(session.line() == "CONFLICT", "accepted a competing writer at the same position")
        # Even at the current version, a writer on a different history
        # cannot append. An empty read must check its predecessor too.
        count, _ = state.position
        session.append(next_event._replace(position=count + 1, previous="0" * 64))
        require(session.line() == "CONFLICT", "accepted a different predecessor")
        print("READ", count, "0" * 64, file=session.process.stdin, flush=True)
        require(session.line() == "CONFLICT", "accepted a different read boundary")

        checkpoint = state.checkpoint()
        pin = digest(checkpoint)
        immutable.publish(Path("pending.itl"), checkpoint)
        measurements.update(checkpointPosition=count, checkpointBytes=len(checkpoint), checkpointSha256=pin)
        through = cut - state.done + 1
        interrupted_worker(state, through, linked=False)
        refresh(session, state, measurements)
        require(len(inventory()) == cut, "worker published before the cut")
        interrupted_worker(state, through, linked=True)
        refresh(session, state, measurements)
        outputs = inventory()
        Path("interrupted.json").write_bytes(encode(state.packet(outputs)) + b"\n")
        # Neither new process inherits the owner's view of missing work.
        # The test harness retains the pin and keeps the writer idle.
        driver = [sys.executable, "-BS", __file__]
        args = [pin, str(leader)]
        interrupted = subprocess.run([*driver, "interrupt", *args], timeout=12)
        require(interrupted.returncode == 73, "unexpected exit during repair")
        repaired = inventory()
        expected = state.pending[through:]
        require(repaired == outputs | dict(outbox.items(expected[:1])), "wrong first repair")
        Path("repair.json").write_bytes(encode(state.packet(repaired)) + b"\n")

        reply = subprocess.check_output([*driver, "replace", *args], timeout=12)
        ready, fresh, observed = json.loads(reply)
        require(fresh == [r["effect"] for r in expected[1:]], "wrong effects after second restart")
        require(not state.missing(inventory()), "replacement left missing effects")
        target = state.pending[through - 1]
        measurements.update(effect=target["effect"], cutJob=target["job"], reused=through, created=len(expected),
                            firstRepair=len(repaired) - len(outputs), secondRepair=len(fresh), replacementMs=ready)
        # Take the other follower away. No acknowledgement may be observed with a lone leader.
        follower, = set(nodes.running) - {leader}
        nodes.kill(follower)
        start = time.monotonic()
        ack = state.proposal(observed)
        submit_isolated(nodes, leader, session, ack)
        require(session.line() == "UNCERTAIN", "write succeeded after loss of the majority")
        measurements["pausedMs"] = elapsed(start)

    start = time.monotonic()
    nodes.start(before)
    nodes.leader()
    with client(nodes, writer=True) as session:
        # Loss of quorum precludes success at the caller. The outstanding
        # transaction can still commit when a majority forms again.
        measurements["uncertainAckFound"] = refresh(session, state, measurements, ack)
        if state.pending:
            outputs = inventory()
            require(not state.missing(outputs), "lost output during majority recovery")
            retry(session, state, ack, measurements)
        measurements.update(restoredMs=elapsed(start))
        # The uncertain acknowledgement is now settled. Drop the active
        # writer and recover the same state from the earlier issue and
        # the one committed successor before proposing any more work.
        expected = state.checkpoint()
        del state
        start = time.monotonic()
        state = Partition.restart(plan, session.stream, inventory,
                                  checkpoint=Path("pending.itl").read_bytes(), pin=pin)
        measurements.update(catchUpMs=elapsed(start), catchUpRecords=state.position[0] - count)
        require(state.checkpoint() == expected and state.position[0] == count + 1,
                "checkpoint restart differs after acknowledgement")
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
    with connect(nodes.addresses, "0" * 64, "writer", refusal="CONFLICT"):
        pass
    with connect(nodes.addresses, nodes.header, nodes.initial, refusal="FENCED"):
        pass
    for peer in peers.IDS:
        with client(nodes, peer, writer=peer == peers.IDS[0]) as session:
            recovered = audit(session, plan, state.position)
            if peer == peers.IDS[0]:
                measurements["writerGeneration"] = session.grant[0]
                # An identical first record cannot be retried on another registration.
                first = Partition(plan).proposal()
                session.append(first._replace(previous="0" * 64))
                require(session.line() == "CONFLICT", "first retry bypassed the original header")
    measurements.update(restartMs=elapsed(start),
                        ordinaryBatches=len(times), ordinaryMs=round(sum(times), 2))
    if times:
        measurements.update(medianBatchMs=statistics.median(times), p95BatchMs=sorted(times)[int(.95 * len(times))])
    return recovered.packet(inventory()), measurements


def rebuild(nodes, plan, backup):
    """Recreate only the private, deterministic files whose digests the backup reports."""
    start = time.monotonic()
    with client(nodes, writer=True) as session:
        state = Partition(plan)
        require(session.read() == ([], state.position), "recovery requires an empty journal")
        observed = None
        for _ in backup["events"]:
            commit(session, state, observed)
            if state.pending:
                chosen = [r for r in state.pending if r["effect"] in backup["outputs"]]
                created, observed = publish(chosen)
                require(len(created) == len(chosen), "duplicate backup output")
            else:
                observed = None
        state = audit(session, plan, state.position)
        require(encode(state.packet(inventory())) == encode(backup), "backup restoration differs")
        metrics = dict(restoredMs=elapsed(start), restoredEvents=state.position[0], restoredOutputs=len(inventory()))
        if state.pending:
            created, observed = repair(state)
            metrics.update(reused=len(observed) - len(created), created=len(created))
            commit(session, state, observed)
        while state.done < len(plan["requests"]):
            deliver(session, state)
        state = audit(session, plan, state.position)
        return state.packet(inventory()), dict(metrics, completedMs=elapsed(start))


def main():
    if len(sys.argv) == 6 and sys.argv[1] == "supervise":
        supervise(*sys.argv[2:])
        return
    plan = json.loads(Path("plan.json").read_bytes())
    if len(sys.argv) == 4 and sys.argv[1] in ("interrupt", "replace"):
        replacement(plan, sys.argv[2], int(sys.argv[3]), interrupt=sys.argv[1] == "interrupt")
        return
    changed = [i for i, r in enumerate(plan["requests"]) if r["before"] != r["flagged"]]
    cut = changed[0] if changed else len(plan["requests"]) // 2
    Path("inbox").mkdir()
    with peers.cluster() as nodes:
        nodes.header = Partition(plan).position[1]
        nodes.initial = ownership.install(WRITER, nodes.header)
        with connect(nodes.addresses, nodes.header, nodes.initial) as registration:
            require(observed(registration) == (0, nodes.initial), "unexpected initial writer")
            refuse(registration, (0, nodes.initial), nodes.header, "READ_ONLY")
        if Path("backup.json").exists():
            packet, measurements = rebuild(nodes, plan, json.loads(Path("backup.json").read_bytes()))
        else:
            packet, measurements = rehearse(nodes, plan, cut)
    Path("journal.json").write_bytes(encode(packet) + b"\n")
    raw = Path("delivery.itl").read_bytes()
    measurements.update(frameBytes=len(raw), frameSha256=digest(raw), engineHead=raw[-64:].decode("ascii"))
    measurements["engine"] = "rust" if native.library() else "python"
    print(json.dumps(measurements, indent=2))


if __name__ == "__main__":
    main()
