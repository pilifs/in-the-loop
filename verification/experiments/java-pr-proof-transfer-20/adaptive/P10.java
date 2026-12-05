import io.github.resilience4j.micrometer.Timer;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class P10 {
    private static void inspect(String scenario, String... kinds) {
        PrometheusMeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        try {
            AtomicInteger rejections = new AtomicInteger();
            registry.config().onMeterRegistrationFailed((id, reason) -> rejections.incrementAndGet());
            Timer timer = Timer.of("checkout", registry);
            for (String kind : kinds) {
                if ("success".equals(kind)) {
                    timer.createContext().onSuccess();
                } else {
                    timer.createContext().onFailure(new IllegalStateException());
                }
            }
            List<String> counts = new ArrayList<>();
            for (String line : registry.scrape().split("\n")) {
                if (line.startsWith("resilience4j_timer_calls_seconds_count{")) {
                    counts.add(line);
                }
            }
            Collections.sort(counts);
            System.out.println(scenario + "_counts=" + String.join(" | ", counts));
            System.out.println(scenario + "_registration_failures=" + rejections.get());
        } finally {
            registry.close();
        }
    }

    public static void main(String[] args) {
        inspect("success_first", "success", "failure");
        inspect("failure_first", "failure", "success");
        inspect("control_failure_only", "failure");
    }
}
