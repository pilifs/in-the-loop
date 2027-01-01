"""Use the client with the real program in throwaway repositories.

Run by `cargo test -p itl --test work`, which passes the program to check.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from itl_work import (ACTIVATE, AGENT, PAUSE, UNKNOWN, Conflict, Invalid, Refused, Unavailable, Unrecorded, Work, agent,
                      answer, check, claim, cover, issue, put, record, release, renew, retry, service, settle, there)

KINDS = """
schema = "itl-events/v1"

[Note]
version = 1
role = "input"
latest = true
keys = { run = "run" }
optional = { run = "name", counts = { map = ["name", "number"] }, text = { elsewhere = "a-text" } }

[Run]
version = 1
role = "decision"
"""


def raises(kind, act, reason=None):
    try:
        act()
    except kind as error:
        assert reason in (None, getattr(error, "reason", str(error))) or reason in str(error), error
        return error
    raise AssertionError(f"expected {kind.__name__}")


def compare_with_ledger(checkout, itl, work):
    """Load a small ledger of the old writer, the way ledger_load.py loads the real one."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work"))
    import ledger_load

    (checkout / ".itl/events").mkdir(parents=True)
    for file in (ledger_load.LANDINGS, ledger_load.OTHERS):
        shutil.copy(file, checkout / ".itl/events")
    assert [itl(checkout, *args)[0] for args in (["init"], ["kinds", "update", "--by", "person"])] == [0, 0]
    # One change per request separates each claim from what became of it.
    with ledger_load.Ledger(":memory:") as ledger, patch.object(ledger_load, "BATCH", 1):
        # Unselected commands share a generation with the next selection.
        for name, selected in (("preview", False), ("first", True), ("second", True)):
            ledger.issue("repo", name, "CancelRunGeneration", "run/r", {"run": "r"}, ["answer"] if name == "preview" else [], select=selected)
        # Commands have decoded JSON answers. Even a consumer named "answer"
        # has a separate delivery, with its own note.
        for name, value in [("preview", "not run"), ("first", [1]), ("second", False)]:
            ledger.answer(name, "completed", value)
        # Retried work can be pending even though somebody already tried it.
        ended = {"run": "r", "stage": "done", "commit": "a" * 40, "memberGeneration": 1}
        event = ledger.fact("repo", "RunFinishObserved", "run/r", "first", ended, ["worker"])
        for now in (1, 3):
            lease = ledger.claim("worker", seconds=10, now=now)
            assert ledger.settle(lease, "blocked", {"reason": "fixture"}, now=now + 1)
            assert ledger.retry(event["id"], "worker")
        history = ledger_load.load(ledger, work)
        result = ledger_load.compare(ledger, work, history)
        assert result == ledger_load.compare(ledger, work, history)
    assert result["a value of ledger_kinds.toml became"] == {"the same value": 6, "a name, once a number": 1}
    assert work.status()["requests"] == 16 and result["compared"]["lookups by run"]["checked"] == 1
    assert all(work.show(name)["command"]["answer"] for name in ("preview", "first", "second"))
    assert work.show("preview")["consumers"][0]["note"] is None
    assert not any(row["different"] for row in result["compared"].values()), result
    # A field that nobody declared, or a cause that is no event, stops the load instead of getting lost.
    with ledger_load.Ledger(":memory:") as ledger:
        ledger.fact("repo", "RunFinishObserved", "run/r", "first", {**ended, "more": 1})
        raises(SystemExit, lambda: ledger_load.load(ledger, work), "RunFinishObserved has fields that nobody declared: cause, more")


