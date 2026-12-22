"""Priority 5a evaluation: Commons CLI #443 past Appendable.append(CharSequence) with unchanged scope and bounds."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROJECT = ROOT / "verification/projects/apache/commons-cli/443"
PINS = PROJECT / "340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330"
REG = PINS / "runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9"
PRIOR_RECEIPT = ROOT / "verification/experiments/jvmcontract-20/commons-cli.json"
BUILD = ROOT / "verification/setups/pr-commons-cli-443-4dde07de0306/build.py"
sys.path.insert(0, str(ROOT / "lib/python"))
import jvmcontract_io as wire


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def prove(work, cp, env, entry, guard, post, sink=True, classes="caller"):
    flags = ["--assume-system-out-sink"] if sink else []
    command = [
        env["JVMCONTRACT"], "prove", entry, "--classes", classes, "--classpath", str(cp),
        "--engine", "native", "--gaps", "strict", "--assume", guard, "--assert", post,
        "--timeout", "60", "--unwind", "32", "--max-array-length", "96", *flags, "--json",
    ]
    proc = subprocess.run(command, env=env, cwd=work, capture_output=True, timeout=105)
    response = json.loads(proc.stdout)
    if sink:
        scope, row = response["scope"], response["outcome"]
        if (response["schema"] != "jvmcontract-scoped-proof/v1" or response["wholeMethodProof"] is not False
                or scope["systemOutSink"] is not True or scope["stopAt"] or scope["abstractCall"]
                or "--assume-system-out-sink" not in scope["statement"]
                or scope["statement"] not in [a["text"] for a in row["stated"]["assumptions"]]):
            raise ValueError("missing scope or unexpected relaxation")
    else:
        row, = response
        scope = None
    facts = wire.facts(row)
    if (proc.returncode != int(row["verdict"] != "verified") or row["target"] != entry
            or row["assume"] != guard or row["assert"] != post or row["search"]["engine"] != "native"
            or row["search"]["gap_mode"] != "strict" or row["search"]["unwind"] != 32
            or row["search"]["max_array_length"] != 96 or facts["assumedGaps"] or facts["contractGaps"]):
        raise ValueError("different checker, statement or bounds")
    if facts["verdict"] == "verified" and not (facts["complete"] and facts["proof"]
                                               and facts["vacuity"] == "non-vacuous"):
        raise ValueError("incomplete positive proof")
    return dict(
        command=command[1:],
        scope=scope,
        facts=facts,
        verdict=row["verdict"],
        seconds=row["search"]["seconds"],
        counterexample=row.get("counterexample"),
        problem=row.get("problem"),
        outcomeSha256=hashlib.sha256(proc.stdout).hexdigest(),
    )


def run_suite(work, cp, env, entry, launch_fn, classes="caller", expect_claim="violation"):
    out = {}
    for role, guard, post in [
        ("claim", "padding >= 3 && padding <= 8", "result"),
        ("positive", "padding == 5", "result"),
        ("negative", "padding == 5", "false"),
    ]:
        item = out[role] = prove(work, cp, env, entry, guard, post, sink=True, classes=classes)
        if item["verdict"] == "violation":
            arg, = item["counterexample"]["inputs"]
            n = arg["value"]
            if arg["type"] != "int" or not 3 <= n <= 8 or (role != "claim" and n != 5):
                raise ValueError("invalid padding witness")
            item["jvmReplay"] = launch_fn(n)
            if post == "result" and item["jvmReplay"] != "false":
                raise ValueError("JVM disagrees with the witness")
        if item["verdict"] == "unverifiable":
            if "Appendable.append" in (item["problem"] or ""):
                raise ValueError("stopped again at Appendable.append: " + str(item["problem"]))
            item["firstBlocker"] = item["problem"]
    out["qualified"] = [out[k]["verdict"] for k in ("claim", "positive", "negative")] == [
        expect_claim, "verified", "violation",
    ]
    if not out["qualified"] and not any(out[k].get("firstBlocker") for k in ("claim", "positive", "negative")):
        raise ValueError("unexpected CLI proof or control verdict")
    return out


def run(work, report):
    deploy = json.loads((PINS / "original-deployment.json").read_bytes())
    if deploy["readiness"] != os.environ["ITL_READINESS_KEY"]:
        raise ValueError("wrong CLI lock")
    op = json.loads((ROOT / "verification/readiness" / (deploy["readiness"] + ".json")).read_bytes())
    home = Path(deploy["jdk"]["path"]).expanduser()
    env = dict(
        os.environ,
        JAVA_HOME=str(home),
        PATH=str(home / "bin") + os.pathsep + os.environ["PATH"],
        PR_MIRROR=op["reads"][0],
        PR_JDK=str(home),
        GIT_NO_LAZY_FETCH="1",
        PR_BEFORE=deploy["revisions"]["parent"],
        PR_AFTER=deploy["revisions"]["fix"],
    )
    subprocess.run([sys.executable, BUILD, work / "deploy", work], env=env, check=True)
    src = work / "Output.java"
    src.write_text("""import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;

