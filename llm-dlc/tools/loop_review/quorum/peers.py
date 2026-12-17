"""Three disposable ZooKeeper processes in the replay's isolated loopback namespace."""
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import time


java = ["/jdk/bin/java", "-XX:ActiveProcessorCount=2", "-Xms16m", "-Xmx64m", "-XX:+UseSerialGC",
        "-Djava.io.tmpdir=/work", "-Djava.net.preferIPv4Stack=true", "-Dzookeeper.admin.enableServer=false",
        "-Dzookeeper.nio.numWorkerThreads=2", "-Dzookeeper.nio.numSelectorThreads=1",
        "-Dzookeeper.preAllocSize=128", "-cp", "/work:/jars/*"]
IDS = (1, 2, 3)
HOST = "127.0.0.1"
MEMBERS = "".join(f"server.{i}={HOST}:{2880 + i}:{3880 + i}\n" for i in IDS)


def _mode(number):
    # During election the process can be alive but unable to serve queries.
    try:
        with socket.create_connection((HOST, 2180 + number), timeout=0.2) as conn:
            conn.sendall(b"srvr")
            with conn.makefile("rb") as reply:
                for line in reply:
                    if line.startswith(b"Mode: "):
                        return line[6:].strip().decode("ascii")
    except OSError:
        pass
    return "waiting"


class _Peers:
    addresses = ",".join(f"{HOST}:{2180 + i}" for i in IDS)

    def __init__(self):
        self.generation = 0
        self.running = {}
        self.folders = {i: Path(f"/work/peer-{i}") for i in IDS}
        for number, folder in self.folders.items():
            folder.mkdir()
            data = folder / "data"
            data.mkdir()
            (data / "myid").write_text(f"{number}\n")
            (folder / "zoo.cfg").write_text(
                f"dataDir={data}\nclientPortAddress={HOST}\nclientPort={2180 + number}\n"
                "tickTime=250\ninitLimit=20\nsyncLimit=4\nminSessionTimeout=1000\nmaxSessionTimeout=20000\n"
                "4lw.commands.whitelist=srvr\n" + MEMBERS)

    def start(self, number):
        """Launch asynchronously. Restarts use the same snapshots and transaction log."""
        if number in self.running:
            raise RuntimeError(f"peer {number} already started")
        folder = self.folders[number]
        command = java + ["org.apache.zookeeper.server.quorum.QuorumPeerMain", str(folder / "zoo.cfg")]
        with (folder / "server.log").open("ab") as log:
            self.running[number] = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL,
                                                    stdout=log, stderr=subprocess.STDOUT)

    def kill(self, number):
        process = self.running.pop(number)
        process.kill()
        process.wait()

    def leader(self):
        """Wait for a majority and for every peer still running to report a serving role."""
        deadline = time.monotonic() + 8
        while True:
            modes = {}
            for number, process in self.running.items():
                if process.poll() is not None:
                    raise RuntimeError(f"peer {number} exited with {process.returncode}, see {self.folders[number]}/server.log")
                modes[number] = _mode(number)
            leaders = [i for i, mode in modes.items() if mode == "leader"]
            if len(modes) >= 2 and len(leaders) == 1 and all(m in ("leader", "follower") for m in modes.values()):
                return leaders[0]
            if time.monotonic() >= deadline:
                raise RuntimeError(f"peers did not settle within eight seconds, last roles {modes}")
            time.sleep(0.05)


def require_isolation():
    if Path.cwd() != Path("/work") or [name for _, name in socket.if_nameindex()] != ["lo"]:
        raise RuntimeError("start the quorum replay inside its loopback-only sandbox in /work")


@contextmanager
def cluster():
    require_isolation()
    nodes = _Peers()
    try:
        for number in IDS:
            nodes.start(number)
        nodes.leader()
        yield nodes
    finally:
        for number in list(nodes.running):
            nodes.kill(number)
