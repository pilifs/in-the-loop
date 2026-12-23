#!/usr/bin/env python3
"""What the trace tools treat as sensitive, and how they find it: redaction, leak and review rules.

Standard library only, and no knowledge of this machine: sync.py passes in the literals that are
personal to it. The stamp at the end of this file names these rules and says when they were last
applied to everything. A file older than that has been checked by them and isn't scanned again,
so editing anything above the stamp voids the date until `sync.py stamp` has rescanned.
"""
from __future__ import annotations

import base64
import bisect
import hashlib
import hmac
import io
import json
import re
import string
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, NamedTuple
from urllib.parse import unquote

# The scanner can be imported later than this module in a long-lived client.
LOADED_RULE_CODE = sys._getframe().f_code

# Bump when redaction changes the bytes it produces (5: Codex account identifiers and usage; 6: Codex encrypted
# reasoning; 7: the same quoted in text; 8: signed-URL credentials; 9: preserve whole markers in those parameters;
# 10: a value of a review kind becomes a marker that names it by a keyed id, unless a person approved it;
# 11: hash-shaped values in HTTP query strings are permanently masked in logs; 12: a JSON line is one line whatever
# its strings hold, half a character no longer stops the sealing, and a marker is no password after `-u`).
REDACTION_POLICY = 12
REDACT_KEYS = {"organizationUuid", "accountUuid", "userID",  # account identifiers Claude Code records,
               "creator_user_id", "creator_account_id", "chatgpt_user_id", "chatgpt_account_id"}  # and Codex
# Account usage Codex records with its token counts (plan, credit balance, how much of each limit is used):
# not secret, but about the account, so the whole object goes.
REDACT_OBJECTS = {"rate_limits": "[REDACTED:account-usage]"}
# Opaque ciphertext that only the model's provider can read: Codex records its reasoning, encrypted by OpenAI, under
# `encrypted_content` (in reasoning items, content parts and compaction history). Not a credential, but bytes a reader
# can do nothing with, each a fresh long-token warning that no evidence can vouch for. The string goes, as the
# signature of a Claude thinking block does. Not audited as a leak (`_unscrubbed`): a log stored before policy 6 that
# holds one is no secret's carrier, and its long-token warnings stay what they were.
REDACT_VALUES = {"encrypted_content": "[REDACTED:encrypted-reasoning]"}
# The same ciphertext is a Fernet token (version byte 0x80, then a timestamp whose top bytes are zero), so it starts
# `gAAAAA` in URL-safe base64. Policy 7 removes it wherever an agent quoted it in text: a command's arguments, a tool's
# output, a file it wrote. Like policy 6 it is not audited as a leak (UNAUDITED_KINDS): a log stored before holds no
# secret, and its long-token warnings stay what they were.
UNAUDITED_KINDS = frozenset({"encrypted-reasoning"})
# Email addresses that are public by design or placeholders; every other address is redacted.
PUBLIC_EMAILS = ("@example.com", "@example.org", "@users.noreply.github.com", "noreply@github.com",
                 "noreply@anthropic.com", "git@github.com", "@langfuse.local", "@localhost")
# These kinds are real by construction: a match is this machine's secret or account, so no review
# can waive them.
NEVER_REVIEWED = frozenset({"local-secret", "account-id"})
ACCOUNT_ID_HIT = "account identifier under a known key"

