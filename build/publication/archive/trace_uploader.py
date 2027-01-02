"""Publish verified trace bytes to the CDN. This module owns R2 credentials and the cache-purge token.
The redaction literal reader also uses its credential reader. All network requests use the transfer budget.
"""
from __future__ import annotations

from datetime import datetime, timezone
from contextvars import ContextVar
from pathlib import Path
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import traceback
import urllib.error
import urllib.parse
import urllib.request

import artifacts
import held_results
import repo_context
import served_logs
import transfers
from measure import perf
from redactor import CheckCache, Redactor, ScanCache, decompress, sha256
from served_logs import CDN_BASE
from trace_store import UploadRecord
from sync_interfaces import Services

# Cloudflare API token with Zone:Read and Cache Purge on the CDN zone; only `unpublish` uses it.
PURGE_TOKEN = Path.home() / ".config" / "llm-traces" / "cloudflare-token"
# An R2 API token for the llm-traces bucket (Object Read & Write): account_id=, access_key_id= and
# secret_access_key= lines. With it, puts and deletes go to R2's S3 API (R2Client); without it, wrangler.
R2_CREDENTIALS = Path.home() / ".config" / "llm-traces" / "r2-credentials"

UPLOAD_JOBS = 4
before_send = ContextVar("before_send", default=None)
PUT_JOBS = 1
REHEARSAL_MARK = "rehearsal"
REHEARSAL_CHECKOUT = "in-the-loop-rehearsal"
WRANGLER_ABSENT = re.compile(r"specified key does not exist|NoSuchKey|\b404\b", re.I)

def cdn_folder(state: Path) -> Path | None:
    """The folder that stands in for the CDN and its bucket (LLM_TRACES_CDN=dir:PATH), as a rehearsal of a promotion
    sets it (rehearsal.py); None for the real ones. It is taken only as a rehearsal sets it, all of it: the
    rehearsal names itself (ITL_REHEARSAL), the folder is in the folder that rehearsal made and marked, and the
    state folder is in there too, so that what a command then records of a log, a publication fact or an upload,
    is never read as said of the CDN. Set any other way (beside the machine's own state folder, beside any state
    folder that is not the rehearsal's, with no rehearsal named, or to anything but a folder) it is refused and
    never passed over: whoever set it meant that nothing be published. Until 2026-12-02 any state folder but
    `~/.local/state` was enough, and the variables of a kept rehearsal left in a shell made `sync.py upload`
    record a log as public that was in a folder."""
    where = os.environ.get("LLM_TRACES_CDN", "")
    if not where:
        return None
    if not where.startswith("dir:") or not where[4:]:
        raise RuntimeError("LLM_TRACES_CDN must be dir:PATH, a folder that stands in for the CDN; nothing was sent anywhere")
    if state.resolve() == (Path.home() / ".local" / "state" / "llm-traces").resolve():
        raise RuntimeError("LLM_TRACES_CDN names a stand-in for the CDN, and the state folder is this machine's own: what was recorded "
                           "there would be read as published; nothing was sent anywhere")
    folder, named = Path(where[4:]), os.environ.get("ITL_REHEARSAL", "")
    root = folder.resolve().parent
    if not named or root.name != named or not (root / REHEARSAL_MARK).is_file() or root not in state.resolve().parents:
        raise RuntimeError("LLM_TRACES_CDN names a stand-in for the CDN, and this is not the rehearsal it belongs to (ITL_REHEARSAL names "
                           "a rehearsal, whose own folder holds the stand-in and the state folder): what was recorded would be read as "
                           "published. Nothing was sent anywhere")
    return folder


