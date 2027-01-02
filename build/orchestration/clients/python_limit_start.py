"""A memory limit for the Python scripts that an agent starts itself (VF-152). `python_limit.py` installs a copy of this file.

Python's user site imports the copy when a variable names an agent's conversation, and calls `start`. If that agent is on the
list, the new interpreter waits for a helper, which is this file again in a Python of its own. The helper finds out which
agent started the script and lets systemd put the waiting interpreter into a new scope. The scripts it starts share that scope.

The helper never sees, runs or repeats the script. Whatever goes wrong, the script runs once, as it was called, and a
warning says that it has no limit. Standard library only, and as few modules as possible: this runs inside other programs.
"""
import os

LIMIT = 16 << 30
OUT_OF_MEMORY = 500      # after the jobs and before the windows: llm-dlc/operating-notes.md#the-kill-order-when-memory-runs-out
UNIT = "agent-python-"
DECIDED = "ITL_PYTHON_LIMIT"  # set where a script goes on without a limit, so that what it starts doesn't ask and warn again
SITE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.normpath(os.path.join(SITE, "../../../.."))
FOLDER = os.path.join(HOME, ".local/state/in-the-loop/python-limit")
LEDGER_SIZE = 1 << 20

# How each client names its conversation to the commands it runs, as in factory/base/person.py.
MARKS = {"claude": ("CLAUDE_CODE_SESSION_ID",), "codex": ("CODEX_SESSION_ID", "CODEX_THREAD_ID"), "agy": ("ANTIGRAVITY_CONVERSATION_ID",)}
LIMITED, NOT_ITS_OWN, UNPROVEN, NO_SCOPE, WRONG_SCOPE, NO_ORDER, SANDBOX, TOO_SLOW = 0, 3, 4, 5, 6, 7, 8, -14  # the last is the alarm of `attach`
OF_CLIENT = 16  # the helper's exit code also says which client it found: this much for the first in MARKS, twice for the second
WHY = {UNPROVEN: "the agent's conversation could not be confirmed", NO_SCOPE: "systemd made no scope for it", WRONG_SCOPE: "the scope has other limits",
       SANDBOX: "it runs in a sandbox", TOO_SLOW: "systemd did not answer in time"}
# What runs jobs, landings and managed runs is no experiment, and what it starts has limits of its own. By file and first words.
MANAGED = (("jobs/pipeline.py", "run"), ("verification/pipeline.py", "run"), ("llm-dlc/tools/sync.py", "writer", "serve"), ("llm-dlc/tools/single_run.py",))
SERVICE = "ITL_WRITER_SERVICE"  # factory/base/person.py sets it for a service and all it starts


def digest(client, conversation):
    """The key under which the journal of `factory pairs` knows this session (`pairing.session`)."""
    from _sha2 import sha256  # hashlib would load OpenSSL into every script

    return sha256(f'["{client}","{conversation}"]'.encode()).hexdigest()


def said(client, environment):
    return next((environment[name] for name in MARKS[client] if environment.get(name)), "")


def read(*path):
    with open(os.path.join(*map(str, path))) as file:
        return file.read()


def listed():
    """{digest of a conversation: the agent's name}. Each line also has the time when it was switched on, for the report."""
    try:
        return dict(line.split()[:2] for line in read(FOLDER, "agents").splitlines())
    except FileNotFoundError:
        return {}


def group(pid="self"):
    return read("/proc", pid, "cgroup").strip().rpartition("::")[2]


def limited():
    """Whether this process is in a scope of ours, with exactly the limits it should have."""
    own = group()
    wanted = {"memory.max": str(LIMIT), "memory.swap.max": "0", "memory.high": "max", "memory.oom.group": "1"}
    return own.split("/")[-2] == "app.slice" and os.path.basename(own).startswith(UNIT) and all(read("/sys/fs/cgroup" + own, name).strip() == value for name, value in wanted.items())


# In the script's own interpreter, before the script.


