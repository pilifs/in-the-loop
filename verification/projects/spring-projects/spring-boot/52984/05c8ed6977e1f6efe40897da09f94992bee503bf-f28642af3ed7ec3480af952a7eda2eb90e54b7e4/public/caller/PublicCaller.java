import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

import io.grpc.ManagedChannel;
import io.grpc.Server;
import io.grpc.inprocess.InProcessChannelBuilder;
import io.grpc.inprocess.InProcessServerBuilder;
import io.grpc.netty.NettyChannelBuilder;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.ssl.SslAutoConfiguration;
import org.springframework.boot.grpc.client.autoconfigure.CompositeChannelFactoryAutoConfiguration;
import org.springframework.boot.grpc.client.autoconfigure.GrpcChannelFactoryCustomizer;
import org.springframework.boot.grpc.client.autoconfigure.GrpcClientAutoConfiguration;
import org.springframework.boot.test.context.FilteredClassLoader;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.MapPropertySource;
import org.springframework.grpc.client.GrpcChannelBuilderCustomizer;
import org.springframework.grpc.client.GrpcChannelFactory;
import org.springframework.grpc.client.InProcessGrpcChannelFactory;

/**
 * Spring Boot #52984: which transport a logical channel name reaches when the in-process and the Netty factory are both
 * there.
 *
 * Each history starts one fresh context. As in examples/598-boot-fallback-bean-order, the answer first says which bean
 * the context selected and which alternatives it holds. A customizer typed for the in-process builder records the target
 * argument it is given, and a second one does the same for the Netty builder, so the answer says which transport built a
 * channel and not only that one was built. Every channel and server is closed before the context is.
 */
public class PublicCaller {

    static final String LOCAL = "spring.grpc.client.channel.local.target=in-process:test";

    /** The caller's in-process customizer: the target argument of each call, in order. */
    static final class InProcessTrace implements GrpcChannelBuilderCustomizer<InProcessChannelBuilder> {

        final List<String> targets = new ArrayList<>();

        @Override
        public void customize(String target, InProcessChannelBuilder builder) {
            this.targets.add(target);
        }

    }

    /** The same for the Netty builder, in the rows that ask which of the two transports built the channel. */
    static final class NettyTrace implements GrpcChannelBuilderCustomizer<NettyChannelBuilder> {

        final List<String> targets = new ArrayList<>();

        @Override
        public void customize(String target, NettyChannelBuilder builder) {
            this.targets.add(target);
        }

    }

    private final InProcessTrace inProcess = new InProcessTrace();

    private final NettyTrace netty = new NettyTrace();

    /** What the factory customizer read before it replaced the mapping. */
    private final List<String> beforeReplacement = new ArrayList<>();

