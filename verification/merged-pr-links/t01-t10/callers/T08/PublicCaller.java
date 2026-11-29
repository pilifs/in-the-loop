package campaign;

import java.util.List;
import org.springframework.boot.actuate.autoconfigure.metrics.export.otlp.OtlpMetricsExportAutoConfiguration;
import org.springframework.boot.actuate.autoconfigure.metrics.export.otlp.OtlpProperties;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;
import io.micrometer.registry.otlp.OtlpConfig;

public class PublicCaller {
    static final String PREFIX = "management.otlp.metrics.export";
    static MapConfigurationPropertySource source(String mode) {
        var source = new MapConfigurationPropertySource();
        source.put(PREFIX + ".url", "http://localhost:4318/v1/metrics");
        if (mode != null) source.put(PREFIX + ".aggregation-temporality", mode);
        return source;
    }

    static OtlpConfig consumer(String high, String low) {
        var props = new OtlpProperties();
        new Binder(List.of(source(high), source(low))).bind(PREFIX, Bindable.ofInstance(props)).get();
        return new OtlpMetricsExportAutoConfiguration(props).otlpConfig();
    }

    public static void observe(int id) {
        var config = switch (id) {
            case 2 -> consumer("cumulative", "delta");
            case 3 -> consumer(null, null);
            case 4 -> consumer("delta", "delta");
            default -> consumer("delta", "cumulative");
        };
        Evidence.field("mode", config.aggregationTemporality());
        Evidence.field("url", config.url());
        if (id == 4) {
            var initial = consumer("delta", "cumulative");
            Evidence.field("sameAsFirst", config.aggregationTemporality() == initial.aggregationTemporality()
                    && config.url().equals(initial.url()));
        }
    }
}
