import java.math.BigInteger;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.SortedSet;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

import io.grpc.BindableService;
import io.grpc.ManagedChannel;
import io.grpc.Server;
import io.grpc.InsecureServerCredentials;
import io.grpc.ServerCredentials;
import io.grpc.ServerServiceDefinition;
import io.grpc.inprocess.InProcessServerBuilder;
import io.grpc.netty.NettyChannelBuilder;
import io.grpc.netty.NettyServerBuilder;
import org.mockito.ArgumentMatchers;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.ssl.SslAutoConfiguration;
import org.springframework.boot.grpc.server.autoconfigure.GrpcServerAutoConfiguration;
import org.springframework.boot.grpc.server.autoconfigure.GrpcServerProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.grpc.server.GrpcServerFactory;
import org.springframework.grpc.server.InProcessGrpcServerFactory;
import org.springframework.grpc.server.ServerBuilderCustomizer;
import org.springframework.grpc.server.lifecycle.GrpcServerLifecycle;
import org.springframework.util.unit.DataSize;

/**
 * Spring Boot #52802: what the two inbound size limits are when they reach the server builder.
 *
 * Each history binds two byte counts, reads them back from GrpcServerProperties, and calls createServer() once on the
 * context's factory. As in examples/607-boot-webserver-restart-drain, making a server is kept apart from its lifecycle:
 * the lifecycle bean is a mock, so the context starts nothing. The builder is genuine unless a row says that it is a
 * recorder. A customizer typed for the builder counts its calls, which come after Boot has mapped the properties.
 */
public class PublicCaller {

    /** The application's customizer for the Netty builder. */
    static final class NettyCallback implements ServerBuilderCustomizer<NettyServerBuilder> {

        private final PublicCaller caller;

        NettyCallback(PublicCaller caller) {
            this.caller = caller;
        }

        @Override
        public void customize(NettyServerBuilder builder) {
            this.caller.called(builder);
        }

    }

    /** The same for the in-process builder. */
    static final class InProcessCallback implements ServerBuilderCustomizer<InProcessServerBuilder> {

        private final PublicCaller caller;

        InProcessCallback(PublicCaller caller) {
            this.caller = caller;
        }

        @Override
        public void customize(InProcessServerBuilder builder) {
            this.caller.called(builder);
        }

    }

    private final List<String> trace = new ArrayList<>();

    private final List<String> builders = new ArrayList<>();

    private final GrpcServerLifecycle lifecycle = Mockito.mock(GrpcServerLifecycle.class);

    void called(Object builder) {
        this.trace.add("callback");
        this.builders.add((Mockito.mockingDetails(builder).isMock() ? "a recording " : "a genuine ") + builder.getClass().getSimpleName());
    }

    private ApplicationContextRunner runner(ServerServiceDefinition service, String message, String metadata) {
        return new ApplicationContextRunner().withConfiguration(AutoConfigurations.of(GrpcServerAutoConfiguration.class, SslAutoConfiguration.class))
            .withBean("probe", BindableService.class, () -> () -> service)
            .withBean("nettyGrpcServerLifecycle", GrpcServerLifecycle.class, () -> this.lifecycle)
            .withBean("nettyCallback", ServerBuilderCustomizer.class, () -> new NettyCallback(this))
            .withPropertyValues("spring.grpc.server.port=0", "spring.grpc.server.inbound.message.max-size=" + message,
                    "spring.grpc.server.inbound.metadata.max-size=" + metadata);
    }

    private static ServerServiceDefinition empty() {
        return ServerServiceDefinition.builder("probe").build();
    }

