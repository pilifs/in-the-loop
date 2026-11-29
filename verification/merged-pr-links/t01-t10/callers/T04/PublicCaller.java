package campaign;

import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import io.micrometer.tracing.otel.bridge.BaggageTaggingSpanProcessor;
import io.micrometer.tracing.propagation.Propagator;
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.trace.ReadableSpan;
import io.opentelemetry.sdk.trace.SpanProcessor;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.micrometer.tracing.opentelemetry.autoconfigure.OpenTelemetryTracingAutoConfiguration;
import org.springframework.boot.opentelemetry.autoconfigure.OpenTelemetrySdkAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

public class PublicCaller {
    static void attributes(Attributes attrs) {
        Evidence.field("t1", attrs.get(AttributeKey.stringKey("t1")));
        Evidence.field("other", attrs.get(AttributeKey.stringKey("other")));
    }

    public static void observe(int id) {
        var runner = new ApplicationContextRunner().withConfiguration(AutoConfigurations.of(
                OpenTelemetrySdkAutoConfiguration.class, OpenTelemetryTracingAutoConfiguration.class))
                .withPropertyValues("management.tracing.sampling.probability=1");
        if (id != 3) runner = runner.withPropertyValues("management.tracing.baggage.tag-fields=t1");
        if (id == 4) runner = runner.withBean(BaggageTaggingSpanProcessor.class,
                () -> new BaggageTaggingSpanProcessor(List.of("other")));
        var ended = new LinkedBlockingQueue<SpanData>();
        if (id == 5) {
            runner = runner.withPropertyValues("management.tracing.propagation.type=W3C",
                        "management.tracing.baggage.remote-fields=t1")
                    .withBean("recordEndedSpans", SpanProcessor.class, () -> SimpleSpanProcessor.create(new SpanExporter() {
                        public CompletableResultCode export(Collection<SpanData> spans) {
                            ended.addAll(spans);
                            return CompletableResultCode.ofSuccess();
                        }
                        public CompletableResultCode flush() { return CompletableResultCode.ofSuccess(); }
                        public CompletableResultCode shutdown() { return CompletableResultCode.ofSuccess(); }
                    }));
        }
        try (var empty = Context.root().makeCurrent()) {
            runner.run(ctx -> {
                if (id == 5) {
                    String trace = "12345678901234567890123456789012", parent = "1234567890123456";
                    var carrier = Map.of("traceparent", "00-" + trace + "-" + parent + "-01", "baggage", "t1=v1");
                    var span = ctx.getBean(Propagator.class).extract(carrier, Map::get)
                            .name("request").kind(io.micrometer.tracing.Span.Kind.SERVER).start();
                    span.end();
                    var data = ended.poll(5, TimeUnit.SECONDS);
                    if (data == null) throw new IllegalStateException("No ended span reached the in-memory exporter");
                    Evidence.field("kind", data.getKind());
                    Evidence.field("remoteParent", trace.equals(data.getTraceId()) && parent.equals(data.getParentSpanId())
                            && data.getParentSpanContext().isRemote());
                    attributes(data.getAttributes());
                }
                else {
                    var builder = ctx.getBean(Tracer.class).spanBuilder("native");
                    var baggage = Baggage.builder().put("t1", "v1").put("other", "v2").build();
                    var span = id == 2 ? builder.startSpan() : null;
                    try (var scope = baggage.makeCurrent()) {
                        if (span == null) span = builder.startSpan();
                        span.end();
                        attributes(((ReadableSpan) span).toSpanData().getAttributes());
                    }
                }
            });
        }
    }
}