def rehearsal_checkout(services: Services) -> str | None:
    """The rehearsal this checkout is the clean clone of, or None. Such a clone knows no remote but a folder, and
    everything else it would write to is a stand-in only in the environment its rehearsal gave the writer: kept
    with `--keep` and entered from an ordinary shell, a command there would reach the real CDN, this machine's
    state folder and its archive."""
    root = services.repo.REPO
    dotgit = root / ".git"
    try:
        if dotgit.is_file():
            prefix, separator, target = dotgit.read_text().strip().partition(": ")
            if prefix != "gitdir" or not separator:
                return None
            worktree = (root / target).resolve()
            common = (worktree / (worktree / "commondir").read_text().strip()).resolve()
            name = (common / REHEARSAL_CHECKOUT).read_text().strip()
            # The shared clone must register this exact working tree. A copied pointer is insufficient.
            backlink = (worktree / (worktree / "gitdir").read_text().strip()).resolve()
            return name if name and worktree.parent == common / "worktrees" and backlink == dotgit.resolve() else None
        if dotgit.exists() or not (root / ".jj/repo").is_file():
            return (dotgit / REHEARSAL_CHECKOUT).read_text().strip() or None
        from git_objects import jj_git_directory
        from run_common import workspaces

        common = jj_git_directory(root)
        if common is None:
            return None
        name = (common / REHEARSAL_CHECKOUT).read_text().strip()
        registered = workspaces(common.parent).values()
        return name if name and any(path and path.resolve() == root.resolve() for path in registered) else None
    except (OSError, ValueError, RuntimeError):
        return None


def rehearsal_state(services: Services) -> str | None:
    """The rehearsal whose folder this command's state folder is in, or None. That folder holds copies of this
    machine's facts with the rehearsal's own added: records that logs are public, at their real addresses, of logs
    it put in a folder."""
    try:
        for parent in services.state.STATE.resolve().parents:
            # The mark names the folder it is in, as a rehearsal writes it: a stray file of that name is none.
            if (parent / REHEARSAL_MARK).is_file() and (parent / REHEARSAL_MARK).read_text().strip() == parent.name:
                return parent.name
    except OSError:
        pass
    return None


def rehearsal_problem(services: Services) -> str | None:
    """Why no command runs here, for what a rehearsal left, or None. Both ways: a rehearsal's clean clone is used
    by that rehearsal alone, with its state folder, and a rehearsal's state folder by its clone alone. Until
    2026-12-02 only the first was asked, of the clone and the rehearsal's name: with a kept rehearsal's
    XDG_STATE_HOME left set in a shell, every command but `upload` ran in any checkout and read that the
    rehearsal's logs were public, and a session's next sync would have written those addresses into its manifest,
    after which nothing uploads the log."""
    clone, state, named = rehearsal_checkout(services), rehearsal_state(services), os.environ.get("ITL_REHEARSAL")
    if clone and not (named == clone == state):
        return (f"this checkout is the clean clone of the rehearsal {clone}, kept to be looked at. No command runs in it outside "
                "that rehearsal: its remote is a stand-in, and everything else it would write to is real")
    if state and state != clone:
        return (f"this command's state folder is the rehearsal {state}'s (XDG_STATE_HOME names a folder of it), and this checkout is "
                "not that rehearsal's clone: what the folder records as public was put in a folder. Nothing was done; unset it")
    return None


def real_cdn(what: str, state: Path | None = None) -> None:
    """Refuse a request to the real CDN, its bucket or its provider while a folder stands in for them."""
    if cdn_folder(repo_context.STATE if state is None else state) is not None:
        raise RuntimeError(f"{what}: a folder stands in for the CDN (LLM_TRACES_CDN), and nothing of a rehearsal reaches the real one")


def fetch_gzip(services: Services, url: str) -> bytes:
    return served_logs.fetch_gzip(url, cdn_folder=services.traces.cdn_folder, base=CDN_BASE)


def fetch_log(services: Services, url: str) -> bytes:
    return served_logs.fetch_log(url, cdn_folder=services.traces.cdn_folder, base=CDN_BASE)


def remote_matches(services: Services, url: str, sha: str) -> bool:
    return served_logs.remote_matches(url, sha, served=services.traces.served)


def served(services: Services, url: str, sha: str) -> str:
    return served_logs.served(url, sha, fetch_log=services.traces.fetch_log)


