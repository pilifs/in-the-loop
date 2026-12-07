"""Fetch and verify a log at its served URL. The caller supplies its validated rehearsal location.

A failed transfer, an absent object and served bytes with the wrong digest remain distinct results.
"""
import gzip
import hashlib
import urllib.error
import urllib.request
import zlib

from measure import perf
import transfer_budget as transfers

CDN_BASE = "https://terminalvalue.net"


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
