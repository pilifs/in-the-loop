import io.github.resilience4j.micrometer.Timer;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

public final class P10 {
    private static final class Counts {
        double success = -1;
        double failed = -1;
        boolean emptySuccessLabel;
        boolean failureClassLabel;
        int registrationFailures;
    }

    private static void record(Timer timer, boolean success) {
        if (success) {
            timer.createContext().onSuccess();
        } else {
            timer.createContext().onFailure(new IllegalStateException());
        }
    }

    private static Counts scrape(boolean successFirst, boolean both) {
        PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        try {
            Counts result = new Counts();
            registry.config().onMeterRegistrationFailed((id, reason) -> result.registrationFailures++);
            Timer timer = Timer.of("observed", registry);
            record(timer, successFirst);
            if (both) {
                record(timer, !successFirst);
            }
            for (String line : registry.scrape().split("\n")) {
                if (!line.startsWith("resilience4j_timer_calls_seconds_count{") || !line.contains("name=\"observed\"")) {
                    continue;
                }
                int end = line.lastIndexOf('}');
                String sample = line.substring(end + 1).trim().split("\\s+")[0];
                double count = Double.parseDouble(sample);
                if (line.contains("kind=\"successful\"")) {
                    result.success = count;
                    result.emptySuccessLabel = line.contains("failure=\"\"");
                }
                if (line.contains("kind=\"failed\"")) {
                    result.failed = count;
                    result.failureClassLabel = line.contains("failure=\"IllegalStateException\"");
                }
            }
            return result;
        } finally {
            registry.close();
        }
    }

    public static void property(boolean successFirst) {
        Counts result = scrape(successFirst, true);
        assert result.success == 1 && result.failed == 1 && result.emptySuccessLabel
                && result.failureClassLabel && result.registrationFailures == 0 : "P10 both Prometheus count series";
    }

    public static void falseControl(boolean successFirst) {
        Counts result = scrape(successFirst, true);
        assert result.failed == 9 : "P10 false after Prometheus scrape";
    }

    private static void print(String label, Counts result) {
        System.out.println(label + "_success_count=" + result.success);
        System.out.println(label + "_failed_count=" + result.failed);
        System.out.println(label + "_empty_success_label=" + result.emptySuccessLabel);
        System.out.println(label + "_failure_class_label=" + result.failureClassLabel);
        System.out.println(label + "_registration_failures=" + result.registrationFailures);
    }

    public static void main(String[] args) {
        if (args.length != 0) {
            if (args.length != 2 || !("true".equals(args[1]) || "false".equals(args[1]))) {
                throw new IllegalArgumentException("Expected property or falseControl and a Boolean");
            }
            boolean input = Boolean.parseBoolean(args[1]);
            if ("property".equals(args[0])) {
                property(input);
            } else if ("falseControl".equals(args[0])) {
                falseControl(input);
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        print("success_first", scrape(true, true));
        print("failure_first", scrape(false, true));
        print("only_failure_control", scrape(false, false));
    }
}
