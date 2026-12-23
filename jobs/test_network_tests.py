#!/usr/bin/env python3
"""Tests of how a test that can't run without a network is told from one that fails (jobs/network_tests.py).

  python3 jobs/test_network_tests.py
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "lib/tools"))
import network_tests  # noqa: E402
import evidence  # noqa: E402

CLASS = """package g;
import static org.assertj.core.api.Assertions.assertThat;
@SpringBootTest
class ATest {
  private final String host = "db.example.org"; // {
  @ParameterizedTest @ValueSource(strings = { "a", "}" })
  void cloud(@Name("(") String name) throws Exception { try (var c = ask(host)) { assertThat(c).isEqualTo('}'); } }
  @Test void other() { }
  private Object ask(String at) { return at; }
}
"""


class WhatATraceSays(unittest.TestCase):
    def test_a_missing_name_route_or_container_engine_is_read_from_the_exceptions_themselves(self):
        for text, why in (
                ("java.net.UnknownHostException: repo.example.org: Name or service not known\n\tat java.base/x", "the host repo.example.org"),
                ("java.lang.IllegalStateException: context\n\tat a.B\nCaused by: java.net.UnknownHostException: db\n\t... 3 more", "the host db"),
                ("com.mongodb.spi.dns.DnsException: no SRV\n\tat a.B\nCaused by: javax.naming.CommunicationException: DNS error "
                 "[Root exception is java.net.PortUnreachableException]\n", "a network"),
                ("java.net.ConnectException: Network is unreachable\n", "a network"),
                ("java.lang.IllegalStateException: Could not find a valid Docker environment. Please see logs\n", "a container engine"),
                ("java.lang.NoClassDefFoundError: Could not initialize class g.C\nCaused by: java.lang.ExceptionInInitializerError: "
                 "Exception java.lang.IllegalStateException: Previous attempts to find a Docker environment failed. Will not retry. [in thread]\n", "a container engine"),
                # A failure that only speaks of one, and a server of the test's own that isn't there, are failures.
                ("org.opentest4j.AssertionFailedError: expected java.net.UnknownHostException: x to be thrown\n\tat java.net.UnknownHostException\n", None),
                ("java.net.ConnectException: Connection refused\n", None),
                ("org.opentest4j.AssertionFailedError: expected <Could not find a valid Docker environment> but was <null>", None),
                ("java.lang.AssertionError: unexpected exception\nCaused by: java.net.UnknownHostException: db", None),
                ("example.UnknownHostException: unrelated", None),
                ("", None)):
            with self.subTest(text=text[:60]):
                self.assertEqual(network_tests.reason(text), why)
        self.assertEqual(network_tests.root_cause("a.X: outer\n\tat b\nCaused by: a.Y: inner\n\tat c"), "a.Y: inner")


    def test_only_current_reports_that_agree_can_set_a_failure_aside(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        permission = root / "tests-fix.json"
        permission.write_text(json.dumps({"setAside": [{"test": "g.C.cloud", "why": "needs the host db"}]}))
        promise = {"reports": ["TEST-*.xml"], "setAside": [permission.name]}
        network = "java.net.UnknownHostException: db"
        wrong = "java.lang.AssertionError: expected one result"

        def check(first, second, *, old=False, **extra):
            for number, message in enumerate((first, second)):
                path = root / f"TEST-{number}.xml"
                path.write_text('<testsuite><testcase classname="g.C" name="ok"/><testcase classname="g.C" name="cloud">'
                                f'<failure>{message}</failure></testcase></testsuite>')
                if old and number:
                    os.utime(path, (1, 1))
            seen = evidence.tests({**promise, **extra}, root, root / "log", since=2)
            return seen["executed"], seen["failed"], bool(seen["unmet"])

        self.assertEqual(check(network, network), (2, 0, False))
        for pair in ((wrong, network), (network, wrong)):
            self.assertEqual(check(*pair), (4, 2, True))
        self.assertEqual(check(wrong, network, old=True), (2, 1, True))
        self.assertEqual(check(network, wrong, old=True), (1, 0, False))
        self.assertEqual(check(network, network, changed=["g.C.cloud"]), (4, 2, True))
        os.utime(permission, (1, 1))
        self.assertEqual(check(network, network), (4, 2, True))


class WhatALandingChanged(unittest.TestCase):
    def test_a_test_is_changed_by_its_own_text_and_by_what_its_file_holds_beside_its_tests(self):
        self.assertEqual([name for name, _, _ in network_tests.methods(CLASS)], ["cloud", "other"])
        for old, new, changed in (("void other() { }", "void other() { more(); } @Test void added() { }", False),
                                  ("import static", "import java.util.List; import static", False), (" // {", " // another remark", False),
                                  ("isEqualTo('}')", "isEqualTo('x')", True), ('"db.example.org"', '"db2.example.org"', True),
                                  ("return at;", "return at + 1;", True), ("@SpringBootTest", "@SpringBootTest(1)", True)):
            with self.subTest(new=new):
                self.assertIn(old, CLASS)
                self.assertEqual(network_tests.changed("cloud(String)[1] a.b", CLASS, CLASS.replace(old, new)), changed)
        self.assertTrue(network_tests.changed("cloud", None, CLASS))
        self.assertFalse(network_tests.changed("cloud", CLASS, CLASS))
        self.assertTrue(network_tests.changed("calls a service", CLASS, CLASS.replace("ask(host)", "otherCall()")))
        spaced = CLASS.replace("ask(host)", 'ask("a b")')
        self.assertTrue(network_tests.changed("cloud", spaced, spaced.replace("a b", "a  b")))


if __name__ == "__main__":
    unittest.main()
