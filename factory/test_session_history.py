"""Invented observations for the offline reader. No provider, exporter, custody or journal."""
from dataclasses import replace
import gzip
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import session_events as cuts, session_history as history, session_journal
from factory.test_session_events import REPO, REVISION, ref, say, target, request, attempt, receipt
from factory.services.session_history import digest, encode, Incomplete

OLD, FIRST, SECOND = "b" * 40, "c" * 40, "d" * 40
RATES = dict(input=1, output=2, cache_read=1, cache_write_5m=1, cache_write_1h=1)


def exchange(day, model, fresh, output):
    start = f"2026-12-{day:02}T10:00:"
    return b"".join(encode(row) + b"\n" for row in [
        dict(type="user", timestamp=start + "00Z", message=dict(content="Count the shapes")),
        dict(type="assistant", timestamp=start + "02Z", requestStart=start + "01Z", effort="high",
             message=dict(id=f"answer-{day}", model=model, content=[dict(type="text", text="Two")],
                          usage=dict(input_tokens=fresh, output_tokens=output))),
    ])


MAIN = exchange(21, "blue", 11, 2)
TAIL = exchange(22, "green", 7, 3)


class Example:
    """A hand-counted inventory with one ITL stream and five other sessions."""

    def __init__(self, origin="traces"):
        self.rows, self.events, self.grants, self.pages, self.objects = [], [], {}, {}, {}
        self.pricing = dict(as_of="2026-12-21", models={"blue": RATES.copy()})
        self.add("old", exchange(20, "blue", 3, 1), origin, [OLD])
        self.add("neighbor", exchange(21, "blue", 13, 1), "providers", [], kind="uncommitted")
        self.add("child", None, "raw", [], kind="helper", visibility="private")
        self.add("scratch", None, "providers", [], visibility="excluded")
        self.add("other", None, "providers", [], kind="uncommitted", visibility="unrelated")
        self.advance(10, MAIN, FIRST)

    def add(self, name, content, origin, commits, *, kind="main", visibility="public", cut=None):
        row = dict(occurrence=name, session=ref(501) if cut else name, origin=origin, current=True,
                   kind=kind, access="restricted" if kind == "helper" else "ordinary", client="codex",
                   stream=ref(800) if cut else None, generation=1 if cut else None, cutId=None, cut=cut,
                   state="excluded" if visibility == "excluded" else "verified", visibility=visibility,
                   sha256=digest(content) if content else None, bytes=len(content) if content else None, commits=commits)
        self.rows.append(row)
        if content:
            sid, sha = ("main" if cut else name), digest(content)
            self.objects[sha] = content
            self.pages[name] = dict(title="Counting " + sid, status="ended", note="Hand-written note", policy=1,
                                    approval=digest(b"first"), gzipBytes=len(gzip.compress(content, mtime=0)),
                                    brief="count" if cut else None)
            self.grants[name] = dict(id=sid, sha256=sha, bytes=len(content), receipt="legacy-verified",
                                     url=f"https://terminalvalue.net/raw-traces/{sid}/{sha}.jsonl.gz")

    def advance(self, n, content, revision, *, revise=False):
        old = self.rows[-1]
        previous = old["cut"]
        if previous:
            old["current"] = False
        cut = ref(n+1)
        sealed = dict(normalizer=ref(301), redaction=ref(302), decisions=ref(303),
                      length=len(content), digest=digest(content))
        if revise:
            self.events.append(say(n+1, "CutRevised", revises=previous, **sealed))
        else:
            prior = {"previous": previous} if previous else {}
            self.events.extend([say(n, "CutObserved", session=ref(501), stream=ref(800), generation=1,
                                    source=ref(n+400), boundary=n, **prior),
                                say(n+1, "CutSealed", observation=ref(n), **sealed)])
        pins = [dict(cut=cut, activity=ref(n+100), basis="ambiguous", authors=[ref(70), ref(71)])]
        self.events.extend([say(n+2, "CutBindingPrepared", attempt=ref(n+110), revision=revision,
                                change=ref(n+130), pins=pins),
                            say(n+3, "CutGitObserved", attempt=ref(n+110), revision=revision,
                                landing=revision, line=REVISION, outcome="accepted")])
        accepted, = cuts.replay(REPO, self.events).joins()
        where = target(n, 1, cut=cut, access="public", encoding="release", purpose="read",
                       representation=ref(n+200), length=len(content), digest=digest(content))
        self.events.extend([accepted, *request(n+4, accepted["id"], where), attempt(n+6, n+5, where),
                            receipt(n+7, n+5, n+6, where)])
        self.add(cut, content, "itl", [revision], cut=cut, kind="tail" if previous else "main")
        self.grants[cut]["receipt"] = ref(n+7)

    def withdraw(self, n):
        cut = ref(n+1)
        self.events.append(say(n+8, "CutWithdrawn", cut=cut, access="public", permission=2,
                               previous=ref(n+4), authority=ref(821)))
        self.deny(cut, "withdrawn")

    def deny(self, name, state):
        next(r for r in self.rows if r["occurrence"] == name)["visibility"] = state
        del self.grants[name], self.pages[name]

    def freeze(self):
        prefix = session_journal.Prefix(digest(encode(self.events)), len(self.events), cuts.replay(REPO, self.events))
        boundary = dict(form=1, repo=REPO, revision=REVISION, head=prefix.head, seq=prefix.seq, prefix=prefix.digest())
        grants = {k: dict(g, metadata=digest(encode(self.pages[k]))) for k, g in self.grants.items()}
        census = encode(dict(boundary=boundary, occurrences=self.rows, grants=grants,
                             revisions=[OLD, FIRST, SECOND, REVISION]))
        edition = encode(dict(boundary=boundary, census=digest(census), pages=self.pages, pricing=self.pricing))
        self.current = history.Pin(REPO, REVISION, prefix.head, prefix.seq, prefix.digest(), digest(census), digest(edition))
        return dict(pin=self.current, current=lambda: self.current, prefix=prefix.export(), census=census,
                    edition=edition, read=self.objects.__getitem__)

    def open(self):
        return history.History(**self.freeze())


