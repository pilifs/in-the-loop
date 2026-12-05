import io.github.resilience4j.micrometer.Timer;
import io.github.resilience4j.micrometer.TimerConfig;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class M10 {
    private static boolean countsMatch(String scrape) {
        String prefix = "resilience4j_timer_calls_seconds_count{";
        int series = 0;
        int successes = 0;
        int failures = 0;
        for (String line : scrape.split("\n")) {
            if (!line.startsWith(prefix)) {
                continue;
            }
            series++;
            int endLabels = line.indexOf('}', prefix.length());
            if (endLabels < 0) {
                return false;
            }
            List<String> labels = Arrays.asList(line.substring(prefix.length(), endLabels).split(","));
            String count = line.substring(endLabels + 1).trim();
            if (!("1".equals(count) || "1.0".equals(count)) || labels.size() != 4
                    || !labels.contains("name=\"local\"") || !labels.contains("region=\"eu\"")) {
                return false;
            }
            if (labels.contains("kind=\"successful\"") && labels.contains("failure=\"\"")) {
                successes++;
            }
            if (labels.contains("kind=\"failed\"") && labels.contains("failure=\"demo\"")) {
                failures++;
            }
        }
        return series == 2 && successes == 1 && failures == 1;
    }

    public static boolean property(boolean successFirst) {
        PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        int[] registrationFailures = {0};
        int[] classifications = {0};
        registry.config().onMeterRegistrationFailed((id, reason) -> registrationFailures[0]++);
        try {
            TimerConfig config = TimerConfig.custom().onFailureTagResolver(throwable -> {
                classifications[0]++;
                return "demo";
            }).build();
            Timer timer = Timer.of("local", registry, config, Collections.singletonMap("region", "eu"));
            IllegalStateException recordedOutcome = new IllegalStateException("demo");
            if (successFirst) {
                timer.createContext().onSuccess();
                timer.createContext().onFailure(recordedOutcome);
            } else {
                timer.createContext().onFailure(recordedOutcome);
                timer.createContext().onSuccess();
            }
            String scrape = registry.scrape();
            return countsMatch(scrape) && classifications[0] == 1 && registrationFailures[0] == 0;
        } finally {
            registry.close();
        }
    }

    public static void check(boolean successFirst) {
        boolean result = property(successFirst);
        assert result;
    }

    public static void falseControl(boolean successFirst) {
        property(successFirst);
        assert false;
    }

    public static void main(String[] args) {
        for (boolean successFirst : new boolean[] {false, true}) {
            System.out.println("successFirst=" + successFirst + " bothPrometheusCountsAndLabels=" + property(successFirst));
        }
    }
}