    private static String observed(ApplicationContextRunner runner, Function<ApplicationContext, String> read) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null) ? Starts.failure(context.getStartupFailure()) : read.apply(context)));
        return answer.get();
    }

    private static String bound(ApplicationContext context) {
        GrpcServerProperties.Inbound inbound = context.getBean(GrpcServerProperties.class).getInbound();
        return "bound message " + inbound.getMessage().getMaxSize().toBytes() + " and metadata " + inbound.getMetadata().getMaxSize().toBytes();
    }

    /** createServer() on the factory: the exception, or a server that USE reads and that is closed afterwards. */
    private String create(GrpcServerFactory factory, Function<Server, String> use) {
        return factory.getClass().getSimpleName() + ".createServer() " + Outcome.of(() -> {
            Server server = factory.createServer();
            return "returns a server" + use.apply(server) + Probe.close(server);
        }) + "; " + this.builders.size() + " application callback(s)" + (this.builders.isEmpty() ? "" : " on " + this.builders);
    }

    /** gRPC refuses to name the port of a server that was not started. */
    private static String notStarted(Server server) {
        try {
            return " that listens on " + server.getPort();
        }
        catch (IllegalStateException ex) {
            return " that says: " + ex.getMessage();
        }
    }

    /** One genuine call as the brief states it, on the context's single factory. */
    private static String genuine(String message, String metadata) {
        PublicCaller caller = new PublicCaller();
        return observed(caller.runner(empty(), message, metadata),
                (context) -> bound(context) + "; " + caller.create(context.getBean(GrpcServerFactory.class), PublicCaller::notStarted));
    }

    /** A builder that checks no argument and records the two size setters and build. */
    private NettyServerBuilder recorder(Server built) {
        return Mockito.mock(NettyServerBuilder.class, Mockito.withSettings().stubOnly().defaultAnswer((call) -> {
            switch (call.getMethod().getName()) {
                case "maxInboundMessageSize" -> this.trace.add("message(" + call.getArgument(0) + ")");
                case "maxInboundMetadataSize" -> this.trace.add("metadata(" + call.getArgument(0) + ")");
                case "build" -> {
                    this.trace.add("build");
                    return built;
                }
                default -> {
                }
            }
            return call.getMethod().getReturnType().isInstance(call.getMock()) ? call.getMock() : Mockito.RETURNS_DEFAULTS.answer(call);
        }));
    }

    /** Runs READ while NettyServerBuilder.forPort(int, ServerCredentials) returns RECORDER on this thread, and notes each such call. */
    private static String substituted(NettyServerBuilder recorder, List<String> entries, Callable<String> read) {
        String answer;
        try (MockedStatic<NettyServerBuilder> entry = Mockito.mockStatic(NettyServerBuilder.class)) {
            entry.when(() -> NettyServerBuilder.forPort(ArgumentMatchers.anyInt(), ArgumentMatchers.any(ServerCredentials.class))).thenAnswer((call) -> {
                entries.add("forPort(" + call.getArgument(0) + ", " + call.getArgument(1).getClass().getSimpleName() + ")");
                return recorder;
            });
            answer = Outcome.of(read);
        }
        boolean genuine = !Mockito.mockingDetails(NettyServerBuilder.forPort(0, InsecureServerCredentials.create())).isMock();
        return answer + (genuine ? "" : "; forPort was still substituted after the call");
    }

    /** The same call on a fresh context with a recorder in place of the Netty builder. The application's callback joins its trace. */
    private static String recorded(String message, String metadata) {
        PublicCaller caller = new PublicCaller();
        Server built = Mockito.mock(Server.class);
        List<String> entries = new ArrayList<>();
        NettyServerBuilder recorder = caller.recorder(built);
        return observed(caller.runner(empty(), message, metadata), (context) -> {
            GrpcServerFactory factory = context.getBean(GrpcServerFactory.class);
            String outcome = substituted(recorder, entries, () -> (factory.createServer() == built) ? "returns the recorder's server" : "returns another server");
            return "createServer() " + outcome + "; substituted " + entries + "; trace " + caller.trace;
        });
    }

    /** Each power of two up to 2^62 with its two neighbours, the negatives of these, and the two ends of long. */
    private static SortedSet<Long> counts() {
        SortedSet<Long> counts = new TreeSet<>(List.of(Long.MIN_VALUE, Long.MAX_VALUE));
        for (int bit = 0; bit <= 62; bit++) {
            for (long near = (1L << bit) - 1; near <= (1L << bit) + 1; near++) {
                counts.add(near);
                counts.add(-near);
            }
        }
        return counts;
    }

    /** The documented rule in arbitrary precision: -1 is the highest limit, other negatives are refused, and the rest is capped. */
    private static String rule(long count) {
        if (count == -1) {
            return "2147483647";
        }
        return (count < 0) ? "refused" : BigInteger.valueOf(count).min(BigInteger.valueOf(Integer.MAX_VALUE)).toString();
    }

    /**
     * What the recorder receives for every one of the counts, against the rule. One context serves them all: the caller
     * sets the count on the bound GrpcServerProperties, which Boot reads again each time a server is created.
     */
    private static String sweep(String limit) {
        PublicCaller caller = new PublicCaller();
        NettyServerBuilder recorder = caller.recorder(Mockito.mock(Server.class, Mockito.withSettings().stubOnly()));
        return observed(caller.runner(empty(), "1024", "1024"), (context) -> {
            GrpcServerFactory factory = context.getBean(GrpcServerFactory.class);
            GrpcServerProperties.Inbound inbound = context.getBean(GrpcServerProperties.class).getInbound();
            return substituted(recorder, new ArrayList<>(), () -> {
                int agree = 0;
                int below = 0;
                int above = 0;
                int silent = 0;
                boolean sentinel = false;
                for (long count : counts()) {
                    if (limit.equals("message")) {
                        inbound.getMessage().setMaxSize(DataSize.ofBytes(count));
                    }
                    else {
                        inbound.getMetadata().setMaxSize(DataSize.ofBytes(count));
                    }
                    caller.trace.clear();
                    String received;
                    try {
                        factory.createServer();
                        received = caller.trace.stream().filter((line) -> line.startsWith(limit + "(")).map((line) -> line.substring(limit.length() + 1, line.length() - 1))
                            .reduce((one, two) -> one + " and " + two).orElse("nothing");
                    }
                    catch (IllegalStateException ex) {
                        received = ex.getMessage().equals("Unsupported max size value " + count + "B") ? "refused" : ex.toString();
                    }
                    if (received.equals(rule(count))) {
                        agree++;
                    }
                    else if (count == -1) {
                        sentinel = true;
                    }
                    else if (count < 0) {
                        below++;
                    }
                    else {
                        above++;
                        silent += received.startsWith("-") ? 0 : 1;
                    }
                }
                return limit + ": " + agree + " of " + counts().size() + " counts arrive as the rule says; otherwise -1: " + (sentinel ? 1 : 0) + ", below -1: " + below
                        + ", above 2147483647: " + above + ", of which " + silent + " arrive as a count that is not negative";
            });
        });
    }

    /**
     * A server that is started on a free port of this machine, and one call for each size. The caller starts it, not the
     * context. A server that could not make the handler of a connection does not terminate, so that is not asked here.
     */
    private static String started(String message, String metadata, String... sizes) {
        PublicCaller caller = new PublicCaller();
        return observed(caller.runner(Probe.service("the server"), message, metadata), (context) -> bound(context) + "; " + Outcome.of(() -> {
            Server server = context.getBean(GrpcServerFactory.class).createServer().start();
            ManagedChannel channel = NettyChannelBuilder.forAddress(new InetSocketAddress(InetAddress.getLoopbackAddress(), server.getPort())).usePlaintext().build();
            try {
                List<String> calls = new ArrayList<>();
                for (String size : sizes) {
                    calls.add(size + " byte(s): " + Probe.call(channel, Integer.parseInt(size)));
                }
                return "the server starts; " + String.join("; ", calls);
            }
            finally {
                channel.shutdownNow();
                server.shutdownNow();
            }
        }));
    }

    /** The in-process factory of the same context, which receives the same two properties. */
    private static String inProcess(String message, String metadata) {
        PublicCaller caller = new PublicCaller();
        return observed(caller.runner(empty(), message, metadata).withPropertyValues("spring.grpc.server.inprocess.name=probe")
            .withBean("inProcessGrpcServerLifecycle", GrpcServerLifecycle.class, () -> caller.lifecycle)
            .withBean("inProcessCallback", ServerBuilderCustomizer.class, () -> new InProcessCallback(caller)),
                (context) -> bound(context) + "; " + caller.create(context.getBean(InProcessGrpcServerFactory.class), PublicCaller::notStarted));
    }

    public static String observe(String[] args) {
        return switch (args[0]) {
            case "genuine Netty" -> genuine(args[1], args[2]);
            case "genuine Netty, then a recorder" -> "genuine: " + genuine(args[1], args[2]) + " | recorder: " + recorded(args[1], args[2]);
            case "a started server" -> started(args[1], args[2], Arrays.copyOfRange(args, 3, args.length));
            case "every power of two" -> sweep("message") + " | " + sweep("metadata");
            case "in-process" -> inProcess(args[1], args[2]);
            default -> throw new IllegalArgumentException(args[0]);
        };
    }

}