def upload_jobs(client) -> tuple[int, int]:
    """(logs handled at once, puts at once). Logs overlap their CDN reads with each other and with
    the puts. Through R2's S3 API (R2Client) every log may put at once. Through wrangler, puts run
    one at a time unless LLM_TRACES_PUT_JOBS says otherwise: every wrangler process uses the one
    OAuth login, and whether several that refresh it at once keep it valid is untested."""
    def number(name: str, default: int) -> int:
        try:
            return max(1, int(os.environ.get(name, default)))
        except ValueError:
            return default
    # The host's budget (transfers.py) is what bounds the requests in flight, whoever makes them: these are how many
    # threads of this command wait for its slots, and never more than it has.
    budget = transfers.budget().settings
    jobs = min(number("LLM_TRACES_UPLOAD_JOBS", UPLOAD_JOBS), budget["requests"])
    return jobs, min(number("LLM_TRACES_PUT_JOBS", jobs if client.configured() else PUT_JOBS), budget["writes"])


class R2Client:
    """R2's S3-compatible API, signed with AWS Signature Version 4 (region "auto"), from the token in
    R2_CREDENTIALS: PUT, DELETE and HEAD of one object, standard library only. Thread-safe: it
    keeps no connection. Errors name the S3 error code only, never a key or a signature."""
    SERVICE, REGION = "s3", "auto"

    @staticmethod
    def state_root() -> Path:
        return repo_context.STATE

    def __init__(self, account_id: str, access_key_id: str, secret_access_key: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{32}", account_id):
            raise ValueError(f"{R2_CREDENTIALS}: account_id is not a Cloudflare account id")
        self.host = f"{account_id}.r2.cloudflarestorage.com"
        self.access_key_id, self._secret = access_key_id, secret_access_key

    @staticmethod
    def configured() -> bool:
        return R2_CREDENTIALS.exists()

    @classmethod
    def from_file(cls, path: Path | None = None) -> "R2Client":
        c = read_r2_credentials(path)
        missing = [k for k in ("account_id", "access_key_id", "secret_access_key") if not c.get(k)]
        if missing:
            raise ValueError(f"{path or R2_CREDENTIALS} lacks {', '.join(missing)}")
        return cls(c["account_id"], c["access_key_id"], c["secret_access_key"])

    def signed_headers(self, method: str, path: str, headers: dict[str, str], payload_sha256: str,
                       at: datetime) -> dict[str, str]:
        """headers plus host, x-amz-date, x-amz-content-sha256 and Authorization, every header signed.
        path: the request path, already URI-encoded; no query string is used."""
        amz_date, day = at.strftime("%Y%m%dT%H%M%SZ"), at.strftime("%Y%m%d")
        headers = {**headers, "x-amz-date": amz_date, "x-amz-content-sha256": payload_sha256}
        canon = {k.lower().strip(): " ".join(str(v).split()) for k, v in headers.items()}
        canon.setdefault("host", self.host)
        names = sorted(canon)
        request = "\n".join([method, path, "", *(f"{k}:{canon[k]}" for k in names), "", ";".join(names), payload_sha256])
        scope = f"{day}/{self.REGION}/{self.SERVICE}/aws4_request"
        to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(request.encode()).hexdigest()])
        key = f"AWS4{self._secret}".encode()
        for part in (day, self.REGION, self.SERVICE, "aws4_request"):
            key = hmac.new(key, part.encode(), hashlib.sha256).digest()
        signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
        return {**headers, "host": canon["host"], "Authorization":
                f"AWS4-HMAC-SHA256 Credential={self.access_key_id}/{scope}, SignedHeaders={';'.join(names)}, Signature={signature}"}

    def request(self, method: str, bucket: str, key: str, body: bytes = b"", headers: dict[str, str] | None = None,
                timeout: float = 300) -> int:
        """The response status; raises RuntimeError for any other than 2xx (404 too, except for HEAD)."""
        if method == "PUT":
            from publication_guard.gates import refuse_legacy
            refuse_legacy(repo_context.REPO)
            refuse_legacy(Path.cwd())
        real_cdn(f"R2 {method}", self.state_root())
        path = "/" + urllib.parse.quote(f"{bucket}/{key}", safe="/-_.~")
        signed = self.signed_headers(method, path, headers or {}, hashlib.sha256(body).hexdigest(),
                                     datetime.now(timezone.utc))
        signed.pop("host")  # urllib sends the same Host itself
        req = urllib.request.Request(f"https://{self.host}{path}", data=body if method == "PUT" else None,
                                     method=method, headers=signed)
        perf.count(f"network requests R2 {method}")
        with transfers.budget().admit(f"r2:{bucket}", method, write=method in ("PUT", "DELETE"),
                                      size=len(body) if method == "PUT" else None) as slot:
            if method == "PUT" and (guard := before_send.get()):
                guard()
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    r.read()
                    return r.status
            except urllib.error.HTTPError as e:
                if (method == "HEAD" and e.code == 404) or (e.code == 412 and "if-none-match" in {k.lower() for k in headers or {}}):
                    slot.record["outcome"] = transfers.classify(status=e.code)
                    return e.code
                code = re.search(rb"<Code>([A-Za-z]{1,64})</Code>", e.read(4096) or b"")
                slot.record["outcome"] = transfers.classify(status=e.code)
                if before_send.get() and (e.code in (408, 429) or e.code >= 500):
                    raise served_logs.RetryableRead(f"R2 HTTP {e.code}", e.headers) from None
                raise RuntimeError(f"R2 {method} {bucket}/{key}: HTTP {e.code}"
                                   + (f" {code.group(1).decode()}" if code else "")) from None

    def put(self, bucket: str, key: str, path: Path) -> bool:
        """Create the object if none is there: a log is named by its content, so one already under its name is
        never written over (what it holds is judged by reading it back through the CDN). Whether it was created."""
        return self.request("PUT", bucket, key, path.read_bytes(), {"content-type": "application/gzip", "if-none-match": "*"}) != 412

    def delete(self, bucket: str, key: str) -> None:
        self.request("DELETE", bucket, key)

    def exists(self, bucket: str, key: str) -> bool:
        return self.request("HEAD", bucket, key) != 404