def run(program, base):
    os.environ["XDG_STATE_HOME"] = str(base / "state")
    # An agent may run this. Without its names, nobody is known to ask.
    for name in [name for name in os.environ if name.startswith(("CLAUDE_", "CODEX_", "ANTIGRAVITY_", "ITL_"))]:
        del os.environ[name]
    me = service("test")

    def repository(name):
        # Two linked checkouts, as `git worktree add` leaves them.
        root = base / name
        (root / "one/.git/worktrees/two").mkdir(parents=True)
        (root / "one/.git/worktrees/two/commondir").write_text("../..\n")
        (root / "two/inside").mkdir(parents=True)
        (root / "two/.git").write_text(f"gitdir: {root}/one/.git/worktrees/two\n")
        (root / "one/.git/HEAD").touch()
        return root

    def itl(where, *args):
        done = subprocess.run([program, "work", *args], cwd=where, capture_output=True, text=True)
        return done.returncode, done.stdout, done.stderr

    # Both checkouts create the journal at once and get the same one.
    main = repository("main")
    one, two = Work(main / "one", program=program, by=me, code="v1"), Work(main / "two/inside", program=program, by=me)
    raises(Unavailable, one.status, "itl work init")
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda place: itl(main / place, "init"), ["one", "two/inside"] * 2))
    assert {code for code, _, _ in made} == {0}, made
    assert len({text.split('"path"')[1] for _, text, _ in made}) == 1 and sum('"new":true' in text for _, text, _ in made) == 1, made

    # The files of one checkout become the journal's kinds, and the journal keeps every version.
    file = main / "one/.itl/events/test.toml"
    kinds = lambda text, *args: (file.write_text(text), itl(main / "one", "kinds", *args))[1]  # noqa: E731
    assert itl(main / "one", "kinds", "check")[0] == 2
    # No component of a declaration path can redirect the import outside the checkout.
    external = base / "external" / "events" / "other.toml"
    external.parent.mkdir(parents=True)
    external.write_text(KINDS)
    for link, target in [(file.parent.parent, external.parent.parent), (file.parent, external.parent), (file, external)]:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
        assert itl(main / "one", "kinds", "update", "--by", "person")[0] != 0
        assert one._call("kinds")["kinds"] == []
        link.unlink()
    conflicting = KINDS.replace("[Note]", '[Note]\nkind = "Other"')
    assert kinds(conflicting, "update", "--by", "person")[0] == 3
    assert one._call("kinds")["kinds"] == []
    code, text, message = kinds(KINDS, "check")
    assert code == 1 and "Run 1 is new" in text and "kinds update" in message, (text, message)
    raises(Refused, lambda: one.apply(record("e", "Note", 1, "run/a", actor=me, inputs=[])), "undeclared")
    assert kinds(KINDS, "update")[0] == 2 and "Copied 2 kinds" in kinds(KINDS, "update", "--by", "person")[1]
    assert kinds(KINDS, "update")[0] == 0 == kinds(KINDS, "check")[0]
    other = KINDS.replace('"number"', '"flag"')
    assert [kinds(other, how)[0] for how in ("check", "update")] == [1, 5] and "version 2" in kinds(other, "check")[1]
    reworded = KINDS.replace('latest = true', 'latest = true\nsays = "Something to know"')
    assert [kinds(reworded, *how)[0] for how in (["check"], ["update", "--by", "unknown"], ["check"])] == [1, 0, 0]
    second = other.replace("version = 1", "version = 2", 1)
    assert kinds(second, "update", "--by", "person")[0] == 0 and "Note 2, which is newer" in kinds(reworded, "check")[1]
    for bad, says in [("schema = 1", "expected schema"), (KINDS + "x", "test.toml: "), (KINDS + "[A]\nversion = 1.5", "A: "),
                      (KINDS + "[A]\nversion = 1\nrole = 'input'\nfacts = { a = 'text' }", "A: a: "), (KINDS + "a = 2026-12-23", "only text")]:
        code, _, message = kinds(bad, "check")
        assert code == 3 and says in message, (bad, message)
    assert [(kind["kind"], kind["version"]) for kind in one._call("kinds")["kinds"]] == [("Note", 1), ("Note", 2), ("Run", 1)]
    # There is no way around the files, and it shows if the journal has something that they do not.
    raises(Invalid, lambda: one.apply({"declare": {"kind": "Mine", "version": 1, "role": "input"}}), "declare a kind in .itl/events")
    assert "No file here declares Run 1" in kinds(KINDS.split("[Run]")[0], "check")[1]
    # What somebody passes by mistake can be anything, so a message only shows where, what belongs there and misspelled options.
    marker = "example-" + "value"
    secret = f"Keep {marker} private, expected on Monday"
    wrong = record("x", "Note", 1, "i", secret, actor=me, inputs=[])
    for change, says in ((wrong, "expected a map"), (record("x", "Note", 1, "i", actor=me, inputs=[secret]), "ASCII characters without spaces"),
                         (settle("c", "x", "k", secret), "expected one of `done`"), ({secret: {}}, "expected one of"), ({"pause": {secret: 1}}, "no fields"),
                         ({"claim": {"consumer": "c", "seconds": 1, "limt": 2}}, "unknown field `limt`"), (check(keys={secret: "x"}, after=0), "a key needs")):
        error = str(raises(Invalid, lambda: one.apply(change), says))
        assert marker not in error and "Monday" not in error, error

    # The largest representable version has no successor to suggest.
    high = KINDS.replace("version = 1", "version = 4294967295", 1)
    assert kinds(high, "update", "--by", "person")[0] == 0
    code, text, _ = kinds(high.replace('"number"', '"flag"'), "check")
    assert code == 1 and "unused version" in text, (code, text)

    # Every change, seen from the other checkout. Text and numbers survive as they are.
    data = {"counts": {"~/{b}": 2**63 - 1, "a": -(2**63)}, "run": "a", "text": {"in": "nowhere"}}
    changes = (record("e", "Note", 1, "run/a", data, actor=agent("claude", "s-1"), inputs=[there("j", "x")], occurred="2026-12-23T03:33:20.125Z",
                      consumers=["c", {"name": "late", "after": 3600}]),
               issue("x", "Run", 1, "run/a", actor=me, inputs=["e"], consumers=["launch"], expect=0), put("mark", 1, 0))
    first = one.apply(*changes, id="first")
    two.apply(put("mark", 2, 1))
    # A repeat says what the first reply said, also after somebody else's change.
    assert one.apply(*changes, id="first") == {**first, "repeated": True} and not first["repeated"]
    shown = two.show("e")
    assert shown["event"]["data"] == data and shown["event"]["occurred"] == "2026-12-23T03:33:20.125Z"
    assert (shown["event"]["actor"]["id"], shown["recorded"]["by"], shown["recorded"]["code"]) == ("s-1", me, "v1")
    assert "occurred" not in two.show("x")["event"]
    held = two.one(claim("c", 60), id="k")
    assert [w["event"]["id"] for w in held["work"]] == ["e"] and two.one(claim("late", 60))["work"] == []
    assert one.one(claim("c", 60))["work"] == []
    failed = record("failed", "Note", 1, "run/a", actor=me, inputs=[])
    one.apply(renew("c", "k", 90), failed, settle("c", "e", "k", "blocked", "failed"))
    one.apply(retry("c", "e"), cover("late", "e", "failed"), answer("x", "started", states=["recorded"]), put("cursor", "a/b", 0))
    again = two.one(claim("c", 60), id="k2")
    assert again["work"][0]["previous"]["id"] == "failed" and two.one(release("c", "e", "k2"))["changed"]
    assert one.value("cursor") == ("a/b", 1) and one.value("none") == (None, 0)
    assert [e["event"]["id"] for e in one.events(run="a")] == ["e"] == [e["event"]["id"] for e in one.events(consumer="c", state="pending")]
    assert [e["event"]["id"] for e in one.events(command_state="started")] == ["x"] == [e["event"]["id"] for e in one.events(input="e")]
    # A check names what a decision rests on. If that moved, the request is refused with one word for it.
    seen = one.status()
    holds = [check(item="run/a", generation=1), check(name="mark", generation=2), check(command="x", state=["started"]),
             check(event="e", consumer="c", state=["pending"], tries=1), check(keys={"run": "a"}, after=seen["events"])]
    assert [reply["changed"] for reply in one.apply(*holds)["replies"]] == [False] * 5 and one.status() == seen
    for moved, reason in [(check(item="run/a", generation=0), "generationMoved"), (check(command="x", state=["recorded"]), "stateMoved"),
                          (check(keys={"run": "a"}, after=0), "newerEvent"), (check(keys={"rum": "a"}, after=0), "undeclared")]:
        raises(Refused, lambda: one.apply(moved, put("never", 1, 0)), reason)
    raises(Invalid, lambda: one.apply({"check": {"item": "run/a"}}), "a check is")
    assert one.value("never") == (None, 0)
    # Several answers about one moment, and the ways to list only what matters.
    told = two.ask({"item": "run/a"}, {"list": {"keys": {"actor": "s-1"}, "data": False}}, {"show": "none"}, {"value": "mark"}, {"status": {}})
    assert (told["head"], told["seq"], told["answers"][2]) == (seen["head"], seen["events"], None)
    assert told["answers"][0] == one.item("run/a") and told["answers"][3] == {"name": "mark", "generation": 2, "value": 2}
    assert [(e["event"]["id"], "data" in e["event"]) for e in told["answers"][1]["events"]] == [("e", False)]
    ids = lambda **how: [e["event"]["id"] for e in one.events(**how)]  # noqa: E731
    assert ids(newest=True) == ids()[::-1] == ["failed", "x", "e"] and ids(newest=True, limit=1) == ["failed"] and ids(newest=True, after=3) == ["x", "e"]
    assert ids(consumer="c", open=True) == ["e"] == ids(consumer="c", state=["pending", "retry"]) and ids(consumer="late", open=True) == [] == ids(consumer="c", state="done")
    assert "data" not in next(one.items("run/", data=False))["latest"]["event"] and "data" not in next(one.events(data=False))["event"]
    raises(Invalid, lambda: one.ask({"list": {"open": True}}), "name the consumer")
    raises(Invalid, lambda: one.ask({"everything": {}}), "everything")
    # One filter must never silently displace another, including aliases.
    assert itl(main / "one", "list", "--key", "run=b", "--key", "run=a")[0] == 2
    assert itl(main / "one", "list", "--kind", "Note", "--key", "kind=Run")[0] == 2
    assert itl(main / "one", "list", "--item", "run/a", "--key", "item=run/b")[0] == 2
    assert itl(main / "one", "list", "--kind", "Note", "--key", "kind=Note") == itl(main / "one", "list", "--kind", "Note")
    assert [(i["item"], i["generation"], i["latest"]["event"]["id"]) for i in one.items("run/")] == [("run/a", 1, "failed")]

    # A command knows the agent that runs it, by the nearest client among its parents, and
    # which tool call or which `itl run` it belongs to. A repeat from elsewhere is still a repeat.
    (base / "codex").symlink_to("/bin/sh")

    def typed(*args, text="", **names):
        done = subprocess.run([base / "codex", "-c", '"$0" work "$@"; exit $?', program, *args], input=text,
                              env={**os.environ, "CODEX_SESSION_ID": "s-2", **names}, cwd=main / "one", capture_output=True, text=True)
        return done.returncode, done.stderr

    def inside(id, by=None, **names):
        request = {"id": id, "changes": [record("by-" + id, "Note", 1, "run/b", actor=UNKNOWN, inputs=[])], **({"by": by} if by else {})}
        assert typed("apply", text=json.dumps(request), **names) == (0, "")
        return one.show("by-" + id)["recorded"]

    asked = inside("a", CODEX_TOOL_CALL_ID="c-1")
    assert asked["by"] == agent("codex", "s-2") and len(asked["call"]["id"]) == 32 and inside("a", CODEX_TOOL_CALL_ID="c-2") == asked
    assert inside("b", CODEX_TOOL_CALL_ID="c-2")["call"] != asked["call"] and "call" not in inside("c")
    # With ITL_HOOKS=off it names nobody by itself. The job runner sets that too, and an agent can have started it.
    off, before = {"CODEX_TOOL_CALL_ID": "c-1", "ITL_HOOKS": "off"}, one.status()
    code, message = typed("apply", text=json.dumps({"id": "d", "changes": [PAUSE]}), **off)
    assert code == 3 and "say who asks" in message and "ITL_HOOKS=off" in message, message
    code, message = typed("claim", "nobody", "--seconds", "1", **off)
    assert code == 2 and "say who asks with --by agent" in message and "ITL_HOOKS=off" in message and one.status() == before, message
    # Only the explicit shorthand can ask for a session ID. A partial
    # identity, positional array or duplicate field must not record one.
    for by in ('["agent"]', '{"kind":"agent","id":null}', '{"kind":"agent","kind":"agent"}'):
        text = '{"id":"bad-by","changes":[{"pause":{}}],"by":' + by + '}'
        assert typed("apply", text=text, **off)[0] == 3
    assert "line 2" in typed("apply", text='{"id":"bad-by","changes":[{"pause":{}}],\n"by":{"kind":5}}', **off)[1] and one.status() == before
    explicit = inside("d", AGENT, **off)
    assert explicit["by"] == asked["by"] and "call" not in explicit
    assert inside("e", UNKNOWN, **off)["by"] == UNKNOWN and typed("claim", "nobody", "--seconds", "1", "--by", "agent", **off) == (0, "")
    assert inside("f", AGENT, ITL_EVENT_INVOCATION="ab" * 16, ITL_HOOKS="off")["call"] == {"id": "ab" * 16}
    # Here either no agent runs this, or one whose names were removed above.
    raises(Invalid, lambda: Work(main / "one", program=program, by=AGENT).apply(PAUSE), "by: ")
    assert itl(main / "one", "claim", "nobody", "--seconds", "1", "--by", "agent")[0] == 2

    # Every refusal has its own class, and none of them records anything.
    head = one.status()["head"]
    raises(Conflict, lambda: one.apply(PAUSE, id="k"))
    raises(Conflict, lambda: one.apply(record("e", "Note", 1, "run/a", actor=me, inputs=[])), "another inputs and data")
    raises(Invalid, lambda: one.apply(record("f", "Note", 1, "run/a", {"prompt": "a secret"}, actor=me, inputs=[])), "data.prompt is not declared")
    raises(Invalid, lambda: Work(main / "one", program=program).apply(PAUSE), "say who asks")
    raises(Invalid, lambda: one.apply(put("n", 2**63, 0)), "64-bit")
    raises(Invalid, lambda: one.apply(put("n", "\ud800", 0)))
    raises(Invalid, lambda: one.apply({"claim": {"consumer": "c", "seconds": 1, "extra": 1}}), "extra")
    raises(Refused, lambda: one.apply(settle("c", "e", "k", "done")), "leaseLost")
    raises(Refused, lambda: one.apply(put("cursor", 2, 0)), "generationMoved")
    raises(Refused, lambda: one.apply(put("cursor", 2, 1), answer("x", "started", "e", states=["recorded"])), "stateMoved")
    raises(Refused, lambda: one.apply(PAUSE, expect="0" * 64), "headMoved")
    assert one.show("missing") is None and one.status()["head"] == head and one.value("cursor") == ("a/b", 1)

    # One program for many requests answers each like a command of its own, and others can write in between.
    with one.writer() as writer:
        assert writer.apply(put("many", 1, 0), id="m1")["replies"] == [{"changed": True, "name": "many", "generation": 1}]
        two.apply(put("many", 2, 1))
        raises(Refused, lambda: writer.apply(put("many", 3, 1)), "generationMoved")
        raises(Conflict, lambda: writer.apply(PAUSE, id="m1"))
        raises(Invalid, lambda: writer.apply(put("n", "\ud800", 0)))
        raises(Invalid, lambda: writer.apply({"claim": {"consumer": "c", "seconds": 1, "extra": 1}}), "extra")
        assert writer.apply(put("many", 1, 0), id="m1")["repeated"] and writer.value("many") == (2, 2)
        assert writer.apply(*(put(f"many/{n}", n, 0) for n in range(300)))["head"] == two.status()["head"]
    lines = [json.dumps({"id": f"l{n}", "by": me, "changes": [put(f"line/{n % 40}", n, 0)]}) for n in range(50)]
    large = json.dumps({"id": "large", "by": me, "changes": [put("large", "?", 0)]})
    large = large.replace("?", "x" * (8 * 1024 * 1024 + 2 - len(large)))  # one byte more than a request can have
    done = subprocess.run([program, "work", "apply", "--stream"], cwd=main / "one", input="\n".join([*lines[:30], "{", large, *lines[30:]]),
                          capture_output=True, text=True)
    answers = [json.loads(line) for line in done.stdout.splitlines()]
    assert (done.returncode, done.stderr, len(answers), answers[30]["status"]) == (0, "", 52, 3), done.stderr
    assert answers.pop(31) == {"request": "large", "status": 3, "error": "a request holds at most 8 MiB"}
    assert [answer["request"] for answer in answers if answer["request"]] == [f"l{n}" for n in range(50)]
    assert [answer.get("status") for answer in answers if answer["request"]] == [None] * 40 + [6] * 10
    head = one.status()["head"]

    # Whatever stops the program from recording stops the caller.
    path = Path(made[0][1].split('"path":"')[1].split('"')[0])
    journal = path / "events"
    # It may finish before it is stopped, so send something that is already so.
    raises(Unrecorded, lambda: Work(main / "one", program=program, timeout=0.0001, attempts=1).apply(ACTIVATE))
    journal.rename(path / "gone")
    raises(Unavailable, lambda: one.apply(PAUSE), "damaged journal")
    (path / "gone").rename(journal)
    raises(Unavailable, Work(main / "one", program=str(base / "none")).status)

    # A moved repository keeps its journal. A copy must say what it is.
    shutil.copytree(main, base / "copy")
    (base / "copy/two/.git").write_text(f"gitdir: {base}/copy/one/.git/worktrees/two\n")
    main = main.rename(base / "moved")
    (main / "two/.git").write_text(f"gitdir: {main}/one/.git/worktrees/two\n")
    one, two = Work(main / "one", program=program, by=me), Work(main / "two", program=program, by=me)
    assert one.status()["head"] == two.status()["head"] == head
    copy = Work(base / "copy/two", program=program, by=me)
    raises(Unavailable, copy.status, "--separate")
    assert itl(base / "copy/two", "init")[0] == 2
    assert itl(base / "copy/two", "init", "--separate")[0] == 0
    assert copy.status()["events"] == 0 and one.status()["head"] == head
    # Its own journal is found again if the original is copied over it once more. An ID can look like an option.
    (base / "copy/two/.itl/events").mkdir(parents=True, exist_ok=True)
    (base / "copy/two/.itl/events/test.toml").write_text(KINDS)
    assert itl(base / "copy/two", "kinds", "update", "--by", "person")[0] == 0
    copy.apply(record("--odd", "Note", 1, "i", actor=me, inputs=[]))
    copy_pointer = base / "copy/one/.git/itl/repository"
    old_folder = path.parent / copy_pointer.read_text().strip()
    shutil.copy(main / "one/.git/itl/repository", base / "copy/one/.git/itl/repository")
    raises(Unavailable, copy.status, "--separate")
    # Two possible previous journals must not be chosen by directory order.
    original = copy_pointer.read_bytes()
    other_folder = old_folder.with_name("f" * 32)
    shutil.copytree(old_folder, other_folder)
    assert "several journals" in itl(base / "copy/two", "init", "--separate")[2]
    assert copy_pointer.read_bytes() == original
    shutil.rmtree(other_folder)
    assert '"new":false' in itl(base / "copy/two", "init", "--separate")[1]
    assert copy.show("--odd")["event"]["id"] == "--odd" and copy.show("--none") is None
    # A prefix like --no-data must not turn into an unfiltered listing.
    copy.apply(record("--help", "Note", 1, "--help", actor=me, inputs=[], consumers=["--help"]),
               record("other", "Note", 1, "--no-data", actor=me, inputs=[]), put("--help", 1, 0))
    assert [item["item"] for item in copy.items("--no-data")] == ["--no-data"]
    assert [item["item"] for item in copy.items("--help", data=False)] == ["--help"]
    assert copy.show("--help")["event"]["id"] == copy.item("--help")["item"] == "--help"
    assert copy.value("--help") == (1, 1) and [e["event"]["id"] for e in copy.events(consumer="--help")] == ["--help"]
    page = itl(base / "copy/two", "list", "--items", "--limit", "1", "--after", "--help")
    assert page[0] == 0 and json.loads(page[1])["items"][0]["item"] == "--no-data"
    for command in ("show", "list"):
        assert "itl work" in itl(main / "one", command, "--help")[1]

    # Nobody is led away from the journal there is. Its ID can get lost, and somebody can look in another state folder.
    pointer = main / "one/.git/itl/repository"
    named = pointer.read_text()
    assert "a journal of its own" in itl(main / "one", "init", "--separate")[2]
    home = path / "home"
    saved = home.read_bytes()
    for damaged in (b"{", None):
        if damaged is None:
            home.unlink()
        else:
            home.write_bytes(damaged)
        code, _, message = itl(main / "one", "init", "--separate")
        assert code == 2 and "whose journal" in message and pointer.read_text() == named
        home.write_bytes(saved)
        assert two.status()["head"] == head
    with patch.dict(os.environ, XDG_STATE_HOME=str(base / "elsewhere")):
        why = str(raises(Unavailable, one.status, "Another state folder may have it"))
        assert "--separate" not in why and itl(main / "one", "init", "--separate")[2] == itl(main / "one", "init")[2]
    # A repository that was moved, or that took the place of another, has to say so.
    def asks():
        pointer.unlink()
        raises(Unavailable, one.status, "finds or creates it")
        assert "--take-over" in itl(main / "one", "init")[2]
        assert '"new":false' in itl(main / "one", "init", "--take-over")[1]
        assert pointer.read_text() == named and one.status()["head"] == head
    earlier = json.loads(home.read_text())
    asks()
    # The old journal still knows the moved folder's device and inode.
    # Losing its pointer must not silently give it an empty journal.
    earlier.pop("born", None)
    home.write_text(json.dumps(earlier))
    asks()
    (main / "one/.git").rename(base / "aside")
    shutil.copytree(base / "aside", main / "one/.git")
    asks()
    # Otherwise it is found.
    pointer.unlink()
    assert "a journal of its own" in itl(main / "one", "init", "--separate")[2]
    assert '"new":false' in itl(main / "two", "init")[1] and pointer.read_text() == named and one.status()["head"] == head
    # A new version can remember more. Without what tells this folder from a deleted one with the same inode, itl asks.
    home = path / "home"
    known = json.loads(home.read_text())
    home.write_text(json.dumps(known | {"later": 1}))
    pointer.unlink()
    assert '"new":false' in itl(main / "one", "init")[1]
    home.write_text(json.dumps(known | {"born": known["born"] - 1}))
    asks()
    # A repository can take the place of a deleted one, and get its inode too.
    for n in range(2):
        (base / "again/.git").mkdir(parents=True)
        assert itl(base / "again", "init")[0] == 2 * n
        shutil.rmtree(base / "again")

    # A restored backup starts paused, and work claimed before cannot finish in it.
    (base / "backups").mkdir(mode=0o700)
    one.apply(claim("c", 3600), id="k3")
    shutil.rmtree(path / "rows-3")  # As if another version of itl had written everything.
    code, text, message = itl(main / "one", "backup", str(base / "backups"))
    assert "made the rows again" in message
    backup = text.split('"path":"')[1].split('"')[0]
    assert code == 0 and itl(main / "one", "backup", str(base / "backups"))[1] == text.replace('"new":true', '"new":false')
    assert itl(main / "one", "restore", backup, "--by", "person")[0] == 2
    one.apply(settle("c", "e", "k3", "done"))
    shutil.rmtree(path)
    raises(Unavailable, one.status, "restore")
    code, text, message = itl(main / "one", "restore", backup, "--by", "person")
    assert code == 0, message
    # A restore can stop right before it writes the ID.
    pointer.unlink()
    assert "`itl work init` finds it" in itl(main / "one", "restore", backup, "--by", "person")[2]
    assert '"new":false' in itl(main / "one", "init")[1]
    assert one.status()["paused"] and one.show("e")["consumers"][0]["state"] == "leased"
    raises(Refused, lambda: one.apply(claim("c", 1)), "paused")
    one.apply(ACTIVATE)
    raises(Refused, lambda: one.apply(settle("c", "e", "k3", "done")), "paused")
    one.apply(settle("c", "e", "k3", "retry"))
    assert one.one(claim("c", 1))["work"] and itl(main / "one", "audit")[0] == 0
    # The older part can be compressed at any time, and says what it said before.
    before, events = json.loads(itl(main / "one", "audit")[1]), ids()
    assert json.loads(itl(main / "one", "pack", "--free")[1])["packs"] == json.loads(itl(main / "one", "audit")[1])["packs"]
    assert {**json.loads(itl(main / "one", "audit")[1]), "packs": 0} == before and ids() == events
    assert itl(main / "one", "pack", "--fre")[0] == 2 and '"new":false' in itl(main / "one", "upgrade")[1]
    # The label's ID becomes part of a path, so it must be one.
    label = Path(backup) / "backup.json"
    text = label.read_text()
    label.write_text(text.replace('"id":"', '"id":"../'))
    assert "invalid repository ID" in itl(main / "one", "restore", backup, "--by", "person")[2]
    label.write_text(text)
    damaged = Path(backup) / json.loads(text)["id"] / "events"
    damaged.write_bytes(damaged.read_bytes()[:-1])
    assert itl(main, "verify", backup)[0] == 2

    other = repository("ledger") / "one"
    compare_with_ledger(other, itl, Work(other, program=program, by=me))


if __name__ == "__main__":
    memory = Path("/dev/shm")
    with tempfile.TemporaryDirectory(dir=memory if memory.is_dir() else None) as folder:
        run(sys.argv[1], Path(folder))
