"""Late, missing and retried worker measurements remain distinct."""
from io import BytesIO
import unittest

import exchange_watch as view
from itl_inference import encode


class Watch(unittest.TestCase):
    def test_partial_line_and_corrective_text_change_the_comparison(self):
        w = view.Watch(dict(schema="exchange/v1",agents=10,id="trial"))

        def line(slot,code,digest,attempt=1):
            stage = f"x{slot}critic2"
            return encode(dict(run="trial",stage=stage,agent="worker",attempt=attempt,
                               id=f"worker-{stage}-0-{attempt}",choice=code,ok=bool(code),
                               error="" if code else "timeout",input_sha256=digest))+b"\n"

        last = line("again","DONE","reversed")
        stream = BytesIO(line("first","MORE","initial")+line("repeat","","initial")+
                         line("reverse","unclear","reversed")+last[:-2])
        w.poll(stream)
        early = w.report()
        self.assertEqual(early["events"],3)
        self.assertEqual(early["pending_failures"],1)
        self.assertEqual(early["votes"]["joint"][0]["pattern"],[1,"absent","gap","absent"])
        pos = stream.tell()
        stream.seek(0,2)
        stream.write(last[-2:]+line("repeat","MORE","corrected",2))
        stream.seek(pos)
        w.poll(stream)
        report = w.report()
        self.assertEqual(report["pending_failures"],0)
        self.assertEqual(report["failed"],{"timeout":1})
        self.assertEqual(report["votes"]["joint"][0]["other"],[1,2,3,3])
        self.assertEqual(report["votes"]["joint"][0]["pattern"],[1,1,"gap",2])
        self.assertEqual(early["votes"]["cases"]["unresolved"],1)
        self.assertNotIn(b"corrected",encode(report))
        self.assertEqual(view.comparisons(w.h)["votes"].joint_agreements("prepared"),report["votes"])
        with self.assertRaisesRegex(ValueError,"unexpected attempt"):
            w.accept(last)
