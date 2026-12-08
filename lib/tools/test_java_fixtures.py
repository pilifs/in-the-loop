"""The two Cargo test binaries may ask for the same application-core classes concurrently."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from cost_tier import cost

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

HELPER = Path(__file__).resolve().parents[1] / "tests/fixtures/application-core/compile.py"


class SharedClasses(unittest.TestCase):
    @cost("tool")
    def test_concurrent_interrupted_and_changed_requests_publish_only_complete_classes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            family = root / "family"
            src = family / "after" / "A.java"
            src.parent.mkdir(parents=True)
            src.write_text("first")
            compiler = root / "javac"
            compiler.write_text(
                "#!" + sys.executable + "\n"
                "from pathlib import Path\nimport sys,time\n"
                "if '-version' in sys.argv: print('fixture jdk 17'); sys.exit(0)\n"
                "root=Path(__file__).parent\n"
                "with (root/'builds').open('a') as f: print('build',file=f)\n"
                "target=Path(sys.argv[sys.argv.index('-d')+1])/'A.class'\n"
                "target.write_bytes(Path('A.java').read_bytes())\n"
                "if (root/'pause').exists():\n"
                "    (root/'started').touch()\n"
                "    for i in range(500):\n"
                "        if not (root/'pause').exists(): break\n"
                "        time.sleep(.01)\n"
            )
            compiler.chmod(0o755)
            args = [sys.executable, str(HELPER), str(family), "after", str(root / "cache")]
            env = {
                **os.environ,
                "PATH": str(root) + os.pathsep + os.environ["PATH"],
                "JAVA_HOME": str(root / "fake-jdk"),
            }
            # Both Cargo binaries can reuse this probe for their requests. A changed compiler invalidates it.
            args.append(subprocess.check_output([sys.executable, str(HELPER), "--compiler"], env=env, text=True))

            def ask():
                return Path(subprocess.check_output(args, env=env, text=True, timeout=12).strip())

            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(lambda _: ask(), range(2)))
            self.assertEqual(results, [ask(), ask()])
            self.assertEqual(len((root / "builds").read_text().splitlines()), 1)
            src.write_text("second")
            (root / "pause").touch()
            with subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL) as builder:
                deadline = time.monotonic() + 5
                while not (root / "started").exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue((root / "started").is_file())
                builder.kill()
            self.assertEqual(len(list((root / "cache").glob("*/receipt.json"))), 1)
            (root / "pause").unlink()
            second = ask()
            self.assertNotEqual(second, results[0])
            self.assertEqual((second / "A.class").read_bytes(), b"second")
            self.assertEqual((results[0] / "A.class").read_bytes(), b"first")
            self.assertEqual(len((root / "builds").read_text().splitlines()), 3)

            with compiler.open("a") as updated:
                updated.write("\n# another compiler revision\n")
            third = ask()
            self.assertNotEqual(third, second)
            self.assertEqual((third / "A.class").read_bytes(), b"second")
            self.assertEqual(len((root / "builds").read_text().splitlines()), 4)