class SessionHistory(unittest.TestCase):
    def test_mixed_ranges_keep_commit_pins_separate_from_activity_and_head(self):
        for layout in ("traces", "changes-traces", "llm-dlc-traces"):
            data = Example(layout)
            data.advance(20, MAIN + TAIL, SECOND)
            source = data.open()
            self.assertEqual(source.coverage(), dict(occurrences=7, sessions=6, visible=3, prior=0,
                                                     pendingHelpers=0, withheldHelpers=0,
                                                     states=dict(public=3, excluded=1, private=1, unrelated=1)))
            self.assertEqual(source.trace(OLD)["bindings"][0]["session"], "old")
            self.assertEqual(source.trace(FIRST)["madeBy"], [])
            self.assertEqual(source.trace(FIRST)["bindings"][0]["binding"], digest(MAIN))
            self.assertEqual(source.trace(SECOND)["bindings"][0]["binding"], digest(MAIN + TAIL))
            self.assertEqual(source.trace(REVISION)["state"], "unbound")

    def test_offline_boundary_needs_independent_inventory_and_current_authority(self):
        data = Example()
        frozen = data.freeze()
        for field in ("census", "edition", "prefix"):
            with self.assertRaisesRegex(Incomplete, "missing"):
                history.History(**{**frozen, field: None})
            with self.assertRaisesRegex(Incomplete, "stale"):
                history.History(**{**frozen, field: frozen[field] + b" "})
        source = history.History(**frozen)
        data.current = None
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            source.coverage()
        data.deny("old", "held")
        self.assertEqual(data.open().trace(OLD)["bindings"], [dict(state="held")])
        with self.assertRaisesRegex(Incomplete, "stale"):
            source.trace(OLD)
        with self.assertRaisesRegex(Incomplete, "stale"):
            history.History(**frozen)

    def test_new_pins_cannot_cover_a_gap_duplicate_or_wrong_receipt(self):
        for change in (lambda d: d.rows.pop(), lambda d: d.rows.append(d.rows[0]),
                       lambda d: d.rows[-1].update(commits=[OLD]),
                       lambda d: d.rows[-1].update(visibility="private"),
                       lambda d: d.grants[ref(11)].update(receipt=ref(49)),
                       lambda d: d.rows[2].update(visibility="public"),
                       lambda d: d.rows[0].update(visibility="unknown"),
                       lambda d: d.events.append(say(80, "CutObserved", session=ref(501), stream=ref(800),
                                                     previous=ref(11), generation=1, source=ref(888), boundary=22)),
                       lambda d: d.events.append(say(80, "CutGap", stream=ref(800), previous=ref(11),
                                                     generation=1, reason="incomplete"))):
            data = Example()
            change(data)
            with self.assertRaises(Incomplete):
                data.open()

    def test_itl_correction_or_withdrawal_vetoes_even_a_positive_census(self):
        data = Example()
        data.events.append(say(80, "CutCorrected", receipt=ref(17), reason="invalid-proof"))
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            data.open()
        data = Example()
        data.withdraw(10)
        self.assertEqual(data.open().trace(FIRST)["bindings"], [dict(state="withdrawn")])
        stale = Example()
        stale.events = data.events
        with self.assertRaisesRegex(Incomplete, "withdrawn"):
            stale.open()

    def test_an_omission_from_the_inventory_is_missing_and_never_an_empty_history(self):
        empty = Example()
        for part in (empty.rows, empty.events, empty.grants, empty.pages):
            part.clear()
        unselected = Example()
        unselected.rows[0]["current"] = False
        revised = Example()  # the stream's head stays, so only the full list of cuts can tell
        revised.events.append(say(80, "CutRevised", revises=ref(11), normalizer=ref(301), redaction=ref(302),
                                  decisions=ref(303), length=len(MAIN), digest=digest(MAIN)))
        for data in (empty, unselected, revised):
            with self.assertRaisesRegex(Incomplete, "missing"):
                data.open()

    def test_a_denial_covers_equal_bytes_and_cannot_hide_behind_another_label(self):
        data = Example()
        data.rows.insert(0, dict(data.rows[0], occurrence="copy", origin="providers", kind="uncommitted",
                                 commits=[], current=False, visibility="held"))
        with self.assertRaisesRegex(Incomplete, "held"):
            data.open()
        data = Example()
        data.withdraw(10)
        data.rows[-1]["visibility"] = "unrelated"
        with self.assertRaisesRegex(Incomplete, "withdrawn"):
            data.open()
        data = Example()
        data.rows[0]["kind"] = "tool-output"
        with self.assertRaises(Incomplete):
            data.open()

    def test_released_bytes_and_page_fields_must_be_the_approved_ones(self):
        data = Example()
        sha = data.grants["old"]["sha256"]
        data.objects[sha] = data.objects[sha].replace(b"Two", b"Six")  # the length alone would pass
        with self.assertRaisesRegex(Incomplete, "stale"):
            data.open().export()
        frozen = Example().freeze()
        census, edition = json.loads(frozen["census"]), json.loads(frozen["edition"])
        census["grants"]["old"]["metadata"] = digest(b"another page")
        census = encode(census)
        edition = encode(dict(edition, census=digest(census)))
        pin = replace(frozen["pin"], census=digest(census), edition=digest(edition))
        with self.assertRaisesRegex(Incomplete, "stale"):
            history.History(**{**frozen, "pin": pin, "current": lambda: pin, "census": census, "edition": edition})
