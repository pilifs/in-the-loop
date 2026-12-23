"""Notes what a test uses: which functions run, which files it reads, which folders it lists and what it starts.

Python loads this file by itself in every process that has its folder on PYTHONPATH, so it also sees the scripts a
test starts. The test runner names a folder in ITL_TEST_USES. Without that, nothing happens here, and no fault in
here may fail a test.

Each process has a file of its own. It gets a line when something is used for the first time in a test case, at once,
because tests also kill what they start:

    P  case  arguments           this process, and the case it was started in
    C  case                      what follows belongs to this case. Empty: to every case of the test file
    F  file  line  function      a function ran
    R  file                      a file of this repository was read
    L  folder                    a folder of it was listed
    S  seen  folder  arguments   a program was started. seen: 1 if it also writes such a file, should it be Python
    X  reason                    something went unseen

A small letter means that every case of the test file uses it, whichever came first: it happened while a module was
loaded, or in a function whose result is kept, and neither happens again for the next case.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FOLDER = os.environ.get("ITL_TEST_USES")
SLOT = 3  # of sys.monitoring. The replay tool uses 4
CUT = 4000  # characters of a program's arguments
NOT_OURS = tuple({f"{prefix}/{lib}/python3" for prefix in (sys.base_prefix, sys.prefix, "/usr", "/usr/local")
                  for lib in ("lib", "lib64")} | {"<"})
_file, _pathname, _seen, _watching = None, None, set(), False
_now, _kept, _keeping = "", set(), False  # the case the test runner is in, what serves later cases too, whether some of it ran


def _write(*fields):
    global _file
    if _keeping and fields[0] in "FRLSX" and _serves_later_cases():
        fields = fields[0].lower(), *fields[1:]
    if _file is not None and fields not in _seen:
        _seen.add(fields)
        line = "\t".join(str(f).replace("\t", " ").replace("\n", " ") for f in fields) + "\n"
        data = line.encode(errors="replace")
        try:
            if os.write(_file, data) == len(data):
                return
        except OSError:
            pass
        # Losing observations must never turn a passing test into a failure.
        fd, _file = _file, None
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.replace(_pathname, _pathname + ".incomplete")
        except OSError:
            pass


def case(name):
    """What is used from now on belongs to the test case NAME."""
    global _now, _keeping
    if _file is not None:
        _now, _keeping = name, False
        _seen.clear()
        os.environ["ITL_TEST_CASE"] = name
        _write("C", name)
        if _watching:
            sys.monitoring.restart_events()


def _open():
    global _file, _pathname
    _file = None
    _seen.clear()
    arguments = "\x1f".join(sys.orig_argv)
    # One server starts processes for many cases.
    own = "" if "forkserver" in arguments or "resource_tracker" in arguments else os.environ.get("ITL_TEST_CASE", "")
    _pathname = f"{FOLDER}/{os.getpid()}-{os.urandom(4).hex()}"
    _file = os.open(_pathname, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC, 0o600)
    _write("P", own, arguments[:CUT])


def _keeps(code, names):
    """Whether what CODE does serves later cases too: it loads a module, functools keeps its result, or it sets a
    name of its module that is still empty. NAMES are the module's."""
    if code.co_name == "<module>":
        return True
    found = names
    for part in code.co_qualname.split("."):
        found = found.get(part) if isinstance(found, dict) else getattr(found, "__dict__", {}).get(part)
    if type(found).__name__ == "_lru_cache_wrapper":
        return True
    import opcode  # here, as most processes never get here and each would wait for it
    sets, steps = opcode.opmap["STORE_GLOBAL"], code.co_code
    return sets in steps[::2] and any(step == sets and not names.get(code.co_names[number])
                                      for step, number in zip(steps[::2], steps[1::2]))


def _serves_later_cases():
    frame = sys._getframe(2)
    while frame and frame.f_code not in _kept:
        frame = frame.f_back
    return frame is not None


def _ran(code, _):
    global _keeping
    if not code.co_filename.startswith(NOT_OURS):
        if _now:
            try:
                if _keeps(code, sys._getframe(1).f_globals):
                    _kept.add(code)
                    _keeping = True
                    sys.monitoring.restart_events()  # what ran before in this case may run again in here
            except Exception as error:
                _write("X", type(error).__name__)
        _write("F", code.co_filename, code.co_firstlineno, code.co_qualname)
    return sys.monitoring.DISABLE  # until the next case


def _reads_code():
    """Whether Python itself reads a file, to run it, to import it or to show a line of it in an error."""
    try:
        frame = sys._getframe(2)  # whoever caused the event
    except ValueError:  # nobody: Python opens the script it was started with
        return True
    name = frame.f_code.co_filename
    if name.startswith("<frozen importlib") or name.endswith("/zipimport.py"):
        return True
    if not name.endswith(("/linecache.py", "/tokenize.py")):
        return False
    while frame and frame.f_code.co_filename.endswith(("/linecache.py", "/tokenize.py", "/traceback.py")):
        frame = frame.f_back
    return not (frame and frame.f_code.co_filename.endswith("/inspect.py"))


def _path(given):
    path = os.path.abspath(os.fsdecode(given))
    return path if path == ROOT or path.startswith(ROOT + "/") else None


def _started(arguments, folder, env):
    env = os.environ if env is None else env
    get = getattr(env, "get", None)
    seen = bool(get and get("ITL_TEST_USES") == FOLDER and get("ITL_TEST_CASE") == os.environ.get("ITL_TEST_CASE")
                and HERE in os.fsdecode(get("PYTHONPATH") or "").split(os.pathsep))
    arguments = [arguments] if isinstance(arguments, (str, bytes, os.PathLike)) else list(arguments)
    _write("S", int(seen), os.fsdecode(folder) if folder else os.getcwd(), "\x1f".join(os.fsdecode(a) for a in arguments)[:CUT])


def _event(event, args):
    if _file is None or event not in EVENTS:
        return
    try:
        if event == "open":
            path, _, flags = args
            if isinstance(path, (str, bytes)) and not (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR)):
                if (path := _path(path)) and not _reads_code():
                    _write("R", path)
        elif event in ("os.listdir", "os.scandir"):
            if not isinstance(args[0], int) and (path := _path(args[0] or ".")) and not _reads_code():
                _write("L", path)
        elif event == "subprocess.Popen":
            _started(args[1], args[2], args[3])
        elif event == "os.system":
            _started(args[0], None, None)
        else:  # os.exec, os.posix_spawn
            _started(args[1], None, args[2])
    except Exception as error:
        _write("X", f"{event}: {type(error).__name__}")


EVENTS = {"open", "os.listdir", "os.scandir", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"}


def _begin():
    global _watching
    _open()
    os.register_at_fork(after_in_child=_open)
    sys.addaudithook(_event)
    try:
        monitor = sys.monitoring
        monitor.use_tool_id(SLOT, "what a test uses")
        monitor.register_callback(SLOT, monitor.events.PY_START, _ran)
        monitor.set_events(SLOT, monitor.events.PY_START)
        _watching = True
    except (AttributeError, ValueError) as error:  # an older Python, or somebody else has the slot
        _write("X", type(error).__name__)


if FOLDER:
    try:
        _begin()
    except Exception:
        _file = None
