"""Try the collector on a real shared journal and a real writer, both made for this and thrown away afterwards.

Run `python3 -m factory.services.rehearse_collector` from the top of a checkout. It takes about ten seconds and prints one line for each
check. It starts itself again with a home, state, journals, stores and caches of its own, so nothing here can reach the live ones.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time
from unittest.mock import patch

from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.places import scratch
from factory.base.refs import CONTROL, JOURNAL, LINE, PREFIX
from factory.landing.commit_writer import FORMAT, GUARDED, Authority
from factory.services import pair_moves, pairs, watcher_collector as service

INSIDE = "ITL_COLLECTOR_REHEARSAL"
ASKS_AND_DIES = """
import os, sys
sys.path[:0] = [{root!r}, {tools!r}]
from factory.landing.commit_writer import Authority, LINE
writer = Authority({repository!r})
writer.request("land-candidate/{revision}", writer.ref(LINE), "{revision}")
os.kill(os.getpid(), 9)
"""


class World:
    """One repository with two agents for each pair. Only the checks of their jj workspaces are stand-ins."""

    def __init__(self, top):
        self.root, self.folder, self.note, self.copies = top / "repository", top / "collector", top / "note", top / "copies"
        self.root.mkdir()
        self.folder.mkdir(mode=0o700)
        self.note.write_text("an invented report")
        kinds = self.root / ".itl/events"
        kinds.mkdir(parents=True)
        shutil.copy(ROOT / ".itl/events/pairs.toml", kinds)
        for args in (["git", "init", "-q"], ["itl", "work", "init"], ["itl", "work", "kinds", "update", "--by", "service:rehearsal"]):
            subprocess.run(args, cwd=self.root, check=True, stdout=subprocess.DEVNULL)
        self.writer, self.names, self.files, self.ahead = Authority(self.root), {}, {}, 0
        self.writer.initialize(self.commit("base"), repository="rehearsal")
        (self.folder / service.MODE).write_text(json.dumps(dict(mode="shadow", repository=service.repository(self.root))))

    def commit(self, name, *parents):
        call, parents = self.writer.call, [self.names.get(p, p) for p in parents]
        files = {k: v for p in parents for k, v in self.files.get(p, {}).items()}
        files[name] = call("hash-object", "-w", "--stdin", data=name.encode()).decode().strip()
        tree = call("mktree", data=b"".join(f"100644 blob {files[f]}\t{f}\n".encode() for f in sorted(files))).decode().strip()
        made = call("-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", "commit-tree", tree,
                    *(word for p in parents for word in ("-p", p)), data=name.encode()).decode().strip()
        self.names[name], self.files[made] = made, files
        return made

    @contextmanager
    def seat(self, name):
        with patch.object(pairing, "location", return_value=name), patch.object(pair_moves, "ready"), patch.object(pair_moves, "verify_scope"):
            yield pairs.Pairs(self.root, actor=itl.agent("codex", name))

    def pair(self, *teams):
        for team in teams:
            for role in ("worker", "reviewer"):
                with self.seat(f"{team}-{role}") as room:
                    room.join(f"{team}-{role}", role, team, "one")

    def say(self, seat, state, revision=None, base="base", phase="part"):
        scope = (self.names[revision], self.names[base], self.note) if revision else ()
        with self.seat(seat) as room:
            room.status(state, phase, *scope)

    def ready(self, team, revision, base="base", phase="part"):
        if revision not in self.names:
            self.commit(revision, base)
        self.say(team + "-worker", "handoff", revision, base, phase)
        self.say(team + "-reviewer", "reviewed", revision, base, phase)

    def ask(self, revision):
        line, incoming = self.writer.ref(LINE), self.names[revision]
        plain = self.writer.ancestor(line, incoming) or self.writer.ancestor(incoming, line)
        return self.writer.request("land-candidate/" + incoming, line, incoming if plain else self.commit("merge-" + revision, line, revision))["attempt"]

    def land(self, attempt):
        def checked(request, satisfied):
            integrity = dict(status="already-reachable" if satisfied else "passed", errors=0)
            return dict(checkedBase=request["before"], candidate=request["candidate"], alreadyReachable=satisfied, integrity=integrity)
        return self.writer.admit(attempt, checked)["state"]

    def replace_line(self, left_out):
        """Start the line again without a revision that it had, as the writer does for a kept result."""
        old, journal, new = self.writer.ref(LINE), self.writer.ref(JOURNAL), self.commit("another-line", "base")
        facts = dict(repository="rehearsal", line="develop")
        moved = self.writer.descriptor(dict(facts, schema=FORMAT, kind="LineReplaced", previous=journal, before=old, after=new, mapping={}), [journal])
        barrier = self.writer.descriptor(dict(facts, schema=GUARDED, kind="WriterBarrier", mode="active", version=1, generation=1, tip=new,
                                              journal=moved, excluded=[self.names[left_out]], replacements=[moved]))
        self.writer.call("update-ref", "--stdin", data="\n".join([
            f"update {LINE} {new} {old}", f"update {JOURNAL} {moved} {journal}", f"create {CONTROL} {barrier}",
            f"create {PREFIX}retained/{moved} {old}", ""]).encode())

    def itl(self, *args):
        return json.loads(subprocess.run(["itl", "work", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout)

    def back_up(self):
        self.copies.mkdir(mode=0o700)
        return self.itl("backup", str(self.copies))["path"]

    def restore(self, copy):
        """Lose the journal, bring the copy back and go on from there."""
        home = Path(os.environ["XDG_STATE_HOME"]) / "itl/repositories" / service.repository(self.root)
        home.rename(self.copies / "lost")
        self.itl("restore", copy, "--by", "service:rehearsal")
        self.itl("activate", "--by", "service:rehearsal")

    def collector(self):
        return service.Collector(self.root, self.folder, clock=lambda: service.now_ms() + self.ahead)

    def look(self):
        return self.collector().look()

    def damage(self, *names):
        for file in (self.folder / name for name in names):
            file.write_text(file.read_text()[:-100])

    def answer(self, **parts):
        (self.folder / service.ANSWERS).write_text(json.dumps(parts))


def stands(view, team):
    return [(i["disposition"], *i["reasons"]) for i in view["items"] if i["team"] == team]


def settled(view, team):
    return [row["disposition"] for row in view["routine"] if row["team"] == team]


def contents(*folders):
    return {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for folder in folders for p in Path(folder).rglob("*") if p.is_file()}


def steps(w):
    """Each yields what should be true and whether it is."""
    w.pair("Ash", "Birch", "Cedar")
    w.ready("Ash", "ash")
    w.ready("Birch", "birch", "ash")
    w.commit("cedar", "base")
    w.say("Cedar-worker", "handoff", "cedar")
    view = w.look()
    of = {i["id"]: i["team"] for i in view["items"]}
    yield "two ready revisions are collected, the parent first", [[of[m] for m in g["members"]] for g in view["proposals"]] == [["Ash", "Birch"]]
    yield "a third waits for its review", stands(view, "Cedar") == [("missing-review", "review-unmatched")]
    before = contents(w.root, os.environ["XDG_STATE_HOME"])
    again = w.look()
    yield "a look writes nothing to the repository or the journal", before == contents(w.root, os.environ["XDG_STATE_HOME"])
    yield "a second look gives the same", again["items"] == view["items"] and not again["decisions"]
    w.ahead = 121_000
    view = w.look()
    yield "after two minutes the group is due", [(d["kind"], d["new"]) for d in view["decisions"]] == [("land", True)]
    yield "and nobody is told twice", [(d["kind"], d["new"]) for d in w.look()["decisions"]] == [("land", False)]

    attempt = w.ask("ash")
    view = w.look()
    yield "a request is in flight, and its child waits", (stands(view, "Ash"), stands(view, "Birch")[0][0]) == ([("in-flight", "landing-asked")], "blocked")
    w.land(attempt)
    view = w.look()
    yield "it was accepted, and its child can go", (settled(view, "Ash"), stands(view, "Birch")) == (["accepted"], [("ready",)])
    code = ASKS_AND_DIES.format(root=str(ROOT), tools=str(ROOT / "llm-dlc/tools"), repository=str(w.root), revision=w.names["birch"])
    died = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True)
    yield "somebody asks and is killed before the answer", died.returncode == -signal.SIGKILL
    view = w.look()
    yield "that is uncertain, and nobody is told yet", (stands(view, "Birch"), view["decisions"][0]["new"]) == ([("uncertain", "landing-interrupted")], False)
    w.ahead += 60_000
    yield "a minute later somebody is", w.look()["decisions"][0]["new"]
    w.writer.record.tend()
    view = w.look()
    yield "the writer gives it up, and it is due as before", (stands(view, "Birch"), view["proposals"][0]["state"]) == ([("ready",)], "due")
    w.writer.record.turn_away("land-candidate/" + w.names["birch"], w.writer.ref(LINE), w.names["birch"], "conflict", "invented")
    yield "a conflict needs somebody", stands(w.look(), "Birch") == [("blocked", "refused-conflict")]
    w.damage(service.VIEW)
    yield "a torn view has a copy", not w.look()["first"]
    w.damage(service.VIEW, service.COPY)
    view = w.look()
    yield "without either the conflict is still known", view["first"] and stands(view, "Birch") == [("blocked", "refused-conflict")]
    w.land(w.ask("birch"))
    yield "landed after all", settled(w.look(), "Birch") == ["accepted"]

    w.say("Cedar-reviewer", "reviewed", "cedar")
    w.say("Cedar-worker", "working", phase="next")
    view = w.look()
    yield "reviewed, but its worker went on", (stands(view, "Cedar"), view["decisions"][0]["kind"]) == ([("moved-on", "worker-resumed")], "moved-on")
    w.ready("Cedar", "cedar-2", "cedar", "next")
    w.land(w.ask("cedar-2"))
    yield "the next part brings it along", sorted(settled(w.look(), "Cedar")) == ["accepted", "indirect"]
    w.pair("Dale", "Elm", "Fir", "Gum")
    w.ready("Dale", "cedar")
    w.land(w.ask("cedar"))
    yield "asked for once more, it was there already", settled(w.look(), "Dale") == ["satisfied"]

    w.ready("Elm", "elm")
    w.ready("Fir", "fir", "elm")
    w.ready("Gum", "gum")
    w.answer(holds=dict(complete=True, at=service.now_ms() + w.ahead, rows=[dict(team="Elm", round="one")]))
    view = w.look()
    yield "a hold keeps its child back, and nobody else", [stands(view, t)[0][0] for t in ("Elm", "Fir", "Gum")] == ["held", "blocked", "ready"]
    (w.folder / service.ANSWERS).unlink()
    view = w.look()
    yield "a missing answer frees nothing", [stands(view, t)[0][0] for t in ("Elm", "Fir", "Gum")] == ["held", "blocked", "blocked"]
    w.answer(holds=dict(complete=True, at=service.now_ms() + w.ahead, rows=[]))
    w.look()
    w.damage(service.VIEW, service.COPY)
    view = w.look()
    yield "a lost view loses nothing that is open", view["first"] and [stands(view, t) for t in ("Elm", "Fir", "Gum")] == [[("ready",)]] * 3
    w.land(w.ask("elm"))
    yield "before the line is replaced one more lands", settled(w.look(), "Elm") == ["accepted"]
    w.replace_line("ash")
    view = w.look()
    yield "its old receipt closes nothing afterwards", stands(view, "Elm")[0][:2] == ("uncertain", "writer-conflict")
    yield "what stands on the replaced part can't go", "replaced-base" in stands(view, "Birch")[0] and stands(view, "Gum") == [("ready",)]
    with service.exclusive(w.folder / "lock", wait=False):
        try:
            w.look()
        except service.Problem:
            yield "only one looks at a time", True

    w.pair("Ivy")
    copy, w.names["ivy-a"] = w.back_up(), w.commit("ivy-a", "another-line")
    w.ready("Ivy", "ivy-a", "another-line")
    going = w.collector()
    going.look()
    w.restore(copy)
    w.ready("Ivy", "ivy-b", "another-line")
    view, wanted = going.look(), [("ready",), ("uncertain", "handoff-not-in-journal")]
    yield "a restored journal is read again, and what it lost is kept", sorted(stands(view, "Ivy")) == wanted
    yield "a new process sees the same", w.look()["items"] == view["items"]

    w.pair("Hay")
    w.commit("hay", "another-line")
    views, ended = [], []

    def loop():
        try:
            views.extend(service.follow(w.collector(), sleep=lambda seconds: time.sleep(min(seconds, 0.05))))
        except service.Off:
            ended.append("off")
    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    while not views:
        time.sleep(0.01)
    time.sleep(0.5)
    asked = time.monotonic()
    w.say("Hay-worker", "handoff", "hay", "another-line")
    while not any(stands(one, "Hay") for one in views) and time.monotonic() - asked < 10:
        time.sleep(0.01)
    yield f"a write to the journal wakes the loop, after {time.monotonic() - asked:.1f} s", time.monotonic() - asked < 5
    (w.folder / service.MODE).rename(w.folder / "switched-off")
    w.say("Hay-worker", "working")
    thread.join(20)
    yield "without its switch the loop ends", ended == ["off"] and not thread.is_alive()
    (w.folder / "switched-off").rename(w.folder / service.MODE)
    print("", *service.summary(w.look(), w.folder / service.VIEW), "", sep="\n  ")


def inside(top):
    began, right = time.monotonic(), []
    for what, ok in steps(World(top)):
        right.append(ok)
        print("ok   " if ok else "WRONG", what, flush=True)
    print(f"{sum(right)} of {len(right)} in {time.monotonic() - began:.0f} s")
    return 0 if all(right) else 1


def main():
    if top := os.environ.get(INSIDE):
        return inside(Path(top))
    with scratch("collector-rehearsal-") as folder:
        top = Path(folder).resolve()
        home = {name: str(top / where) for name, where in {
            "HOME": "", "TMPDIR": "", "XDG_STATE_HOME": "state", "XDG_CACHE_HOME": "cache", "XDG_DATA_HOME": "data", "XDG_CONFIG_HOME": "config",
            "ITL_ORIGINALS_HOME": "archive", "ITL_ORIGINALS_CACHE": "list-cache", "ITL_TRANSFERS_HOME": "transfers", INSIDE: ""}.items()}
        stores = {"ITL_ORIGINALS_STORE": f"dir:{top / 'store'}", "LLM_TRACES_CDN": f"dir:{top / 'cdn'}", "ITL_ORIGINALS_UPLOAD": "manual"}
        env = dict(home, **stores, PATH=os.environ["PATH"], LANG="C.UTF-8", ITL_HOOKS="off", ITL_LANDING_RELAY="off", GIT_CONFIG_NOSYSTEM="1",
                   PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "factory.services.rehearse_collector"], cwd=ROOT, env=env, timeout=120).returncode


if __name__ == "__main__":
    sys.exit(main())
