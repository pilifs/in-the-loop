"""The sole disclosure point for a stored pairs observation. No refresh or remembered success."""
import time

from factory.base.refs import key
from . import database, pairs, pairs_policy as policy

WITHHELD = 403, b'{"schema":"pairs.board/1","state":"withheld"}'
UNAVAILABLE = 503, b'{"schema":"pairs.board/1","state":"unavailable"}'


def _allowed(root):
    cfg = database.config(root)
    return cfg, policy.permit(root, cfg)


def _read(cfg, permit):
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        try:
            doc, payload, seal = pairs.snapshot(db, cfg, permit)
        finally:
            db.rollback()
    # A rebuild (even by an older tool) invalidates the old snapshot.
    with database.reader(cfg) as db:
        if not database.has_pairs(db) or database.version(db) != database.WRITER:
            return None
        db.execute("BEGIN")
        manifest = pairs._manifest(db, cfg)
        if key(manifest) != seal:
            return None
    return doc, payload


def read(root):
    """No SQLite transaction survives a call. A denial wins even over a failed data read."""
    start = time.monotonic()
    try:
        cfg, permit = _allowed(root)
    except Exception:
        return WITHHELD
    try:
        result = _read(cfg, permit)
    except policy.Denied:
        return WITHHELD
    except Exception:
        result = None
    try:
        if _allowed(root) != (cfg, permit):
            return WITHHELD
    except Exception:
        return WITHHELD
    if not result or time.monotonic() - start > 1:
        return UNAVAILABLE
    doc, payload = result
    now = pairs.now()
    if not doc["checkedAtMs"] <= now < doc["expiresAtMs"] or doc["expiresAtMs"] - now < 20_000:
        return UNAVAILABLE
    return 200, payload