def put_log(services: Services, key: str, path: Path, *, client) -> None:
    """Put a log in R2 at key ("raw-traces/SESSION/SHA.jsonl.gz" in CDN_BUCKET): through the S3 API
    with an R2 token, through wrangler otherwise. Raises RuntimeError if it fails. In a rehearsal the bucket is a
    folder (cdn_folder), which like the bucket creates an object only where there is none."""
    from publication_guard.gates import trace
    folder = services.traces.cdn_folder()
    if trace(services, key, path, folder):
        return
    if folder is not None:
        dest = folder / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{threading.get_ident()}")
        shutil.copyfile(path, tmp)
        try:
            os.link(tmp, dest)
        except FileExistsError:
            pass
        finally:
            os.unlink(tmp)
        perf.count("stand-in CDN puts")
        return
    if client.configured():
        perf.count("r2 puts")
        client.from_file().put(services.traces.CDN_BUCKET, key, path)
        return
    from factory.landing.writer_workspace import configured
    if configured(services.repo.REPO):
        raise RuntimeError("public transfer requires conditional object creation for this destination")
    if not services.traces.WRANGLER.exists():
        raise FileNotFoundError("wrangler is not installed and there is no R2 token; run: python3 llm-dlc/tools/sync.py init")
    # wrangler's put replaces whatever is under the name, where the S3 path only creates: the bucket is asked first,
    # and nothing is sent unless it answers that the name is free (until 2026-12-03 the fallback wrote over an object).
    held = services.traces.wrangler_holds(f"{services.traces.CDN_BUCKET}/{key}", path)
    if held == "same":
        return  # the log is there already: nothing to put
    if held == "other":
        raise RuntimeError(f"the bucket holds other bytes under {key}: nothing was written over")
    if held != "absent":
        raise RuntimeError(f"wrangler could not say what the bucket holds under {key} ({held}): nothing was put, since its put would "
                           "replace an object")
    r = services.traces.wrangler_put(f"{services.traces.CDN_BUCKET}/{key}", path)
    if r.returncode != 0:
        raise RuntimeError(f"wrangler r2 object put failed:\n{r.stdout}{r.stderr}")


