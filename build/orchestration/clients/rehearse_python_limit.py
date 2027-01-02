"""Try the memory limit for agents' Python scripts with stand-ins (VF-152). Run with
python3 -B -m factory.services.rehearse_python_limit [--overrun | --measure]

It has a home folder and a tmux server of its own. Three small programs called claude, codex and agy show their conversation
the way the real clients do. The scopes are real ones of this user's systemd. No agent, client setting or file of the real
home folder is touched. --overrun also lets one script ask for 48 MiB under a limit of 32 MiB. The kernel then stops it.
--measure tries python_limit_measure.py instead, on scripts whose memory and number are known.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import pty
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock

from . import python_limit, python_limit_measure, python_limit_start as start

CLIENT = r'''#!/usr/bin/python3 -ISB
"""A stand-in for a client: it shows which conversations it has open and runs the commands it is told to, through a shell."""
import json, os, socket, subprocess, sys, threading
from pathlib import Path
home, kind = Path(os.environ["HOME"]), Path(sys.argv[0]).name
folder, held = {"claude": home / ".claude/sessions", "codex": home / ".codex/thread-writer-locks", "agy": home / ".gemini/antigravity-cli/presence"}[kind], {}

def show(conversations):
    folder.mkdir(parents=True, exist_ok=True)
    if kind == "claude":
        began = Path("/proc/self/stat").read_text().rpartition(")")[2].split()[19]
        (folder / f"{os.getpid()}.json").write_text(json.dumps({"pid": os.getpid(), "procStart": began, "sessionId": conversations[0]}))
        return
    for gone in held.keys() - set(conversations):
        held.pop(gone).close()
    for new in set(conversations) - held.keys():
        held[new] = open(folder / f"{new}.lock", "w")

def answer(link):
    with link, link.makefile("rw") as talk:
        asked = json.loads(talk.readline())
        if "show" in asked:
            show(asked["show"])
            said = {"pid": os.getpid()}
        else:
            env = {**os.environ, **{k: v.replace("PID", str(os.getpid())) for k, v in asked["env"].items()}}
            ran = subprocess.run(["/bin/bash", "-c", asked["shell"], "bash", *asked["argv"]], input=asked["stdin"], env=env, text=True,
                                 capture_output=True, cwd=home, start_new_session=True)
            said = {"code": ran.returncode, "out": ran.stdout, "err": ran.stderr}
        talk.write(json.dumps(said) + "\n")

door = socket.socket(socket.AF_UNIX)
door.bind(sys.argv[-1])
door.listen(50)
while True:
    threading.Thread(target=answer, args=(door.accept()[0],), daemon=True).start()
'''
LOOK = """import json, os, sys
own = open('/proc/self/cgroup').read().strip().rpartition('::')[2]
def value(name):
    return open('/sys/fs/cgroup' + own + '/' + name).read().strip()
seen = {'unit': own.rsplit('/', 1)[1], 'slice': own.rsplit('/', 2)[1], 'max': value('memory.max'), 'swap': value('memory.swap.max'),
        'group': value('memory.oom.group'), 'high': value('memory.high'), 'loaded': 'itl_python_limit' in sys.modules,
        'out': open('/proc/self/oom_score_adj').read().strip(), 'pid': os.getpid()}
