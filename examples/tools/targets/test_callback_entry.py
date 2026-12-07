"""Exercise the guard and generic bridge against javac's real declarations."""
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from targets import callback_entry, frame_transfer, runtime_jdk
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class GuardedCallback(unittest.TestCase):
    @cost("tool")
    def test_guard_and_bridge_keep_the_saved_receiver_and_original_argument(self):
        source = HERE.parents[1] / "650-reference-array-atomics/controls/GuardedDelivery.java"
        with tempfile.TemporaryDirectory() as work:
            subprocess.run([Path(runtime_jdk.build_home()) / "bin/javac", "--release", "21", "-g:none",
                            "-d", work, source], check=True, capture_output=True)
            classes = {p.stem: p.read_bytes() for p in Path(work).glob("*.class")}
        owner = "GuardedDelivery"
        api = owner + "$Sink"
        pool = owner + "$Recorder"
        signature = "(L" + api + ";)V"
        def bind(data, method="deliver", descriptor=signature):
            return callback_entry.bind(data, owner=owner, interface=api, implementation=pool, argument="DeliveredOwner",
                                       method=method, descriptor=descriptor, entry=0, saved_local=1, callback="accept")
        bound = bind(classes)
        self.assertEqual(bound.target, (pool, "accept", "(LGuardedDelivery;)V"))
        receiver = frame_transfer.Ref("r")
        frame = frame_transfer.Frame(0, (receiver, frame_transfer.Ref("A", "second")), ())
        pools = frozenset({"A", "B"})
        self.assertEqual(bound.endpoint(frame, receiver, pools), {
            "outcome": "typed callback entry", "entries": 1, "pc": 0,
            "receiver": "A", "installation": "second", "argument": "r"})
        empty = replace(frame, locals=(receiver, None))
        self.assertEqual(bound.endpoint(empty, receiver, pools), {"outcome": "normal return", "entries": 0})
        with self.assertRaisesRegex(ValueError, "bound pool identity"):
            bound.endpoint(frame, receiver, frozenset({"B"}))
        for wrong in (replace(frame, pc=False), replace(frame, stack=(receiver,)), replace(frame, locals=(None, None))):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "differs at the guard"):
                bound.endpoint(wrong, receiver, pools)
        for method, descriptor in (("inverted", signature), ("otherArgument", "(L" + api + ";L" + owner + ";)V"),
                                   ("otherReceiver", "(L" + api + ";L" + api + ";)V")):
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "unsupported " + method):
                bind(classes, method, descriptor)
        # An ifnull with the same opcodes but a different destination must also fail.
        _, _, body, _ = callback_entry.concrete_method(classes[owner], "deliver", signature)
        guard = bound.null_path[1]
        changed = bytearray(body)
        changed[guard+1:guard+3] = (3).to_bytes(2, "big")
        self.assertEqual(classes[owner].count(body), 1)
        with self.assertRaisesRegex(ValueError, "null branch"):
            bind({**classes, owner: classes[owner].replace(body, bytes(changed))})
        # A compiler bridge can have the correct descriptor and still read the wrong local.
        _, _, body, _ = callback_entry.concrete_method(classes[pool], *bound.bridge[1:])
        changed = bytes((0x2b,)) + body[1:]
        self.assertEqual(classes[pool].count(body), 1)
        with self.assertRaisesRegex(ValueError, "unsupported accept"):
            bind({**classes, pool: classes[pool].replace(body, changed)})
        with self.assertRaisesRegex(ValueError, "own class bytes"):
            bind({**classes, pool: classes[owner]})
