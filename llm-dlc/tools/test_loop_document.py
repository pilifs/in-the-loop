"""The browser reads data. Only a verified regeneration can admit a shared page."""
from base64 import b64encode
from hashlib import sha256
import json
import re
import unittest

from loop_review import digest, document, encode, phase_page, review_reference, scope_exchange, scope_review


class OfflineDocument(unittest.TestCase):
    def test_escaped_payload_is_reversible_even_beside_literal_escape_text(self):
        for width in range(12):
            for suffix in ("<", "u003c", "</script>", "→\x00", "\u2028"):
                data = {"z": ["\\" * width + suffix, -0., 0, 2**80, True], "a": {"<": "café"}}
                raw = encode(data)
                embedded = document.inert(raw)
                self.assertNotIn(b"<", embedded)
                self.assertEqual(json.loads(embedded), data)
                self.assertEqual(document.recover(embedded), raw)
                self.assertEqual(phase_page.render(data, "pin"),
                                 phase_page.render(dict(reversed(data.items())), "pin"))
        with self.assertRaises(ValueError):
            phase_page.render({"bad": float("nan")}, "pin")

    def test_only_the_exact_local_programs_and_styles_are_listed_in_tour_order(self):
        def pin(source):
            return "'sha256-" + b64encode(sha256(source.encode()).digest()).decode() + "'"

        data = {"code": "</script> <style>unused</style>", "text": "<tag>"}
        chapters = {k: document.review(k, "<main></main>", data, "style-" + k, "script-" + k)
                    for k in ("z", "a")}
        html = document.render("sample", "<main></main>", chapters, "sheet", "code", element="pages")
        rules, = re.findall('http-equiv="Content-Security-Policy" content="([^"]+)"', html)
        self.assertEqual(rules, "default-src 'none'; base-uri 'none'; form-action 'none'; "
                         f"style-src {pin('sheet')} {pin('style-z')} {pin('style-a')}; "
                         f"script-src {pin('code')} {pin('script-z')} {pin('script-a')}")
        payload, = re.findall('id="pages">(.*?)</script>', html)
        self.assertNotIn("<", payload)
        self.assertEqual(list(json.loads(payload).items()), list(chapters.items()))
        with self.assertRaises(ValueError):
            document.render("broken", "", {"x": chapters["a"] + "<script></script>"}, "", "", element="pages")

    def test_reference_preserves_exact_numbers_and_all_fields_outside_the_two_inputs(self):
        header = dict(schema=scope_exchange.SCHEMA, answers=None, scope={"price": 1})
        pin = digest(b"example page")
        for text in ("<", r"\u003c", "</script>", "é"):
            page = dict(header, history=dict(inputs={"flag": False}, job=text),
                        inputs=dict(history={"amount": 2**81 + 1}, balance=-0.0))
            event = dict(page=page, pageSha256=pin)
            journal = encode(dict(body=dict(schema=scope_review.FRAME, event=event))) + b"\nsuffix\n"
            reference = review_reference.detach(journal)
            restore = review_reference.restore_page
            self.assertEqual(restore(reference, page, pin, digest(journal)), journal)
            data = document.inert(encode(page))
            self.assertEqual(restore(reference, data, pin, digest(journal)), journal)
            for bad in (data.replace(b'"price":1', b'"price":true'),
                        data.replace(b'"balance":-0.0', b'"balance":0'),
                        data.replace(b'"job"', b'"extra":true,"job"'),
                        b'{"history":{},' + data[1:], data[:-1], data + b'{}'):
                with self.assertRaises(ValueError):
                    restore(reference, bad, pin, digest(journal))