"""
PRINT = LOOK + "print(json.dumps(seen))"


class Client:
    def __init__(self, stage, kind, conversations, *flags, window):
        self.stage, self.kind, self.window = stage, kind, window
        self.start(conversations, *flags)

    def start(self, conversations, *flags):
        self.door = self.stage.home / f"{self.window}-{time.monotonic_ns()}"
        self.stage.tmux("new-window", "-d", "-n", self.window, str(self.stage.home / "bin" / self.kind), *flags, str(self.door))
        wait(self.door.exists)
        self.pid = self.ask(show=conversations)["pid"]
        self.scope = os.path.basename(start.group(self.pid))

    def ask(self, **words):
        with socket.socket(socket.AF_UNIX) as link:
            link.connect(str(self.door))
            with link.makefile("rw") as talk:
                talk.write(json.dumps(words) + "\n")
                talk.flush()
                return json.loads(talk.readline())

    def run(self, conversation, *argv, shell='"$@"; exit $?', stdin="", env=None):
        names = {"claude": {"CLAUDE_CODE_SESSION_ID": conversation, "CLAUDE_PID": "PID"}, "agy": {"ANTIGRAVITY_CONVERSATION_ID": conversation},
                 "codex": {"CODEX_SESSION_ID": conversation, "CODEX_THREAD_ID": conversation}}[self.kind]
        return self.ask(shell=shell, argv=list(argv), stdin=stdin, env={**names, **(env or {})})

    def look(self, conversation, *flags, **more):
        ran = self.run(conversation, "python3", *flags, "-c", PRINT, **more)
        assert ran["code"] == 0, ran
        return {**json.loads(ran["out"]), "err": ran["err"]}


class Stage:
    """The home folder, the tmux server and somebody who looks at it."""

    def __init__(self, home: Path):
        self.home, self.shown = home, bytearray()
        (home / "bin").mkdir()
        for name in start.MARKS:
            (home / "bin" / name).write_text(CLIENT)
            (home / "bin" / name).chmod(0o700)
        self.env = {k: os.environ[k] for k in ("PATH", "XDG_RUNTIME_DIR", "USER", "LANG", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
        self.env.update(HOME=str(home), TERM="xterm-256color", TMPDIR=str(home))
        self.switch = python_limit.Switch(home)
        self.tmux("new-session", "-d", "-s", "main", "/bin/sleep", "600")
        master, slave = pty.openpty()
        self.viewer = subprocess.Popen(self.call("attach-session", "-t", "main"), env=self.env, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        threading.Thread(target=self.watch, args=(master,), daemon=True).start()

    def watch(self, master):
        try:
            while text := os.read(master, 8192):
                self.shown.extend(text)
        except OSError:
            pass

    def call(self, *words):
        return ["/usr/bin/tmux", "-S", str(self.home / "tmux"), "-f", "/dev/null", *words]

    def tmux(self, *words):
        return subprocess.run(self.call(*words), env=self.env, check=True, capture_output=True, text=True, timeout=10).stdout.strip()

    def close(self):
        subprocess.run(self.call("kill-server"), env=self.env, capture_output=True, timeout=10)
        self.viewer.wait(timeout=10)


def wait(until, seconds=5):
    end = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < end, "waited too long"
        time.sleep(.01)


def bounded(seen, limit=start.LIMIT):
    wanted = {"slice": "app.slice", "max": str(limit), "swap": "0", "group": "1", "high": "max", "out": "500", "err": ""}
    assert seen["unit"].startswith(start.UNIT) and {k: seen[k] for k in wanted} == wanted, seen
    return seen["unit"]


def free(seen, client, warned=False):
    assert seen["unit"] == client.scope and seen["out"] == "0" and ("runs without one" in seen["err"]) == warned, (seen, client.scope)


def tree(home: Path):
    return {str(p.relative_to(home)) for p in (home / ".local").rglob("*")}


def rehearse(stage: Stage, overrun: bool, say) -> None:
    switch, home = stage.switch, stage.home
    # The report looks for its agents among all clients of this user. Here it may see the stand-ins only.
    panes = lambda: [int(pid) for pid in stage.tmux("list-panes", "-s", "-F", "#{pane_pid}").split()]  # noqa: E731
    with mock.patch.object(python_limit, "processes", panes):
        play(stage, switch, home, overrun, say)


def play(stage: Stage, switch: python_limit.Switch, home: Path, overrun: bool, say) -> None:
    on = lambda name, client, word: switch.on(name, start.digest(client, word))  # noqa: E731
    (home / ".local/lib").mkdir(parents=True)
    before = tree(home)
    agents = {"INK": ("claude", "c-ink"), "JET": ("claude", "c-jet"), "AXE": ("codex", "t-axe"), "in-r": ("codex", "t-inr"), "solo": ("codex", "t-solo"), "ax-r": ("agy", "g-axr")}
    known = {name: {"digest": start.digest(*who), "role": "worker"} for name, who in agents.items()}
    ink = Client(stage, "claude", ["c-ink"], window="INK")
    jet = Client(stage, "claude", ["c-jet"], window="JET")
    shared = Client(stage, "codex", ["t-axe", "t-inr"], "app-server", window="service")
    solo = Client(stage, "codex", ["t-solo"], window="solo")
    agy = Client(stage, "agy", ["g-axr"], window="ax-r")
    everyone = [(ink, "c-ink"), (jet, "c-jet"), (shared, "t-axe"), (shared, "t-inr"), (solo, "t-solo"), (agy, "g-axr")]
    for client, word in everyone:
        seen = client.look(word)
        free(seen, client)
        assert not seen["loaded"]
    time.sleep(2)  # what a client starts in its first two seconds doesn't count for the report
    say("off: every client's script runs in its client's own scope, and nothing is loaded")

    on("INK", "claude", "c-ink")
    on("AXE", "codex", "t-axe")
    units = {bounded(ink.look("c-ink")), bounded(shared.look("t-axe"))}
    free(jet.look("c-jet"), jet)
    free(shared.look("t-inr"), shared)
    assert len(units) == 2
    say("on for two: both get 16 GiB, no swap, a scope each. The other window and the other conversation on the same Codex service don't")
    for name in ("solo", "ax-r"):
        on(name, *agents[name])
    bounded(solo.look("t-solo"))
    bounded(agy.look("g-axr"))
    say("Codex on its own and Antigravity get it too")
    if shutil.which("bwrap"):
        ran = agy.run("g-axr", "bwrap", "--bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-pid", "python3", "-c", PRINT)
        free({**json.loads(ran["out"]), "err": ran["err"]}, agy, warned=True)
        seen = python_limit.look(switch, time.time_ns(), known.get)
        assert "it runs in a sandbox" in ran["err"] and "ax-r  NOT CONFIRMED" in "\n".join(python_limit.report(seen, time.time_ns())), (ran, seen)
        bounded(agy.look("g-axr"))
        say("in a sandbox a script runs without a limit. It says so, and the report counts it")

    script = home / "a script.py"
    script.write_text(LOOK + "import subprocess\nassert sys.argv[1:] == ['two words', '$HOME', '*', ''] and sys.stdin.read() == 'given' and os.getcwd() == " + repr(str(home)) +
                      "\nchild = json.loads(subprocess.run(['python3', '-c', " + repr(PRINT) + "], capture_output=True, text=True).stdout)\n"
                      "assert child['unit'] == seen['unit'] and 'ITL_PYTHON_LIMIT' not in os.environ\nprint(json.dumps(seen))\nsys.exit(23)\n")
    ran = ink.run("c-ink", "python3", str(script), "two words", "$HOME", "*", "", stdin="given")
    assert ran["code"] == 23, ran
    bounded({**json.loads(ran["out"]), "err": ran["err"]})
    ran = shared.run("t-axe", "python3", "-", stdin=PRINT)
    bounded({**json.loads(ran["out"]), "err": ran["err"]})
    say("a script keeps its arguments, input, folder and exit code 23. The Python it starts shares its limit. A script from standard input has one too")
    with ThreadPoolExecutor(4) as pool:
        assert len(set(pool.map(lambda _: bounded(ink.look("c-ink")), range(4)))) == 4
    say("four scripts at the same time get four scopes")
    job = ink.run("c-ink", "systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=128M", "-p", "MemorySwapMax=0", "python3", "-c", PRINT)
    assert json.loads(job["out"])["max"] == str(128 << 20) and not job["err"], job
    (home / "jobs").mkdir()
    (home / "jobs/pipeline.py").write_text(PRINT)
    ran = ink.run("c-ink", "python3", "jobs/pipeline.py", "run")
    free({**json.loads(ran["out"]), "err": ran["err"]}, ink)
    say("a probe or job with a limit of its own keeps it, and the job runner gets none")
    for flag in ("-I", "-s", "-S"):
        free(ink.look("c-ink", flag), ink)
    bounded(ink.look("c-ink", "-E"))
    free(ink.look("c-ink", env={"CLAUDE_CODE_SESSION_ID": ""}), ink)
    say("known gaps: with -I, -s or -S, or without the agent's mark, a script runs without a limit and without a warning")

    left = ink.run("c-ink", PRINT, shell='(sleep .1; exec python3 -c "$1") > late 2>&1 & disown; exit 0')
    assert left["code"] == 0
    late = home / "late"
    wait(lambda: late.is_file() and late.read_text().strip().endswith("}"))
    bounded({**json.loads(late.read_text()), "err": ""})
    say("a script in the background whose shell has already ended gets its limit")

    free(shared.look("t-inr", shell='CODEX_THREAD_ID=t-axe CODEX_SESSION_ID=t-axe "$@"; exit $?'), shared, warned=True)
    free(jet.look("c-jet", shell='CLAUDE_CODE_SESSION_ID=c-ink "$@"'), jet, warned=True)
    shared.ask(show=["t-inr"])
    free(shared.look("t-axe"), shared, warned=True)
    shared.ask(show=["t-inr", "t-axe"])
    bounded(shared.look("t-axe"))
    say("a borrowed mark, or a conversation that the service doesn't hold, is never moved, and says so")
    count = lambda name: sum(row["digest"] == known[name]["digest"] for row in switch.starts(0))  # noqa: E731
    was = count("INK"), count("AXE")
    bounded(shared.look("t-axe", env={"CLAUDE_CODE_SESSION_ID": "c-ink", "CLAUDE_PID": "1"}))
    assert (count("INK"), count("AXE")) == (was[0], was[1] + 1)
    say("a script with the marks of two listed agents counts for the nearest one")
    ink.ask(show=["c-new"])
    free(ink.look("c-new"), ink)
    seen = python_limit.look(switch, time.time_ns(), {**known, "INK": {"digest": start.digest("claude", "c-new"), "role": "worker"}}.get)
    assert "INK  NOT PROTECTED: it has another conversation now" in "\n".join(python_limit.report(seen, time.time_ns())), seen
    ink.ask(show=["c-ink"])
    say("after a cleared conversation the scripts run without a limit, and the report says NOT PROTECTED")
    stage.tmux("rename-window", "-t", "INK", "old")
    stage.tmux("move-window", "-s", "old", "-t", "31")
    bounded(ink.look("c-ink"))
    os.kill(shared.pid, 15)
    shared.start(["t-axe", "t-inr"], "app-server")
    bounded(shared.look("t-axe"))
    free(shared.look("t-inr"), shared)
    say("a moved and renamed window, and a restarted Codex service, go on without switching anything again")

    mark, stage.shown[:] = home / "ran", b""
    (switch.folder / "warned").unlink(missing_ok=True)
    once = "open('ran', 'a').write('x'); print(input()); raise SystemExit(37)"
    ran = ink.run("c-ink", "python3", "-c", once, stdin="given\n", env={"DBUS_SESSION_BUS_ADDRESS": f"unix:path={home}/nobody"})
    assert (ran["code"], ran["out"], mark.read_text()) == (37, "given\n", "x") and "systemd made no scope" in ran["err"], ran
    wait(lambda: b"memory limit not confirmed" in stage.shown)
    with socket.socket(socket.AF_UNIX) as deaf:
        deaf.bind(str(home / "deaf"))
        deaf.listen(5)
        began = time.monotonic()
        ran = ink.run("c-ink", "python3", "-c", once, stdin="given\n", env={"DBUS_SESSION_BUS_ADDRESS": f"unix:path={home}/deaf"})
        spent = time.monotonic() - began
    assert (ran["code"], ran["out"], mark.read_text()) == (37, "given\n", "xx") and "runs without one" in ran["err"] and spent < 6, (ran, spent)
    row = next(r for r in python_limit.look(switch, time.time_ns(), known.get)["agents"] if r["name"] == "INK")
    assert row["last"] == "without" and row["notConfirmed"][start.WHY[start.NO_SCOPE]] == row["notConfirmed"][start.WHY[start.TOO_SLOW]] == 1, row
    bounded(ink.look("c-ink"))
    say(f"without systemd, and with one that never answers ({spent:.1f} s), the script runs once with its input and exit code 37. The warning is in its output and in the tmux window")

    if overrun:
        text = switch.module.read_text()
        small = text.replace("LIMIT = 16 << 30", "LIMIT = 32 << 20")
        assert small != text and home in switch.module.parents
        with ThreadPoolExecutor(1) as pool:
            other = pool.submit(ink.run, "c-ink", "python3", "-c", LOOK + "import time; time.sleep(3); print(json.dumps(seen))")
            time.sleep(.6)
            switch.copy(small)
            greedy = LOOK + f"assert seen['max'] == '{32 << 20}' and seen['swap'] == '0' and seen['group'] == '1'\nprint(json.dumps(seen), flush=True)\nx = bytearray(48 << 20)\nprint('alive')"
            ran = ink.run("c-ink", "python3", "-c", greedy)
            switch.copy(text)
            assert ran["code"] == 137 and "alive" not in ran["out"], ran
            bounded(ink.look("c-ink"))
            bounded({**json.loads(other.result()["out"]), "err": ""})
        assert ink.ask(show=["c-ink"])["pid"] == ink.pid and stage.tmux("list-windows", "-F", "#{window_name}").count("\n") == 5
        unit = json.loads(ran["out"])["unit"]
        wait(lambda: unit in (python_limit.stopped(time.time() - 60) or ()))
        say(f"48 MiB under a limit of 32 MiB: only that script is stopped ({unit}). Its agent, all windows, a second script and the next command go on, and the report counts it")

    time.sleep(2)  # the service has been restarted
    for client, word in ((ink, "c-ink"), (shared, "t-axe"), (solo, "t-solo"), (agy, "g-axr")):
        bounded(client.look(word))
    seen = python_limit.look(switch, time.time_ns(), known.get)
    assert (seen["installed"], seen["loads"]) == ("yes", True) and [r["name"] for r in seen["agents"]] == ["AXE", "INK", "ax-r", "solo"], seen
    assert {r["name"]: python_limit.state(r, seen) for r in seen["agents"]} == dict.fromkeys(("AXE", "INK", "ax-r", "solo"), "works: its last script got the limit")
    print("\n".join("      | " + line for line in python_limit.report(seen, time.time_ns())))
    say("the report")

    pairs = 15
    for title, client, word in (("a protected script", solo, "t-solo"), ("another conversation", jet, "c-jet"), ("no agent at all", jet, "")):
        took = {}
        for way in ("on", "off") * pairs:
            if way == "off":
                switch.line.rename(home / "aside")
            began = time.perf_counter()
            client.run(word, "/usr/bin/python3", "-c", "pass")
            took.setdefault(way, []).append((time.perf_counter() - began) * 1000)
            if way == "off":
                (home / "aside").rename(switch.line)
        said = {way: f"{statistics.median(v):.1f} ms, p95 {statistics.quantiles(v, n=20)[-1]:.1f}" for way, v in took.items()}
        say(f"start of {title}: {said['off']} without, {said['on']} with ({pairs} pairs)")
    inner = "import subprocess, time; t = time.perf_counter(); [subprocess.run(['/usr/bin/python3', '-c', 'pass']) for _ in range(40)]; print((time.perf_counter() - t) * 25)"
    within = float(solo.run("t-solo", "python3", "-c", inner)["out"])
    switch.line.rename(home / "aside")
    plain = float(solo.run("t-solo", "python3", "-c", inner)["out"])
    (home / "aside").rename(switch.line)
    say(f"each Python that a protected script starts: {plain:.1f} ms without, {within:.1f} ms with (mean of 40)")

    assert switch.off("INK") == (True, [])
    free(ink.look("c-ink"), ink)
    bounded(shared.look("t-axe"))
    bounded(agy.look("g-axr"))
    for name in ("AXE", "solo", "ax-r"):
        switch.off(name)
    for client, word in everyone:
        seen = client.look(word)
        free(seen, client)
        assert not seen["loaded"]
    rest = tree(home) - before
    assert {p for p in rest if "state" not in p} == set() and {Path(p).name for p in rest} == {"state", "in-the-loop", "python-limit", "starts"}, rest
    say("taking one back leaves the others. Taking back the last removes every file but the record of starts")


def file_reader(path: Path, size_mib: int) -> str:
    """Charge the file pages to the reader. A parent that writes them can keep
    some of the charge even after fsync and POSIX_FADV_DONTNEED. Size a new
    file without writing it and keep the pages mapped throughout the read."""
    return f"""import mmap
