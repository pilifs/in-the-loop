"""Readability checks on disposable writer and plain Git histories."""

from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from factory.landing import projection_history as history
from factory.older import sync
from test_writer_workflows import Outage
from factory.landing import writer_outputs
import writer_projections
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402



README = "llm-dlc/README.md"
PAGE = "llm-dlc/traces/session-1/summary.md"
INTRO = f"Reader's guide\n{sync.INDEX_BEGIN}\n"
END = f"{sync.INDEX_END}\nAuthored footer\n"
ORIGINAL = INTRO + "old\n" + END
UPDATED = INTRO + "new\n" + END
OUTPUTS = {
    README: UPDATED,
    "llm-dlc/index.json": "{}\n",
    "llm-dlc/traces/README.md": "overview\n",
    "llm-dlc/traces/metrics.json": "{}\n",
    "llm-dlc/traces/loops.json": "{}\n",
    "llm-dlc/traces/loops.md": "loops\n",
    "llm-dlc/traces/session-1/metrics.json": "{}\n",
    PAGE: "summary\n",
}


class MetricsHistory(unittest.TestCase):
    @cost("tool")
    def test_a_late_request_labels_the_actual_input_once_and_a_noop_creates_no_commit(self):
        renderer = (
            "from pathlib import Path\n"
            f"for name, data in {OUTPUTS!r}.items():\n"
            "    path = Path(name)\n"
            "    path.parent.mkdir(parents=True, exist_ok=True)\n"
            "    path.write_text(data)\n"
        )
        host = Outage(self, baseline_files={README: ORIGINAL, "llm-dlc/tools/sync.py": renderer})
        authority, services = host.authority, sync.services()
        before = writer_outputs.publish(
            authority, services, "projection/other", host.base, {PAGE: b"older\n"}, "Render metrics"
        )["after"]
        event = {"handler": "metrics", "revision": host.base, "repository": authority.baseline()["repository"]}
        result = writer_projections.render(services, authority, event)
        commit = result["revision"]
        self.assertEqual((result["input"], result["requested"]), (before, host.base))
        self.assertEqual(set(result["files"]), set(OUTPUTS))
        for name, text in OUTPUTS.items():
            self.assertEqual(authority.call("cat-file", "blob", f"{commit}:{name}"), text.encode())
        message = subprocess.check_output(["git", "log", "-1", "--format=%B", commit], cwd=host.root, text=True).strip()
        self.assertEqual(message, f"Render metrics\n\nITL-Projection: metrics\nITL-Input: {before}")
        self.assertEqual(list(history.technical_log(host.root, f"{host.base}..{commit}")), [(before, "Render metrics")])
        with mock.patch.object(history, "pure_metrics", side_effect=AssertionError("labelled a no-op")):
            noop = writer_projections.render(services, authority, {**event, "revision": commit})
        self.assertEqual((noop["files"], noop["revision"]), ({}, commit))
        mixed = writer_outputs.publish(
            authority, services, "projection/mixed", commit,
            {README: b"Authored preface\n" + ORIGINAL.encode(), PAGE: b"changed\n"},
            "Render metrics", projection="metrics"
        )["after"]
        self.assertEqual(authority.call("log", "-1", "--format=%B", mixed).strip(), b"Render metrics")

    @cost("tool")
    def test_the_log_keeps_lookalikes_unknown_projections_mixed_edits_and_merges(self):
        host = Outage(self, baseline_files={README: ORIGINAL})
        root, fixture = host.root, host.fixture
        visible = []
        parent = host.base
        for suffix, paths in (
            ("\n\nQuoted in a paragraph", {}),
            ("\nITL-Projection: other", {}),
            ("", {README: UPDATED + "Extra prose\n"}),
            ("", {README: UPDATED + END}),
            ("", {"llm-dlc/traces/session-1/manifest.json": "{}"}),
            ("", {"llm-dlc/traces/session-1/runs/work.md": "a run"}),
            ("", {"llm-dlc/traces/session-1/nested/metrics.json": "{}"}),
            ("", {"itl/highlights/2026/12/change.md": "Highlight"}),
        ):
            message = f"Render metrics\n\n{history.trailers(parent)}{suffix}"
            parent = fixture.commit(message, {PAGE: f"summary {len(visible)}", **paths})
            visible.append(parent)
        parent = fixture.commit("Render metrics\n\n" + history.trailers(host.base), {PAGE: parent})
        visible.append(parent)
        unknown = history.trailers(parent).replace("metrics", "another")
        parent = fixture.commit("Render metrics\n\n" + unknown, {PAGE: parent})
        visible.append(parent)
        left = fixture.commit("Render metrics\n\n" + history.trailers(parent), {PAGE: "pure\n"})
        fixture.jj("new", parent)
        right = fixture.commit("Other branch", {"llm-dlc/traces/loops.md": "changed"})
        fixture.jj("new", left, right)
        merge = fixture.commit("Render metrics\n\n" + history.trailers(left))
        ordinary = subprocess.check_output(["git", "rev-list", f"{host.base}..{merge}"], cwd=root, text=True)
        self.assertCountEqual(ordinary.splitlines(), [*visible, left, right, merge])
        self.assertCountEqual(
            [sha for sha, _ in history.technical_log(root, f"{host.base}..{merge}")], [*visible, right, merge]
        )

    def test_only_exact_metrics_outputs_count_and_unreadable_objects_stay_visible(self):
        parent, commit = "a" * 40, "b" * 40
        raw = f"parent {parent}\n\n".encode()
        header = b":100644 100644 abc def M\0"
        for path in ("verification/findings.md", "verification/scripts.md", "verification/review-candidates.md",
                     "verification/projects/example/review.json", "lib/tests/costs.json", "llm-dlc/reviewed-findings.json",
                     "llm-dlc/traces/loops.txt", "llm-dlc/traces/s1/logs/metrics.json", "itl/changes/product.md"):
            with self.subTest(path=path), mock.patch.object(history, "_git", side_effect=[raw, header + path.encode() + b"\0"]):
                self.assertFalse(history.pure_metrics(".", parent, commit))
        for delta in (b"", b":100644 000000 abc def D\0", b":100644 100755 abc def M\0", b":120000 100644 abc def T\0"):
            with mock.patch.object(history, "_git", side_effect=[raw, delta + PAGE.encode() + b"\0" if delta else b""]):
                self.assertFalse(history.pure_metrics(".", parent, commit))
        for bad in (UPDATED + "prose", UPDATED + END, END + INTRO, "no markers", INTRO + UPDATED):
            replies = [raw, header + README.encode() + b"\0", ORIGINAL.encode(), bad.encode()]
            with mock.patch.object(history, "_git", side_effect=replies):
                self.assertFalse(history.pure_metrics(".", parent, commit))
        with mock.patch.object(history, "_git", side_effect=OSError):
            self.assertFalse(history.pure_metrics(".", parent, commit))
        with mock.patch.object(history, "technical_log", return_value=[(commit, "Example")]), \
                mock.patch("builtins.print", side_effect=BrokenPipeError):
            history.main(["HEAD"])


if __name__ == "__main__":
    unittest.main()
