"""Witness one trusted reader in a fresh local process. Never included in the offline reader."""
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import subprocess
import tempfile


MAX_ANSWER = 1 << 20


def observe(program: bytes, inputs: bytes) -> tuple[str, int | None, bytes | None]:
    """Pass the staged bytes unchanged. The caller checks the returned document."""
    base = Path(os.environ.get("TMPDIR") or Path.home() / ".cache/in-the-loop")
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base, prefix="exchange-") as tmp:
        root = Path(tmp)
        candidate, questions, out = root / "candidate.pyz", root / "questions.json", root / "out"
        candidate.write_bytes(program)
        questions.write_bytes(inputs)
        out.mkdir()
        command = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
                   "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                   "--ro-bind", candidate, "/candidate.pyz", "--ro-bind", questions, "/questions.json",
                   "--bind", out, "/out", "--remount-ro", "/", "--chdir", "/",
                   "/usr/bin/python3", "-I", "-S", "/candidate.pyz", "answer", "/questions.json",
                   "--out", "/out/answers.json"]
        try:
            code = subprocess.run(command, env={}, timeout=5, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        except subprocess.TimeoutExpired:
            return "timeout", None, None
        except OSError:
            return "failed", None, None
        if code:
            return "failed", code, None
        return _answer(out / "answers.json")


def _answer(path):
    """The process namespace has exited. Never follow a link or wait for a FIFO."""
    try:
        with open(path, "rb", opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_ANSWER:
                return "invalid", 0, None
            # Buffered reads consume short reads. Check for growth and early EOF.
            raw = stream.read(MAX_ANSWER + 1)
            if len(raw) != info.st_size:
                return "invalid", 0, None
            return "returned", 0, raw
    except FileNotFoundError:
        return "missing", 0, None
    except OSError:
        return "invalid", 0, None


def _candidate(path, expected):
    from . import digest

    raw = Path(path).read_bytes()
    if digest(raw) != expected:
        raise ValueError("candidate differs from the trusted program digest")
    code = {k: digest(v) for k, v in sources(raw).items()}
    return dict(programSha256=expected, code=code), raw


def sources(raw):
    import io
    import zipfile

    code = {}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as program:
            for key, name in (("choices", "runner_time.py"), ("rules", "timeout_policy.py")):
                if program.namelist().count(name) != 1:
                    raise ValueError("missing or ambiguous runner source in program")
                code[key] = program.read(name)
    except zipfile.BadZipFile as exc:
        raise ValueError("expected a trusted Python reader archive") from exc
    return code


@contextmanager
def journal(path, schema):
    """One signing key per file. A failed write leaves an uncertain tail for inspection."""
    import time
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from . import decode, digest, encode, files, native, needs_depth_check, witness

    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw()
    pin = digest(public)
    head, sequence, ready = None, 0, True

    def signed(event, encoded):
        envelope = dict(schema=schema, witness=public.hex(), previous=head, sequence=sequence, unixNs=time.time_ns())
        if encoded:
            body = files.object_bytes(envelope, event=files.object_bytes(event, **encoded))
        else:
            body = encode(dict(envelope, event=event))
        # Append the exact signed bytes even for a large registration.
        raw = files.object_bytes(dict(signature=key.sign(body).hex()), body=body)
        # Ordinary records already came from the local encoder. Recheck
        # embedded fragments and possible depth overflow on the exact bytes
        # before staging a transition or writing any part of this record.
        if encoded or needs_depth_check(raw):
            if native.library():
                witness._spans(raw, sequence, head)
            else:
                decode(raw)
        return raw

    def publish(event, *, prepare=None, **encoded):
        """Optional fragments must be canonical JSON from the trusted local encoder."""
        nonlocal head, sequence, ready
        if not ready or stream.closed:
            raise ValueError("witness journal closed or previous append uncertain")
        # A pure admission failure occurs before the first write. After
        # that point any error, including a failed sync, fences this writer.
        ready = False
        try:
            raw = signed(event, encoded)
            published = digest(raw)
            link = sequence, head, published
            commit = prepare(link) if prepare is not None else None
        except Exception:
            ready = True
            raise
        remaining = memoryview(raw + b"\n")
        while remaining:
            written = stream.write(remaining)
            if not written:
                raise OSError("incomplete witness journal write")
            remaining = remaining[written:]
        os.fsync(stream.fileno())
        if commit is not None:
            commit(link)
        publish.link = link
        head, sequence = published, sequence + 1
        ready = True

    # A file sync alone cannot make a new directory entry durable. Create
    # relative to the same open directory that we sync before the first start.
    path = Path(path)
    folder = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        with open(path.name, "xb", buffering=0,
                  opener=lambda name, flags: os.open(name, flags, 0o600, dir_fd=folder)) as stream:
            os.fsync(folder)
            publish.link = None
            yield pin, publish
    finally:
        os.close(folder)


def response(program, item, questions):
    import time
    from . import decode, encode, implementation, same

    start = time.monotonic_ns()
    status, code, raw = observe(program, encode(questions) + b"\n")
    elapsed = time.monotonic_ns() - start
    answers = None
    if raw is not None:
        try:
            if not raw.endswith(b"\n"):
                raise ValueError("missing answer terminator")
            answer = decode(raw[:-1])
            implementation.validate(questions, answer)
            if not same(answer["code"], item["code"]):
                raise ValueError("unexpected answer bytes or code")
            answers = answer
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            status = "invalid"
    return dict(status=status, exit=code, answers=answers, elapsedNs=elapsed)


def run(args):
    from . import bundle, digest, encode, implementation, witness

    request = bundle.read(args.challenge)
    if (set(request) != {"schema", "manifestSha256", "reviewSha256", "questions"}
            or request["schema"] != witness.CHALLENGE):
        raise ValueError("expected a runner challenge")
    bundle._hex(request["reviewSha256"])
    if request["manifestSha256"] is not None:
        bundle._hex(request["manifestSha256"])
    questions = request["questions"]
    implementation.validate_questions(questions)
    if len(args.candidate) > witness.MAX_ATTEMPTS:
        raise ValueError(f"at most {witness.MAX_ATTEMPTS} candidates in one registration")
    programs = [_candidate(*pair) for pair in args.candidate]
    with journal(args.out, witness.FRAME) as (pin, publish):
        publish(dict(challengeSha256=digest(encode(request)), candidates=[item for item, _ in programs]))
        print("Registered", len(programs), "attempts · witness fingerprint", pin, flush=True)
        protocol = witness.Exchange(len(programs), 1, report=False, publish=publish)
        subject = digest(encode(questions))
        for number, (item, program) in enumerate(programs, 1):
            protocol.start(number, 1, subject, program=item["programSha256"])
            event = response(program, item, questions)
            protocol.finish(event, item, questions)
            print(f"Attempt {number} · {event['status']} · {event['elapsedNs']/1e6:.1f} ms", flush=True)
    _, responses = witness.inspect(args.out.read_bytes(), request, pin)
    return int(len(responses) != len(programs))
