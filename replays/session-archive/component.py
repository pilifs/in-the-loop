"""Exercise the actual prefix planner on invented rendered bytes, with no store or journal."""
from hashlib import sha256
from io import BytesIO

from factory.services import session_archive

WATCH = [session_archive]


def history():
    return iter(())


def answer(given):
    def cut(data):
        return dict(stream="one", session="a", generation=1, normalizer="fixed", redaction="old", decisions="first",
                    length=len(data), digest=sha256(data).hexdigest())

    prior = dict(request="first", inventory="manifest", occurrence=dict(cut(b"ab"), cut="earlier"))
    result = []
    for text, changes in given:
        data = text.encode()
        occurrence = dict(cut(data), previous="earlier") | changes
        plan = session_archive._plan(dict(occurrence=occurrence), BytesIO(data), prior)
        result.append([plan["start"], plan["parent"] is not None, [p["bytes"] for p in plan["parts"]]])
    return result
