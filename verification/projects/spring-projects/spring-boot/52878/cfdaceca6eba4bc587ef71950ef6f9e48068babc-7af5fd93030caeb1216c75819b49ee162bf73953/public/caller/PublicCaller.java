import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import io.opentelemetry.exporter.otlp.http.logs.OtlpHttpLogRecordExporter;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;

import org.springframework.beans.factory.BeanCreationException;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.logging.DeferredLogs;
import org.springframework.boot.opentelemetry.autoconfigure.OpenTelemetryEnvironmentVariableEnvironmentPostProcessor;
import org.springframework.boot.opentelemetry.autoconfigure.OpenTelemetrySdkAutoConfiguration;
import org.springframework.boot.opentelemetry.autoconfigure.logging.OpenTelemetryLoggingAutoConfiguration;
import org.springframework.boot.opentelemetry.autoconfigure.logging.otlp.OtlpLoggingAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.StandardEnvironment;

/**
 * Spring Boot #52878: what a timeout of zero in an OpenTelemetry environment variable becomes, and whether the SDK can use it.
 *
 * Every history first says which OTEL_ variables this JVM has, then runs the post-processor through its public
 * constructor, which reads System.getenv, on a new StandardEnvironment. A property is read with getRequiredProperty,
 * parsed with Duration.parse and converted with toNanos(), each step kept apart. Signal-specific settings stay
 * separate, as in examples/623-boot-otlp-signal-defaults; where that example sent records to a collector, this
 * caller starts the SDK's processor or exporter on the mapped text and reads the nanoseconds it reports. Nothing is exported.
 */
public class PublicCaller {

    static final String LOGS = "management.opentelemetry.logging.export.timeout";

    static final String LOGS_OTLP = "management.opentelemetry.logging.export.otlp.timeout";

    /** The OTEL_ variables of this JVM, sorted by name. */
    static String variables() {
        Map<String, String> seen = new TreeMap<>();
        System.getenv().forEach((name, value) -> {
            if (name.startsWith("OTEL_")) {
                seen.put(name, value);
            }
        });
        return "OTEL_ variables of this JVM " + seen;
    }

    static StandardEnvironment mapped() {
        StandardEnvironment environment = new StandardEnvironment();
        new OpenTelemetryEnvironmentVariableEnvironmentPostProcessor(new DeferredLogs()).postProcessEnvironment(environment, new SpringApplication());
        return environment;
    }

    /** The mapped text of one key, the duration it parses to, and its conversion to nanoseconds. */
    static String read(StandardEnvironment environment, String key) {
        String value;
        try {
            value = environment.getRequiredProperty(key);
        }
        catch (IllegalStateException ex) {
            return key + ": getRequiredProperty throws " + ex.getClass().getName();
        }
        Duration parsed = Duration.parse(value);
        String nanos;
        try {
            nanos = "toNanos() returns " + parsed.toNanos();
        }
        catch (ArithmeticException ex) {
            nanos = "toNanos() throws " + ex.getClass().getName() + "(" + ex.getMessage() + ")";
        }
        return key + " = " + value + "; Duration.parse gives " + parsed.getSeconds() + " s and " + parsed.getNano() + " ns; " + nanos;
    }

    /** How a failed start ended: the last cause, and the bean named by the innermost bean creation failure. */
    static String failed(Throwable failure) {
        Throwable root = failure;
        String bean = "none";
        for (int depth = 0; depth < 64; depth++) {
            if (root instanceof BeanCreationException creation && creation.getBeanName() != null) {
                bean = creation.getBeanName();
            }
            if (root.getCause() == null) {
                break;
            }
            root = root.getCause();
        }
        return "the context failed to start; root cause " + root.getClass().getName() + "(" + root.getMessage() + "); the innermost bean that could not be created is "
                + bean;
    }

    /** One number that follows a label in a component's own text. */
    static String reported(Object component, String label) {
        Matcher matcher = Pattern.compile("(?<![A-Za-z])" + label + "=(-?[0-9]+)").matcher(String.valueOf(component));
        return label + "=" + (matcher.find() ? matcher.group(1) : "not in its text");
    }

    static String started(ApplicationContextRunner runner, Function<ApplicationContext, String> read) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null) ? failed(context.getStartupFailure()) : "the context started; " + read.apply(context)));
        return answer.get();
    }

    static ApplicationContextRunner logging(String... properties) {
        return new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(OpenTelemetrySdkAutoConfiguration.class, OpenTelemetryLoggingAutoConfiguration.class))
            .withPropertyValues(properties);
    }

    static String processors(ApplicationContext context, boolean timeout) {
        Map<String, BatchLogRecordProcessor> beans = context.getBeansOfType(BatchLogRecordProcessor.class);
        String out = "BatchLogRecordProcessor beans " + beans.size();
        if (timeout) {
            List<String> texts = new ArrayList<>();
            beans.values().forEach((processor) -> texts.add(reported(processor, "exporterTimeoutNanos")));
            out += "; the processor reports " + String.join(", ", texts);
        }
        return out;
    }

    public static String observe(String[] args) {
        String seen = variables();
        StandardEnvironment environment = mapped();
        switch (args[0]) {
            case "property":
                return seen + "; " + read(environment, args[1]);
            case "properties": {
                List<String> out = new ArrayList<>();
                for (int i = 1; i < args.length; i++) {
                    out.add(read(environment, args[i]));
                }
                return seen + "; " + String.join(" | ", out);
            }
            case "processor from the mapped text":
            case "processor timeout from the mapped text": {
                String text = environment.getRequiredProperty(LOGS);
                boolean timeout = args[0].startsWith("processor timeout");
                return seen + "; " + LOGS + " = " + text + " handed to a context; " + started(logging(LOGS + "=" + text), (context) -> processors(context, timeout));
            }
            case "OTLP log exporter from the mapped text": {
                String text = environment.getRequiredProperty(LOGS_OTLP);
                ApplicationContextRunner runner = new ApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(OpenTelemetrySdkAutoConfiguration.class, OpenTelemetryLoggingAutoConfiguration.class,
                            OtlpLoggingAutoConfiguration.class))
                    .withPropertyValues("management.opentelemetry.logging.export.otlp.endpoint=http://127.0.0.1:9/v1/logs", LOGS_OTLP + "=" + text);
                return seen + "; " + LOGS_OTLP + " = " + text + " handed to a context; " + started(runner, (context) -> {
                    Map<String, OtlpHttpLogRecordExporter> exporters = context.getBeansOfType(OtlpHttpLogRecordExporter.class);
                    List<String> texts = new ArrayList<>();
                    exporters.values().forEach((exporter) -> texts.add(reported(exporter, "timeoutNanos") + " and " + reported(exporter, "connectTimeoutNanos")));
                    return "OtlpHttpLogRecordExporter beans " + exporters.size() + "; the exporter reports " + String.join(", ", texts);
                });
            }
            case "no variable": {
                List<String> out = new ArrayList<>();
                for (int i = 1; i < args.length; i++) {
                    out.add(read(environment, args[i]));
                }
                return seen + "; " + String.join(" | ", out) + "; a context without the property: " + started(logging(), (context) -> processors(context, true));
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