def wrangler_get(services: Services, key: str, dest: Path) -> subprocess.CompletedProcess:
    services.traces.real_cdn("wrangler r2 object get")
    perf.count("subprocess wrangler r2 get")
    with transfers.budget().admit("wrangler", "GET") as slot:
        r = subprocess.run([services.traces.NODE, str(services.traces.WRANGLER), "r2", "object", "get", key, "--remote", "--file", str(dest)],
                           cwd=services.traces.CDN_DIR, capture_output=True, text=True, timeout=300,
                           env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        slot.record["outcome"] = "ok" if r.returncode == 0 else "absent" if WRANGLER_ABSENT.search(r.stdout + r.stderr) else "retryable"
        return r


def wrangler_holds(services: Services, key: str, path: Path) -> str:
    """What the bucket holds under a name the fallback is about to put: `absent`, `same` (the bytes of `path`),
    `other` (an object with other bytes), or the reason it could not be told. Two uploaders that both find the
    name free can still both put: wrangler has no put that only creates, which the S3 path has."""
    held = Path(tempfile.mkdtemp(prefix="held-", dir=services.state.STATE if services.state.STATE.is_dir() else None)) / "object"
    try:
        try:
            r = services.traces.wrangler_get(key, held)
        except (OSError, subprocess.SubprocessError) as e:
            return f"{type(e).__name__}: {e}"[:200]
        if r.returncode != 0:
            said = " ".join((r.stdout + r.stderr).split())
            return "absent" if WRANGLER_ABSENT.search(said) else (said[-200:] or f"wrangler ended with {r.returncode}")
        try:
            with open(held, "rb") as theirs, open(path, "rb") as ours:
                return "same" if hashlib.file_digest(theirs, "sha256").digest() == hashlib.file_digest(ours, "sha256").digest() else "other"
        except OSError as e:
            return f"what wrangler fetched could not be read ({e.strerror})"
    finally:
        shutil.rmtree(held.parent, ignore_errors=True)


def wrangler_put(services: Services, key: str, path: Path) -> subprocess.CompletedProcess:
    from publication_guard.gates import refuse_legacy
    refuse_legacy(services.repo.REPO)
    services.traces.real_cdn("wrangler r2 object put")
    perf.count("subprocess wrangler r2 put")
    with transfers.budget().admit("wrangler", "PUT", write=True, size=path.stat().st_size) as slot:
        r = subprocess.run([services.traces.NODE, str(services.traces.WRANGLER), "r2", "object", "put", key, "--remote",
                            "--file", str(path), "--content-type", "application/gzip"],
                           cwd=services.traces.CDN_DIR, capture_output=True, text=True, timeout=300,
                           env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        slot.record["outcome"] = "ok" if r.returncode == 0 else "retryable"
        return r


class UploadStopped(Exception):
    """A log not uploaded because the upload was interrupted before its put started."""


class Uploader:
    """Puts logs in R2, several at once (upload_jobs). Each log is first looked for on the CDN; one
    not served there is verified against its name and scanned, then put, then read back through the
    CDN. Verifying and scanning take turns (the redactor and caches are not shared between
    threads) and read the caches `check` keeps: by the stored .gz bytes, then by content, so a
    log is scanned again only if check has not scanned exactly that content under these rules.
    With LLM_TRACES_FULL=1 nothing is taken from them."""

    def __init__(self, services: Services, redact: Redactor, scans: ScanCache | None = None, checks: CheckCache | None = None,
                 record: UploadRecord | None = None, puts: int = 1, where=None, place=None, require_seal=False) -> None:
        self.services = services
        self.require_seal = require_seal
        self.redact = redact
        self.where = where or self.services.traces.log_path  # (session, log) -> the .gz file to send: a workspace's, or one the archive gave
        # (session, content) -> the .gz file of a log sealed again before its upload: in this checkout's traces, or
        # where a release keeps what it publishes, which changes no workspace.
        self.place = place or (lambda sid, data: self.services.traces.log_path(sid, self.services.traces.store_log(sid, data)["sha256"]))
        self.resealed: dict[tuple[str, str], dict] = {}  # (session, log) -> what it was sealed again as, and why
        self.scans = scans or self.services.state.ScanCache(redact, path=None)
        self.checks = checks or self.services.state.CheckCache(redact, path=None)
        self.record = record or self.services.traces.UploadRecord()
        self.withdrawn = self.services.traces.withdrawn_logs()
        self.cpu, self.puts = threading.Lock(), threading.Semaphore(puts)
        # Set on an interrupt, here or in cmd_upload: a worker freed by it would otherwise start the next
        # queued log before the pool is shut down. A put already running finishes; none starts after.
        self.stopped = threading.Event()

    def __call__(self, sid: str, sha: str) -> str:
        """Put one log in R2 (unless the CDN already serves it) and prove the CDN returns its bytes.
        Nothing the current redactor would change may go public."""
        try:
            return self.upload(sid, sha)
        except BaseException as e:
            if not isinstance(e, Exception):  # KeyboardInterrupt or SystemExit in this worker
                self.stopped.set()
            raise

    def stop_point(self, sid: str, sha: str) -> None:
        if self.stopped.is_set():
            raise UploadStopped(f"log {sha[:12]} of {sid} not uploaded: the upload was interrupted")
        if why := held_results.before_an_upload(self.services.repo.REPO, sid):
            raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: {why[0]}")

    def checked_gzip(self, sid: str, sha: str, path: Path):
        stored = self.checks.snapshot(path, by_stat=False)
        if stored is None:
            raise FileNotFoundError(f"log {sha[:12]} of {sid} is neither stored locally nor on the CDN")
        actual, size, data, gz = stored
        if actual != sha:
            raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: its content does not match its name")
        return size, data, gz

    def upload(self, sid: str, sha: str) -> str:
        self.stop_point(sid, sha)
        if (sid, sha) in self.withdrawn:
            raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: it is on record as withdrawn on this machine")
        url = self.services.traces.log_url(sid, sha)
        if self.services.traces.remote_matches(url, sha):
            transfers.note_public(f"{sid}/{sha}", None)  # a case raised when it served other bytes is over
            self.record.mark(sid, sha, "verified")
            return url
        path = self.where(sid, sha)
        with self.cpu:
            size, data, gz = self.checked_gzip(sid, sha, path)
            found = self.scans.hits(sid, sha, data if data is not None else (lambda gz=gz: decompress(gz)), size)
            if leaks := self.redact.cached_leaks(found):
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: unredacted {leaks}")
            again = self.sealed_again(sid, sha, found, data if data is not None else decompress(gz)) if self.redact.reseals(found) else None
            del data
            if again is not None and (sid, again["sha256"]) in self.withdrawn:
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: sealed again it is log {again['sha256'][:12]}, which is "
                                   "on record as withdrawn on this machine. The withdrawal stands for this log too")
            if again is None:  # as it was sealed; what the rules leave for a person is said, as it always was
                for warning in self.redact.cached_review(found):
                    print(f"warn  {sid[:8]}/{sha[:12]}: {warning}")
        named = sha  # the log a commit names; what goes out is that log, or the one it was sealed again as
        if again is not None:
            sha = again["sha256"]
            url = self.services.traces.log_url(sid, sha)
            print(f"note  {sid[:8]}/{named[:12]}: sealed again as {sha[:12]} before its upload: {again['restored']} marker(s) put back "
                  f"to a value a person approved, {again['marked']} value(s) of review kinds redacted")
        if again is None or not self.services.traces.remote_matches(url, sha):
            if again is not None:
                with self.cpu:
                    gz = self.checked_gzip(sid, sha, again["path"])[2]
            # A path-based transport may open its source after waiting for a PUT slot.
            # Give it the exact gzip checked above, in a private file for the life of this PUT.
            self.services.state.STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix="upload-", suffix=".gz", dir=self.services.state.STATE) as outgoing:
                outgoing.write(gz)
                outgoing.flush()
                del gz
                with self.puts:
                    self.stop_point(sid, named)
                    if {(sid, named), (sid, sha)} & self.services.traces.withdrawn_logs():
                        raise RuntimeError(f"refusing to upload log {named[:12]} of {sid}: it was withdrawn on this machine while its upload waited")
                    self.record.mark(sid, sha, "attempted")
                    self.services.traces.put_log(f"raw-traces/{sid}/{sha}.jsonl.gz", Path(outgoing.name))
        if not self.services.traces.remote_matches(url, sha):
            # Verified from the served URL, apart from the put: a put that created nothing found an object under
            # the log's name, and other bytes there are never written over. That is a person's to look at.
            if self.services.traces.served(url, sha) == "mismatch":
                transfers.note_public(f"{sid}/{sha}", "the CDN serves other bytes under this log's name; nothing was written over")
                raise RuntimeError(f"log {sha[:12]} of {sid}: the CDN serves other bytes under its name at {url}. Nothing was "
                                   "written over; `transfers.py attention` lists it for a person")
            raise RuntimeError(f"uploaded {url} but the CDN does not serve content with sha256 {sha}")
        transfers.note_public(f"{sid}/{sha}", None)
        self.record.mark(sid, sha, "verified")
        if again is not None:
            self.resealed[sid, named] = again  # only now: the log it was sealed again as is public
        return url

    def sealed_again(self, sid: str, sha: str, found: dict, data: bytes) -> dict | None:
        """A log that is not public yet, brought to the decisions in force before it goes out (Rules.resealed): a
        marker whose value a person approved since the log was made is put back to the value, and a value of a review
        kind that nobody approved, which a log made before policy 10 holds as found, becomes its marker. The result
        is another log, with another name: it is stored (`place`), read under the rules like any log, and sealed in
        the private archive beside the one it replaces, which stays there as the commit named it. None when nothing
        changes. When the result would hold what the rules remove (a value put back beside text that makes it a
        credential), nothing is put back and that is said: the log is still sealed again for the values of review
        kinds nobody approved, which a log of before policy 10 holds as found, so none goes out for want of a
        restore. A published log never comes here: `upload` asks the CDN first."""
        for restore in (True, False):
            with perf.phase("seal logs again"):
                new, restored, marked = self.redact.resealed(data, restore=restore)
            self.services.state.remember_marked(self.redact, sid)  # the values it marked are kept here, as for a log made now
            digest = sha256(new)
            if digest == sha:
                if found.get("queryHashes"):
                    raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: URL query hashes remain")
                return None
            entry = self.scans.hits(sid, digest, new)
            leaks = self.redact.cached_leaks(entry)
            if entry.get("queryHashes"):
                leaks.append("url-query-hash")
            if not leaks:
                break
            if not restore:  # marking alone takes values out: this cannot be, and nothing unread goes out if it is
                raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: sealed again it would hold unredacted {leaks}")
            print(f"warn  {sid[:8]}/{sha[:12]}: with {restored} approved value(s) put back it would hold unredacted {leaks}: "
                  "no value is put back in it, and its markers stay")
        del data
        path = self.place(sid, new)
        again = {"sha256": digest, "path": path, "restored": restored, "marked": marked, "bytes": len(new),
                 "lines": new.count(b"\n"), "gzip_bytes": path.stat().st_size}
        del new
        try:  # "seal again": beside the log it replaces, when that one is in the archive (a test's made-up log is not)
            if self.require_seal and artifacts.off():
                raise RuntimeError("cannot publish a replacement without private capture")
            if not artifacts.off():
                archive = artifacts.Archive()
                try:
                    if self.require_seal or archive.db.execute("SELECT 1 FROM objects WHERE access='ordinary' AND digest=? AND encoding='gzip'", (sha,)).fetchone():
                        receipt = archive.seal_log(path, digest, f"llm-dlc/traces/{sid}/logs/{digest}.jsonl.gz", session=sid,
                                         notes={"stage": "sealed again before its upload", "replaces": sha, "restored": restored,
                                                "marked": marked, "workspace": self.services.repo.REPO.name})
                        if self.require_seal and not receipt:
                            raise RuntimeError("could not seal replacement in private archive")
                finally:
                    archive.close()
        except Exception:
            if self.require_seal:
                raise
            self.services.state.log(traceback.format_exc())
        perf.count("trace logs sealed again before their upload")
        return again


