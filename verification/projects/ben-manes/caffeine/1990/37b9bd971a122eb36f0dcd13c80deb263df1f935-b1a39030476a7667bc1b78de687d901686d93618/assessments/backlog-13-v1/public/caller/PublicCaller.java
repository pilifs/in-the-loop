import com.github.benmanes.caffeine.cache.simulator.policy.PolicyStats;
import com.github.benmanes.caffeine.cache.simulator.report.table.TableReporter;
import com.typesafe.config.ConfigFactory;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.Set;

public class PublicCaller {
    static final class Capture extends ByteArrayOutputStream {
        int closes;
        @Override public void close() { closes++; }
    }

    static void marker(PrintStream stream) {
        stream.print("[done]");
        stream.flush();
    }

    public static String observe(String[] args) {
        int q = Integer.parseInt(args[0]);
        PolicyStats stats = new PolicyStats("test");
        stats.recordHit();
        stats.recordMiss();
        TableReporter reporter = new TableReporter(
                ConfigFactory.load().getConfig("caffeine.simulator"), Set.of());
        Capture sink = new Capture();
        PrintStream saved = System.out;
        PrintStream stream = new PrintStream(sink, true, StandardCharsets.UTF_8);
        try {
            System.setOut(stream);
            if (q == 2) marker(stream);
            reporter.print(List.of(stats));
            int first = sink.size();
            if (q == 1) marker(stream);
            if (q == 4) reporter.print(List.of(stats));
            boolean error = stream.checkError();
            String text = sink.toString(StandardCharsets.UTF_8);
            String position = text.startsWith("[done]") ? "first" : text.endsWith("[done]") ? "last" : "none";
            return "closes=" + sink.closes + " error=" + error + " marker=" + position
                    + " tables=" + (text.split("Policy", -1).length - 1)
                    + " rows=" + (text.split("test", -1).length - 1)
                    + " LF=" + text.endsWith("\n") + " firstBytes=" + first
                    + " bytes=" + Base64.getEncoder().encodeToString(sink.toByteArray());
        } finally {
            System.setOut(saved);
            stream.close();
        }
    }
}