public class Output {
    public static boolean write(int n) { System.out.print(n); return true; }
    public static boolean observed(int n) { write(n); return !System.out.checkError(); }
    public static boolean suppliedWriterPreserved(int n) throws IOException {
        System.out.print(n);
        StringWriter buf = new StringWriter();
        PrintWriter out = new PrintWriter(buf);
        ((Appendable) out).append("v=").append(Integer.toString(n));
        out.flush();
        return buf.toString().equals("v=" + n);
    }
    public static void main(String[] args) throws IOException {
        int n = Integer.parseInt(args[0]);
        boolean ok = args.length > 1 && "writer".equals(args[1]) ? suppliedWriterPreserved(n) : observed(n);
        if (!ok) throw new AssertionError();
    }
}""")
    subprocess.run(
        [home / "bin/javac", "-parameters", "-cp", work / "parent/original.jar",
         "-d", work / "caller", PINS / "public/caller/PublicCaller.java", src],
        env=env, check=True,
    )

    companion = work / "CompanionClaims.java"
    companion.write_text("""import java.io.PrintWriter;
import java.io.StringWriter;
import org.apache.commons.cli.HelpFormatter;
import org.apache.commons.cli.Option;
import org.apache.commons.cli.Options;

public class CompanionClaims {
    static final class CrlfWriter extends PrintWriter {
        CrlfWriter(StringWriter out) {
            super(out);
        }

        @Override
        public void println() {
            print("\\r\\n");
        }

        @Override
        public void println(String x) {
            print(x);
            print("\\r\\n");
        }

        @Override
        public void println(Object x) {
            print(String.valueOf(x));
            print("\\r\\n");
        }
    }

    private static int[] columns(int padding, boolean explicitCrlf) {
        Option option = Option.builder("n").since("1.0").desc("Count").get();
        Options options = new Options().addOption(option);
        StringWriter buffer = new StringWriter();
        PrintWriter output = explicitCrlf ? new CrlfWriter(buffer) : new PrintWriter(buffer);
        HelpFormatter formatter = HelpFormatter.builder().setShowSince(true).get();
        if (explicitCrlf) {
            formatter.setNewLine("\\r\\n");
        }
        formatter.printHelp(output, 80, "count", null, options, padding, 5, null, false);
        output.flush();
        int header = -1;
        int row = -1;
        for (String line : buffer.toString().split("\\\\R")) {
            if (line.startsWith("Options")) {
                header = line.indexOf("Since");
            }
            if (line.contains("-n")) {
                row = line.indexOf("1.0");
            }
        }
        return new int[]{header, row};
    }

    public static boolean explicitNewlineOriginal(int padding) {
        int[] offsets = columns(padding, true);
        return offsets[0] == 7 + padding && offsets[1] == offsets[0];
    }

    public static boolean explicitNewlineCorrected(int padding) {
        int[] offsets = columns(padding, true);
        int expected = Math.max(7, 2 + padding) + padding;
        return offsets[0] == expected && offsets[1] == offsets[0];
    }

    public static boolean standardLinesOriginal(int padding) {
        String sep = System.lineSeparator();
        int[] offsets;
        if ("\\n".equals(sep)) {
            offsets = columns(padding, false);
        } else if ("\\r\\n".equals(sep)) {
            offsets = columns(padding, false);
        } else {
            return true;
        }
        return offsets[0] == 7 + padding && offsets[1] == offsets[0];
    }

