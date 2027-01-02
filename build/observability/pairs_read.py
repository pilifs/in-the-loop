"""The sole disclosure point for a stored pairs observation. No refresh or remembered success."""
import time

from factory.base.refs import key
from factory.operational import database, pairs, pairs_policy as policy, pairs_wire

WITHHELD = 403, b'{"schema":"pairs.board/2","state":"withheld"}'
UNAVAILABLE = 503, b'{"schema":"pairs.board/2","state":"unavailable"}'
READING = pairs_wire.Progress.READING, UNAVAILABLE[1]


def _allowed(root):
    cfg = database.config(root)
    return cfg, policy.permit(root, cfg)


def _read(cfg, permit):
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        try:
            if database.has_pairs(db):
                attempt = pairs._current(db, "pair_attempt")
                if attempt["state"] == "reading":
                    if attempt["binding"] != permit.stamp:
                        raise policy.Denied()
                    # An abandoned read must not keep the page waiting indefinitely.
                    return READING if 0 <= pairs.now() - attempt["at"] < 30_000 else None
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
    for pause in (0.03, 0.1, None):
        try:
            result = _read(cfg, permit)
        except policy.Denied:
            return WITHHELD
        except Exception:
            result = None
        if result or not pause:
            break
        time.sleep(pause)  # A publication in progress withholds both versions for about 30 ms.
    try:
        if _allowed(root) != (cfg, permit):
            return WITHHELD
    except Exception:
        return WITHHELD
    if not result or time.monotonic() - start > 1:
        return UNAVAILABLE
    if result is READING:
        return READING
    doc, payload = result
    now = pairs.now()
    if not doc["checkedAtMs"] <= now < doc["expiresAtMs"] or doc["expiresAtMs"] - now < 20_000:
        return UNAVAILABLE
    return 200, payload
