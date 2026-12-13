import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import org.junit.runner.Description;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;
import org.junit.runner.notification.Failure;
import org.junit.runner.notification.RunListener;

/**
 * Runs named JUnit 4 test classes and writes one Surefire-shaped report a class (proof-follow-ups setup).
 *
 * Usage: java RunJUnit REPORT_DIR CLASS... . Exit 0 when every class ran at least one test and none failed.
 * Written for lz4-java, whose Ant build runs its tests with randomizedtesting's own Ant task: this runs the same
 * classes with JUnit's own runner, so that a chosen few run without the build's whole suite.
 */
public final class RunJUnit {
    static String esc(String s) {
        if (s == null) return "";
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;");
    }

    public static void main(String[] args) throws Exception {
        File dir = new File(args[0]);
        dir.mkdirs();
        boolean ok = true;
        for (int i = 1; i < args.length; i++) {
            final String name = args[i];
            final List<String[]> cases = new ArrayList<>();
            final long[] started = {0};
            RunListener listener = new RunListener() {
                @Override public void testStarted(Description d) {
                    started[0] = System.nanoTime();
                }
                @Override public void testFinished(Description d) {
                    String[] row = findOrAdd(cases, d);
                    row[2] = String.format("%.3f", (System.nanoTime() - started[0]) / 1e9);
                }
                @Override public void testFailure(Failure f) {
                    String[] row = findOrAdd(cases, f.getDescription());
                    row[3] = "failure";
                    row[4] = f.getMessage();
                    row[5] = f.getTrace();
                }
                @Override public void testAssumptionFailure(Failure f) {
                    String[] row = findOrAdd(cases, f.getDescription());
                    row[3] = "skipped";
                    row[4] = f.getMessage();
                }
                @Override public void testIgnored(Description d) {
                    String[] row = findOrAdd(cases, d);
                    row[3] = "skipped";
                }
            };
            JUnitCore core = new JUnitCore();
            core.addListener(listener);
            long t0 = System.nanoTime();
            Result result = core.run(Request.aClass(Class.forName(name)));
            double seconds = (System.nanoTime() - t0) / 1e9;
            int failures = 0, skipped = 0;
            for (String[] row : cases) {
                if ("failure".equals(row[3])) failures++;
                if ("skipped".equals(row[3])) skipped++;
            }
            try (Writer w = new OutputStreamWriter(new FileOutputStream(new File(dir, "TEST-" + name + ".xml")), StandardCharsets.UTF_8)) {
                w.write("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
                w.write("<testsuite name=\"" + esc(name) + "\" tests=\"" + cases.size() + "\" failures=\"" + failures
                        + "\" errors=\"0\" skipped=\"" + skipped + "\" time=\"" + String.format("%.3f", seconds) + "\">\n");
                for (String[] row : cases) {
                    w.write("  <testcase classname=\"" + esc(row[0]) + "\" name=\"" + esc(row[1]) + "\" time=\"" + (row[2] == null ? "0" : row[2]) + "\"");
                    if ("failure".equals(row[3])) {
                        w.write("><failure message=\"" + esc(row[4]) + "\">" + esc(row[5]) + "</failure></testcase>\n");
                    } else if ("skipped".equals(row[3])) {
                        w.write("><skipped/></testcase>\n");
                    } else {
                        w.write("/>\n");
                    }
                }
                w.write("</testsuite>\n");
            }
            System.out.println(name + ": run " + result.getRunCount() + ", failed " + result.getFailureCount() + ", ignored "
                    + result.getIgnoreCount() + " (" + String.format("%.1f", seconds) + " s)");
            for (Failure f : result.getFailures()) System.out.println("  FAILED " + f.getTestHeader() + ": " + f.getMessage());
            if (result.getRunCount() == 0 || result.getFailureCount() > 0) ok = false;
        }
        System.exit(ok ? 0 : 1);
    }

    static String[] findOrAdd(List<String[]> cases, Description d) {
        String cls = d.getClassName() == null ? "" : d.getClassName();
        String method = d.getMethodName() == null ? d.getDisplayName() : d.getMethodName();
        for (String[] row : cases) if (row[0].equals(cls) && row[1].equals(method)) return row;
        String[] row = {cls, method, null, null, null, null};
        cases.add(row);
        return row;
    }
}
