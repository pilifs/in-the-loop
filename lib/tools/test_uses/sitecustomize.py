"""Notes what a test uses: which functions run, which files it reads, which folders it lists and what it starts.

Python loads this file by itself in every process that has its folder on PYTHONPATH, so it also sees the scripts a
test starts. The test runner names a folder in ITL_TEST_USES. Without that, nothing happens here, and no fault in
here may fail a test.

Each process has a file of its own. It gets a line when something is used for the first time in a test case, at once,
because tests also kill what they start. Only the test runner writes its lines when it ends, as a write can wait long for
a busy disk. If it is killed, its run has no record anyway:

    P  case  program             this process: the case it was started in, and the script or command that it runs
    C  case                      what follows belongs to this case. Empty: to every case of the test file
    F  file  line  function      a function ran
    R  file                      a file of this repository was read, or a Python file elsewhere: it can be a copy
    L  folder                    a folder of it was listed
    E  path                      somebody asked whether it is there, or whether it is a file or a folder
    T  path                      somebody asked for more about it, such as its size or its time
    S  seen  folder  arguments   a program was started. seen: 1 if it also writes such a file, should it be Python
    X  reason                    something went unseen

A small letter means that every case of the test file uses it, whichever came first: it happened while a module was
loaded, or in a function whose result is kept, and neither happens again for the next case.
"""
import atexit
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FOLDER = os.environ.get("ITL_TEST_USES")
SLOT = 3  # of sys.monitoring. The replay tool uses 4
CUT = 4000  # characters of a program's arguments
NOT_OURS = tuple({f"{prefix}/{lib}/python3" for prefix in (sys.base_prefix, sys.prefix, "/usr", "/usr/local")
                  for lib in ("lib", "lib64")} | {"<", __file__})
FILL = {"add", "append", "extend", "setdefault", "update"}
# Python reports no event for a question about a file. These functions of its library ask about the files in their arguments.
ASK = {("<frozen genericpath>", "/genericpath.py"): {**dict.fromkeys(("exists", "lexists", "isfile", "isdir", "islink", "samefile"), "E"),
                                                     **dict.fromkeys(("getsize", "getmtime", "getatime", "getctime"), "T")},
       ("<frozen posixpath>", "/posixpath.py"): {"realpath": "E"},
       "/pathlib/__init__.py": {"Path.stat": "T", "Path.lstat": "T"}}
# Our own code can also ask directly, by calling one of these.
FILE_QUERIES = {"stat", "lstat", "access", "readlink"} | {n for n in vars(os.stat_result) if n.startswith("st_")}
CALLS = {id(call): kind for call, kind in ((os.stat, "T"), (os.lstat, "T"), (os.DirEntry.stat, "T"), (os.readlink, "T"), (os.access, "E"))}
_file, _pathname, _own, _seen, _watching = None, None, None, set(), False
_now, _keeping = "", False  # the case the test runner is in, whether something that serves later cases ran in it
_outer = None  # None for the first runner, "" for a child of a shared fixture, or the case that started it
_lines = None  # in the test runner: what it writes when it ends
_known = {}  # id of a code object -> [itself, its line or "" if it isn't ours, the names of its module it may fill, or KEPT, its ASK]
_watched = {}  # id of a code object -> (its module globals, their state on entry)
_real = {}  # a folder outside this repository -> where it really is
_asked_paths = set()  # absolute metadata queries since the last change to a link or directory
KEPT = "what it does serves later cases too"
MACHINERY = "<frozen importlib", "<frozen zipimport"


def _line(fields):
    return "\t".join(str(f).replace("\t", " ").replace("\n", " ") for f in fields) + "\n"


def _write(*fields):
    inside = _inside() if (_keeping or _watched) and fields[0] in "RLETSX" else ()
    if (inside, fields) not in _seen:
        _seen.add((inside, fields))
        _note(_line(fields), inside)


def _note(line, inside=()):
    if _lines is None:
        _put(line)
    else:
        _lines.append(line if not inside else line[0].lower() + line[1:] if inside is KEPT else (inside, line))


