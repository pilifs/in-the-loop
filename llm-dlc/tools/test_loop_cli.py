"""The checkout and standalone reader share command registration and dispatch."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import sys
import unittest
from unittest.mock import patch

import loop


class Invocation(unittest.TestCase):
    def test_one_command_keeps_the_script_arguments_and_the_offline_guard(self):
        from loop_review import selection

        args = ["select", "original", "--publisher", "pin", "--after", "prior", "hash", "--match", "crossing"]
        expected = loop.parser().parse_args(args)
        self.assertNotIn("handler", vars(expected))
        # Reject an unrelated import even when the module is already cached.
        load = __import__

        def guarded(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "loop_review" and set(fromlist or ()) & {"consequences", "turns", "capacity_cli"}:
                self.fail("unrelated adapter loaded")
            return load(name, globals, locals, fromlist, level)

        with patch.object(sys, "argv", ["loop", *args]), patch("builtins.__import__", guarded), \
                patch.object(sys, "addaudithook") as install, patch.object(selection, "run", return_value=7) as run:
            self.assertEqual(loop.main(), 7)
            run.assert_called_once_with(expected)
            install.assert_called_once_with(loop.offline)

    def test_dispatch_keeps_the_command_specific_calling_convention(self):
        from loop_review import control_focus, controls, proposal_writer, turns

        for args, module, attribute, extra in [
            (["turns", "--example"], turns, "run", (loop.offline,)),
            (["controls"], controls, "run", (loop.offline,)),
            (["controls", "--focus", "case"], control_focus, "run", (loop.offline,)),
            (["repair", "review", "--expect", "pin", "--attempt", "1", "--collection", "history",
              "--pin", "head", "--out", "result"], proposal_writer, "repair_run", ()),
            (["combine", "--budget", "a", "key", "1", "--warning", "b", "pin", "2", "--out", "result"],
             proposal_writer, "combine", ()),
        ]:
            with self.subTest(command=args), patch.object(sys, "argv", ["loop", *args]), \
                    patch.object(module, attribute, return_value=11) as run:
                expected = loop.parser().parse_args(args)
                self.assertEqual(loop.main(), 11)
                run.assert_called_once_with(expected, *extra)

    def test_single_invocation_keeps_usage_and_unknown_command_diagnostics(self):
        for args in [["--help"], ["turns", "--help"], ["select"], ["other"]]:
            def capture(call):
                output = StringIO()
                with redirect_stdout(output), redirect_stderr(output), self.assertRaises(SystemExit) as result:
                    call()
                return result.exception.code, output.getvalue()

            with patch.object(sys, "argv", ["loop", *args]):
                self.assertEqual(capture(loop.main), capture(loop.parser().parse_args))
