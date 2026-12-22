import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Mono;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.graphql.autoconfigure.GraphQlProperties;
import org.springframework.boot.graphql.autoconfigure.servlet.GraphQlWebMvcAutoConfiguration;
import org.springframework.boot.http.converter.autoconfigure.ServerHttpMessageConvertersCustomizer;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.graphql.ExecutionGraphQlService;
import org.springframework.graphql.server.webmvc.GraphQlHttpHandler;
import org.springframework.graphql.server.webmvc.GraphQlWebSocketHandler;
import org.springframework.http.HttpInputMessage;
import org.springframework.http.HttpOutputMessage;
import org.springframework.http.MediaType;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.http.converter.HttpMessageConverters.ServerBuilder;

/**
 * Spring Boot #50908: the order in which the servlet GraphQL WebSocket handler calls converter customizers.
 *
 * Each history starts one servlet context with GraphQlWebMvcAutoConfiguration alone, a stub execution service and
 * bound GraphQlProperties, as the brief asks, and registers labelled customizers in a stated sequence. A customizer
 * appends its label and the builder it was handed to a trace when it is called. Registration order and effective
 * order stay separate observations, as in examples/598-boot-fallback-bean-order: the sequence of registration is
 * the caller's input, and the trace is what the context did. No connection is opened and no query runs.
 */
public class PublicCaller {

    /** What the customizers of one context were called with, in call order. */
    public static final class Trace {

        private final List<String> calls = new ArrayList<>();

        private final List<Object> builders = new ArrayList<>();

        private final List<String> asked = new ArrayList<>();

        synchronized void called(String label, ServerBuilder builder) {
            this.calls.add(label);
            for (Object seen : this.builders) {
                if (seen == builder) {
                    return;
                }
            }
            this.builders.add(builder);
        }

        synchronized void askedForJsonMap(String label) {
            this.asked.add(label);
        }

        synchronized String callbacks() {
            return "customize called " + this.calls + " on " + this.builders.size()
                    + ((this.builders.size() == 1) ? " builder" : " builders");
        }

        synchronized String asked() {
            return "converters asked whether they read a JSON Map: " + this.asked;
        }

    }

    /** A customizer that says its label. */
    public interface Named extends ServerHttpMessageConvertersCustomizer {

        String label();

    }

    /** A customizer without an order of its own. With {@code json} it also puts a marked JSON converter on the builder. */
    public static class Plain implements Named {

        private final Trace trace;

        private final String label;

        private final boolean json;

        Plain(Trace trace, String label, boolean json) {
            this.trace = trace;
            this.label = label;
            this.json = json;
        }

        @Override
        public void customize(ServerBuilder builder) {
            this.trace.called(this.label, builder);
            if (this.json) {
                builder.withJsonConverter(new Marked(this.trace, this.label));
            }
        }

        @Override
        public String label() {
            return this.label;
        }

    }

    /** A customizer that states its order through {@link Ordered}, as the brief's rows do. */
    public static final class Prioritized extends Plain implements Ordered {

        private final int order;

        Prioritized(Trace trace, String label, int order, boolean json) {
            super(trace, label, json);
            this.order = order;
        }

        @Override
        public int getOrder() {
            return this.order;
        }

    }

    /**
     * A JSON converter that carries the label of the customizer that set it. It records each time it is asked whether
     * it reads a Map from JSON, which is how the auto-configuration picks the handler's converter from the built list.
     * It converts nothing: no message is read or written in any history.
     */
    public static final class Marked implements HttpMessageConverter<Object> {

        private final Trace trace;

        private final String label;

        Marked(Trace trace, String label) {
            this.trace = trace;
            this.label = label;
        }

        @Override
        public boolean canRead(Class<?> type, MediaType mediaType) {
            boolean json = mediaType == null || MediaType.APPLICATION_JSON.includes(mediaType);
            if (type == Map.class && json) {
                this.trace.askedForJsonMap(this.label);
            }
            return json;
        }

        @Override
        public boolean canWrite(Class<?> type, MediaType mediaType) {
            return mediaType == null || MediaType.APPLICATION_JSON.includes(mediaType);
        }

        @Override
        public List<MediaType> getSupportedMediaTypes() {
            return List.of(MediaType.APPLICATION_JSON);
        }

