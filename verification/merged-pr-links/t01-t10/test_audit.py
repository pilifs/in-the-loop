"""The published claims must follow from the captured bytes, clocks and command arrays."""
import base64
import json
import unittest

from audit import HERE, check_buildpack_commands, check_sbom_output, delayed_cleanup, jms_timings, read


class ObservationAuditTest(unittest.TestCase):
    def test_sbom_checks_complete_help_and_file_bytes(self):
        raw = read(HERE / "measurements/T05.json")
        fixtures = read(HERE / "source-review.json")[0]["helpFixtures"]
        check_sbom_output(raw, fixtures)
        parent = raw["sides"]["parent"]["trials"]["spring-projects/spring-boot#51505.3"]["fields"]
        help_bytes = base64.b64decode(parent["stdoutBytes"])
        parent["stdoutBytes"] = base64.b64encode(help_bytes.replace(b"List layers", b"Get layers")).decode()
        with self.assertRaisesRegex(ValueError, "pinned tools-help-output"):
            check_sbom_output(raw, fixtures)
        parent["stdoutBytes"] = base64.b64encode(help_bytes).decode()
        fix = raw["sides"]["fix"]["trials"]["spring-projects/spring-boot#51505.4"]["fields"]
        fix["fileBytes"] = base64.b64encode(base64.b64decode(fix["fileBytes"]).replace(b"\r\n", b"\n")).decode()
        with self.assertRaisesRegex(ValueError, "independent stdout"):
            check_sbom_output(raw, fixtures)

    def test_jms_distinguishes_caller_cleanup_from_a_late_watchdog(self):
        raw = read(HERE / "measurements/T09.json")
        claim = "spring-projects/spring-boot#50957.5"
        for side, timing in jms_timings(raw).items():
            with self.subTest(side=side):
                self.assertEqual(delayed_cleanup(side, timing[claim]), "matched")
                self.assertEqual(delayed_cleanup(side, dict(timing[claim], watchdogCloses=[])), "refuted")
                late = dict(timing[claim], healthReturned=timing[claim]["watchdogCloses"][0])
                self.assertEqual(delayed_cleanup(side, late), "open")
        fields = raw["sides"]["fix"]["trials"][claim]["fields"]
        key, = [k for k, v in fields.items() if k.startswith("event.") and v.startswith("timeout-warning\t")]
        name, ns, _ = fields[key].split("\t")
        fields[key] = f"{name}\t{ns}\tmain"
        with self.assertRaisesRegex(ValueError, "thread"):
            jms_timings(raw)

    def test_clean_cache_checks_the_actual_analyzer_arguments(self):
        raw = read(HERE / "measurements/T10.json")
        check_buildpack_commands(raw)
        fields = raw["sides"]["fix"]["trials"]["spring-projects/spring-boot#50899.6"]["fields"]
        args = json.loads(fields["untrusted-analyzer-args"])
        i = args.index("-cache-image")
        args[i], args[i + 1] = args[i + 1], args[i]
        fields["untrusted-analyzer-args"] = json.dumps(args)
        with self.assertRaisesRegex(ValueError, "analyzer creation"):
            check_buildpack_commands(raw)


if __name__ == "__main__":
    unittest.main()