def _settle():
    """At the end of a case. If a function filled something of its module, what ran in it serves later cases too."""
    filled = {key for key, (names, before) in _watched.items() if any(_state(names.get(n)) != old for n, old in before.items())}
    for n in range(len(_lines) - 1, -1, -1):
        if type(_lines[n]) is tuple:
            inside, line = _lines[n]
            _lines[n] = line[0].lower() + line[1:] if filled.intersection(inside) else line
        elif _lines[n].startswith("C\t"):
            break
    _watched.clear()


def _put(text):
    global _file
    if _file is None:
        return
    data, ours = text.encode(errors="replace"), False
    try:
        there = os.fstat(_file)
        ours = (there.st_dev, there.st_ino) == _own  # a program can close every file it has open and open others
        if ours and os.write(_file, data) == len(data):
            return
    except OSError:
        pass
    # Losing observations must never turn a passing test into a failure.
    fd, _file = _file, None
    try:
        if ours:
            os.close(fd)
    except OSError:
        pass
    try:
        os.replace(_pathname, _pathname + ".incomplete")
    except OSError:
        pass


def case(name):
    """What is used from now on belongs to the test case NAME."""
    global _now, _keeping, _lines
    if _file is not None and _outer is None:
        if _lines is None:
            _lines = []
            atexit.register(_end)
        _settle()
        _now, _keeping = name, False
        _seen.clear()
        _real.clear()
        _asked_paths.clear()
        os.environ["ITL_TEST_CASE"] = name
        _write("C", name)
        if _watching:
            sys.monitoring.restart_events()


def _end():
    global _lines
    if _lines is not None:  # not in a fork
        _settle()
        lines, _lines = _lines, None
        _put("".join(lines))


def _program():
    """What this process runs: the full path of a script, or a command by its text. A module such as unittest can do anything."""
    first = sys.argv[0]
    if first == "-c":
        return f"-c {zlib.crc32(sys.orig_argv[-len(sys.argv)].encode('utf-8', 'replace')):x}"
    return "?" if first in ("", "-", "-m") else os.path.abspath(first)


PROGRAM = _program() if FOLDER else None  # now, as the test runner changes sys.argv


def _open():
    global _file, _pathname, _own, _now, _keeping, _lines, _outer
    _file, _now, _keeping, _lines = None, "", False, None  # also in a fork of the test runner
    _seen.clear()
    _watched.clear()
    _real.clear()
    _asked_paths.clear()
    arguments = "\x1f".join(sys.orig_argv)
    # One server starts processes for many cases.
    _outer = os.environ.get("ITL_TEST_CASE")
    if _outer and ("forkserver" in arguments or "resource_tracker" in arguments):
        _outer = ""
    # A nested runner can start at import or class setup, before the first case has a name.
    os.environ["ITL_TEST_CASE"] = _outer or ""
    _pathname = f"{FOLDER}/{os.getpid()}-{os.urandom(4).hex()}"
    _file = os.open(_pathname, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC, 0o600)
    there = os.fstat(_file)
    _own = there.st_dev, there.st_ino
    _write("P", _outer or "", PROGRAM)


def _may_fill(code, names):
    """KEPT for what loads a module or whose result functools keeps. Of others, the names of their module that they set
    or can fill. NAMES are the module's."""
    if code.co_name == "<module>":
        return KEPT
    found = names
    for part in code.co_qualname.split("."):
        found = found.get(part) if isinstance(found, dict) else getattr(found, "__dict__", {}).get(part)
    if type(found).__name__ == "_lru_cache_wrapper":
        return KEPT
    import opcode  # here, as most processes never get here and each would wait for it
    steps, numbers = code.co_code[::2], code.co_code[1::2]
    fills = {code.co_names[number] for step, number in zip(steps, numbers) if step == opcode.opmap["STORE_GLOBAL"]}
    if opcode.opmap["STORE_SUBSCR"] in steps or FILL.intersection(code.co_names):
        fills.update(name for name in code.co_names if issubclass(type(names.get(name)), (dict, list, set)))
    return fills


def _state(value):
    """Notice replacement as well as growth, without asking user objects for truth or equality."""
    kind = type(value)
    if value is None:
        return None
    for base in (dict, list, set):
        if issubclass(kind, base):
            # Share the use if the table is too large to snapshot or changes during iteration.
            if base.__len__(value) > 1024:
                return object()
            try:
                if base is dict:
                    return tuple((id(k), id(v)) for k, v in dict.items(value))
                return tuple(map(id, base.__iter__(value)))
            except RuntimeError:
                return object()
    return bool(value) if any(kind is t for t in (int, float, bool, str, bytes, tuple)) else id(value)


