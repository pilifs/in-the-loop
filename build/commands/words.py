"""How the commands write a time, a length or a long text, so every answer reads alike."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone

_clock = ContextVar("briefing_clock", default=None)


@contextmanager
def at(moment):
    """Render all the sections of one briefing on the same side of midnight."""
    token = _clock.set(moment)
    try:
        yield
    finally:
        _clock.reset(token)


def when(stamp: str | None, now: datetime | None = None) -> str:
    """`2026-12-23T09:30:12Z` as `09:30Z` today, `22 Dec 09:30Z` before, and with the year in another one."""
    try:
        t = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return str(stamp or "?")
    t = t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)
    now = now or _clock.get() or datetime.now(timezone.utc)
    if t.date() == now.date():
        return f"{t:%H:%MZ}"
    return f"{t.day} {t:%b %H:%MZ}" if t.year == now.year else f"{t.day} {t:%b %Y}"


def cut(text, most: int = 160) -> str:
    """The text on one line, and no longer than MOST."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= most else text[:most - 1].rstrip() + "…"


def home(path) -> str:
    from pathlib import Path
    return str(path or "").replace(str(Path.home()), "~", 1)
