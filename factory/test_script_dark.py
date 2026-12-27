"""Compare invented receipts and independent ITL decisions. Never read the host ledger."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cost_tier import cost
from factory.base.refs import key
from factory.services import script_dark as check, script_dark_render as consumer
from factory.services.script_dark_fixture import fixture

SCRIPT = "verification/tool.py"
START = {"jobs/script_inventory.py":"# inert, never imported\n", SCRIPT:"print(1)\n"}


def altered(interval, edit):
    """An independently sealed observation of a faulty producer, not corruption after sealing."""
    result = deepcopy(interval)
    edit(result)
    result["end"]["chain"] = check.interval_key(result)
    return result, key(result)


def one(packet):
    series = check.Series()
    series.extend(*packet)
    return series


def row(packet, side, kind):
    return next(e for e in packet[side] if e["kind"] == kind)


class Evidence(unittest.TestCase):
    def test_equal_hashes_alone_cannot_hide_a_missing_extra_or_changed_file(self):
        old = dict(zip(check.PATHS,(b"{}\n",b"## Synthetic\n")))
        digests = {p:check.digest(b) for p,b in old.items()}
        self.assertTrue(consumer._compare(dict(old),old,digests))
        for path in check.PATHS:
            self.assertFalse(consumer._compare({**old, path:b"wrong"},old,digests))
            self.assertFalse(consumer._compare(old,{**old, path:b"wrong"},digests))
            self.assertFalse(consumer._compare(old,old,{**digests,path:"0"*64}))
            self.assertFalse(consumer._compare(old,{p:b for p,b in old.items() if p != path},digests))
        self.assertFalse(consumer._compare({**old,"extra":b"more"},old,digests))

    def test_frozen_cases_only_establish_two_decisions(self):
        report = consumer.frozen_sample()
        self.assertEqual((report["positive"],report["negative"],report["decisionsMatched"]),(1,1,2))
        self.assertIsNone(report["attempts"])
        self.assertEqual(report["historicalOutputs"],0)
        self.assertFalse(report["authorized"])


@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs local ITL and jj")
class Histories(unittest.TestCase):
    def example(self):
        lab = self.enterContext(fixture())
        # The comparison gets two new journals with their own real registered declarations.
        for dest in lab.folders.values():
            from factory.services import dark_box
            subprocess.run(["itl","work","kinds","check"], cwd=dest/"repo", env=dark_box.own(dest),
                           capture_output=True, timeout=5, check=True)
        return lab

    @cost("tool")
    def test_wait_moved_input_lost_ack_and_restart_do_not_turn_tries_into_requests(self):
        f = self.example()
        a = f.land({**START,"verification/test-costs/sample.json":"{}\n"})
        self.assertEqual(f.attempt(),"waiting")
        first = f.freeze()
        series = one(first)
        self.assertEqual(check.inspect(f,series).report()["observations"]["pending"],1)
        b = f.land({"guide.md":"See tool.py\n"})
        f.costs_ready()
        self.assertEqual(f.attempt(lose=True),"lost")
        lost = one(first)
        lost.extend(*f.freeze(lost.end))
        seen = check.inspect(f,lost)
        self.assertEqual([seen.counts[n] for n in ("pending","changed","unacknowledged")],[0,1,1])
        self.assertFalse(seen.report()["complete"])
        # A copied completion without a new lease cannot acknowledge the lost reply.
        packet, _ = f.freeze()
        def forge(part):
            fact = row(part,"ledger","ViewPublished")
            request = next(r for r in part["ledger"] if r.get("handler") == check.HANDLER
                           and r["kind"] == "ProjectionRequested")
            delivery = part["deliveries"][check.HANDLER+":"+request["id"]]
            delivery.update(state="done", detail={k:fact[k] for k in ("handler","requested","revision","files","input")})
        bad = check.inspect(f,one(altered(packet,forge)))
        self.assertIn("delivery-link",[why for _,why in bad.gaps])
        self.assertEqual(f.attempt(),"duplicate")
        second = f.freeze(series.end)
        interrupted = deepcopy(second[0])
        interrupted["mirror"].pop()
        with self.assertRaises(check.Gap):
            series.extend(interrupted,second[1])
        self.assertEqual(series.end,first[0]["end"])
        self.assertTrue(series.extend(*second))
        self.assertFalse(series.extend(*second))
        self.assertFalse(series.extend(*first))
        before = f.sentinel()
        current = check.inspect(f,series)
        self.assertEqual(current.gaps,[])
        self.assertNotEqual(a,b)
        self.assertEqual(current.outputs[0][1],b)
        self.assertNotEqual(current.outputs[0][2],b)
        self.assertEqual([current.counts[n] for n in ("positive","negative","distinctRequests",
                                                      "attempts","pending","duplicate","changed")], [1,2,1,3,0,1,1])
        restored = one(json.loads(json.dumps(first)))
        restored.extend(*json.loads(json.dumps(second)))
        self.assertEqual(check.inspect(f,restored).report(),current.report())
        self.assertEqual(before[1:3],(7,2))
        self.assertEqual(f.sentinel(),before)
        with self.assertRaises(check.Gap):
            one(second)

    @cost("tool")
    def test_inapplicable_and_unchanged_need_independent_evidence(self):
        f = self.example()
        f.land({SCRIPT:"print(0)\n"})
        self.assertEqual(f.attempt(),"inapplicable")
        f.land(START)
        f.attempt()
        f.land({SCRIPT:"print(2)\n"})
        f.attempt()
        packet = f.freeze()
        current = check.inspect(f,one(packet))
        self.assertFalse(current.gaps)
        self.assertEqual(current.outputs[-1][1],current.outputs[-1][2])
        self.assertEqual([current.counts[n] for n in ("positive","negative","inapplicable","changed","unchanged")],
                         [3,1,1,1,1])
        def swap(data):
            item = next(d for d in data["deliveries"].values() if d["detail"].get("state")=="not-applicable")
            item["detail"]["revision"] = current.outputs[-1][1]
        altered_check = check.inspect(f,one(altered(packet[0],swap)))
        self.assertIn("inapplicable-unproven",dict(altered_check.gaps).values())
        self.assertEqual(altered_check.counts["incomparable"],1)

    @cost("tool")
    def test_lag_truncation_and_a_missing_dark_decision_are_different(self):
        f = self.example()
        f.land(START)
        f.attempt()
        late = one(f.freeze(lag=True))
        self.assertEqual([why for _,why in check.inspect(f,late).gaps],["relay-lag"])
        late.extend(*f.freeze(late.end))
        self.assertEqual(check.inspect(f,late).gaps,[])
        packet, _ = f.freeze()

        def drop(part):
            part["shadow"].remove(row(part,"shadow","ProjectionRequested"))
            part["end"]["shadow"]["seq"] -= 1

        held = check.inspect(f,one(altered(packet,drop)))
        self.assertIn("dark-request",[r for _,r in held.gaps])
        with self.assertRaisesRegex(check.Gap,"interval-size"):
            one(altered(packet,lambda part:part["records"].pop()))
        with self.assertRaisesRegex(check.Gap,"journal-identities"):
            one(altered(packet,lambda p:p["end"]["mirror"].update(repository=p["end"]["shadow"]["repository"])))

    @cost("tool")
    def test_extra_output_missing_request_and_wrong_parent_fail_independently(self):
        f = self.example()
        f.land(START)
        f.attempt()
        packet, _ = f.freeze()
        def add(data):
            original = row(data,"mirror","PagePublished")
            data["mirror"].append(dict(original,id="a"*64))
            data["end"]["mirror"]["seq"] += 1

        def cross(data):
            request = row(data,"mirror","ProjectionRequested")
            request["inputs"] = [row(data,"shadow","CommitLanded")["id"]]

        def extra(data):
            data["mirror"].append(dict(row(data,"mirror","ProjectionRequested"),id="f"*64))
            data["end"]["mirror"]["seq"] += 1

        for edit,reason in ((add,"extra-output"),(cross,"writer-request"),(extra,"extra-writer-request")):
            with self.subTest(why=reason):
                result = check.inspect(f,one(altered(packet,edit)))
                self.assertIn(reason,[why for _,why in result.gaps])
                self.assertFalse(result.report()["complete"])
        outcome = row(packet,"mirror","PagePublished")["data"]["line"]
        real = check._commit
        def wrong(git, rev):
            tree, parents, message = real(git,rev)
            return tree, ([f.lab.base] if rev == outcome else parents), message
        with patch.object(check,"_commit",wrong), self.assertRaisesRegex(check.Gap,"candidate-parents"):
            check.inspect(f,one(altered(packet,lambda _:None)))

    @cost("tool")
    def test_a_later_success_cannot_cover_an_earlier_unknown_edition_or_attempt(self):
        f = self.example()
        f.land(START)
        f.attempt()
        f.land({SCRIPT:"print(2)\n"})
        f.attempt()
        packet, _ = f.freeze()
        unknown = one(altered(packet,lambda p:p["attempts"][0].pop("seal")))
        result = check.inspect(f,unknown)
        self.assertEqual(len(result.outputs),1)
        self.assertEqual(result.report()["earliest"],(3,"producer-unverified"))
        self.assertEqual(result.counts["incomparable"],1)
        def remove(data):
            data["attempts"].pop(0)
            data["end"]["attempts"] -= 1
        result = check.inspect(f,one(altered(packet,remove)))
        self.assertIsNone(result.counts["attempts"])
        self.assertIn("attempts-unknown",[why for _,why in result.gaps])

    @cost("tool")
    def test_each_page_must_have_the_same_head_and_consecutive_rows(self):
        f = self.example()
        f.land(START)
        f.attempt()
        packet, _ = f.freeze()
        work = f.clients["mirror"]
        ask = work.ask
        for fault in ("moved","truncated","discontinuous","cursor"):
            def broken(*questions):
                answer = ask(*questions)
                if questions[-1]["list"]["after"]:
                    page = answer["answers"][-1]
                    if fault == "moved":
                        answer["head"] = "f"*64
                    if fault == "truncated":
                        page["events"].pop()
                    if fault == "discontinuous":
                        page["events"][0]["seq"] += 1
                    if fault == "cursor":
                        page["after"] = 22
                return answer
            with patch.object(work,"ask",broken), self.subTest(fault=fault), self.assertRaises(check.Gap):
                check.page(work,packet["end"]["mirror"]["repository"])

    @cost("tool")
    def test_itl_consumes_the_actual_render_input_and_detects_one_wrong_file(self):
        import script_inventory

        f = self.example()
        a = f.land(START)
        b = f.land({"guide.md":"Read verification/tool.py.\n"})
        f.attempt()
        s = one(f.freeze())
        before = f.sentinel()
        real = consumer._project
        with patch.object(consumer,"_project",wraps=real) as calls:
            report = consumer.compare(f,s)
            calls.assert_called_once_with(f.git,b,check._commit(f.git,b)[0],s.end["edition"])
        self.assertTrue(report["complete"])
        self.assertNotEqual(a,b)
        self.assertEqual(report["observations"]["matched"],1)
        self.assertEqual(report["realInputs"],0)
        # Replacing the actual classifier is independently disallowed. Change one output
        # on the way to the comparer, leaving the producer and its evidence intact.
        with patch.object(script_inventory,"inventory_at"), self.assertRaisesRegex(check.Gap,"code-changed"):
            consumer.compare(f,s)
        def wrong(*args):
            group, files = real(*args)
            return group, {**files,check.PATHS[1]:b"# Wrong\n"}
        with patch.object(consumer,"_project",side_effect=wrong):
            bad = consumer.compare(f,s)
        self.assertFalse(bad["complete"])
        self.assertEqual((bad["observations"]["matched"],bad["observations"]["differing"]),(0,1))
        self.assertEqual(bad["earliest"][1],"files-differ")
        self.assertEqual(f.sentinel(),before)

    @cost("tool")
    def test_a_caller_only_control_is_never_an_old_publication(self):
        f = self.example()
        f.land(START)
        f.attempt()
        f.land({"guide.md":"Use verification/tool.py.\n"},caller=True)
        s = one(f.freeze())
        observed = consumer.compare(f,s)
        self.assertTrue(observed["complete"])
        counts = observed["observations"]
        self.assertEqual([counts[n] for n in ("callerOnly","matched","positive","negative","distinctRequests")],
                         [1,1,1,2,1])
        command = f.git.command
        def unavailable(*args,**kwargs):
            if args[0] == "grep":
                raise OSError("unavailable")
            return command(*args,**kwargs)
        with patch.object(f.git,"command",side_effect=unavailable):
            self.assertEqual(consumer.compare(f,s)["earliest"][1],"caller-reference")
        with self.assertRaisesRegex(check.Gap,"not-caller-only"):
            consumer._caller(check.inspect(f,s),f.lab.base)

    @cost("tool")
    def test_equivalent_inputs_count_once_across_publications_and_equal_bytes_still_need_receipts(self):
        f = self.example()
        f.land(START)
        f.attempt()
        f.land({SCRIPT:"print(2)\n"})
        f.land({SCRIPT:START[SCRIPT]})
        f.attempt()
        f.attempt()
        s = one(f.freeze())
        result = consumer.compare(f,s)
        self.assertTrue(result["complete"])
        counts = result["observations"]
        self.assertEqual([counts[n] for n in ("distinctRequests","matched","changed","unchanged","repeatedInputs")],
                         [3,1,1,2,2])
        with patch.object(check,"_blobs",side_effect=check.Gap("missing-blob")):
            missing = consumer.compare(f,s)
        self.assertEqual(missing["observations"]["incomparable"],3)
        self.assertFalse(missing["complete"])
