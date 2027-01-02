"""Fetch and verify a log at its served URL. The caller supplies its validated rehearsal location.

A failed transfer, an absent object and served bytes with the wrong digest remain distinct results.
"""
import gzip
import hashlib
import http.client
import urllib.error
import urllib.request
import zlib

from measure import perf
import transfer_budget as transfers

CDN_BASE = "https://terminalvalue.net"
RETRY_AFTER_CEILING = 600


def log_url(sid: str, sha: str, base: str = CDN_BASE) -> str:
    return f"{base}/raw-traces/{sid}/{sha}.jsonl.gz"


class NotInStandIn(FileNotFoundError):
    """The folder that stands in for the CDN has no object under a log's name."""


def fetch_gzip(url: str, *, cdn_folder, base: str = CDN_BASE) -> bytes:
    if (folder := cdn_folder()) is not None:
        try:
            return (folder / url.removeprefix(base + "/")).read_bytes()
        except FileNotFoundError:
            raise NotInStandIn(f"the stand-in for the CDN has nothing at {url}") from None
    perf.count("network requests CDN")
    req = urllib.request.Request(url, headers={"User-Agent": "llm-traces-sync"})
    with transfers.budget().admit("cdn", "GET") as slot:  # a CDN check is a request like any other: admitted, measured
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        slot.record["bytes"] = len(data)
    return data


def fetch_log(url: str, *, cdn_folder, base: str = CDN_BASE) -> bytes:
    return gzip.decompress(fetch_gzip(url, cdn_folder=cdn_folder, base=base))


def served(url: str, sha: str, *, fetch_log) -> str:
    """What the CDN serves at a log's URL, as transfers.classify names it: `ok` (content with that SHA-256),
    `absent` (it answered that there is none), `mismatch` (other bytes under the log's name), `unauthorized`, or
    `retryable` (no usable answer: nothing is known of what it holds)."""
    try:
        return "ok" if hashlib.sha256(fetch_log(url)).hexdigest() == sha else "mismatch"
    except urllib.error.HTTPError as e:
        return transfers.classify(e, status=e.code)
    except NotInStandIn:
        return "absent"
    except (EOFError, gzip.BadGzipFile, zlib.error):
        return "mismatch"
    except OSError:
        return "retryable"


def remote_matches(url: str, sha: str, *, served) -> bool:
    return served(url, sha) == "ok"


class RetryableRead(OSError):
    """No reliable answer about the served bytes."""
    def __init__(self, message, headers=None, *, retry_after=None):
        super().__init__(message)
        if retry_after is None:
            delay = str((headers or {}).get("Retry-After", "")).strip()
            retry_after = 0
            if delay.isascii() and delay.isdecimal():
                # Bound the conversion even for a malformed, very long integer.
                delay = delay.lstrip("0") or "0"
                retry_after = int(delay) if len(delay) <= len(str(RETRY_AFTER_CEILING)) else RETRY_AFTER_CEILING
        self.retry_after = min(RETRY_AFTER_CEILING, max(0, retry_after))


class _CompressedBody:
    """Count the payload even for chunked responses. Check short reads before gzip sees them."""
    def __init__(self, response, record):
        self.response, self.record = response, record
        record["bytes"] = 0

    def read(self, n):
        try:
            data = self.response.read(n)
        except http.client.IncompleteRead as exc:
            self.record["bytes"] += len(exc.partial)
            raise
        self.record["bytes"] += len(data)
        # HTTPResponse.read(n) can return a short prefix without raising. Gzip would
        # accept EOF between members or reject a one-byte header as corrupt.
        if len(data) < n and self.response.length:
            raise RetryableRead("short CDN response")
        return data


def verified_length(url, sha, *, cdn_folder, base=CDN_BASE):
    """Return the uncompressed byte count, or None for a confirmed absence only."""
    def verify(source):
        digest, size = hashlib.sha256(), 0
        with gzip.GzipFile(fileobj=source) as body:
            while chunk := body.read(256 * 1024):
                digest.update(chunk)
                size += len(chunk)
        if digest.hexdigest() != sha:
            raise ValueError("integrity failure at the immutable public content address")
        return size

    try:
        if (folder := cdn_folder()) is not None:
            try:
                with (folder / url.removeprefix(base + "/")).open("rb") as source:
                    return verify(source)
            except FileNotFoundError:
                return None
        perf.count("network requests CDN")
        req = urllib.request.Request(url, headers={"User-Agent": "llm-traces-sync"})
        with transfers.budget().admit("cdn", "GET") as slot:
            with urllib.request.urlopen(req, timeout=60) as response:
                if response.status != 200:
                    raise RetryableRead("incomplete CDN response")
                try:
                    size = verify(_CompressedBody(response, slot.record))
                except EOFError as exc:
                    if response.length == 0 or getattr(response, "chunked", False):
                        raise ValueError("integrity failure in served gzip") from exc
                    raise
                if response.length:
                    raise RetryableRead("short CDN response")
                return size
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        if exc.code in (408, 429) or exc.code >= 500:
            raise RetryableRead(f"CDN HTTP {exc.code}", exc.headers) from exc
        raise ValueError(f"CDN HTTP {exc.code}") from exc
    except (gzip.BadGzipFile, zlib.error) as exc:
        raise ValueError("integrity failure in served gzip") from exc
    except RetryableRead:
        raise
    except (OSError, EOFError, http.client.HTTPException) as exc:
        raise RetryableRead("CDN response unavailable or truncated") from exc
