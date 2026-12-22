import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import io.grpc.Metadata;
import io.grpc.MethodDescriptor;
import io.grpc.ServerCall;
import io.grpc.ServerCallHandler;
import io.grpc.Status;
import io.micrometer.core.instrument.binder.grpc.GrpcServerObservationContext;
import io.micrometer.core.instrument.binder.grpc.GrpcServerObservationConvention;
import io.micrometer.core.instrument.binder.grpc.ObservationGrpcServerInterceptor;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.grpc.server.autoconfigure.GrpcServerObservationAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.ApplicationContext;

/**
 * Spring Boot #49730: who owns the gRPC server observation interceptor, and what a supplied convention reaches.
 *
 * Each history starts one context with GrpcServerObservationAutoConfiguration alone and a registry from
 * ObservationRegistry.create(), as the brief asks. Ownership is read as in examples/602-boot-late-meter-ownership:
 * the beans of the one concrete type, each compared by identity with the instance this caller supplied. Lookups name
 * ObservationGrpcServerInterceptor alone, so the coroutine interceptor on this class path is never counted.
 * No server is started.
 */
public class PublicCaller {

    static final String DEFAULT_NAME = "grpcServerObservationInterceptor";

    /**
     * The caller's convention. The brief asks for a mock; this is a hand-written implementation of the interface, so
     * that no mocking library and no agent runs in the observation JVM. Every other method keeps the interface's default.
     */
    public static final class CallerConvention implements GrpcServerObservationConvention {

        @Override
        public String getName() {
            return "caller.convention";
        }

        @Override
        public String getContextualName(GrpcServerObservationContext context) {
            return "caller convention " + context.getFullMethodName();
        }

    }

    /** Writes a text as its UTF-8 bytes. No message is marshalled in any history: a method descriptor needs one. */
    static final class Text implements MethodDescriptor.Marshaller<String> {

        @Override
        public InputStream stream(String value) {
            return new ByteArrayInputStream(value.getBytes(StandardCharsets.UTF_8));
        }

        @Override
        public String parse(InputStream stream) {
            try {
                return new String(stream.readAllBytes(), StandardCharsets.UTF_8);
            }
            catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }

    }

    /** A server call that sends nothing and names one unary method. */
    static final class Call extends ServerCall<String, String> {

        private final MethodDescriptor<String, String> method = MethodDescriptor.<String, String>newBuilder()
            .setType(MethodDescriptor.MethodType.UNARY)
            .setFullMethodName("caller.Echo/Say")
            .setRequestMarshaller(new Text())
            .setResponseMarshaller(new Text())
            .build();

        @Override
        public void request(int messages) {
        }

        @Override
        public void sendHeaders(Metadata headers) {
        }

        @Override
        public void sendMessage(String message) {
        }

        @Override
        public void close(Status status, Metadata trailers) {
        }

        @Override
        public boolean isCancelled() {
            return false;
        }

        @Override
        public MethodDescriptor<String, String> getMethodDescriptor() {
            return this.method;
        }

    }

    /** Records the name each observation has when it starts. */
    static final class Started implements ObservationHandler<Observation.Context> {

        final List<String> names = new ArrayList<>();

        @Override
        public void onStart(Observation.Context context) {
            this.names.add(String.valueOf(context.getName()));
        }

        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

    }

    private static ApplicationContextRunner runner(ObservationRegistry registry) {
        return new ApplicationContextRunner().withConfiguration(AutoConfigurations.of(GrpcServerObservationAutoConfiguration.class))
            .withBean(ObservationRegistry.class, () -> registry);
    }

    /** The beans of the concrete interceptor type by name, sorted, each said to be the supplied instance or not. */
    private static String beans(ApplicationContext context, ObservationGrpcServerInterceptor supplied) {
        Map<String, ObservationGrpcServerInterceptor> found = new TreeMap<>(context.getBeansOfType(ObservationGrpcServerInterceptor.class));
        List<String> out = new ArrayList<>();
        found.forEach((name, bean) -> out.add(name + ((bean == supplied) ? " = the supplied instance" : " = an instance Boot created")));
        return "ObservationGrpcServerInterceptor beans " + out;
    }