def upload_log(services: Services, sid: str, sha: str, redact: Redactor) -> str:
    """One log, as cmd_upload would put it, without its caches."""
    return Uploader(services, redact)(sid, sha)


def cloudflare(method: str, path: str, token: str, body: dict | None = None, *, guard=real_cdn) -> dict:
    guard("the Cloudflare API")
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    perf.count("network requests Cloudflare API")
    with transfers.budget().admit("cloudflare", method, write=method != "GET") as slot:  # a purge is a request like any other
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            slot.record["outcome"] = transfers.classify(status=e.code)
            return json.load(e)


def delete_log(services: Services, sid: str, sha: str, *, client) -> None:
    services.traces.real_cdn("unpublish")
    key = f"raw-traces/{sid}/{sha}.jsonl.gz"
    traces = services.traces
    if client.configured():
        client.from_file().delete(traces.CDN_BUCKET, key)
        return
    with transfers.budget().admit("wrangler", "DELETE", write=True):
        result = subprocess.run([traces.NODE, str(traces.WRANGLER), "r2", "object", "delete",
                                 f"{traces.CDN_BUCKET}/{key}", "--remote"], cwd=traces.CDN_DIR,
                                capture_output=True, text=True, timeout=300,
                                env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
    if result.returncode:
        raise RuntimeError(f"wrangler r2 object delete failed:\n{result.stdout}{result.stderr}")


def purge_url(url: str, *, request=cloudflare) -> None:
    """Evict one URL from every Cloudflare edge cache (including Worker Cache API entries)."""
    if not PURGE_TOKEN.exists():
        raise FileNotFoundError(f"no Cloudflare API token at {PURGE_TOKEN} (llm-dlc/specification.md, Storage)")
    token = PURGE_TOKEN.read_text().strip()
    host = urllib.parse.urlsplit(url).hostname
    zones = request("GET", f"/zones?name={host}", token)
    if not zones.get("success") or not zones.get("result"):
        raise RuntimeError(f"zone lookup for {host} failed: {zones.get('errors')}")
    r = request("POST", f"/zones/{zones['result'][0]['id']}/purge_cache", token, {"files": [url]})
    if not r.get("success"):
        raise RuntimeError(f"cache purge failed: {r.get('errors')}")


def withdrawal_occurrence(services: Services, sid: str, sha: str) -> str:
    """All withdrawals refer to a verified restore of the exact log, in restricted custody."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("invalid session ID or log digest")
    if artifacts.off():
        raise RuntimeError("withdrawal requires archive capture")
    path = services.traces.log_path(sid, sha)
    archive = artifacts.Archive()
    try:
        return archive.snapshot_for_withdrawal(path, str(path.relative_to(services.repo.REPO)), sid, sha)
    except artifacts.Unavailable as e:
        raise RuntimeError(str(e)) from e
    finally:
        archive.close()


def read_r2_credentials(path: Path | None = None) -> dict[str, str]:
    """The key=value lines of the R2 token file (R2_CREDENTIALS), keys lowercased; {} without it."""
    out = {}
    path = path or R2_CREDENTIALS
    if path.exists():
        for line in path.read_text().splitlines():
            k, sep, v = line.strip().partition("=")
            if sep and not k.startswith("#"):
                out[k.strip().lower()] = v.strip().strip('"')
    return out