        @Override
        public Object read(Class<?> type, HttpInputMessage message) {
            throw new UnsupportedOperationException("no message is read in this fixture");
        }

        @Override
        public void write(Object value, MediaType contentType, HttpOutputMessage message) {
            throw new UnsupportedOperationException("no message is written in this fixture");
        }

    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(GraphQlProperties.class)
    static class BoundProperties {

    }

    /** The landed test's form: the order is an annotation on each bean method, and the later one is declared first. */
    @Configuration(proxyBeanMethods = false)
    static class AnnotatedCustomizers {

        @Bean
        @Order(1)
        ServerHttpMessageConvertersCustomizer after(Trace trace) {
            return new Plain(trace, "after", false);
        }

        @Bean
        @Order(-1)
        ServerHttpMessageConvertersCustomizer before(Trace trace) {
            return new Plain(trace, "before", false);
        }

    }

    private static WebApplicationContextRunner runner(Trace trace, boolean webSocket) {
        ExecutionGraphQlService service = (request) -> Mono.error(new UnsupportedOperationException("no query runs in this fixture"));
        WebApplicationContextRunner runner = new WebApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(GraphQlWebMvcAutoConfiguration.class))
            .withUserConfiguration(BoundProperties.class)
            .withBean(ExecutionGraphQlService.class, () -> service)
            .withBean(Trace.class, () -> trace);
        return webSocket ? runner.withPropertyValues("spring.graphql.websocket.path=/ws") : runner;
    }

    private static WebApplicationContextRunner with(WebApplicationContextRunner runner, Named customizer) {
        return runner.withBean(customizer.label(), ServerHttpMessageConvertersCustomizer.class, () -> customizer);
    }

    /** Starts the context and reads the trace and the handlers, and with {@code provider} the context's own ordering. */
    private static String observed(WebApplicationContextRunner runner, Trace trace, boolean converters, boolean provider) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> {
            if (context.getStartupFailure() != null) {
                answer.set(Starts.failure(context.getStartupFailure()));
                return;
            }
            StringBuilder out = new StringBuilder(trace.callbacks());
            if (converters) {
                out.append("; ").append(trace.asked());
            }
            out.append("; GraphQlWebSocketHandler beans ").append(context.getBeansOfType(GraphQlWebSocketHandler.class).size());
            out.append("; GraphQlHttpHandler beans ").append(context.getBeansOfType(GraphQlHttpHandler.class).size());
            if (provider) {
                List<String> ordered = new ArrayList<>();
                context.getBeanProvider(ServerHttpMessageConvertersCustomizer.class)
                    .orderedStream()
                    .forEach((customizer) -> ordered.add(((Named) customizer).label()));
                out.append("; the context's orderedStream() gives ").append(ordered);
                out.append("; afterwards ").append(trace.callbacks());
            }
            answer.set(out.toString());
        });
        return answer.get();
    }

    public static String observe(String[] args) {
        Trace trace = new Trace();
        Named late = new Prioritized(trace, "late", 20, false);
        Named early = new Prioritized(trace, "early", -10, false);
        switch (args[0]) {
            case "late then early":
                return observed(with(with(runner(trace, true), late), early), trace, false, false);
            case "early then late":
                return observed(with(with(runner(trace, true), early), late), trace, false, false);
            case "late then early, no WebSocket path":
                return observed(with(with(runner(trace, false), late), early), trace, false, false);
            case "late, early, then middle": {
                Named middle = new Prioritized(trace, "middle", 0, false);
                return observed(with(with(with(runner(trace, true), late), early), middle), trace, false, true);
            }
            case "each sets a JSON converter": {
                Named lateJson = new Prioritized(trace, "late", 20, true);
                Named earlyJson = new Prioritized(trace, "early", -10, true);
                return observed(with(with(runner(trace, true), lateJson), earlyJson), trace, true, false);
            }
            case "order on bean methods":
                return observed(runner(trace, true).withUserConfiguration(AnnotatedCustomizers.class), trace, false, false);
            case "equal and absent orders": {
                WebApplicationContextRunner runner = runner(trace, true);
                runner = with(runner, new Plain(trace, "plainB", false));
                runner = with(runner, new Prioritized(trace, "tieB", 5, false));
                runner = with(runner, new Prioritized(trace, "tieA", 5, false));
                runner = with(runner, new Plain(trace, "plainA", false));
                return observed(runner, trace, false, false);
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