def _inside():
    """KEPT inside something whose work the next case won't repeat. Else the functions around this that may fill
    something of their module: the end of the case shows whether they did."""
    frame, found = sys._getframe(2), ()
    while frame:
        key = id(frame.f_code)
        if key in _watched:
            found += (key,)
        elif (known := _known.get(key)) and known[2] is KEPT:
            return KEPT
        frame = frame.f_back
    return found


def _meet(code):
    """What `_known` says of a code object."""
    if code.co_filename.startswith(NOT_OURS):
        return [code, "", None, next((asks.get(code.co_qualname) for file, asks in ASK.items() if code.co_filename.endswith(file)), None)]
    # An alias can hide the name of stat even when the caller uses a result field such as st_size.
    if not FILE_QUERIES.isdisjoint(code.co_names):
        sys.monitoring.set_local_events(SLOT, code, sys.monitoring.events.CALL)
    return [code, _line((code.co_filename, code.co_firstlineno, code.co_qualname)), None, None]


def _asked(kind, given):
    cls = type(given)
    if cls is int:
        return  # a descriptor
    if cls is not str and cls is not bytes and cls is not os.DirEntry:
        # Calling a custom __fspath__ a second time can change the result or raise.
        # Avoid importing pathlib at the start of every child process.
        paths = sys.modules.get("pathlib")
        if paths is None or (cls is not paths.PosixPath and cls is not paths.PurePosixPath):
            _write("X", "custom path")
            return
    given = os.fsdecode(given)
    if (kind, given) in _asked_paths and not _keeping and not _watched:
        return
    if path := _path(given, relative_to_cwd=True, copies=kind == "T"):
        _write(kind, path)
    if given.startswith("/"):
        _asked_paths.add((kind, given))


def _called(code, _, what, given):
    """Our code calls something in a function that may ask about files directly."""
    if kind := CALLS.get(id(what)):  # at the same place it can call something else the next time
        try:
            _asked(kind, given)
        except Exception as error:
            _write("X", type(error).__name__)


def _ran(code, _):
    global _keeping
    known = _known.get(id(code))
    if known is None:
        known = _known[id(code)] = _meet(code)
    if known[3]:
        frame = sys._getframe(1)
        if not (frame.f_back and frame.f_back.f_code.co_filename == __file__):
            try:
                for name in code.co_varnames[:code.co_argcount]:
                    _asked(known[3], frame.f_locals[name])
            except Exception as error:
                _write("X", type(error).__name__)
        return None  # next time it is asked about another file
    if known[1]:
        inside = ()
        if _now:
            try:
                if known[2] is None:
                    known[2] = _may_fill(code, sys._getframe(1).f_globals)
                if known[2] and id(code) not in _watched:
                    if known[2] is KEPT:
                        _keeping = True
                    else:
                        names = sys._getframe(1).f_globals
                        _watched[id(code)] = names, {name: _state(names.get(name)) for name in known[2]}
                    sys.monitoring.restart_events()  # what ran before in this case may run again in here
                if _keeping or _watched:
                    inside = _inside()
            except Exception as error:
                _write("X", type(error).__name__)
        _note("F\t" + known[1], inside)
    return sys.monitoring.DISABLE  # until the next case


def _of_no_use(path):
    """Whether what is read serves nobody by itself: Python reads a file to run it, to import it or to show a line of it
    in an error, or our code copies a Python file to the same place in another folder. What runs there, or is read there,
    is known to be a copy by its path."""
    try:
        frame = sys._getframe(2)  # whoever caused the event
    except ValueError:  # nobody: Python opens the script it was started with
        return True
    if path and path.endswith(".py"):
        ours = path[len(ROOT):] if path.startswith(ROOT + "/") else None
        caller = frame
        while caller and caller.f_code.co_filename.startswith(NOT_OURS):
            if ours and caller.f_code.co_name == "copyfile":
                # Only an external copy with its folder name can be mapped back by the reader.
                dst = os.path.abspath(os.fsdecode(caller.f_locals["dst"]))
                return "/" in ours[1:] and dst.endswith(ours) and not dst.startswith(ROOT + "/")
            caller = caller.f_back
    name = frame.f_code.co_filename
    if name.startswith(MACHINERY):  # it also looks whether a script is a zip file. Our code can ask a loader for data
        return not frame.f_back or frame.f_back.f_code.co_filename.startswith(MACHINERY)
    if not name.endswith(("/linecache.py", "/tokenize.py")):
        return False
    while frame and frame.f_code.co_filename.endswith(("/linecache.py", "/tokenize.py", "/traceback.py")):
        frame = frame.f_back
    return not (frame and frame.f_code.co_filename.endswith("/inspect.py"))


