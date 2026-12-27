"""Refusal and recovery without a running producer, Git command or live source."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.base.refs import BASE, encoded
from factory.operational import database, pairs, pairs_policy as policy, pairs_read as guard, pairs_wire
from factory.operational.test_pairs_store import SCOPE, no_disk
from factory.operational.test_pairs_wire import example, reference, response
from factory.test_pairs_provider import GET, SocketFixture, provider
import held_results
from cost_tier import cost
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Access(SocketFixture, unittest.TestCase):
    def setUp(self):
        no_disk(self)
        self.enterContext(patch.object(guard.time, "sleep"))
        # A managed run's TMPDIR need not belong to the isolated HOME.
        # Put both fixture paths under their own private home, as the policy requires.
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        if not base.is_relative_to(Path.home() / ".cache/in-the-loop"):
            self.enterContext(patch.dict(os.environ, HOME=str(base)))
            base = base / ".cache/in-the-loop"
        self.state = base / "state"
        self.root = base / "checkout"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.state)))
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.enterContext(patch.object(policy, "tool", return_value="fixture"))
        self.enterContext(patch("factory.operational.source.repository", return_value="synthetic"))
        self.enterContext(patch("subprocess.run", side_effect=AssertionError("not on the read path")))
        self.enterContext(patch.object(pairs, "now", return_value=1000))
        (self.root / ".itl").mkdir(parents=True)
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        database.init(self.cfg)
        work = "a"*32
        self.pointer = self.root / ".git/itl/repository"
        for path, text in [(self.pointer, work), (self.root / ".git" / BASE, "f"*40),
                           (self.state / "itl/repositories" / work / "home", "fixture")]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def allow(self, kept="strict"):
        policy.configure(self.root, self.cfg, "allow", scope=SCOPE, audience="fixture", kept=kept)

    def publish(self):
        with database.writer(self.cfg, "local", False) as db:
            database.enable_pairs(db)
            access = policy.permit(self.root, self.cfg)
            epoch, serial = pairs.next_version(db, self.cfg, access)
            board = dict(example("01-open"), scope=SCOPE, epoch=epoch, version=serial, checkedAtMs=1000, expiresAtMs=61000)
            payload = pairs_wire.encode(board)
            pairs.publish(db, self.cfg, access, database.instance(db), payload)
            return payload

    def hold(self, state):
        path = held_results.home() / "H1/hold.json"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(encoded(dict(schema=held_results.SCHEMA, id="H1", repository=str(self.root), state=state,
                                     case="fixture/private", sessions=[], why="fixture", by="fixture", at=0,
                                     decided=None if state == held_results.WAITS else dict(why="fixture", at="then"))))
        return path

    def test_disabled_and_revoked_even_when_the_data_is_absent(self):
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        raw = self.publish()
        self.assertEqual(guard.read(self.root), (200, raw))
        said = []
        self.assertEqual(run.run(["store", "pairs", "--json"], out=said.append), 0)
        self.assertEqual(json.loads(said[0]), json.loads(raw))
        self.assertEqual(run.run(["store", "pairs-access", "deny"], out=said.append), 0)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        new = self.publish()
        self.assertNotEqual(json.loads(raw)["epoch"], json.loads(new)["epoch"])
        self.assertEqual(guard.read(self.root), (200, new))
        self.pointer.write_text("b"*32)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_grant_for_different_names_cannot_be_reused(self):
        with patch.object(policy, "ALIASES", "neutral-v1"):
            self.allow()
            old = self.publish()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow()
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        new = self.publish()
        self.assertNotEqual(json.loads(new)["epoch"], json.loads(old)["epoch"])
        self.assertEqual(guard.read(self.root), (200, new))
        with patch.object(pairs_wire, "CONTRACT", (ROOT / "factory/contracts/pairs_board_v1.sha256").read_text().split()[0]):
            self.allow()  # Permission for v1 doesn't cover v2.
        self.assertRaises(policy.Denied, self.publish)

    def request(self, status):
        self.assertEqual(GET.splitlines()[0], b"GET /v2/pairs HTTP/1.1")
        client, server = socket.socketpair()
        with client, server, patch.object(database, "writer") as writer:
            client.settimeout(1)
            client.sendall(GET)
            code, body = provider._answer(server, lambda: guard.read(self.root), time.monotonic())
            self.assertEqual(code, status)
            provider._send(server, code, body)
            server.shutdown(socket.SHUT_WR)
            with client.makefile("rb") as f:
                board = response(f.read())
            self.assertEqual(board, commands.store.pairs().data)
            writer.assert_not_called()
        return board

    def test_reading_progress_hides_the_old_board_and_yields_to_revocation(self):
        self.allow()
        self.publish()
        with database.writer(self.cfg, "local", False) as db:
            pairs.starting(db, self.cfg, policy.permit(self.root, self.cfg))
        self.assertIs(guard.read(self.root), guard.READING)
        self.assertEqual(commands.store.pairs().lines, ["Pairs · still reading"])
        self.assertEqual(commands.store.pairs().code, 3)
        self.assertEqual(commands.store.pairs().data, json.loads(guard.UNAVAILABLE[1]))
        self.assertEqual(commands.store.compare(pairs=True).data, {"state": "reading"})
        self.request(503)
        with patch.object(pairs, "now", return_value=31000):
            self.assertIs(guard.read(self.root), guard.UNAVAILABLE)
        old = policy.permit(self.root, self.cfg)
        with patch.object(policy, "permit", side_effect=[old, policy.Denied()]):
            self.assertIs(guard.read(self.root), guard.WITHHELD)
        policy.configure(self.root, self.cfg, "deny")
        self.assertIs(guard.read(self.root), guard.WITHHELD)

    def test_compare_checks_permission_and_the_publication_on_both_sides_of_the_terminal_read(self):
        from factory.operational.test_pairs_board import PAIR, desk, pairs_board
        from factory.rules import pair_updates

        def publish():
            with database.writer(self.cfg, "local", False) as db:
                database.enable_pairs(db)
                access = policy.permit(self.root, self.cfg)
                epoch, version = pairs.next_version(db, self.cfg, access)
                doc = pairs_board.board(PAIR, desk.LINE_OUTSIDE, scope=SCOPE, epoch=epoch,
                                        version=version, checked=1000, expires=61000)
                pairs.publish(db, self.cfg, access, database.instance(db), pairs_wire.encode(doc))

        def check(expect, code=3, *more):
            said = []
            self.assertEqual(run.run(["store", "compare", "--pairs", *more, "--json"], out=said.append), code)
            self.assertEqual(json.loads(said[0]), expect)

        update = pair_updates.board(pair_updates.prepare(PAIR), desk.LINE_OUTSIDE, 1000)
        def expire(root):
            pairs.now.return_value = 61000
            return update

        def refresh(root):
            publish()
            return update

        def revoke(root):
            policy.configure(root, self.cfg, "deny")
            return update

        with patch("factory.services.pair_updates.read", return_value=update) as terminal:
            for other in ("--local", "--briefing"):
                check({"state": "bad-query"}, 2, other)
            check({"state": "withheld"})
            self.allow()
            check({"state": "unavailable"})
            terminal.assert_not_called()
            publish()
            counts = dict(matched=1, different=0, missing=0, extra=0, support_only=0)
            check(dict(counts, state="agrees", checks=0), 0)
            terminal.return_value = dict(update, updates=[dict(update["updates"][0], kind="check")])
            check(dict(counts, state="check", checks=1))
            terminal.side_effect = expire
            check({"state": "unavailable"})
            pairs.now.return_value = 1000
            terminal.side_effect = refresh
            check({"state": "moved"})
            terminal.side_effect = revoke
            check({"state": "withheld"})

    def test_compare_counts_open_editor_rounds_only_at_matching_positions(self):
        from dataclasses import replace
        from factory.operational import pairs_compare
        from factory.operational.test_pairs_board import PAIR, INFO, desk, pairs_board
        from factory.rules import pair_updates

        extra = replace(desk.WORKER, seq=5, id="helper", member="helper", seat="stand-in", role="advisor", round="advice")
        cut = replace(PAIR, seq=5, events=PAIR.events+(extra,), bindings=PAIR.bindings+(replace(desk.W, member="helper"),))
        board = pairs_board.board(cut, desk.LINE_OUTSIDE, **INFO)
        updates = pair_updates.board(pair_updates.prepare(cut), desk.LINE_OUTSIDE, 1000)
        row, = updates["updates"]
        check = pairs_compare.compare
        self.assertEqual(check(board, updates),
                         dict(state="agrees", matched=1, missing=0, extra=0, different=0, support_only=1, checks=0))
        for field in ("head", "writerJournal", "writerControl"):
            moved = dict(updates, cut={**updates["cut"], field: "f"*40})
            self.assertEqual(check(board, moved), {"state": "moved"})
        for edits in ({"review": "unmatched"}, {"integration": "accepted"}, {"open": []},
                      {"handoff": dict(row["handoff"], revision="f"*40)}):
            self.assertEqual(check(board, dict(updates, updates=[dict(row, **edits)]))["different"], 1)
        changed = check(board, dict(updates, updates=[dict(row, round="another")]))
        self.assertEqual((changed["state"], changed["missing"], changed["extra"]), ("different", 1, 1))
        shown, = [r for r in board["rounds"] if r["label"] == pairs_board.Labels(INFO["scope"], INFO["epoch"]).label("round", r["id"])
                  and len(r["seats"]) == 2]
        old = dict(shown, id="0"*32, closed=True)
        for rows, rounds, found in (([row, dict(row, round="another")], [], ("different", 1, 1, 0, 0)), ([], [], ("different", 0, 0, 1, 0)),
                                    ([row], [old], ("agrees", 1, 0, 0, 0)), ([row], [dict(old, closed=False)], ("different", 1, 0, 1, 0))):
            result = check(dict(board, rounds=board["rounds"]+rounds), dict(updates, updates=rows))
            self.assertEqual(tuple(result[k] for k in ("state", "matched", "missing", "extra", "different")), found)
        renamed = dict(board, rounds=[dict(r, label="mat-1") if r is shown else r for r in board["rounds"]])
        self.assertEqual(check(renamed, updates)["different"], 1)
        for unsure in (dict(updates=None), dict(problems=["writer-moved"]), dict(updates=[dict(row, uncertain=["INK"])])):
            self.assertEqual(check(board, dict(updates, **unsure)), {"state": "incomplete"})
        warned = check(board, dict(updates, updates=[dict(row, kind="check", review="unmatched")]))
        self.assertEqual((warned["state"], warned["different"], warned["checks"]), ("different", 1, 1))
        self.assertEqual(check(board, dict(updates, updates=[row, row])), {"state": "incomplete"})
        self.assertEqual(check(dict(board, state="partial"), updates), {"state": "incomplete"})

        named = replace(PAIR, events=(replace(desk.WORKER, team="ink", round="ink-7", seat="INK"),
                                     replace(desk.REVIEW, team="ink", round="ink-7", seat="in-r"), *PAIR.events[2:]))
        permitted = pairs_board.board(named, desk.LINE_OUTSIDE, **INFO)
        live = pair_updates.board(pair_updates.prepare(named), desk.LINE_OUTSIDE, 1000)
        self.assertEqual(check(permitted, live)["state"], "agrees")
        named_row, = live["updates"]
        wrong = dict(live, updates=[dict(named_row, open=["INK", "unlisted"])])
        self.assertEqual(check(permitted, wrong)["different"], 1)

        # The terminal can also describe the previous worker's receipt separately.
        closed = desk.status(5, state="closed")
        new = replace(desk.WORKER, seq=6, id="next", member="next", actor="three", seat="next")
        working = desk.status(7, "next", "working", actor="three", revision="f"*40)
        next_cut = replace(PAIR, seq=7, events=PAIR.events+(closed, new, working),
                           bindings=(replace(desk.W, active=False), desk.R, replace(desk.W, member="next", owner="three")))
        updates = pair_updates.board(pair_updates.prepare(next_cut), desk.LINE_OUTSIDE, 1000)
        self.assertIn("earlierHandoff", updates["updates"][0])
        self.assertEqual(check(pairs_board.board(next_cut, desk.LINE_OUTSIDE, **INFO), updates)["state"], "agrees")

    def test_corruption_releases_every_snapshot_before_retry_or_response(self):
        self.request(403)
        self.allow()
        self.request(503)
        self.publish()
        with database.writer(self.cfg, "local", False) as db, db:
            db.execute("DELETE FROM pair_fragment")
        opened = []
        reader = database.reader

        @contextmanager
        def track(cfg):
            with reader(cfg) as db:
                opened.append(db)
                try:
                    yield db
                finally:
                    opened.remove(db)

        def released(*args):
            self.assertFalse(opened)
            return unittest.mock.DEFAULT

        with (patch.object(database, "reader", track), patch.object(guard.time, "sleep", side_effect=released) as wait,
              patch.object(provider, "_send", wraps=provider._send, side_effect=released) as send):
            self.request(503)
            self.assertEqual((wait.call_count, send.call_count), (4, 1))

    def test_the_v2_reader_keeps_the_reviewers_receipt_after_the_worker_closes(self):
        from dataclasses import replace
        from factory.operational.test_pairs_board import desk, evidence, show

        def publish(doc):
            with database.writer(self.cfg, "local", False) as db:
                database.enable_pairs(db)
                access = policy.permit(self.root, self.cfg)
                epoch, version = pairs.next_version(db, self.cfg, access)
                doc.update(scope=SCOPE, epoch=epoch, version=version)
                pairs.publish(db, self.cfg, access, database.instance(db), pairs_wire.encode(doc))
            self.assertEqual(self.request(200), doc)
            return doc

        self.allow()
        line = evidence.writer(desk.authority(), [desk.REV])
        first = publish(show(line=line))
        next_board = publish(show(desk.status(5, state="closed"), bindings=(replace(desk.W, active=False), desk.R),
                                  line=line, head="c"*64))
        self.assertEqual(self.request(200), next_board)
        self.assertEqual((next_board["version"], next_board["epoch"], next_board["writerPin"]),
                         (first["version"] + 1, first["epoch"], first["writerPin"]))
        self.assertNotEqual(first["workPin"], next_board["workPin"])
        before, = first["rounds"]
        after, = next_board["rounds"]
        self.assertEqual((after["review"], after["baseReplaced"], after["gaps"]), ("unknown", None, []))
        worker, reviewer = after["seats"]
        self.assertNotEqual(worker["id"], before["seats"][0]["id"])
        self.assertEqual(reviewer["id"], before["seats"][1]["id"])
        self.assertEqual([(a["seat"], a["reason"]) for a in after["actions"]], [(reviewer["id"], "cleanup")])

        def receipt(row):
            return tuple(row[k] for k in ("id", "incoming", "integration", "admitted"))

        self.assertTrue(before["admitted"])
        self.assertEqual(receipt(after), receipt(before))
        # A valid response can still be wrong for this particular history.
        lost = dict(next_board, rounds=[dict(after, admitted=None)])
        valid = reference()["validate"](json.dumps(lost).encode())
        self.assertNotEqual(receipt(valid["rounds"][0]), receipt(before))

    @cost("tool")
    def test_v2_publications_reach_the_socket_and_command_with_the_same_evidence(self):
        from dataclasses import replace
        from factory.operational.test_pairs_board import PAIR, desk, evidence, pairs_board, Inclusion

        self.path = self.root.parent / "runtime/board.sock"
        self.path.parent.mkdir(mode=0o700)

        def request(status):
            head, _, body = self.exchange().partition(b"\r\n\r\n")
            self.assertEqual(int(head.split()[1]), status)
            self.assertTrue(json.loads(body) == commands.store.pairs().data)
            return body

        def publish(cut, line):
            access = policy.permit(self.root, self.cfg)
            epoch, serial = pairs.next_version(db, self.cfg, access)
            doc = pairs_board.board(cut, line, scope=SCOPE, epoch=epoch, version=serial, checked=1000, expires=61000)
            raw = pairs_wire.encode(doc)
            pairs.publish(db, self.cfg, access, database.instance(db), raw)
            self.assertTrue(request(200) == raw)
            return doc, doc["rounds"][0]

        with self.running(lambda: guard.read(self.root)), database.writer(self.cfg, "local", False) as db:
            database.enable_pairs(db)
            self.assertTrue(self.path.is_socket() and not self.path.is_symlink())
            old = (ROOT / "factory/contracts/pairs_board_v1.sha256").read_text().split()[0]
            with patch.object(pairs_wire, "CONTRACT", old):
                self.allow()
            self.assertEqual(request(403), guard.WITHHELD[1])
            self.allow("independent")
            first, row = publish(PAIR, desk.LINE_OUTSIDE)
            self.assertEqual((row["review"], row["integration"]), ("observed-match", "outside"))
            self.assertTrue(request(200) == pairs_wire.encode(first))
            receipt = evidence.writer(desk.authority(), [desk.REV])
            second, landed = publish(PAIR, receipt)
            self.assertEqual((second["epoch"], second["version"], second["workPin"]),
                             (first["epoch"], first["version"]+1, first["workPin"]))
            self.assertNotEqual(second["writerPin"], first["writerPin"])
            self.assertEqual(landed["integration"], "accepted")
            self.assertTrue(landed["admitted"] and landed["admitted"] != landed["incoming"])
            revision, base = "f"*40, "9"*40
            newer = replace(PAIR, seq=5, head="b"*64,
                            events=PAIR.events+(desk.status(5, revision=revision, base=base),))
            line = replace(receipt, results=(Inclusion(revision, "outside"),), replaced_bases=(base,), control="8"*40)
            _, current = publish(newer, line)
            self.assertEqual(current["id"], row["id"])
            self.assertNotEqual(current["incoming"], landed["incoming"])
            self.assertEqual((current["review"], current["integration"], current["admitted"], current["baseReplaced"]),
                             ("unmatched", "outside", None, True))
            self.assertEqual([a["reason"] for a in current["actions"]], ["move"])
            with patch.object(pairs, "now", return_value=61000):
                self.assertEqual(request(503), guard.UNAVAILABLE[1])
            policy.configure(self.root, self.cfg, "deny")
            self.assertEqual(request(403), guard.WITHHELD[1])

    def test_the_baseline_is_found_in_a_large_packed_file(self):
        self.allow()
        raw = self.publish()
        loose = self.root / ".git" / BASE
        loose.unlink()
        many = b"".join(b"%040x refs/heads/%064d\n" % (i, i) for i in range(50_000))  # over 5 MB. One real repository has 26.
        line = b"f"*40 + b" " + BASE.encode()
        packed = self.root / ".git/packed-refs"
        packed.write_bytes(b"# pack-refs with: peeled fully-peeled sorted\n" + many + line + b"\n")
        self.assertEqual(guard.read(self.root), (200, raw))
        with patch.object(policy.os, "pread", wraps=os.pread) as checked:
            self.assertEqual(guard.read(self.root), (200, raw))
            self.assertEqual(checked.call_count, 2)  # The offset alone cannot authorize a read.
        for other in (many, many + line + b"-other\n", many + line.replace(b"f", b"e", 40) + b"\n",
                      line + b"\n" + line + b"\n", b""):
            packed.write_bytes(other)
            self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_publication_in_progress_is_no_outage(self):
        self.allow()
        raw = self.publish()
        actual = pairs.snapshot
        for failures, answer in ((2, (200, raw)), (3, guard.UNAVAILABLE)):
            with patch.object(pairs, "snapshot", side_effect=[*[ValueError()]*failures, unittest.mock.DEFAULT], wraps=actual) as reads:
                self.assertEqual(guard.read(self.root), answer)
                self.assertEqual(reads.call_count, 3)

    def test_withdrawal_wins_even_during_a_failed_sqlite_read(self):
        self.allow()
        self.publish()
        actual = guard._read
        for success in (True, False):
            self.allow()
            self.publish()
            def during(*args):
                result = actual(*args)
                policy.configure(self.root, self.cfg, "deny")
                if not success:
                    raise ValueError("not public")
                return result
            with patch.object(guard, "_read", side_effect=during):
                self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_a_hold_that_has_already_cleared_and_two_permanent_hold_policies(self):
        self.allow()
        self.publish()
        self.hold(held_results.WAITS)
        self.hold(held_results.CLEARED)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.publish()
        self.hold(held_results.KEPT)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.allow("independent")
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        raw = self.publish()
        self.assertEqual(guard.read(self.root), (200, raw))
        path = self.hold(held_results.WAITS)
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        self.assertRaises(policy.Denied, self.publish)  # Nor does the next observation show anything.
        path.write_bytes(b'{}')
        self.assertEqual(guard.read(self.root), guard.WITHHELD)
        path.unlink()
        path.symlink_to("missing")
        self.assertEqual(guard.read(self.root), guard.WITHHELD)

    def test_guard_allows_one_second_but_no_longer(self):
        self.allow()
        raw = self.publish()
        with patch.object(guard, "time") as clock:
            clock.monotonic.side_effect = (0, 1, 0, 1.001)
            self.assertEqual(guard.read(self.root), (200, raw))
            self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)

    def test_failed_refresh_recovers_in_sequence_but_rollback_loses_the_epoch(self):
        self.allow()
        first = json.loads(self.publish())
        before = self.enterContext(database.scratch())
        with database.writer(self.cfg, "local", False) as db:
            db.backup(before)
            pairs.failed(db, self.cfg)
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        raw = self.publish()
        second = json.loads(raw)
        self.assertEqual((second["epoch"], second["version"]), (first["epoch"], first["version"] + 1))
        self.assertEqual(guard.read(self.root), (200, raw))
        with database.writer(self.cfg, "local", False) as db:
            before.backup(db)  # The witness still names the second publication.
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        self.assertNotEqual(json.loads(self.publish())["epoch"], first["epoch"])
        pairs.witness(self.cfg).unlink()
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)

    def test_no_stale_future_or_rebuilt_answer(self):
        self.allow()
        self.publish()
        for when, code in [(999, 503), (1000, 200), (41000, 200), (41001, 503), (61000, 503)]:
            with patch.object(pairs, "now", return_value=when):
                self.assertEqual(guard.read(self.root)[0], code)
        actual = pairs.snapshot
        def rebuild(*args):
            data = actual(*args)
            with database.writer(self.cfg, "local", False) as db, db:
                db.execute("BEGIN IMMEDIATE")
                database.renew(db)
            return data
        with patch.object(pairs, "snapshot", side_effect=rebuild):
            self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
        self.assertEqual(guard.read(self.root), guard.UNAVAILABLE)