    /** getBean by the concrete type: the bean it returns, or the names an ambiguity reports. */
    private static String lookup(ApplicationContext context, ObservationGrpcServerInterceptor supplied) {
        ObservationGrpcServerInterceptor bean;
        try {
            bean = context.getBean(ObservationGrpcServerInterceptor.class);
        }
        catch (NoUniqueBeanDefinitionException ex) {
            return "getBean by type throws " + ex.getClass().getName() + " for " + ex.getNumberOfBeansFound() + " beans "
                    + new TreeSet<>(ex.getBeanNamesFound());
        }
        String name = "a bean under no name";
        for (Map.Entry<String, ObservationGrpcServerInterceptor> entry : context.getBeansOfType(ObservationGrpcServerInterceptor.class).entrySet()) {
            if (entry.getValue() == bean) {
                name = "the bean " + entry.getKey();
            }
        }
        return "getBean by type returns " + name + ((bean == supplied) ? ", the supplied instance" : ", an instance Boot created");
    }

    private static String observed(ApplicationContextRunner runner, java.util.function.Function<ApplicationContext, String> read) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null) ? Starts.failure(context.getStartupFailure()) : read.apply(context)));
        return answer.get();
    }

    private static ApplicationContextRunner lazyConvention(ApplicationContextRunner runner, AtomicInteger created) {
        return runner.withBean("callerConvention", GrpcServerObservationConvention.class, () -> {
            created.incrementAndGet();
            return new CallerConvention();
        }, (definition) -> definition.setLazyInit(true));
    }

    public static String observe(String[] args) {
        ObservationRegistry registry = ObservationRegistry.create();
        ObservationGrpcServerInterceptor supplied = new ObservationGrpcServerInterceptor(registry);
        AtomicInteger created = new AtomicInteger();
        switch (args[0]) {
            case "supplied interceptor": {
                ApplicationContextRunner runner = runner(registry).withBean(args[1], ObservationGrpcServerInterceptor.class, () -> supplied);
                return observed(runner, (context) -> beans(context, supplied) + "; " + lookup(context, supplied));
            }
            case "default only":
                return observed(runner(registry), (context) -> beans(context, supplied) + "; " + lookup(context, supplied)
                        + "; the same object as getBean(\"" + DEFAULT_NAME + "\"): "
                        + (context.containsBean(DEFAULT_NAME) && context.getBean(DEFAULT_NAME) == context.getBean(ObservationGrpcServerInterceptor.class)));
            case "default with a lazy convention":
                return observed(lazyConvention(runner(registry), created), (context) -> beans(context, supplied) + "; "
                        + lookup(context, supplied) + "; the convention's supplier ran " + created.get() + " time(s)");
            case "supplied interceptor with a lazy convention": {
                ApplicationContextRunner runner = lazyConvention(runner(registry), created)
                    .withBean(args[1], ObservationGrpcServerInterceptor.class, () -> supplied);
                return observed(runner, (context) -> beans(context, supplied) + "; " + lookup(context, supplied)
                        + "; the convention's supplier ran " + created.get() + " time(s)");
            }
            case "one call through the default interceptor": {
                Started started = new Started();
                registry.observationConfig().observationHandler(started);
                ApplicationContextRunner runner = runner(registry).withBean("callerConvention", GrpcServerObservationConvention.class, CallerConvention::new);
                return observed(runner, (context) -> {
                    ObservationGrpcServerInterceptor interceptor = context.getBean(DEFAULT_NAME, ObservationGrpcServerInterceptor.class);
                    ServerCallHandler<String, String> next = (call, headers) -> new ServerCall.Listener<String>() {
                    };
                    ServerCall.Listener<String> listener = interceptor.interceptCall(new Call(), new Metadata(), next);
                    return beans(context, supplied) + "; one call to caller.Echo/Say returned a listener: " + (listener != null)
                            + "; observations started under the names " + started.names;
                });
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