with open({str(path)!r}, "x+b") as file:
    size = {size_mib} << 20
    file.truncate(size)
    with mmap.mmap(file.fileno(), size, access=mmap.ACCESS_READ) as pages:
        read = 0
        while chunk := pages.read(1 << 20):
            read += len(chunk)
        assert read == size
"""


def measure(stage: Stage, say) -> None:
    """Scripts whose number and memory are known, and what the measurement says of them."""
    switch, home, mib = stage.switch, stage.home, 1 << 20
    ink, jet = Client(stage, "claude", ["c-ink"], window="INK"), Client(stage, "claude", ["c-jet"], window="JET")
    shared = Client(stage, "codex", ["t-axe", "t-inr"], "app-server", window="codex")
    for name, client, word in (("INK", "claude", "c-ink"), ("JET", "claude", "c-jet"), ("AXE", "codex", "t-axe")):
        switch.on(name, start.digest(client, word))
    subprocess.run(["/usr/bin/python3", "-m", "venv", "--without-pip", str(home / "venv")], check=True, env=stage.env)
    hold = "import time; time.sleep(.5)"
    big = f"x = bytearray(90 * {mib}); {hold}"
    nested = f"import subprocess, sys; subprocess.run([sys.executable, '-S', '-c', {hold!r}])"
    limited = {"small": hold, "starts one with -S": nested, "90 MiB": big, "two children of 50 MiB": f"import subprocess, sys; [p.wait() for p in [subprocess.Popen([sys.executable, '-c', 'x = bytearray(50 * {mib}); {hold}']) for _ in range(2)]]",
               "reads 150 MiB": file_reader(home / "file", 150) + hold}
    skipping = {"-I": ("python3", "-I"), "-S after an option": ("python3", "-W", "ignore", "-S"), "venv": (str(home / "venv/bin/python3"),),
                "no user site": ("env", "PYTHONNOUSERSITE=1", "python3"), "no mark": ("env", "-u", "CLAUDE_CODE_SESSION_ID", "python3")}
    watch, over = python_limit_measure.Watch(switch, "claude", "c-ink", ink.pid), threading.Event()
    looking = threading.Thread(target=watch.run, args=(50, over.is_set))
    looking.start()
    with ThreadPoolExecutor(8) as pool:
        ran = [pool.submit(ink.run, "c-ink", "python3", "-c", code) for code in limited.values()]
        ran += [pool.submit(ink.run, "c-ink", *call, "-c", hold) for call in skipping.values()]
        ran.append(pool.submit(ink.run, "c-ink", "env", "PYTHONNOUSERSITE=1", "python3", "-E", "-c", hold))  # -E ignores the variable, so it asks
        ran.append(pool.submit(ink.ask, shell='"$@"; exit $?', argv=["python3", "-c", hold], stdin="", env={"CLAUDE_CODE_SESSION_ID": "c-ink"}))  # a tool server
        ran.append(pool.submit(ink.run, "c-jet", "python3", "-c", hold))  # another conversation, in this window and in its own
        ran.append(pool.submit(jet.run, "c-jet", "python3", "-c", hold))
        # It asks in vain, and what it starts isn't counted again.
        ran.append(pool.submit(ink.run, "c-ink", "python3", "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {hold!r}])", env={"DBUS_SESSION_BUS_ADDRESS": "unix:path=/nowhere"}))
        assert all(one.result()["code"] == 0 for one in ran), [one.result() for one in ran]
    switch.line.rename(home / "aside")
    ink.run("c-ink", "python3", "-c", hold)  # a hook that fails without a word
    (home / "aside").rename(switch.line)
    text = switch.module.read_text()
    switch.copy(text.replace("LIMIT = 16 << 30", "LIMIT = 32 << 20"))
    assert ink.run("c-ink", "python3", "-c", f"x = bytearray(48 * {mib})")["code"] == 137
    switch.copy(text)
    over.set()
    looking.join()
    got = watch.result()
    print("\n".join("      | " + line for line in python_limit_measure.report(got)))
    assert (got["with"], got["ended"], got["stopped"], got["silent"], got["unseen"], got["alone"], got["running"], got["unknown"]) == (7, 7, 1, 1, 0, 1, 0, 0), got
    assert got["without"] == {start.WHY[start.NO_SCOPE]: 1}, got
    assert got["skipped"] == {"python3 -I, -s or -S": 2, "a virtual environment": 1, "another home folder, or Python's user folder switched off": 1, "without the agent's mark": 1}, got
    say("each start is counted once and in the right place, and no other agent's")
    peaks, own = sorted(peak // mib for peak in got["peaks"]), sorted(mine // mib for mine in got["own"])
    assert len(peaks) == 3 and 90 <= peaks[0] < 125 and 90 <= peaks[1] < 125 and 150 <= peaks[2] < 175 and len(own) >= 6 and own[-3] < 40 <= 90 <= own[-2] <= own[-1] < 125, (peaks, own)
    say(f"memory: peaks of {peaks} MiB for scripts with 90 and 2 x 50 MiB and one that reads 150 MiB. That one's own memory is small: {own} MiB")

    module = ("python3", "-m", "factory.services.python_limit_measure", "1")
    here = {"PYTHONPATH": str(Path(__file__).resolve().parents[3])}
    ran = ink.run("c-ink", "timeout", "2", *module, env=here)
    assert "0 Python programs of this agent seen to start" in ran["out"], ran
    for held in (["t-axe", "t-inr"], ["t-axe"]):
        shared.ask(show=held)
        ran = shared.run("t-axe", *module, env=here)
        assert ran["code"] == 1 and "can have other conversations too" in ran["err"], ran
    watch = python_limit_measure.Watch(switch, "claude", "c-ink", ink.pid)
    ink.ask(show=["c-other"])
    with ThreadPoolExecutor(1) as pool, mock.patch.object(start, "words", side_effect=AssertionError("it read a program of another conversation")):
        ran = pool.submit(ink.run, "c-other", "python3", "-S", "-c", hold)
        watch.run(5)
        assert watch.broke and ran.result()["code"] == 0 and not any(one["counts"] for one in watch.starts), watch.broke
    ink.ask(show=["c-ink"])
    watch = python_limit_measure.Watch(switch, "claude", "c-ink", ink.pid)
    switch.off("JET")
    watch.run(.2)
    assert not watch.broke, watch.broke
    switch.off("INK")
    with mock.patch.object(start, "words", side_effect=AssertionError("it read on after the limit was switched off")):
        watch.run(5)
    assert "switched off" in watch.broke, watch.broke
    ran = ink.run("c-ink", *module, env=here)
    assert ran["code"] == 1 and "isn't switched on for this conversation" in ran["err"], ran
    say("as a command it measures the agent that started it, says what it has when it is stopped, and refuses on a shared service or without the limit. When the conversation changes or the limit is switched off, it reads nothing more")


def main(words):
    real = Path.home() / ".local/lib/python{}.{}".format(*sys.version_info)
    there = real.exists()
    os.umask(0o077)
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="python-limit-") as folder:
        home = Path(folder).resolve()
        stage = Stage(home)
        try:
            say = lambda text: print("PASS", text, flush=True)  # noqa: E731
            measure(stage, say) if "--measure" in words else rehearse(stage, "--overrun" in words, say)
        finally:
            stage.close()
    assert real.exists() == there
    print(f"all passed in {time.monotonic() - began:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