    private ApplicationContextRunner runner(String... properties) {
        return new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(GrpcClientAutoConfiguration.class, SslAutoConfiguration.class,
                    CompositeChannelFactoryAutoConfiguration.class))
            .withBean("inProcessTrace", GrpcChannelBuilderCustomizer.class, () -> this.inProcess)
            .withPropertyValues(properties);
    }

    private ApplicationContextRunner withNettyTrace(ApplicationContextRunner runner) {
        return runner.withBean("nettyTrace", GrpcChannelBuilderCustomizer.class, () -> this.netty);
    }

    /** On the in-process factory alone: read supports("local"), then map only `custom` and return other names unchanged. */
    private ApplicationContextRunner withReplacement(ApplicationContextRunner runner) {
        return runner.withBean("replacement", GrpcChannelFactoryCustomizer.class, () -> (factory) -> {
            if (factory instanceof InProcessGrpcChannelFactory target) {
                this.beforeReplacement.add("supports(local) = " + target.supports("local"));
                target.setVirtualTargets((name) -> "custom".equals(name) ? "in-process:test" : name);
            }
        });
    }

    private static String observed(ApplicationContextRunner runner, Function<ApplicationContext, String> read) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null) ? Starts.failure(context.getStartupFailure()) : read.apply(context)));
        return answer.get();
    }

    /** The bean a lookup by interface selects, and every factory of the context by name. */
    private static String factories(ApplicationContext context) {
        Map<String, String> found = new TreeMap<>();
        context.getBeansOfType(GrpcChannelFactory.class).forEach((name, bean) -> found.put(name, bean.getClass().getSimpleName()));
        return "getBean(GrpcChannelFactory) gives " + context.getBean(GrpcChannelFactory.class).getClass().getSimpleName() + " among " + found;
    }

    private static String supports(GrpcChannelFactory factory, String name) {
        return "supports(" + name + ") = " + factory.supports(name);
    }

    /** createChannel(name): the exception, or an open channel that USE reads and that is closed afterwards. */
    private String create(GrpcChannelFactory factory, String name, Function<ManagedChannel, String> use) {
        return "createChannel(" + name + ") " + Outcome.of(() -> {
            ManagedChannel channel = factory.createChannel(name);
            String state = (channel.isShutdown() || channel.isTerminated()) ? "returns a closed channel" : "returns an open channel";
            String used = use.apply(channel);
            return state + used + Probe.close(channel);
        }) + "; in-process callbacks " + this.inProcess.targets;
    }

    private String create(GrpcChannelFactory factory, String name) {
        return create(factory, name, (channel) -> "");
    }

    /** Runs READ while the in-process servers `test` and `other` are up. Each answers a call with its own name. */
    private static String withServers(Callable<String> read) throws Exception {
        List<Server> servers = new ArrayList<>();
        try {
            for (String name : List.of("test", "other")) {
                servers.add(InProcessServerBuilder.forName(name).addService(Probe.service("the in-process server " + name)).build().start());
            }
            return read.call();
        }
        finally {
            for (Server server : servers) {
                server.shutdownNow();
            }
        }
    }

    private static String called(ManagedChannel channel) {
        return ", and a call on it is " + Probe.call(channel, 1);
    }

    public static String observe(String[] args) throws Exception {
        PublicCaller caller = new PublicCaller();
        switch (args[0]) {
            case "composite":
                return observed(caller.runner(LOCAL), (context) -> {
                    GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                    return factories(context) + "; " + supports(factory, args[1]) + "; " + caller.create(factory, args[1]);
                });
            case "in-process factory":
                return observed(caller.runner(LOCAL), (context) -> {
                    InProcessGrpcChannelFactory factory = context.getBean(InProcessGrpcChannelFactory.class);
                    return factories(context) + "; on InProcessGrpcChannelFactory " + supports(factory, args[1]) + "; " + caller.create(factory, args[1]);
                });
            case "replaced mapping":
                return observed(caller.withReplacement(caller.runner(LOCAL)), (context) -> {
                    InProcessGrpcChannelFactory factory = context.getBean(InProcessGrpcChannelFactory.class);
                    return "in the customizer " + caller.beforeReplacement + "; after refresh [" + supports(factory, "local") + ", "
                            + supports(factory, "custom") + "]; " + caller.create(factory, "custom");
                });
            case "composite and a call":
                return withServers(() -> observed(caller.runner(LOCAL), (context) -> {
                    GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                    return supports(factory, args[1]) + "; " + caller.create(factory, args[1], PublicCaller::called);
                }));
            case "a name longer than the prefix":
                return withServers(() -> observed(caller.runner("spring.grpc.client.channel." + args[1] + ".target=in-process:test"), (context) -> {
                    InProcessGrpcChannelFactory factory = context.getBean(InProcessGrpcChannelFactory.class);
                    return "on InProcessGrpcChannelFactory " + supports(factory, args[1]) + "; " + caller.create(factory, args[1], PublicCaller::called);
                }));
            case "a literal target with settings of its own":
                return withServers(() -> observed(caller.runner().withInitializer((context) -> context.getEnvironment().getPropertySources()
                    .addFirst(new MapPropertySource("caller", Map.of("spring.grpc.client.channel[" + args[1] + "].user-agent", "caller")))), (context) -> {
                        GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                        return supports(factory, args[1]) + "; " + caller.create(factory, args[1], PublicCaller::called);
                    }));
            case "a name of the other transport":
                return observed(caller.withNettyTrace(caller.runner(LOCAL, "spring.grpc.client.channel." + args[1] + ".target=static://localhost:9090")), (context) -> {
                    GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                    return supports(factory, args[1]) + "; on InProcessGrpcChannelFactory " + supports(context.getBean(InProcessGrpcChannelFactory.class), args[1]) + "; "
                            + caller.create(factory, args[1]) + "; Netty callbacks " + caller.netty.targets;
                });
            case "replaced mapping, in-process only": {
                ApplicationContextRunner runner = caller.withReplacement(caller.runner().withClassLoader(new FilteredClassLoader(NettyChannelBuilder.class)));
                String[] properties = Arrays.copyOfRange(args, 1, args.length);
                return observed(runner.withPropertyValues(properties), (context) -> {
                    GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                    return factories(context) + "; " + supports(factory, "custom") + "; " + caller.create(factory, "custom");
                });
            }
            case "replaced mapping, through the composite":
                return observed(caller.withNettyTrace(caller.withReplacement(caller.runner())), (context) -> {
                    GrpcChannelFactory factory = context.getBean(GrpcChannelFactory.class);
                    return factories(context) + "; on InProcessGrpcChannelFactory " + supports(context.getBean(InProcessGrpcChannelFactory.class), "custom") + "; "
                            + caller.create(factory, "custom") + "; Netty callbacks " + caller.netty.targets;
                });
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