def _behind(path):
    """Where a path outside this repository leads: a test can link from its own folder into it."""
    folder, name = os.path.split(path)
    if folder not in _real:
        _real[folder] = os.path.realpath(folder)
    path = os.path.join(_real[folder], name)
    try:
        os.readlink(path)
    except OSError:
        return path
    return os.path.realpath(path)


def _path(given, *, relative_to_cwd=False, copies=False):
    given = os.fsdecode(given)
    if not relative_to_cwd and not os.path.isabs(given):
        try:
            os.lstat(given)
        except OSError:
            return None  # low-level operations may be relative to an unknown directory descriptor
    path = os.path.abspath(given)
    if path != ROOT and not path.startswith(ROOT + "/") and not path.startswith(NOT_OURS):
        real = _behind(path)
        if real == ROOT or real.startswith(ROOT + "/"):
            return real
    return path if path == ROOT or path.startswith(ROOT + "/") or copies and path.endswith(".py") and not path.startswith(NOT_OURS) else None


def _started(arguments, folder, env):
    env = os.environ if env is None else env
    get = getattr(env, "get", None)
    # Without the name of a case, as in an environment that was copied at import, its uses count for all of them.
    seen = bool(get and get("ITL_TEST_USES") == FOLDER and get("ITL_TEST_CASE") in ("", os.environ.get("ITL_TEST_CASE"))
                and HERE in os.fsdecode(get("PYTHONPATH") or "").split(os.pathsep))
    arguments = [arguments] if isinstance(arguments, (str, bytes, os.PathLike)) else list(arguments)
    where = os.path.abspath(os.fsdecode(folder)) if folder else os.getcwd()
    _write("S", int(seen), where, "\x1f".join(os.fsdecode(a) for a in arguments)[:CUT])


def _event(event, args):
    if _file is None or event not in EVENTS:
        return
    try:
        if event == "open":
            path, mode, flags = args
            if mode is None and sys._getframe(1).f_code.co_name.startswith("_rmtree"):
                return  # cleaning up opens folders by their name alone
            # An update such as r+ can read the previous contents before writing.
            if isinstance(path, (str, bytes)) and not (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_TRUNC)):
                if (path := _path(path, relative_to_cwd=mode is not None, copies=True)) and not _of_no_use(path):
                    _write("R", path)
        elif event in ("os.listdir", "os.scandir"):
            if not isinstance(args[0], int) and (path := _path(args[0] or ".", relative_to_cwd=True)) and not _of_no_use(None):
                _write("L", path)
        elif event in ("os.symlink", "os.rename", "os.remove"):
            # A temporary link can be replaced between two observations in the same case.
            _real.clear()
            _asked_paths.clear()
        elif event == "subprocess.Popen":
            _started(args[1], args[2], args[3])
        elif event == "os.system":
            _started(args[0], None, None)
        else:  # os.exec, os.posix_spawn
            _started(args[1], None, args[2])
    except Exception as error:
        _write("X", f"{event}: {type(error).__name__}")


EVENTS = {"open", "os.listdir", "os.scandir", "os.symlink", "os.rename", "os.remove",
          "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"}


def _begin():
    global _watching
    _open()
    os.register_at_fork(after_in_child=_open)
    sys.addaudithook(_event)
    try:
        monitor = sys.monitoring
        monitor.use_tool_id(SLOT, "what a test uses")
        monitor.register_callback(SLOT, monitor.events.PY_START, _ran)
        monitor.register_callback(SLOT, monitor.events.CALL, _called)
        monitor.set_events(SLOT, monitor.events.PY_START)
        _watching = True
    except (AttributeError, ValueError) as error:  # an older Python, or somebody else has the slot
        _write("X", type(error).__name__)


if FOLDER:
    try:
        _begin()
    except Exception:
        _file = None
