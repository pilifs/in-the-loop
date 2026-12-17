"""Exercise an inbox fork on three private ZooKeeper peers. No access to the live inbox."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile

from .. import ROOT, bundle, digest, encode, files, native, outbox

HERE = Path(__file__).resolve().parent

KEY = "5d279b19f783d1296038e709b3d7497752cd7d381b8b2a4231eb595098fc2489"
JDK = "~/.sdkman/candidates/java/17.0.21.0+9-tem"
JARS = {"zookeeper-3.8.4", "zookeeper-jute-3.8.4", "metrics-core-4.1.12.1", "commons-io-2.14.0",
        "snappy-java-1.1.10.5", "slf4j-api-2.0.0", "slf4j-simple-2.0.0",
        *("netty-" + module + "-4.1.125.Final" for module in
          ("buffer", "codec", "common", "handler", "resolver", "transport", "transport-native-unix-common"))}


def dependencies(jdk, cache):
    import readiness

    receipt = json.loads((ROOT / f"verification/readiness/receipts/{KEY}.json").read_bytes())
    if receipt["state"] != "ready" or receipt["key"] != KEY:
        raise ValueError("expected the recorded ready dependency bundle")
    expected, = [row["sha256"] for row in readiness.reads_of(receipt["operation"]) if row["path"] == JDK]
    if readiness.read_digest(jdk)[0] != expected:
        raise ValueError("the JDK differs from its recorded tree")
    required = {name + ".jar" for name in JARS}
    jars = {}
    for row in receipt["bundle"]["files"]:
        rel = Path(row["path"])
        if rel.name not in required:
            continue
        path = (cache / rel).resolve()
        if (not path.is_relative_to(cache) or rel.name in jars or readiness.digest(path) != row["sha256"]):
            raise ValueError(f"unverified or ambiguous dependency {rel.name}")
        jars[rel.name] = path
    if len(jars) != len(JARS):
        raise ValueError("missing ZooKeeper dependencies")
    return jars


def exercise(plan, work, jdk, jars, backup):
    if backup is not None:
        (work / "backup.json").write_bytes(encode(backup))
    (work / "plan.json").write_bytes(encode(plan))
    box = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/work", "--setenv", "TMPDIR", "/work",
           "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
           "--dev", "/dev", "--proc", "/proc", "--bind", work, "/work", "--chdir", "/work",
           "--ro-bind", jdk, "/jdk"]
    for name, path in jars.items():
        box.extend(["--ro-bind", path, "/jars/" + name])
    for path in (HERE / "Journal.java", HERE / "peers.py", HERE / "driver.py", HERE / "partition.py",
                 HERE / "ownership.py",
                 ROOT / "jobs/immutable.py", ROOT / "llm-dlc/tools/loop_review/journal.py",
                 ROOT / "llm-dlc/tools/loop_review/native.py", ROOT / "llm-dlc/tools/loop_review/__init__.py",
                 ROOT / "llm-dlc/tools/loop_review/outbox.py"):
        dest = "loop_review/" + path.name if path.parent.name == "loop_review" else path.name
        box.extend(["--ro-bind", path, "/src/llm-dlc/tools/" + dest])
    # Recheck the exact build inside the namespace. Bind only the inputs
    # needed for its source fingerprint and the trusted checkout library.
    if lib := native.library():
        box.extend(["--setenv", "ITL_ENGINE", "rust",
                    "--ro-bind", lib._name, "/src/engine/target/release/libitl_bridge.so"])
        for rel in ("engine/Cargo.toml", "engine/Cargo.lock",
                    "engine/src", "engine/bridge/Cargo.toml", "engine/bridge/build.rs", "engine/bridge/src"):
            box.extend(["--ro-bind", ROOT / rel, "/src/" + rel])
    else:
        box.extend(["--setenv", "ITL_ENGINE", "python"])
    compile_java = ["/jdk/bin/javac", "-J-XX:ActiveProcessorCount=2", "-J-Xmx96m",
                    "-proc:none", "-cp", "/jars/*", "-d", "/work", "/src/llm-dlc/tools/Journal.java"]
    run_driver = ["/usr/bin/python3", "-BS", "/src/llm-dlc/tools/driver.py"]
    for cmd, timeout in ((compile_java, 10), (run_driver, 40)):
        try:
            subprocess.run([*box, "--", *cmd], check=True, timeout=timeout)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f"inbox rehearsal stopped at {cmd[0]}") from exc
    cut = backup if backup is not None else bundle.read(work / "interrupted.json")
    return bundle.read(work / "journal.json"), cut, (work / "delivery.itl").read_bytes()


def arguments(parser):
    parser.add_argument("package", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--publisher", required=True, help="trusted import fingerprint")
    parser.add_argument("--out", type=Path, required=True, help="save the recovered journal for offline review")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--recover", type=Path, help="restore a pinned journal on fresh peers and resume delivery")
    parser.add_argument("--expect-journal", metavar="SHA256", help="required journal digest for --recover")
    mode.add_argument("--save-cut", type=Path, help="save the interrupted delivery before reconciliation")
    parser.add_argument("--save-repair", type=Path, help="save the same committed issue after the first replacement exits")
    parser.add_argument("--save-engine", type=Path, help="save the actual replicated frames with their plan header")
    parser.add_argument("--batch", type=int, help="notifications per transaction, 1 to 64 (default 16)")
    parser.add_argument("--jdk", type=Path, default=Path(JDK).expanduser())
    parser.add_argument("--bundle", type=Path, default=Path.home() / ".cache/in-the-loop/readiness/bundles" / KEY)


def run(args):
    if args.recover and args.save_repair:
        raise ValueError("--save-repair requires a new interruption")
    outputs = [p.resolve() for p in (args.out, args.save_engine, args.save_cut, args.save_repair) if p]
    if len(outputs) != len(set(outputs)):
        raise ValueError("use separate output files for the journals")
    package = bundle.read(args.package)
    _, evidence = bundle.inspect(package, publisher=args.publisher)
    report = files.verify(args.receipt, package["history"], package["body"]["review"]["historySha256"])
    backup = None
    if args.recover is not None:
        backup = bundle.read(args.recover)
        if digest(encode(backup)) != args.expect_journal:
            raise ValueError("--recover requires a matching --expect-journal pin")
        if args.batch is not None and args.batch != backup["batch"]:
            raise ValueError("cannot change the recorded batch size on recovery")
        args.batch = backup["batch"]
    elif args.expect_journal is not None:
        raise ValueError("--expect-journal needs --recover")
    replay = outbox.Replay(report, 16 if args.batch is None else args.batch)
    if backup is not None:
        replay.verify(backup)
    plan = replay.plan
    jdk = args.jdk.resolve()
    jars = dependencies(jdk, args.bundle.resolve())
    temp = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    temp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp) as folder:
        packet, cut, raw = exercise(plan, Path(folder), jdk, jars, backup)
        repair = bundle.read(Path(folder) / "repair.json") if backup is None else None
    result = replay.verify(packet)
    if not result["complete"]:
        raise RuntimeError("incomplete recovery")
    prefix = replay.verify(cut)
    outbox.require_prefix(cut, packet)
    if repair is not None:
        middle = replay.verify(repair)
        outbox.require_prefix(cut, repair)
        outbox.require_prefix(repair, packet)
        if (middle["events"] != prefix["events"]
                or middle["outputs"] != min(prefix["outputs"] + 1, prefix["acknowledged"] + prefix["pending"])):
            raise RuntimeError("unexpected journal progress during worker repair")
    pin = outbox.check_frames(io.BytesIO(raw), plan, packet["events"])
    if args.save_engine:
        files.put(args.save_engine, raw)
        print("Engine journal ·", pin)
    if args.save_cut:
        files.put(args.save_cut, encode(cut) + b"\n")
        print("Interrupted journal ·", prefix["journalSha256"])
    if args.save_repair:
        files.put(args.save_repair, encode(repair) + b"\n")
        print("First repair journal ·", middle["journalSha256"])
    files.put(args.out, encode(packet) + b"\n")
    print("Import publisher ·", evidence["publisher"])
    print("Recovered journal ·", result["journalSha256"])
    print(f"{result['events']} events · {result['acknowledged']} acknowledged · {result['flagged']} flagged")
    return 0