def start():
    try:
        # A window's own scope is the only one to leave. A job, a probe or a script that has its limit stays where it is.
        if not os.path.basename(group()).startswith("tmux-spawn-"):
            return
        agents = listed()
        mine = {client: d for client in MARKS if (word := said(client, os.environ)) and (d := digest(client, word)) in agents}
        if not mine or set(mine.values()) <= set(os.environ.get(DECIDED, "").split(",")):
            return
    except Exception:
        warn("the list of agents could not be read")
        return
    import time

    began, code, unit, whose = time.monotonic(), None, "-", list(mine.values())
    try:
        me = f"{os.getpid()}, {stat('self')[1]!r}"
        helper = f"import sys; sys.path.insert(0, {SITE!r}); import {__name__} as m; sys.exit(m.attach({me}))"
        # A sandbox of its own, as Antigravity can use, hides the client above and has no way to systemd.
        code = SANDBOX if read("/proc/1/comm").strip() != "systemd" else spawn(["/usr/bin/python3", "-ISB", "-c", helper])
        if code and code >= OF_CLIENT:  # the helper found the nearest client. An agent can have the marks of the one that started it, too
            client, code = list(MARKS)[code // OF_CLIENT - 1], code % OF_CLIENT
            whose = [mine[client]]
        if code == LIMITED:
            code = WRONG_SCOPE  # until this process has seen it for itself
        if limited():
            code, unit = NO_ORDER, os.path.basename(group())
            if int(read("/proc/self/oom_score_adj")) < OUT_OF_MEMORY:
                with open("/proc/self/oom_score_adj", "w") as file:
                    file.write(str(OUT_OF_MEMORY))
            code = LIMITED
    except Exception:
        pass
    if code in (LIMITED, NO_ORDER):
        whose = whose if len(whose) == 1 else []  # nobody is credited with a script that could be somebody else's
    else:
        os.environ[DECIDED] = ",".join(mine.values())
        if code == NOT_ITS_OWN:
            return
        warn(WHY.get(code, "the helper failed"), " or ".join(agents[d] for d in whose))
    try:
        for one in whose:
            note(f"{time.time_ns()} {one} {code} {unit} {round((time.monotonic() - began) * 1000)}\n")
    except Exception:
        pass  # Counting comes after protecting, and before nothing.


def spawn(command):
    """Run this without the script's input and output, and without modules that the script didn't ask for."""
    quiet = [(os.POSIX_SPAWN_OPEN, fd, "/dev/null", os.O_RDWR, 0) for fd in (0, 1, 2)]
    pid = os.posix_spawn(command[0], command, os.environ, file_actions=quiet)
    try:
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    except ChildProcessError:  # whoever started the script ignores the end of children
        return None


def warn(why, name=""):
    """Tell the agent and the person. If one of the two can't be told, the other still is."""
    text = f"memory limit not confirmed, {why}"
    try:
        os.write(2, f"WARNING: {text}. This script runs without one.\n".encode())
    except Exception:
        pass  # its output is closed
    try:
        if name and not warned():
            spawn(["/usr/bin/timeout", "1", "/usr/bin/tmux", "display-message", "-d", "12000", f"{name}: {text}. A Python script runs without one."])
    except Exception:
        pass


def warned():
    """Whether tmux has shown a warning in the last minute. If that can't be kept, it is shown again."""
    import time

    stamp = os.path.join(FOLDER, "warned")
    try:
        if time.time() - os.stat(stamp).st_mtime <= 60:
            return True
    except OSError:
        pass
    try:
        os.close(os.open(stamp, os.O_WRONLY | os.O_CREAT, 0o600))
        os.utime(stamp)
    except OSError:
        pass
    return False


def note(line):
    path = os.path.join(FOLDER, "starts")
    file = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(file, line.encode())
        if os.fstat(file).st_size > LEDGER_SIZE:
            os.replace(path, path + ".old")
    finally:
        os.close(file)


# In the helper.


def stat(pid):
    """The parent and the start time."""
    fields = read("/proc", pid, "stat").rpartition(")")[2].split()
    return int(fields[1]), fields[19]


def name_of(pid):
    return read("/proc", pid, "comm").strip()


def words(pid, what):
    with open(f"/proc/{pid}/{what}", "rb") as file:
        return [os.fsdecode(word) for word in file.read().split(b"\0") if word]


def environment_of(pid):
    return dict(item.split("=", 1) for item in words(pid, "environ") if "=" in item)


def conversations(client, pid, home=HOME, *, standard_home=False):
    """The conversations that this process of the client has open now, by what the client itself keeps about them."""
    if client == "claude":
        import json

        kept = json.loads(read(home, ".claude/sessions", f"{pid}.json"))
        return {kept["sessionId"]} if (str(kept["pid"]), str(kept["procStart"])) == (str(pid), stat(pid)[1]) else set()
    held = "/thread-writer-locks/" if client == "codex" else "/presence/"
    found = set()
    for number in os.listdir(f"/proc/{pid}/fd"):
        try:
            path = os.readlink(f"/proc/{pid}/fd/{number}")
        except OSError:
            continue
        if held in path and path.endswith(".lock"):
            if standard_home:
                folder = ".codex/thread-writer-locks" if client == "codex" else ".gemini/antigravity-cli/presence"
                if os.path.dirname(path) != os.path.join(home, folder):
                    raise ValueError("conversation lock outside the standard client directory")
            found.add(os.path.basename(path)[:-5])
    return found


def program(pid):
    """The file that this Python runs, by its real path, and what follows it. Empty for a module, `-c` and standard input."""
    call = words(pid, "cmdline")[1:]
    while call and call[0].startswith("-"):
        option = call.pop(0)
        if option in ("-W", "-X", "--check-hash-based-pycs"):
            del call[:1]
        elif option == "-" or option[1] not in "-WX" and {"c", "m"} & set(option):
            return []
    return call and [os.path.realpath(os.path.join(f"/proc/{pid}/cwd", call[0])), *call[1:]]


def managed(pid, environment):
    call = program(pid)
    return bool(environment.get(SERVICE)) or any(call and call[0].endswith("/" + file) and call[1:1 + len(first)] == list(first) for file, *first in MANAGED)


def confirmed(client, pid, environment):
    """Whether this process of the client has every conversation open that the marks name. A helper of Codex has two."""
    named = {environment[name] for name in MARKS[client] if environment.get(name)}
    return bool(named) and named <= conversations(client, pid)


def verdict(pid, environment):
    """Whether a listed agent started this process in its own scope, and the client. The nearest client above the process decides."""
    if name_of(pid) in MARKS or managed(pid, environment):
        return NOT_ITS_OWN, None
    agents, own = listed(), group(pid)
    top, up = pid, stat(pid)[0]
    while up > 1 and group(up) == own:
        if (client := name_of(up)) in MARKS:
            word = said(client, environment)
            if digest(client, word) not in agents:
                return NOT_ITS_OWN, None
            # The client gave the mark to the command it started. A mark that was changed on the way down proves nothing. One case
            # can't be seen: on the shared Codex service a command that replaces its own shell and names another conversation.
            given = environment_of(top)
            if client == "claude" and "CLAUDE_PID" not in given:
                return NOT_ITS_OWN, None  # a tool server that Claude keeps, no command of the agent
            same = all(given.get(name) == environment.get(name) for name in MARKS[client])
            return LIMITED if same and confirmed(client, up, environment) else UNPROVEN, client
        top, up = up, stat(up)[0]
    # What started the script has already ended, as with `script &`. The scope still says whose it is, unless clients share it.
    marks = {client: word for client in MARKS if (word := said(client, environment))}
    near = [(name_of(p), p) for p in read("/sys/fs/cgroup" + own, "cgroup.procs").split()]
    holders = [(client, p) for client, p in near if client in MARKS]
    alone = [(client, p) for client, p in holders if client in marks and digest(client, marks[client]) in agents and confirmed(client, p, environment)]
    if len(marks) == len(holders) == len(alone) == 1 and "app-server" not in words(alone[0][1], "cmdline"):
        return LIMITED, alone[0][0]
    return UNPROVEN, None


def scope(pinned, unit):
    """Ask the user's systemd for a scope with this process in it. It gets the process itself and not its number, and no name of the script."""
    import sys

    sys.path.append("/usr/lib/python3/dist-packages")
    import dbus  # only its public side: without it, its fast inner module crashes when the connection ends
    from dbus.types import UnixFd

    systemd = dbus.SessionBus().get_object("org.freedesktop.systemd1", "/org/freedesktop/systemd1", introspect=False)
    asked = [("Description", "An agent's Python script with a memory limit"), ("Slice", "app.slice"),
             ("PIDFDs", dbus.Array([UnixFd(pinned)], signature="h")), ("MemoryMax", dbus.UInt64(LIMIT)),
             ("MemorySwapMax", dbus.UInt64(0)), ("OOMPolicy", "kill"), ("CollectMode", "inactive-or-failed")]
    systemd.StartTransientUnit(unit, "fail", dbus.Array(asked, signature="(sv)"), dbus.Array([], signature="(sa(sv))"),
                               dbus_interface="org.freedesktop.systemd1.Manager", timeout=2)


def attach(pid, began):
    """In the helper: move the interpreter that waits for it. PID and BEGAN say which one that is. If it has ended, the helper has
    another parent now, which could be the agent itself, and nothing may be moved."""
    import signal
    import time

    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_SETMASK, [])
    signal.alarm(3)  # The script waits for this process, so it has to end.
    try:
        if os.getppid() != pid:
            return UNPROVEN
        pinned = os.pidfd_open(pid)
        if os.getppid() != pid or stat(pid)[1] != began:
            return UNPROVEN
        found, client = verdict(pid, os.environ)
    except Exception:
        return UNPROVEN
    of = OF_CLIENT * (list(MARKS).index(client) + 1) if client else 0
    if found != LIMITED:
        return found + of
    unit = f"{UNIT}{os.urandom(12).hex()}.scope"
    try:
        scope(pinned, unit)
        end = time.monotonic() + 1
        while os.path.basename(group(pid)) != unit:
            if time.monotonic() > end:
                return NO_SCOPE + of
            time.sleep(.002)
    except Exception:
        return NO_SCOPE + of
    return LIMITED + of
