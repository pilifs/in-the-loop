//! Exact `Appendable.append` dispatch across builders/buffers/writers and qualified `String.split("\\R")`.
use serde_json::Value;
use std::process::Command;

// guards: esc-7c97847ac4bc405a991e08d6990f386a
#[test]
fn appendable_dispatch_and_unicode_linebreak_split_match_the_jvm() {
    jvmcontract::tool_tier!();
    let default_version = Command::new("java").arg("-version").output().unwrap();
    let default_is_21 = String::from_utf8_lossy(&default_version.stderr).contains("Temurin-21.0.13+9");
    let sdkman_21 = std::env::var_os("HOME")
        .map(std::path::PathBuf::from)
        .map(|h| h.join(".sdkman/candidates/java/21.0.13.0+9-tem"))
        .filter(|p| p.join("bin/java").is_file() && p.join("bin/javac").is_file());
    let pinned_21 = if default_is_21 { None } else { sdkman_21 };
    let has_pinned_21 = default_is_21 || pinned_21.is_some();
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    std::fs::write(
        dir.join("AppendAndSplit.java"),
        r#"
package local;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.CharBuffer;
import java.util.Arrays;

public final class AppendAndSplit {
    static final class ThrowingSink implements Appendable {
        final StringBuilder seen = new StringBuilder();
        int calls;

        @Override
        public Appendable append(CharSequence csq) throws IOException {
            if (++calls > 1) {
                throw new IOException("boom");
            }
            seen.append(csq);
            return this;
        }

        @Override
        public Appendable append(CharSequence csq, int start, int end) throws IOException {
            throw new IOException("slice");
        }

        @Override
        public Appendable append(char c) throws IOException {
            seen.append(c);
            return this;
        }
    }

    static <A extends Appendable> A chain(A out, CharSequence first, CharSequence second) throws IOException {
        Appendable a = out.append(first);
        if (a != out) throw new AssertionError("lost receiver identity");
        Appendable b = out.append(second, 1, 3);
        if (b != out) throw new AssertionError("lost range receiver identity");
        Appendable c = out.append('!');
        if (c != out) throw new AssertionError("lost char receiver identity");
        return out;
    }

    public static boolean buildersAndCustomAppendable() throws IOException {
        StringBuilder sb = new StringBuilder("0");
        if (chain(sb, "ab", "XcdY") != sb) return false;
        ((Appendable) sb).append((CharSequence) null);
        ((Appendable) sb).append((CharSequence) null, 1, 3);
        // Self-alias append and range append preserve snapshot semantics.
        ((Appendable) sb).append(sb, 0, 3);
        if (!sb.toString().equals("0abcd!nullul0ab")) return false;
        StringBuilder alias = new StringBuilder("xy");
        ((Appendable) alias).append(alias);
        if (!alias.toString().equals("xyxy")) return false;

        try {
            ((Appendable) sb).append("hi", 1, 3);
            return false;
        } catch (IndexOutOfBoundsException expected) {
            if (!sb.toString().equals("0abcd!nullul0ab")) return false;
        }

        ThrowingSink custom = new ThrowingSink();
        Appendable dispatch = custom;
        if (dispatch.append("ok") != custom || dispatch.append('?') != custom) return false;
        try {
            dispatch.append("second");
            return false;
        } catch (IOException expected) {
            if (!"ok?".equals(custom.seen.toString()) || !"boom".equals(expected.getMessage())) return false;
        }

        try {
            Appendable missing = null;
            missing.append("x");
            return false;
        } catch (NullPointerException expected) {
            // expected
        }
        return true;
    }

    public static boolean buffersAndWriters() throws IOException {
        // Changing the byte width must not double a buffer that still has space.
        StringBuffer wide = new StringBuffer(512);
        String chars = "abcdefgh";
        for (int i = 0; i < 5; i++) chars += chars;
        ((Appendable) wide).append(chars).append('\u0100');
        if (wide.charAt(256) != '\u0100' || wide.charAt(255) != 'h') return false;

        StringBuilder alias = new StringBuilder("xyxy");
        StringBuffer buf = new StringBuffer();
        if (chain(buf, "pq", "_rs_") != buf) return false;
        ((Appendable) buf).append(alias);
        ((Appendable) buf).append(buf, 0, 2);
        ((Appendable) buf).append("\u0100");
        if (buf.length() != 12 || !buf.toString().equals("pqrs!xyxypq\u0100")) return false;
        try {
            ((Appendable) buf).append("hi", -1, 1);
            return false;
        } catch (IndexOutOfBoundsException expected) {
            if (!buf.toString().equals("pqrs!xyxypq\u0100")) return false;
        }

        StringWriter sw = new StringWriter();
        StringBuffer backing = sw.getBuffer();
        if (chain(sw, "hi", "[jk]") != sw || sw.getBuffer() != backing) return false;
        ((Appendable) sw).append((CharSequence) null, 0, 4);
        if (!sw.toString().equals("hijk!null")) return false;

        StringWriter sink = new StringWriter();
        PrintWriter pw = new PrintWriter(sink);
        if (chain(pw, "L1", "<23>") != pw) return false;
        pw.print(new StringBuilder("+end"));
        pw.flush();
        String rendered = sink.toString();
        return rendered.equals("L123!+end");
    }

    public static boolean appendSlice(int end) throws IOException {
        StringBuffer b = new StringBuffer(4);
        ((Appendable) b).append("abcdef", 0, end);
        return b.length() == end && b.charAt(end - 1) == 'a' + end - 1;
    }

    public static boolean splitUnicodeLinebreaks() {
        String plain = new String("unchanged");
        String[] miss = plain.split("\\R");
        if (miss.length != 1 || miss[0] != plain) return false;
        String[] empty = "".split("\\R");
        if (empty.length != 1 || !empty[0].isEmpty()) return false;
        if ("\n".split("\\R").length != 0 || "\r\n\n\r".split("\\R").length != 0) return false;

        String sample = "\r\nalpha\r\n\r\nbeta\u0085gamma\u2028\u2029delta\u000b\feps\r\r\n";
        String[] trimmed = sample.split("\\R");
        String[] expectedTrimmed = {"", "alpha", "", "beta", "gamma", "", "delta", "", "eps"};
        if (!Arrays.equals(trimmed, expectedTrimmed)) return false;

        String[] kept = "a\r\n\r\n".split("\\R", -1);
        String[] expectedKept = {"a", "", ""};
        if (!Arrays.equals(kept, expectedKept)) return false;

        try {
            plain.split(null);
            return false;
        } catch (NullPointerException expected) {
            return true;
        }
    }

    private static String pad(int n) {
        char[] chars = new char[n];
        Arrays.fill(chars, ' ');
        return new String(chars);
    }

    static final class CrlfWriter extends PrintWriter {
        CrlfWriter(StringWriter out) {
            super(out);
        }

        @Override
        public void println() {
            print("\r\n");
        }

        @Override
        public void println(String x) {
            print(x);
            print("\r\n");
        }

        @Override
        public void println(Object x) {
            print(String.valueOf(x));
            print("\r\n");
        }
    }

    public static boolean symbolicWriterAndSplit(int padding) throws IOException {
        StringWriter buffer = new StringWriter();
        PrintWriter out = new CrlfWriter(buffer);
        System.out.println(padding);
        StringBuilder header = new StringBuilder("Options");
        ((Appendable) header).append(pad(padding)).append("Since");
        out.println(header);
        StringBuilder row = new StringBuilder();
        ((Appendable) row).append(pad(padding)).append("-n").append(pad(padding)).append("1.0");
        out.println(row);
        out.flush();
        String[] lines = buffer.toString().split("\\R");
        if (lines.length != 2) return false;
        return lines[0].indexOf("Since") == 7 + padding && lines[1].indexOf("1.0") == 7 + padding;
    }

    public static boolean guardedPrintlnAndSplit(int padding) throws IOException {
        String sep = System.lineSeparator();
        if (!"\n".equals(sep) && !"\r\n".equals(sep)) return true;
        StringWriter buffer = new StringWriter();
        PrintWriter out = new PrintWriter(buffer);
        StringBuilder header = new StringBuilder("Options");
        ((Appendable) header).append(pad(padding)).append("Since");
        out.println(header);
        StringBuilder row = new StringBuilder();
        ((Appendable) row).append(pad(padding)).append("-n").append(pad(padding)).append("1.0");
        out.println(row);
        out.flush();
        String[] lines = buffer.toString().split("\\R");
        return lines.length == 2 && lines[0].indexOf("Since") == 12 && lines[1].indexOf("1.0") == 12;
    }

    public static boolean opaqueAppendable(Appendable cb) throws IOException {
        cb.append("a");
        return true;
    }

    public static boolean sinkAppendableRejected() throws IOException {
        Appendable out = new PrintWriter(System.out);
        out.append("a");
        return true;
    }

    public static void main(String[] args) throws Exception {
        if (!buildersAndCustomAppendable() || !buffersAndWriters() || !splitUnicodeLinebreaks()) {
            throw new AssertionError("concrete checks failed");
        }
        for (int i = 1; i <= 6; i++) if (!appendSlice(i)) throw new AssertionError("slice");
        if (!symbolicWriterAndSplit(5) || symbolicWriterAndSplit(3)) {
            throw new AssertionError("symbolic checks disagreed");
        }
    }
}
"#,
    )
    .unwrap();
    assert!(Command::new("javac")
        .current_dir(dir)
        .args(["--release", "21", "-parameters", "-g", "-d", ".", "AppendAndSplit.java"])
        .status()
        .unwrap()
        .success());
    assert!(Command::new("java")
        .current_dir(dir)
        .args(["-cp", ".", "local.AppendAndSplit"])
        .status()
        .unwrap()
        .success());

    let prove_with = |home: Option<&std::path::Path>, target: &str, extra: &[&str]| -> Value {
        let mut cmd = Command::new(env!("CARGO_BIN_EXE_jvmcontract"));
        cmd.current_dir(dir)
            .args(["prove", target, "--classes", ".", "--engine", "native", "--gaps", "strict", "--unwind", "24", "--max-array-length", "64", "--json"])
            .args(extra);
        if let Some(jdk) = home {
            let path = format!("{}:{}", jdk.join("bin").display(), std::env::var("PATH").unwrap_or_default());
            cmd.env("JAVA_HOME", jdk).env("PATH", path);
        }
        let out = cmd.output().unwrap();
        serde_json::from_slice(&out.stdout)
            .unwrap_or_else(|_| panic!("stderr: {}", String::from_utf8_lossy(&out.stderr)))
    };

    let row = &prove_with(None, "local.AppendAndSplit#buildersAndCustomAppendable()", &["--assert", "result"])[0];
    assert_eq!(row["verdict"], "verified", "{row}");

    let split = &prove_with(None, "local.AppendAndSplit#splitUnicodeLinebreaks()", &["--assert", "result"])[0];
    assert_eq!(split["verdict"], "verified", "{split}");

    let opaque = &prove_with(None, "local.AppendAndSplit#opaqueAppendable(java.lang.Appendable)", &["--assume", "cb != null", "--assert", "result"])[0];
    assert_eq!(opaque["verdict"], "unverifiable", "{opaque}");
    assert!(
        opaque["problem"].as_str().unwrap().contains("Appendable") || opaque["problem"].as_str().unwrap().contains("interface"),
        "{opaque}"
    );

    if has_pinned_21 {
        let jdk21 = pinned_21.as_deref();
        let buf_row = &prove_with(jdk21, "local.AppendAndSplit#buffersAndWriters()", &["--assert", "result"])[0];
        assert_eq!(buf_row["verdict"], "verified", "{buf_row}");

        let slice = &prove_with(jdk21, "local.AppendAndSplit#appendSlice(int)",
            &["--assume", "end >= 1 && end <= 6", "--assert", "result"])[0];
        assert_eq!(slice["verdict"], "verified", "{slice}");

        // Under --assume-system-out-sink, supplied PrintWriter(StringWriter) keeps its effects while remaining scoped.
        let pos = prove_with(
            jdk21,
            "local.AppendAndSplit#symbolicWriterAndSplit(int)",
            &["--assume-system-out-sink", "--assume", "padding == 5", "--assert", "result"],
        );
        assert_eq!(pos["schema"], "jvmcontract-scoped-proof/v1");
        assert_eq!(pos["wholeMethodProof"], false);
        assert_eq!(pos["outcome"]["verdict"], "verified", "{pos}");

        let neg = prove_with(
            jdk21,
            "local.AppendAndSplit#symbolicWriterAndSplit(int)",
            &["--assume-system-out-sink", "--assume", "padding >= 3 && padding <= 6", "--assert", "result"],
        );
        assert_eq!(neg["outcome"]["verdict"], "violation", "{neg}");
        assert_eq!(neg["outcome"]["replay"]["by"], "jvm");
        assert_eq!(neg["outcome"]["replay"]["reproduced"], true);

        let guarded = &prove_with(
            jdk21,
            "local.AppendAndSplit#guardedPrintlnAndSplit(int)",
            &["--assume", "padding == 5", "--assert", "result"],
        )[0];
        assert_eq!(guarded["verdict"], "verified", "{guarded}");

        // Unscoped System.out and Appendable.append on a System.out sink PrintWriter remain refused.
        let unscoped = &prove_with(
            jdk21,
            "local.AppendAndSplit#symbolicWriterAndSplit(int)",
            &["--assume", "padding == 5", "--assert", "result"],
        )[0];
        assert_eq!(unscoped["verdict"], "unverifiable", "{unscoped}");
        assert!(unscoped["problem"].as_str().unwrap().contains("System.out"), "{unscoped}");

        let sink_append = prove_with(
            jdk21,
            "local.AppendAndSplit#sinkAppendableRejected()",
            &["--assume-system-out-sink", "--assert", "result"],
        );
        assert_eq!(sink_append["outcome"]["verdict"], "unverifiable", "{sink_append}");
        assert!(
            sink_append["outcome"]["problem"].as_str().unwrap().contains("output premise does not cover"),
            "{sink_append}"
        );
    } else {
        use std::io::Write;
        let reason = "the writer checks require Temurin-21.0.13+9 on PATH or in $HOME/.sdkman/candidates/java/21.0.13.0+9-tem";
        assert!(std::env::var("JVMCONTRACT_SKIP_MISSING_TOOLS").is_ok_and(|v| v == "1"), "{reason}");
        writeln!(std::io::stderr(), "Skipping the pinned Appendable checks because {reason}.").unwrap();
    }
}