    public static boolean correctedColumnClaim(int padding) {
        String sep = System.lineSeparator();
        int[] offsets;
        if ("\\n".equals(sep)) {
            offsets = columns(padding, false);
        } else if ("\\r\\n".equals(sep)) {
            offsets = columns(padding, false);
        } else {
            return true;
        }
        int expected = Math.max(7, 2 + padding) + padding;
        return offsets[0] == expected && offsets[1] == offsets[0];
    }

    public static void main(String[] args) {
        String mode = args[0];
        int n = Integer.parseInt(args[1]);
        boolean ok;
        switch (mode) {
            case "explicit-original":
                ok = explicitNewlineOriginal(n);
                break;
            case "explicit-corrected":
                ok = explicitNewlineCorrected(n);
                break;
            case "corrected":
                ok = correctedColumnClaim(n);
                break;
            default:
                ok = standardLinesOriginal(n);
                break;
        }
        System.out.println(ok);
    }
}""")
    (work / "companion").mkdir()
    subprocess.run(
        [home / "bin/javac", "-parameters", "-cp", work / "parent/original.jar",
         "-d", work / "companion", companion],
        env=env, check=True,
    )

    def launch(cp, main, *extra_args, jvm_flags=(), classes_dir="caller"):
        return subprocess.check_output(
            [home / "bin/java", *jvm_flags, "-cp", classes_dir + os.pathsep + str(cp), main, *[str(a) for a in extra_args]],
            cwd=work, env=env, text=True, timeout=15,
        ).strip()

    cp = work / "parent/original.jar"
    controls = report["outputControls"] = {}
    controls["observedBytes"] = launch(cp, "Output", 7)
    controls["suppliedWriterJvmBytes"] = launch(cp, "Output", 7, "writer")
    for key, method, sink in [
        ("default", "write", False),
        ("explicit", "write", True),
        ("observable", "observed", True),
        ("suppliedWriterPreserved", "suppliedWriterPreserved", True),
    ]:
        controls[key] = prove(work, cp, env, "Output#" + method + "(int)", "n == 7", "result", sink)
    if (controls["observedBytes"] != "7"
            or controls["suppliedWriterJvmBytes"] != "7"
            or controls["default"]["verdict"] != "unverifiable"
            or "System.out" not in controls["default"]["problem"]
            or controls["explicit"]["verdict"] != "verified"
            or controls["observable"]["verdict"] != "unverifiable"
            or "checkError" not in controls["observable"]["problem"]
            or controls["suppliedWriterPreserved"]["verdict"] != "verified"):
        raise ValueError(f"output boundary control failed: {controls}")

    baseline = json.loads(PRIOR_RECEIPT.read_bytes())
    report["priorReceipt"] = dict(path="verification/experiments/jvmcontract-20/commons-cli.json",
                                  sha256=digest(PRIOR_RECEIPT), job=baseline["job"])
    report["jdkRelease"] = digest(home / "release")
    report["deployment"] = digest(PINS / "original-deployment.json")
    report["explicitNewlineOriginal"] = {}
    report["explicitNewlineCorrected"] = {}
    report["correctedColumnClaim"] = {}
    report["standardLinesOriginal"] = {}
    for side in ("parent", "fix"):
        cp = work / side / "original.jar"
        prior = json.loads((REG / ("native-" + side + ".json")).read_bytes())
        data = report["sides"][side] = dict(
            pin=deploy["revisions"][side],
            jar=digest(cp),
            caller=digest(work / "caller/PublicCaller.class"),
        )
        if (data["jar"] != deploy["orderedClasspaths"]["pins"][side][0]["sha256"]
                or data["caller"] != prior["callerClassSha256"]["PublicCaller.class"]):
            raise ValueError("changed deployment")
        data["jvm"] = [launch(cp, "PublicCaller", n) for n in range(3, 9)]
        data["jvmPipeLineSeparatorAt5"] = launch(cp, "PublicCaller", 5, jvm_flags=("-Dline.separator=|",)).rstrip("|")
        if data["jvm"] != [str(row["value"]).lower() for row in prior["jvmReadbacks"]]:
            raise ValueError("padding control changed")
        if data["jvmPipeLineSeparatorAt5"] != "false":
            raise ValueError(f"expected unguarded PublicCaller(5) to return false under -Dline.separator=|, got {data['jvmPipeLineSeparatorAt5']!r}")
        suite = run_suite(work, cp, env, "PublicCaller#aligned(int)", lambda n, cp=cp: launch(cp, "PublicCaller", n))
        data.update(suite)

        exp_orig_jvm = [launch(cp, "CompanionClaims", "explicit-original", n, classes_dir="companion") for n in range(3, 9)]
        if exp_orig_jvm != data["jvm"]:
            raise ValueError("explicit-CRLF original companion disagreed with PublicCaller")
        exp_orig_suite = run_suite(
            work, cp, env, "CompanionClaims#explicitNewlineOriginal(int)",
            lambda n, cp=cp: launch(cp, "CompanionClaims", "explicit-original", n, classes_dir="companion"),
            classes="companion",
        )
        exp_orig_suite["jvm"] = exp_orig_jvm
        report["explicitNewlineOriginal"][side] = exp_orig_suite

        std_jvm = [launch(cp, "CompanionClaims", "original", n, classes_dir="companion") for n in range(3, 9)]
        std_crlf = [launch(cp, "CompanionClaims", "original", n, jvm_flags=("-Dline.separator=\r\n",), classes_dir="companion") for n in range(3, 9)]
        if std_jvm != data["jvm"] or std_crlf != data["jvm"]:
            raise ValueError("standard-line companion disagreed with PublicCaller")
        std_suite = run_suite(
            work, cp, env, "CompanionClaims#standardLinesOriginal(int)",
            lambda n, cp=cp: launch(cp, "CompanionClaims", "original", n, classes_dir="companion"),
            classes="companion",
        )
        std_suite["jvmLf"] = std_jvm
        std_suite["jvmCrlf"] = std_crlf
        report["standardLinesOriginal"][side] = std_suite
        if not (exp_orig_suite["qualified"] or std_suite["qualified"]):
            raise ValueError(f"original claim did not fully qualify on {side}: explicit={exp_orig_suite}, standard={std_suite}")

        corr_jvm = [launch(cp, "CompanionClaims", "corrected", n, classes_dir="companion") for n in range(3, 9)]
        exp_corr_jvm = [launch(cp, "CompanionClaims", "explicit-corrected", n, classes_dir="companion") for n in range(3, 9)]
        expected_corr = ["false", "false", "true", "true", "true", "true"] if side == "parent" else ["true"] * 6
        if corr_jvm != expected_corr or exp_corr_jvm != expected_corr:
            raise ValueError(f"unexpected corrected column JVM readback on {side}: {corr_jvm} / {exp_corr_jvm}")
        exp_corr_suite = run_suite(
            work, cp, env, "CompanionClaims#explicitNewlineCorrected(int)",
            lambda n, cp=cp: launch(cp, "CompanionClaims", "explicit-corrected", n, classes_dir="companion"),
            classes="companion",
            expect_claim="violation" if side == "parent" else "verified",
        )
        exp_corr_suite["jvm"] = exp_corr_jvm
        report["explicitNewlineCorrected"][side] = exp_corr_suite

        corr_suite = run_suite(
            work, cp, env, "CompanionClaims#correctedColumnClaim(int)",
            lambda n, cp=cp: launch(cp, "CompanionClaims", "corrected", n, classes_dir="companion"),
            classes="companion",
            expect_claim="violation" if side == "parent" else "verified",
        )
        corr_suite["jvm"] = corr_jvm
        report["correctedColumnClaim"][side] = corr_suite
        if not (exp_corr_suite["qualified"] or corr_suite["qualified"]):
            raise ValueError(f"corrected claim did not fully qualify on {side}: explicit={exp_corr_suite}, standard={corr_suite}")


if __name__ == "__main__":
    receipt = dict(
        job=os.environ["VERIFY_JOB_ID"],
        libTree=os.environ["JVMCONTRACT_LIB_TREE"],
        checker=digest(Path(os.environ["JVMCONTRACT"])),
        sides={},
    )
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), receipt)
    finally:
        (HERE / "commons-cli-443.json").write_text(json.dumps(receipt, indent=2) + "\n")