# Credential formats that are recognisable on sight, applied after the personal literals.
# An entry is (kind, pattern), replaced by "[REDACTED:<kind>]", or (kind, pattern, replacement)
# when part of the match must survive: the key of a KEY=VALUE pair, the user of a URL.
# Patterns never match their own replacement, so redaction is idempotent and `leaks` can
# run the same rules over a finished log.
SECRET_PATTERNS = [
    ("anthropic-key", r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    ("langfuse-key", r"[ps]k-lf-[A-Za-z0-9\-]{16,}"),
    ("api-key", r"\bsk-[A-Za-z0-9_\-]{20,}"),  # OpenAI and other sk- keys
    ("github-token", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    ("gitlab-token", r"\bglpat-[A-Za-z0-9_\-]{20,}"),
    ("aws-key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("google-key", r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    ("google-oauth", r"\bya29\.[0-9A-Za-z_\-]{20,}"),
    ("slack-token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    ("slack-webhook", r"https://hooks\.slack\.com/services/[A-Za-z0-9/]+"),
    ("discord-webhook", r"https://(?:[a-z]+\.)?discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_\-]+"),
    ("npm-token", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("huggingface-token", r"\bhf_[A-Za-z0-9]{30,}\b"),
    ("stripe-key", r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{20,}"),
    ("sendgrid-key", r"\bSG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43}"),
    ("encrypted-reasoning", r"(?<![A-Za-z0-9_\-])gAAAAA[A-Za-z0-9_\-]{60,}={0,2}"),  # see UNAUDITED_KINDS
    ("jwt", r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    ("private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----"),
    ("bearer", r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}"),
    ("basic-auth", r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?basic\s+)[A-Za-z0-9+/]{16,}={0,2}",
     r"\1[REDACTED:basic-auth]"),
    # Credentials in URLs and curl arguments: scheme://user:password@host, -u user:password
    ("url-password", r"\b([a-z][a-z0-9+.\-]*://[^/\s:@\"'\\]+):([^@\s/\"'\\\[\$<{%][^@\s/\"'\\]*)@",
     r"\1:[REDACTED:url-password]@"),
    # A marker in the user's name is one piece of it: its own colon separates nothing, and a password after it still goes.
    ("curl-user", r"((?:^|\s)(?:-u|--user)[ =])(?!\$|\[(?!REDACTED:))((?:\[REDACTED:[\w.#-]+\]|[^\s:\"'])++:[^\s\"']+)", r"\1[REDACTED:curl-user]"),
    # The credentials of a signed or presigned URL, in its query: AWS S3 (SigV4 and SigV2), Google Cloud Storage,
    # Azure SAS, CloudFront. A storage host that a repository redirects a download to hands them out (VF-088:
    # repo.spring.io's redirect to its S3 store), short-lived and anonymous, but a credential all the same. The
    # parameter's name is kept, so a reader still sees which kind of URL it was; written plainly, as JSON writes
    # `&` (\u0026), as HTML does (&amp;), and percent-encoded inside another URL. Earlier rules can already
    # have redacted the whole value. A marker is complete only at the same delimiters that end a raw value.
    ("signed-url", r"((?i:(?:[?&]|&amp;|\\u0026|%26|%3F)(?:X-Amz-(?:Credential|Signature|Security-Token)|X-Goog-(?:Credential|Signature)"
                   r"|GoogleAccessId|AWSAccessKeyId|Signature|sig|Key-Pair-Id|Policy)(?:=|%3D)))"
                   r"(?!\[REDACTED:[a-z][a-z0-9]*(?:-[a-z0-9]+)*(?:#[0-9a-f]{16})?\](?:[&\s\"'\\#<>]|\Z))([^&\s\"'\\#<>]{8,})",
     r"\1[REDACTED:signed-url]"),
    # Account identifiers inside strings (a transcript or ~/.claude.json echoed by a tool),
    # where the structural rule in _scrub cannot see the key.
    ("account-id", r"((?:accountUuid|organizationUuid|userID|creator_user_id|creator_account_id|chatgpt_user_id|chatgpt_account_id)"
                   r"\\*[\"']?\s*[:=]\s*\\*[\"']?)([0-9A-Fa-f\-]{32,64}|user-[A-Za-z0-9]{16,64})",
     r"\1[REDACTED:account-id]"),
    # KEY=VALUE and "key": "value" pairs whose key says it is a secret: .env files, shell exports,
    # YAML, JSON. Templates (${VAR}, <placeholder>, {{ }}), ${VAR:-defaults}, expressions, paths,
    # flags and short values are left.
    ("env-secret", r"(?i)(\b[A-Z0-9_]*(?:PASSWORD|PASSWD|PASSPHRASE|SECRET|TOKEN|CREDENTIALS?|"
                   r"(?:SECRET|PRIVATE|API|ACCESS|ENCRYPTION|SIGNING|AUTH|LICENSE|SSH)[_-]?KEY|APIKEY|_AUTH|AUTHORIZATION)"
                   r"[\"']?\s*[=:]\s*[\"']?)(?![\[\$<{%(\-~/])([^\s\"'`()\[\]{}<>,;]{8,})(?=$|[\s\"'`)\]}>,;])",
     r"\1[REDACTED:env-secret]"),
]

# Cheap first tests for rules that are slow on text they do not match: a rule's hint matches
# somewhere in any text the rule matches, so text the hint does not match is skipped, with the
# same result. env-secret backtracks through every word looking for its keywords. Each keyword
# holds one of the hint's words with only letters after it, and the rule needs its separator
# right after the keyword; both compared case-insensitively by the same engine, so ſ, the Kelvin
# sign and dotted İ fold alike. Half the cost on real logs (Nov 3 2026).
HINTS = {"env-secret": r"(?i)(?:pass|secret|token|credential|key|auth)[A-Z0-9_]*[\"']?\s*[=:]"}


class Gate(NamedTuple):
    """What every match of a rule holds: one of `words`, exactly or, with `ignorecase`, compared
    as re.I compares; and a match of `pattern`, which has no lookaround, anchor or \\b, so that it
    matches wherever its text is, whatever surrounds it. Either may be left out; the words are
    tested first, as they are cheaper."""
    words: tuple[str, ...] = ()
    ignorecase: bool = False
    pattern: str = ""


# Per-line gates. A line holds some 50 JSON strings and the rules are some 60, so most of a scan's
# time went into calling rules on strings they cannot match (llm-dlc/performance.md). A string
# holds what its rule's gate names wherever the rule matches it, and then so do the line's strings
# joined, by \0. So the gate is tested once on that joined text, and a rule whose gate fails is
# skipped on every string of the line, with the same result. The redactor's rules run one after
# another on a string, so its later rules see text the earlier ones replaced: a gate there holds
# only until a rule changes the string, and from then on every rule runs. A personal literal gates
# on itself, the username rule on the name, email on @. A rule with no gate runs on every string.
GATES = {
    "anthropic-key": Gate(("sk-ant-",)),
    "langfuse-key": Gate(("k-lf-",)),
    "api-key": Gate(("sk-",)),
    "github-token": Gate(("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_")),
    "gitlab-token": Gate(("glpat-",)),
    "aws-key": Gate(("AKIA",)),
    "google-key": Gate(("AIza",)),
    "google-oauth": Gate(("ya29.",)),
    "slack-token": Gate(("xoxa-", "xoxb-", "xoxp-", "xoxr-", "xoxs-")),
    "slack-webhook": Gate(("https://hooks.slack.com/services/",)),
    "discord-webhook": Gate(("/api/webhooks/",)),
    "npm-token": Gate(("npm_",)),
    "huggingface-token": Gate(("hf_",)),
    "stripe-key": Gate(("k_live_", "k_test_")),
    "sendgrid-key": Gate(("SG.",)),
    "encrypted-reasoning": Gate(("gAAAAA",)),
    "jwt": Gate(("eyJ",)),
    "private-key": Gate(("-----BEGIN ",)),
    "bearer": Gate(("bearer",), ignorecase=True),
    "basic-auth": Gate(("basic",), ignorecase=True),
    "url-password": Gate(("://",), pattern="@"),
    "curl-user": Gate(("-u ", "-u=", "--user ", "--user=")),
    "signed-url": Gate(("x-amz-", "x-goog-", "accessid", "accesskeyid", "sig", "key-pair-id", "policy"), ignorecase=True),
    "account-id": Gate(("accountUuid", "organizationUuid", "userID", "creator_user_id", "creator_account_id",
                        "chatgpt_user_id", "chatgpt_account_id")),
    # Each keyword holds one of these words, and the hint matches in the rule's match: see HINTS,
    # which is then tested on each string of a line that passes.
    "env-secret": Gate(("pass", "secret", "token", "credential", "key", "auth"), ignorecase=True,
                       pattern=HINTS["env-secret"]),
    "windows-user": Gate(("Users",)),
    # Review rules, tested on the strings with colour codes removed; so are their gates.
    "public-ip": Gate(pattern=r"\d\.\d{1,3}\.\d{1,3}\.\d"),  # the end of the first number to the start of the last
    "ipv6": Gate(pattern=r"[0-9A-Fa-f]:[0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}:[0-9A-Fa-f]"),  # three of its five colons or more
    "mac-address": Gate(pattern=r"[0-9A-Fa-f]:[0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}:[0-9A-Fa-f]"),
    "other-home-dir": Gate(("/home/", "/Users/")),
    "auth-header": Gate(("authorization", "cookie", "x-api-key"), ignorecase=True),  # and set-cookie, proxy-...
    "long-token": Gate(pattern=r"[A-Za-z0-9+/_\-]{40}"),
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9\-])")
# EMAIL_RE retries its local part from every character of a run of local-part characters, which
# is quadratic on a long run, @ or not. email_spans finds the same matches in linear time; EMAIL_RE
# stays as their definition and is what the tests compare against.
_LOCAL_CHARS = frozenset(string.ascii_letters + string.digits + "._%+-")  # [A-Za-z0-9._%+\-]
_EMAIL_DOMAIN_RE = re.compile(r"[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9\-])")


def email_spans(s: str):
    """(start, end) of each match of EMAIL_RE.finditer(s). A match holds one @, its local part is
    the run of local-part characters before it, and that run cannot reach back past where the last
    match ended: so each @ is looked at once, and its run is walked back from it."""
    pos = 0
    while (at := s.find("@", pos)) >= 0:
        start = at
        while start > pos and s[start - 1] in _LOCAL_CHARS:
            start -= 1
        if start < at and (m := _EMAIL_DOMAIN_RE.match(s, at + 1)):
            yield start, m.end()
            pos = m.end()
        else:
            pos = at + 1

# Windows account names in paths seen from WSL: /mnt/c/Users/<name>, C:\Users\<name>.
WIN_USER_RE = re.compile(r"((?:/mnt/[A-Za-z]/Users/|[A-Za-z]:\\+Users\\+)(?:[^/\\\s\"'<>|]+))")
WIN_SHARED = {"public", "default", "default user", "all users", "user", "desktop.ini"}

# Findings the redactor does not act on, for a person to judge before a push (`scan`, `check`).
# Each is (kind, pattern, keep): keep(match) says whether the match is worth a warning.
_RESERVED_IP = re.compile(r"^(?:0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\."
                          r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.|22[4-9]\.|2[3-5]\d\."
                          r"|1\.1\.1\.1$|1\.0\.0\.1$|8\.8\.[48]\.[48]$|9\.9\.9\.9$|255\.)")
# A four-part version looks exactly like an IP address, so only its surroundings tell them apart:
# `openjdk version "...`, `java.base@...` (not any `@`: root@<ip> must still warn), or an SDK
# listing whose row goes on to an identifier such as `| ...-graalce`.
VERSION_BEFORE = re.compile(r"(?i)(?:\b(?:version|ver\.?|openjdk|jdk|javac?|adoptium|temurin|corretto|graalvm(?: ce)?)"
                            r"|\b(?:java|jdk)\.[a-z.]+@)[\s\"'=:_\-]*$")
VERSION_AFTER = re.compile(r"\s*\|\s*[\d.]+(?:\+\d+)?-[a-z]")
DECISION_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-D\d{3,}")
REVIEW_PATTERNS = [
    ("public-ip",r"(?<![\w.\-+])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\w.\-+])",
     lambda s: not _RESERVED_IP.match(s)),
    ("ipv6", r"(?<![\w:.])(?:[0-9a-fA-F]{1,4}:){5,7}[0-9a-fA-F]{1,4}(?![\w:])",
     lambda s: s.strip("0:") and not s.lower().startswith(("fe80:", "fd", "fc", "::1", "2001:db8:"))),
    ("mac-address", r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b", lambda s: s.lower() != "00:00:00:00:00:00"),
    ("other-home-dir", r"(?<![\w.])/(?:home|Users)/(?!user\b)[A-Za-z][\w.\-]*", lambda s: True),
    ("auth-header", r"(?i)\b(?:authorization|cookie|set-cookie|x-api-key|proxy-authorization)[\"']?\s*[:=]\s*[\"']?[^\s\"']{8,}",
     lambda s: "[REDACTED" not in s),
    # Long mixed-case strings with digits: API keys of unknown formats, base64 blobs. Hashes
    # (hex, lower case) and UUIDs do not match; integrity hashes, file paths and embedded images
    # (base64 PNG, JPEG, GIF, PDF, WEBP, or anything over 1000 characters) are skipped, and so are the ids
    # of llm-dlc/decisions/ (a record's name, lower-case words and dashes, then -D and a number).
    ("long-token", r"(?<![\w/+=\-])(?!sha(?:1|256|384|512)-)(?=[A-Za-z0-9+/_\-]*\d)(?=[A-Za-z0-9+/_\-]*[a-z])"
                   r"(?=[A-Za-z0-9+/_\-]*[A-Z])[A-Za-z0-9+/_\-]{40,}={0,2}(?![\w/+=\-])",
     lambda s: len(s) < 1000 and not s.startswith(("iVBORw0KGgo", "/9j/", "R0lGOD", "JVBERi0", "UklGR"))
     and ("/" not in s or "+" in s or s.endswith("=")) and not DECISION_ID_RE.fullmatch(s)),
]
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

# A value of one of these kinds is not removed as a secret is: it may identify someone or something, and nobody has
# looked at it. Since policy 10 it is replaced, where a log is made, by a marker that names it, `[REDACTED:kind#id]`,
# unless a person approved exactly that value (the allow list). The id is the first MARKER_ID digits of the value's
# finding id, which for these kinds is keyed (finding_id): the same value gives the same marker in every log made on
# a machine, so a reader can follow it, and a marker says nothing of its value to anyone without the key. A plain
# hash would: every IPv4 address can be hashed in minutes, a MAC address with a known vendor prefix in less, a home
# directory's name from a short list. `#` and not `:` before the id: `long-token:0123...` is a key and a value to the
# env-secret rule, which would redact the marker's own id.
REVIEW_KINDS = frozenset(kind for kind, _, _ in REVIEW_PATTERNS)
MARKER_ID = 16
MARKER_RE = re.compile(r"\[REDACTED:(" + "|".join(sorted(REVIEW_KINDS)) + r")#([0-9a-f]{%d})\]" % MARKER_ID)
MARKER_BYTES_RE = re.compile(MARKER_RE.pattern.encode())
# What stood beside a marked value and went with it (Rules._reach): the rest of a header's value, the dotted tail of
# a token, what was left of a second value that overlapped the first. It names no value and is never put back.
REST = "[REDACTED:rest]"
_TOKEN_MORE = re.compile(r"(?:\.[A-Za-z0-9+/_=\-]+)+")
_QUOTED_VALUE = re.compile(r"[:=]\s*([\"'])")


def unkeyed_id(kind: str, value: str) -> str:
    """A finding's id as it was for every kind until policy 10, and still is for the kinds the redactor removes: a
    plain hash of the kind and the value. The reviewed findings are named by it."""
    return hashlib.sha256(f"{kind}\0{value}".encode(errors="replace")).hexdigest()[:32]


def finding_id(kind: str, value: str, key: bytes | None = None) -> str:
    """Names a finding without repeating it. For a review kind, under a key: HMAC-SHA256 of the kind and the value,
    so that the id (in a marker, in the allow list, in a commit message) cannot be matched to a value by trying
    values. Without a key, or for a kind the redactor removes, the plain hash."""
    if key and kind in REVIEW_KINDS:
        return hmac.new(key, f"{kind}\0{value}".encode(errors="replace"), hashlib.sha256).hexdigest()[:32]
    return unkeyed_id(kind, value)


def marker(kind: str, fid: str) -> str:
    """What stands in a log for a value of a review kind nobody approved: its kind and the start of its keyed id."""
    return f"[REDACTED:{kind}#{fid[:MARKER_ID]}]"


def markers_in(data: bytes) -> dict[str, Counter]:
    """The markers of review kinds in a log's bytes, kind -> marker id -> how often. A marker is plain ASCII with
    nothing JSON escapes, so the bytes are read as they are."""
    found: dict[str, Counter] = {}
    for kind, fid in MARKER_BYTES_RE.findall(data):
        found.setdefault(kind.decode(), Counter())[fid.decode()] += 1
    return found


def _is_version(m: re.Match) -> bool:
    """Whether an address-shaped match is a version number, judged by the text around it."""
    return bool(VERSION_BEFORE.search(m.string, max(0, m.start() - 40), m.start())
                or VERSION_AFTER.match(m.string, m.end()))


QUERY_HASH_MARKER = "[REDACTED:url-query-hash]"
_DIGEST_PREFIX = re.compile(r"^(?:md5|sha(?:1|224|256|384|512))[:-]", re.I)
_B64_DIGEST_BYTES = {16, 20, 28, 32, 48, 64}
_B64_LENGTHS = {n for size in _B64_DIGEST_BYTES for n in ((size * 8 + 5) // 6, 4 * ((size + 2) // 3))}


def _hash_shaped(raw: str) -> bool:
    value = _DIGEST_PREFIX.sub("", unquote(raw), count=1)
    if marker := re.match(r"\[REDACTED:[a-z0-9-]+(?:#[a-f0-9]+)?\]", value):
        value = value[marker.end():]
    if len(value) < 8:
        return False
    if re.fullmatch(r"[A-Fa-f0-9]+", value):
        return len(value) >= 32 or not value.isdigit()
    if len(value) not in _B64_LENGTHS or not value.isascii():
        return False
    standard = value.replace("-", "+").replace("_", "/")
    if standard != value and ("+" in value or "/" in value):
        return False
    try:
        data = base64.b64decode(standard + "=" * (-len(standard) % 4), validate=True)
    except ValueError:
        return False
    canonical = base64.b64encode(data).decode()
    return len(data) in _B64_DIGEST_BYTES and standard in (canonical, canonical.rstrip("="))


# Work inside an HTTP URL only. An encoded URL in an outer parameter has its own query
# separators. Handle that spelling first, stopping at the outer URL's raw separators.
_URL_CHARS = r"""[^\x00-\x20\x7f\s"'<>\\]*"""
_URL_BODY = _URL_CHARS + r"(?:\\(?:/|u0026|u003d)" + _URL_CHARS + r")*"
_PLAIN_URL = re.compile(r"\bhttps?:(?://|\\/\\/)(?=[^/?#\s])" + _URL_BODY, re.I)
_ENCODED_URL = re.compile(r"""\bhttps?%3a%2f%2f[^\s"'<>\\&#]+""", re.I)
_FIELDS = re.compile(r"&amp;|\\u0026|&|\[REDACTED:[a-z0-9-]+(?:#[a-f0-9]+)?\]|#", re.I)
_ENCODED_FIELDS = re.compile(r"%26|%23", re.I)
_NESTED_QUERY = re.compile(r"https?://[^/?#\s][^?#\s]*\?[^=&\s]+(?:=|\\u003d)", re.I)


def _query_values(url: str, encoded: bool, approved) -> str:
    # Sentence and Markdown delimiters after a quoted URL are outside the digest.
    body = url.rstrip(".,;:!?)}")
    question = "%3f" if encoded else "?"
    start = body.lower().find(question)
    if start < 0 or ("%23" if encoded else "#") in body[:start].lower():
        return url
    start += len(question)
    parts = []
    copied = 0

    def field(end):
        nonlocal copied
        chunk = body[start:end]
        sep = re.search(r"%3d" if encoded else r"=|\\u003d", chunk, re.I)
        if not sep or not sep.start():
            return
        value_start = sep.end()
        if not encoded:
            # An unescaped inner URL owns its first query field. Each match consumes its
            # prefix once, even when several download redirects are nested.
            while nested := _NESTED_QUERY.match(chunk, value_start):
                value_start = nested.end()
        raw = chunk[value_start:]
        candidate = unquote(raw) if encoded else raw
        if approved and "[REDACTED:" in candidate:
            candidate = MARKER_RE.sub(lambda m: approved.get((m[1], m[2]), m[0]), candidate)
        if _hash_shaped(candidate):
            replacement = QUERY_HASH_MARKER
        elif raw.endswith("]") and _hash_shaped(candidate.rstrip("]")):
            replacement = QUERY_HASH_MARKER + raw[len(raw.rstrip("]")):]
        else:
            return
        if replacement != raw:
            parts.extend((url[copied:start + value_start], replacement))
            copied = end

    for boundary in (_ENCODED_FIELDS if encoded else _FIELDS).finditer(body, start):
        if boundary[0].startswith("["):
            continue
        field(boundary.start())
        if boundary[0].lower() in ("#", "%23"):
            break
        start = boundary.end()
    else:
        field(len(body))
    return "".join(parts) + url[copied:] if parts else url


def redact_query_hashes(text: str, approved=None) -> str:
    """Permanently remove digest-shaped HTTP query values, preserving the surrounding spelling."""
    if "?" not in text and "%" not in text:
        return text
    if "%" in text and "%3f" in text.lower():
        text = _ENCODED_URL.sub(lambda m: _query_values(m[0], True, approved), text)
    if "?" in text and ("://" in text or r":\/\/" in text):
        text = _PLAIN_URL.sub(lambda m: _query_values(m[0], False, approved), text)
    return text


def query_hashes_in_log(data: bytes) -> bool:
    """Publication transform needed for these log bytes, independent of credential findings."""
    for raw in io.BytesIO(data):
        if b"?" not in raw and b"%" not in raw and b"\\u" not in raw:
            continue
        if b"http" not in raw.lower() and b"\\u" not in raw:
            continue
        line = raw.decode(errors="replace")
        try:
            strings = _strings(json.loads(line))
        except ValueError:
            strings = (line,)
        if any(redact_query_hashes(s) != s for s in strings):
            return True
    return False


def _walk(obj, fn):
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, list):
        return [_walk(v, fn) for v in obj]
    if isinstance(obj, dict):
        return {fn(k): _walk(v, fn) for k, v in obj.items()}
    return obj


def _scrub(obj):
    """Rules that act on JSON structure rather than on strings: account identifiers that
    Claude Code and Codex record under known keys, Codex's account usage, Codex's encrypted
    reasoning, and thinking-block signatures (opaque bytes)."""
    if isinstance(obj, list):
        return [_scrub(v) for v in obj]
    if isinstance(obj, dict):
        return {k: "[REDACTED:account-id]" if k in REDACT_KEYS and isinstance(v, str)
                else REDACT_VALUES[k] if k in REDACT_VALUES and isinstance(v, str)
                else REDACT_OBJECTS[k] if k in REDACT_OBJECTS and v is not None else _scrub(v)
                for k, v in obj.items() if not (k == "signature" and obj.get("type") == "thinking")}
    return obj


def _unscrubbed(obj) -> bool:
    if isinstance(obj, list):
        return any(_unscrubbed(v) for v in obj)
    if isinstance(obj, dict):
        return any((k in REDACT_KEYS and isinstance(v, str) and not v.startswith("[REDACTED"))
                   or (k in REDACT_OBJECTS and v is not None and v != REDACT_OBJECTS[k]) or _unscrubbed(v)
                   for k, v in obj.items())
    return False


def _strings(obj):
    """Every string in a JSON value, keys included."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _strings(v)


def _min_width(rx: re.Pattern) -> int:
    """The fewest characters a match of rx can take: a string shorter than that holds none. 0, so
    that the rule always runs, when the parser that knows it is not there."""
    try:
        return re._parser.parse(rx.pattern, rx.flags).getwidth()[0]
    except Exception:  # noqa: BLE001 - a private module: any failure means "don't know"
        return 0


def _gate_test(gate: Gate | None) -> Callable[[str, str | None], bool] | None:
    """gate as a test of (a line's strings joined, the same lowered if it is all ASCII, else None);
    None when there is no gate. For ASCII text and ASCII words, re.I compares as str.lower does:
    its other folds (ſ, the Kelvin sign, İ, ı) all pair an ASCII letter with a non-ASCII one."""
    if gate is None:
        return None
    words_test = _words_test(gate.words, gate.ignorecase) if gate.words else None
    if not gate.pattern:
        return words_test
    search = re.compile(gate.pattern).search
    if words_test is None:
        return lambda joined, _lowered: search(joined) is not None
    return lambda joined, lowered: words_test(joined, lowered) and search(joined) is not None


def _words_test(words: tuple[str, ...], ignorecase: bool) -> Callable[[str, str | None], bool]:
    if not ignorecase:
        if len(words) == 1:
            word = words[0]
            return lambda joined, _lowered: word in joined
        return lambda joined, _lowered: any(w in joined for w in words)
    search = re.compile("|".join(map(re.escape, words)), re.I).search
    if not all(w.isascii() for w in words):
        return lambda joined, _lowered: search(joined) is not None
    lowered_words = tuple(w.lower() for w in words)
    return lambda joined, lowered: (any(w in lowered for w in lowered_words) if lowered is not None
                                    else search(joined) is not None)


class _Plan(NamedTuple):
    """The rules of a Rules, each with its gate (an index into tests, or -1 for none), the shortest
    string it can match and what it does: finds leaks, finds reviewable text, or redacts."""
    tests: list[Callable[[str, str | None], bool]]
    leaks: list[tuple[int, int, Callable[[str, list], None]]]
    review: list[tuple[int, int, Callable[[str, list], None]]]
    steps: list[tuple[int, int, Callable[[str], str]]]
    marking: list[tuple[int, int, str, re.Pattern, Callable[[str], bool]]] = []  # the review rules, as _mark applies them


def home_pattern(literal: str) -> str:
    """A home component ends at a path separator, including the dashed project spelling."""
    continuation = r"[\w.]" if literal.startswith("-") else r"[\w.\-]"
    return re.escape(literal) + "(?!" + continuation + ")"


def log_lines(text: str) -> list[str]:
    """The lines of a log, or of any other text. A JSON line is one line whatever its strings hold: JSON lets U+2028,
    U+2029 and U+0085 stand unescaped, and str.splitlines cuts there. Neither part is JSON then, so its strings are
    not read as such, and a value after an escaped line break is not found (VF-115). Everything else is cut where
    str.splitlines cuts it."""
    lines = text.splitlines()
    if len(lines) == text.count("\n") + (text[-1:] not in ("", "\n")):
        return lines  # cut at line feeds alone, as nearly every text
    out: list[str] = []
    for row in io.StringIO(text, newline="\n"):
        parts = row.splitlines()
        if len(parts) > 1:
            try:
                json.loads(row)
                parts = [row.removesuffix("\n")]
            except ValueError:
                pass
        out += parts
    return out


class Rules:
    """The rules, with the literals of one machine. Hits come back with no judgement applied:
    what a person has reviewed is the caller's business."""

    def __init__(self, pairs: list[tuple[str, str, int, str]], user: str, marking: tuple | None = None) -> None:
        """marking: (the key as hex, [[kind, value]] a person approved, the ids of findings a person reviewed), or
        None for rules that leave the review kinds in a log as found, as all did until policy 10."""
        self.key = bytes.fromhex(marking[0]) if marking else None
        self.approved = frozenset((kind, value) for kind, value in marking[1]) if marking else frozenset()
        self.approved_values = frozenset(value for _, value in self.approved)
        self.waived = frozenset(marking[2]) if marking and len(marking) > 2 else frozenset()
        self.marked: dict[str, tuple[str, str]] = {}  # finding id -> (kind, value) of what these rules marked: never stored here
        self.marks = 0  # how many values they marked, each occurrence counted
        self.literals = [(kind, re.compile(rf"(?<![A-Za-z0-9]){re.escape(lit)}(?![A-Za-z0-9])" if kind == "hostname"
                                           else home_pattern(lit) if kind == "home" else re.escape(lit), flags), rep)
                         for lit, rep, flags, kind in pairs]
        # Also match right after a literal backslash-n/t/r: JSON echoed inside a tool result
        # keeps its escapes, so there is no word boundary before the name.
        # In a home component, punctuation such as a dot or hyphen can belong to a longer
        # username. Preserve that whole value for the foreign-home marker. An ordinary
        # word in prose and the dashed spelling of a project retain their own boundaries.
        word = re.escape(user)
        self.user_re = (re.compile(rf"(?:(?<!/home/)(?<!/Users/)(?<!-home-)(?<!-Users-)"
                                   rf"(?:(?<=\\[nrt])|(?<![A-Za-z0-9_])){word}\b"
                                   rf"|(?:(?<=/home/)|(?<=/Users/)){word}(?![\w.\-])"
                                   rf"|(?:(?<=-home-)|(?<=-Users-)){word}(?![\w.]))")
                        if len(user) >= 3 else None)
        self._user_hint = (self.user_re, user)  # the name the pattern holds, as long as it is this pattern
        self.secret_res = [(p[0], re.compile(p[1], re.S), p[2] if len(p) > 2 else f"[REDACTED:{p[0]}]")
                           for p in SECRET_PATTERNS]
        self.hints = {kind: re.compile(hint) for kind, hint in HINTS.items()}
        self.review_res = [(kind, re.compile(pattern), keep) for kind, pattern, keep in REVIEW_PATTERNS]
        self._seen: dict[bytes, tuple[list, list]] = {}  # logs repeat each other's lines: see hits_of_text
        # Gates by the pattern they gate, so that a pattern put in place of one of these after
        # construction (tests do) runs ungated. A literal gates on itself, in its case or under re.I.
        self._gates: dict[re.Pattern, Gate] = {
            rx: Gate((lit,), ignorecase=bool(flags & re.I))
            for (_kind, rx, _rep), (lit, _r, flags, _k) in zip(self.literals, pairs) if flags & ~re.I == 0}
        self._gates.update({rx: GATES[kind] for kind, rx, _rep in self.secret_res if kind in GATES})
        self._gates.update({rx: GATES[kind] for kind, rx, _keep in self.review_res if kind in GATES})
        if self.user_re is not None:
            self._gates[self.user_re] = Gate((user,))
        self._gates.update({EMAIL_RE: Gate(("@",)), WIN_USER_RE: GATES["windows-user"]})
        self._plan_key: tuple = ()
        self._plan_value: _Plan | None = None

    @staticmethod
    def _public_email(address: str) -> bool:
        return address.lower().endswith(PUBLIC_EMAILS)

    @staticmethod
    def _win_user(m: re.Match) -> str:
        path = m.group(1)
        prefix, name = re.match(r"(.*[/\\])([^/\\]*)$", path).groups()
        return path if name.lower() in WIN_SHARED else prefix + "user"

    def _may_match(self, kind: str, text: str) -> bool:
        """False only when the rule of this kind cannot match the text: see HINTS."""
        hint = self.hints.get(kind)
        return hint is None or hint.search(text) is not None

    def _user_may_match(self, text: str) -> bool:
        if self.user_re is None:
            return False
        rx, user = self._user_hint
        return rx is not self.user_re or user in text  # the pattern matches the name, case and all

    def _emails_redacted(self, text: str) -> str:
        """EMAIL_RE.sub of the addresses that are not public, by email_spans."""
        out, last = [], 0
        for start, end in email_spans(text):
            address = text[start:end]
            out += [text[last:start], address if self._public_email(address) else "[REDACTED:email]"]
            last = end
        return "".join(out) + text[last:] if out else text

    def _plan(self) -> _Plan:
        """The plan for the rules as they are now: built again when one of the lists of rules or
        the username pattern is replaced."""
        key = (self.literals, self.secret_res, self.user_re, self.review_res, self.hints)
        if self._plan_value is not None and all(a is b for a, b in zip(key, self._plan_key)):
            return self._plan_value
        tests: list = []
        index: dict[Gate, int] = {}

        def gate(rx: re.Pattern) -> int:
            g = self._gates.get(rx)
            if g is None:
                return -1
            if g not in index:
                index[g] = len(tests)
                tests.append(_gate_test(g))
            return index[g]

        def found(kind, rx):
            return lambda s, out: out.extend([(kind, m.group(0)) for m in rx.finditer(s)])

        def hinted(kind, rx):
            def find(s, out):
                if self._may_match(kind, s):
                    out.extend((kind, match.group()) for match in rx.finditer(s))
            return find

        def emails(s, out):
            out += [("email", s[a:b]) for a, b in email_spans(s) if not self._public_email(s[a:b])]

        def win_users(s, out):
            out += [("windows-user", m.group(0)) for m in WIN_USER_RE.finditer(s) if self._win_user(m) != m.group(0)]

        def reviewed(kind, rx, keep):
            return lambda s, out: out.extend([(kind, m.group(0)) for m in rx.finditer(s)
                                              if keep(m.group(0)) and not (kind == "public-ip" and _is_version(m))])

        def literal(rx, rep):
            return lambda t: rx.sub(lambda _m: rep, t)

        def secret(kind, rx, rep):
            return lambda t: rx.sub(rep, t) if self._may_match(kind, t) else t

        leaks = [(gate(rx), _min_width(rx), found(kind, rx)) for kind, rx, _ in self.literals]
        leaks += [(gate(rx), _min_width(rx), (lambda s, out: None) if kind in UNAUDITED_KINDS else hinted(kind, rx))
                  for kind, rx, _ in self.secret_res]  # one entry per rule, in order: tests pair them
        leaks += [(gate(EMAIL_RE), _min_width(EMAIL_RE), emails), (gate(WIN_USER_RE), _min_width(WIN_USER_RE), win_users)]
        steps = [(gate(rx), _min_width(rx), literal(rx, rep)) for _kind, rx, rep in self.literals]
        steps += [(gate(rx), _min_width(rx), secret(kind, rx, rep)) for kind, rx, rep in self.secret_res]
        steps += [(gate(EMAIL_RE), _min_width(EMAIL_RE), self._emails_redacted),
                  (gate(WIN_USER_RE), _min_width(WIN_USER_RE), lambda t: WIN_USER_RE.sub(self._win_user, t))]
        if (rx := self.user_re) is not None:
            leaks.append((gate(rx), _min_width(rx), lambda s, out: out.extend(
                [("username", m.group(0)) for m in rx.finditer(s)] if self._user_may_match(s) else ())))
            steps.append((gate(rx), _min_width(rx), lambda t: rx.sub("user", t) if self._user_may_match(t) else t))
        review = [(gate(rx), _min_width(rx), reviewed(kind, rx, keep)) for kind, rx, keep in self.review_res]
        marking = [(gate(rx), _min_width(rx), kind, rx, keep) for kind, rx, keep in self.review_res]
        self._plan_key, self._plan_value = key, _Plan(tests, leaks, review, steps, marking)
        return self._plan_value

    @staticmethod
    def _passed(tests, joined: str) -> list[bool]:
        """Which gates the strings of one line pass, all tested on the strings joined by \\0."""
        lowered = joined.lower() if joined.isascii() else None
        return [test(joined, lowered) for test in tests]

    def _redacted(self, text: str, steps: list) -> str:
        """The steps of the plan, in order, on one string. steps holds those whose gate the line
        passed; once one changes the string, the gates say nothing about it, so every later step
        of the plan runs."""
        original = text
        for n, (minimum, apply) in steps:
            if len(text) >= minimum:
                text = apply(text)
                if text is not original:
                    for _gate, minimum, apply in self._plan().steps[n + 1:]:
                        if len(text) >= minimum:
                            text = apply(text)
                    return redact_query_hashes(text)
        return redact_query_hashes(text)

    def _steps_of(self, strings: list[str] | None) -> list:
        """(index in the plan, shortest match, step) of the steps whose gate a line's strings pass;
        every step for strings=None."""
        plan = self._plan()
        passed = self._passed(plan.tests, "\x00".join(strings)) if strings is not None else None
        return [(n, (minimum, apply)) for n, (g, minimum, apply) in enumerate(plan.steps)
                if g < 0 or passed is None or passed[g]]

    def string(self, text: str) -> str:
        text = self._redacted(text, self._steps_of(None))
        return self._mark(text, self._markers_of(None)) if self.key is not None else text

    def _markers_of(self, strings: list[str] | None) -> list:
        """(shortest match, kind, pattern, keep) of the review rules whose gate a line's strings pass, tested as the
        scan tests them: on the strings without colour codes. Every rule for strings=None."""
        plan = self._plan()
        if strings is None:
            return [rule[1:] for rule in plan.marking]
        joined = "\x00".join(strings)
        if "\x1b" in joined:
            joined = ANSI_RE.sub("", joined)
        lowered, passed, rules = joined.lower() if joined.isascii() else None, {}, []
        for rule in plan.marking:  # these rules' gates alone: the redacting rules' were tested before they ran
            if (g := rule[0]) >= 0 and g not in passed:
                passed[g] = plan.tests[g](joined, lowered)
            if g < 0 or passed[g]:
                rules.append(rule[1:])
        return rules

    def _approved(self, kind: str, value: str) -> bool:
        """Whether a person decided that this value stays in a log as found: an approved entry of the allow list
        names it, or a reviewed finding does, by its id of either form. An approval is of a value: the same text
        found as another review kind (six pairs of hex digits are a MAC address and an IPv6 address to the rules) is
        the value a person looked at, and stays too."""
        if value in self.approved_values:
            return True
        return bool(self.waived) and (unkeyed_id(kind, value) in self.waived or finding_id(kind, value, self.key) in self.waived)

    @staticmethod
    def _reach(plain: str, kind: str, start: int, end: int) -> int:
        """Where the text that goes with a marked value ends. The rules name the least that makes a finding, and a
        person who reviewed one saw the words around it. Nobody sees them now, so what the value is only the start
        of goes with it: a header to the end of its value (the closing quote when it stands in quotes, else the end
        of the line: `Cookie: a=...; b=...` is found up to the first blank), a token over the dotted parts that
        follow it (a signed token's other fields, the digits of an address it ran into)."""
        reach = end
        if kind == "auth-header":
            quote = plain[start - 1] if start and plain[start - 1] in "\"'" else None
            if quote is None and (m := _QUOTED_VALUE.search(plain, start, end)):
                quote = m.group(1)
            stops = [i for i in (plain.find("\n", end), plain.find("\r", end), plain.find(quote, end) if quote else -1) if i >= 0]
            reach = min(stops) if stops else len(plain)
            while reach > end and plain[reach - 1].isspace():
                reach -= 1
        elif kind == "long-token" and (m := _TOKEN_MORE.match(plain, end)):
            reach = m.end()
        return reach

    def _mark_once(self, text: str, rules: list) -> str:
        """text with each value of a review kind that nobody approved replaced by its marker. The rules read the
        string as the scan does, without colour codes, so a value is found wherever the scan would find it; a code
        inside a value goes with it. Where two rules match overlapping text, the one that starts first stands, the
        longer of two that start together, and of two that match the very same text the later rule (a MAC address
        is one, and not the IPv6 address its six groups also are). What is left of the one that does not stand, and
        what goes with a value (_reach), is replaced by REST: half a token or the rest of a cookie is no finding to
        any rule, and would otherwise go out with nobody having seen it."""
        plain, codes = text, []
        if "\x1b" in text:
            codes = [m.span() for m in ANSI_RE.finditer(text)]
            plain = ANSI_RE.sub("", text) if codes else text
        found = []
        for order, (minimum, kind, rx, keep) in enumerate(rules):
            if len(plain) >= minimum:
                found += [(m.start(), -m.end(), -order, kind, m.group(0)) for m in rx.finditer(plain)
                          if keep(m.group(0)) and not (kind == "public-ip" and _is_version(m)) and not self._approved(kind, m.group(0))]
        if not found:
            return text
        spans, last = [], 0  # [start, end of the value, its marker, end of what goes with it]
        for start, end, _order, kind, value in sorted(found):  # of two rules that match the same text, the later one names it
            end = -end
            if start >= last:
                fid = finding_id(kind, value, self.key)
                self.marked[fid] = (kind, value)
                last = self._reach(plain, kind, start, end)
                spans.append([start, end, marker(kind, fid), last])
            elif (reach := self._reach(plain, kind, start, end)) > last:
                spans[-1][3] = last = reach
        self.marks += len(spans)
        if codes:  # the same places in the string as it is: from a value's first character to its last
            removed, wheres, totals = 0, [], []  # where in `plain` a code stood, how many characters were removed up to and with it
            for a, b in codes:
                wheres.append(a - removed)
                totals.append(removed := removed + b - a)

            def place(i: int) -> int:
                """Where the character at i of `plain` is in `text`: after every code that stood at or before it."""
                n = bisect.bisect_right(wheres, i)
                return i + (totals[n - 1] if n else 0)

            spans = [[place(start), place(end - 1) + 1, rep, place(reach - 1) + 1] for start, end, rep, reach in spans]
        out, last = [], 0
        for start, end, rep, reach in spans:
            out += [text[last:start], rep, REST if reach > end else ""]
            last = reach
        return "".join(out) + text[last:]

    def _mark(self, text: str, rules: list) -> str:
        """_mark_once, and then the rules that redact once more over what it made, and so on until nothing changes: a
        marker can stand where a rule reads its surroundings (the password of a URL, the value of a signed
        parameter), a value can be one only once the value before it is a marker (`/home/a/home/b`: the second is
        no path while a letter stands before it), and the log must be one the rules would leave as it is. Every
        round that changes the text takes a value or a secret out of it, so it ends; the bound is never reached."""
        marked = self._mark_once(text, rules)
        if marked is text or marked == text:
            return text
        steps, every = self._steps_of(None), self._markers_of(None)
        for _ in range(len(text) + 1):
            again = self._mark_once(self._redacted(marked, steps), every)
            if again == marked:
                break
            marked = again
        return marked

    def restored(self, text: str, values: dict[tuple[str, str], str]) -> str:
        """text with each marker put back to its value where `values` has one for (kind, marker id): the approved
        values, by the markers these rules give them."""
        if "[REDACTED:" not in text:
            return text
        return MARKER_RE.sub(lambda m: values.get((m.group(1), m.group(2)), m.group(0)), text)

    def markers_of_approved(self) -> dict[tuple[str, str], str]:
        """(kind, marker id) -> value for every approved value: what `restored` reads."""
        # Under every review kind: an approval is of a value (_approved), and the marker a log holds for it names it by
        # the kind of the rule that found it there, which may be another than the entry's (a MAC address as `ipv6`).
        return {(kind, finding_id(kind, value, self.key)[:MARKER_ID]): value
                for _kind, value in self.approved for kind in REVIEW_KINDS} if self.key else {}

    def resealed(self, log: bytes, restore: bool = True) -> tuple[bytes, int, int]:
        """A finished log brought to the decisions in force, line by line: a marker whose value a person has approved
        since is put back to the value, and a value of a review kind that nobody approved (a log made before policy
        10 holds them) becomes its marker. A line that neither touches keeps its bytes. Returns the log, how many
        markers were put back and how many values were marked. restore=False puts nothing back and only marks: for
        a log in which a value put back would complete something the rules remove."""
        values, out, restored, marked = self.markers_of_approved() if restore else {}, [], 0, 0
        for raw in log.split(b"\n"):
            line = raw.decode(errors="replace")
            try:
                obj = json.loads(line) if line else None
            except ValueError:
                obj = None
            strings = [line] if obj is None else list(_strings(obj))
            scrubbed = {s: new for s in strings if (new := redact_query_hashes(s, values)) != s}
            if scrubbed:
                strings = [scrubbed.get(s, s) for s in strings]
            back = sum(1 for s in strings for m in MARKER_RE.finditer(s) if (m.group(1), m.group(2)) in values) if values else 0
            rules = self._markers_of([self.restored(s, values) for s in strings] if back else strings) if self.key else []
            if not back and not rules and not scrubbed:
                out.append(raw)
                continue
            count = [0]

            def bring(s: str) -> str:
                new = self.restored(scrubbed.get(s, s), values)
                if rules and self.key is not None:
                    new = self._mark(new, rules)
                if new != s:
                    count[0] += 1
                return new

            before = self.marks
            new = bring(line) if obj is None else _walk(obj, bring)
            if not count[0]:
                out.append(raw)
                continue
            restored += back
            marked += self.marks - before
            out.append((new if obj is None else json.dumps(new, ensure_ascii=False, separators=(",", ":"))).encode(errors="replace"))
        return b"\n".join(out), restored, marked

    def __call__(self, jsonl: str) -> bytes:
        """Redact every string (keys included) of every JSON line. Working on decoded
        strings matters: in raw JSON "\\nname" hides the word boundary before "name".
        Deterministic and line-local, so an append-only transcript gives an append-only log."""
        out = []
        for line in log_lines(jsonl):
            try:
                obj = json.loads(line)
            except ValueError:
                line = self._redacted(line, self._steps_of([line]))
                out.append(self._mark(line, self._markers_of([line])) if self.key is not None else line)
                continue
            obj = _scrub(obj)
            steps = self._steps_of(list(_strings(obj)))
            obj = _walk(obj, lambda s: self._redacted(s, steps))
            if self.key is not None and (rules := self._markers_of(list(_strings(obj)))):
                obj = _walk(obj, lambda s: self._mark(s, rules))
            out.append(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
        return ("\n".join(out) + "\n" if out else "").encode(errors="replace")  # half a character has no bytes

    def hits_of_line(self, line: str) -> tuple[list, list]:
        """(what the redactor would still change, what is left for a person), as (kind, value)."""
        leaks: list = []
        reviewable: list = []
        try:
            obj = json.loads(line)
        except ValueError:
            obj, strings = None, [line]
        else:
            strings = list(_strings(obj))
        plan = self._plan()
        joined = "\x00".join(strings)
        passed = self._passed(plan.tests, joined)
        finders = [(minimum, find) for g, minimum, find in plan.leaks if g < 0 or passed[g]]
        if finders:
            for s in strings:
                n = len(s)
                for minimum, find in finders:
                    if n >= minimum:
                        find(s, leaks)
        # Colour codes glue digits onto the words they precede: the review rules, and so their
        # gates, see the strings without them.
        if "\x1b" in joined:
            strings = [ANSI_RE.sub("", s) for s in strings]
            passed = self._passed(plan.tests, "\x00".join(strings))
        reviewers = [(minimum, find) for g, minimum, find in plan.review if g < 0 or passed[g]]
        if reviewers:
            for s in strings:
                n = len(s)
                for minimum, find in reviewers:
                    if n >= minimum:
                        find(s, reviewable)
        if obj is not None and _unscrubbed(obj):
            leaks.append(("account-id", ACCOUNT_ID_HIT))
        return leaks, reviewable

    def hits_of_text(self, text: str) -> tuple[dict[str, Counter], dict[str, Counter]]:
        """hits_of_line over a text, by kind and value. Each snapshot of a log repeats the one
        before it, so a line is scanned once; only a digest of it is kept."""
        leaks: dict[str, Counter] = {}
        reviewable: dict[str, Counter] = {}
        for line in log_lines(text):
            key = hashlib.blake2b(line.encode(errors="replace"), digest_size=16).digest()
            if (hits := self._seen.get(key)) is None:
                hits = self._seen[key] = self.hits_of_line(line)
            for found, into in zip(hits, (leaks, reviewable)):
                for kind, value in found:
                    into.setdefault(kind, Counter())[value] += 1
        return leaks, reviewable


def source_hash() -> str:
    """The hash of this file above its stamp."""
    text = Path(__file__).read_text()
    return hashlib.sha256(text[:text.rindex(_STAMP_MARK)].encode()).hexdigest()


def older_than_stamp(path: Path) -> bool:
    """Whether these rules have already been applied to this file. Rules edited since the stamp
    have not seen it, whatever its age."""
    generated = datetime.fromisoformat(RULES_GENERATED).timestamp()
    return RULES_HASH == source_hash() and path.stat().st_mtime < generated


def write_stamp(generated: str | None = None) -> None:
    """Record these rules as applied to everything up to now, or up to `generated`: the date of the
    last stamp, kept by rules shown to give the same results as the ones stamped then."""
    file = Path(__file__)
    text = file.read_text()
    now = generated or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    head = text[:text.rindex(_STAMP_MARK)]
    file.write_text(head + f"""{_STAMP_MARK}: written by `sync.py stamp`; the hash covers everything above this line.
RULES_HASH = "{source_hash()}"
RULES_GENERATED = "{now}"
RULES_STAMP = f"{{RULES_HASH}}@{{RULES_GENERATED}}"
""")


_STAMP_MARK = "# --- " + "stamp"
# --- stamp: written by `sync.py stamp`; the hash covers everything above this line.
RULES_HASH = "b60f33a969259ceec18b6bbda99868fd0e682946ba98e3f556683695ab09c80e"
RULES_GENERATED = "2026-12-23T23:37:18+00:00"
RULES_STAMP = f"{RULES_HASH}@{RULES_GENERATED}"
