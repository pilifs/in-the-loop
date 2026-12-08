"""Read local storage and OAuth credential literals for redaction. Values stay in the redactor."""
import re
from pathlib import Path

import trace_uploader

# Where the private archive of original outputs keeps its R2 tokens (llm-dlc/tools/artifacts.py): secrets of this
# machine like the one above, so the redactor removes them from every log.
ORIGINALS_CREDENTIALS = Path.home() / ".config" / "in-the-loop"

# Wrangler keeps its OAuth tokens here; the spec forbids printing them, redaction removes them anyway.
WRANGLER_CONFIGS = (Path.home() / ".config" / ".wrangler" / "config" / "default.toml",
                    Path.home() / ".wrangler" / "config" / "default.toml")


def rotating_literals() -> list[str]:
    """The protected literals that change by themselves: wrangler's OAuth tokens, which wrangler replaces whenever a
    command of it finds the access token expired (an hour after the last refresh), whoever runs that command and for
    whichever project. They are redacted like every other secret (personal_literals). They are named apart because
    every cached redaction, scan and check is filed under the literal set (Redactor.fingerprint), so a refresh makes
    the next command in each workspace sync and check every session again (literals_note says so when it happens)."""
    found = []
    for cfg in WRANGLER_CONFIGS:
        try:
            found += re.findall(r'^(?:oauth_token|refresh_token)\s*=\s*"([^"]+)"', cfg.read_text(), re.M)
        except OSError:
            pass
    return found


def storage_literals() -> list[str]:
    secrets = []
    if trace_uploader.PURGE_TOKEN.exists():
        secrets.append(trace_uploader.PURGE_TOKEN.read_text().strip())
    # Both keys; the account id is not a secret (it is in every R2 endpoint) and is left alone.
    secrets += [v for k, v in trace_uploader.read_r2_credentials().items() if k in ("access_key_id", "secret_access_key")]
    # The private archive's tokens (artifacts.py): the writer's and each reader's.
    for credential in sorted(ORIGINALS_CREDENTIALS.glob("r2-originals-*")) if ORIGINALS_CREDENTIALS.is_dir() else []:
        secrets += [v for k, v in trace_uploader.read_r2_credentials(credential).items() if k in ("access_key_id", "secret_access_key")]
    return secrets
