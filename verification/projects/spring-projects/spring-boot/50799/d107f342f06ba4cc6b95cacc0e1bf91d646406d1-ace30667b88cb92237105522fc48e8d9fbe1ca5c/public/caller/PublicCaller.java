import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import io.grpc.Status;
import io.grpc.StatusException;
import io.grpc.StatusRuntimeException;
import io.grpc.health.v1.HealthCheckRequest;
import io.grpc.health.v1.HealthCheckResponse;
import io.grpc.health.v1.HealthGrpc;
import io.grpc.protobuf.services.HealthStatusManager;
import io.grpc.stub.StreamObserver;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.grpc.server.autoconfigure.health.GrpcServerHealthAutoConfiguration;
import org.springframework.boot.grpc.server.health.GrpcServerHealth;
import org.springframework.boot.grpc.server.health.HealthCheckedGrpcComponent;
import org.springframework.boot.grpc.server.health.HealthCheckedGrpcComponents;
import org.springframework.boot.health.autoconfigure.registry.HealthContributorRegistryAutoConfiguration;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

/**
 * Spring Boot #50799: gRPC health with overall health disabled.
 *
 * Each history starts an {@code ApplicationContextRunner} with {@code HealthContributorRegistryAutoConfiguration} and
 * {@code GrpcServerHealthAutoConfiguration}, {@code spring.grpc.server.health.enabled=true} and two counting
 * {@code HealthIndicator} beans named {@code orders} and {@code mail}. It inspects the
 * {@code HealthCheckedGrpcComponents} bean, sets the counters to zero and calls {@code GrpcServerHealth.update} once.
 * Updates and indicator calls are counted apart. No gRPC server, scheduler or timer takes part.
 */
public class PublicCaller {

    private static final String OVERALL = "spring.grpc.server.health.include-overall-health";

    private static final String CHECKOUT = "spring.grpc.server.health.service.checkout.include=orders";

    public static String observe(String[] args) {
        switch (args[0]) {
            case "disabled":
                return updates(true, OVERALL + "=false");
            case "enabled":
                return updates(true, OVERALL + "=true");
            case "unset":
                return updates(true);
            case "disabled with checkout":
                return updates(true, OVERALL + "=false", CHECKOUT);
            case "status manager":
                return statusManager();
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    /** A health indicator that counts how often it is asked. */
    static final class Counting implements HealthIndicator {

        private final AtomicInteger calls = new AtomicInteger();

        private final boolean up;

        Counting(boolean up) {
            this.up = up;
        }

        @Override
        public Health health() {
            this.calls.incrementAndGet();
            return (this.up ? Health.up() : Health.down()).build();
        }
    }

    private static ApplicationContextRunner runner(Counting orders, Counting mail, String... properties) {
        List<String> values = new ArrayList<>(List.of("spring.grpc.server.health.enabled=true"));
        values.addAll(Arrays.asList(properties));
        return new ApplicationContextRunner()
            .withConfiguration(
                    AutoConfigurations.of(HealthContributorRegistryAutoConfiguration.class, GrpcServerHealthAutoConfiguration.class))
            .withBean("orders", HealthIndicator.class, () -> orders)
            .withBean("mail", HealthIndicator.class, () -> mail)
            .withPropertyValues(values.toArray(String[]::new));
    }

    /** The components, then one update with a recording consumer, with the counters at zero when the update starts. */
    private static String updates(boolean ordersUp, String... properties) {
        Counting orders = new Counting(ordersUp);
        Counting mail = new Counting(true);
        String[] result = new String[1];
        runner(orders, mail, properties).run((context) -> {
            if (context.getStartupFailure() != null) {
                result[0] = Starts.failure(context.getStartupFailure());
                return;
            }
            String components = components(context);
            String startup = "indicator calls before the update: orders " + orders.calls.getAndSet(0) + ", mail " + mail.calls.getAndSet(0);
            List<String> updates = new ArrayList<>();
            context.getBean(GrpcServerHealth.class).update((service, status) -> updates.add("(" + quoted(service) + ", " + status + ")"));
            result[0] = components + "; " + startup + "; updates " + updates + "; indicator calls during the update: orders "
                    + orders.calls.get() + ", mail " + mail.calls.get();
        });
        return result[0];
    }

    private static String components(AssertableApplicationContext context) {
        HealthCheckedGrpcComponents components = context.getBean(HealthCheckedGrpcComponents.class);
        StringBuilder out = new StringBuilder("getServer() " + membership(components.getServer()) + "; service names "
                + new ArrayList<>(components.getServiceNames()));
        for (String name : components.getServiceNames()) {
            out.append("; getService(").append(quoted(name)).append(") ").append(membership(components.getService(name)));
        }
        return out.toString();
    }

    private static String membership(HealthCheckedGrpcComponent component) {
        if (component == null) {
            return "null";
        }
        return "a component with isMember(orders) " + component.isMember("orders") + " and isMember(mail) " + component.isMember("mail");
    }

    private static String quoted(String text) {
        return "\"" + Recorder.text(text) + "\"";
    }

    /**
     * What a client of the gRPC health service is told. The orders indicator reports DOWN, overall health is disabled
     * and the checkout service includes orders. The context's own {@code HealthStatusManager} is updated once, and its
     * health service is asked in process, as a server would ask it, for the overall name and for checkout.
     */
    private static String statusManager() {
        Counting orders = new Counting(false);
        Counting mail = new Counting(true);
        String[] result = new String[1];
        runner(orders, mail, OVERALL + "=false", CHECKOUT).run((context) -> {
            if (context.getStartupFailure() != null) {
                result[0] = Starts.failure(context.getStartupFailure());
                return;
            }
            HealthStatusManager manager = context.getBean(HealthStatusManager.class);
            HealthGrpc.HealthImplBase service = (HealthGrpc.HealthImplBase) manager.getHealthService();
            String before = "before any update: check(\"\") " + check(service, "") + ", check(\"checkout\") " + check(service, "checkout");
            orders.calls.set(0);
            mail.calls.set(0);
            context.getBean(GrpcServerHealth.class).update(manager);
            result[0] = "orders reports DOWN and mail UP; " + before + "; after one update: check(\"\") " + check(service, "")
                    + ", check(\"checkout\") " + check(service, "checkout") + "; indicator calls during the update: orders "
                    + orders.calls.get() + ", mail " + mail.calls.get();
        });
        return result[0];
    }

    /** One unary health check, answered in the calling thread. */
    private static String check(HealthGrpc.HealthImplBase service, String name) {
        List<String> events = new ArrayList<>();
        service.check(HealthCheckRequest.newBuilder().setService(name).build(), new StreamObserver<HealthCheckResponse>() {

            @Override
            public void onNext(HealthCheckResponse response) {
                events.add(String.valueOf(response.getStatus()));
            }

            @Override
            public void onError(Throwable failure) {
                Status status = (failure instanceof StatusException checked) ? checked.getStatus()
                        : (failure instanceof StatusRuntimeException unchecked) ? unchecked.getStatus() : null;
                events.add((status != null)
                        ? "error " + status.getCode() + " (" + Recorder.text(String.valueOf(status.getDescription())) + ")"
                        : "error " + failure.getClass().getName());
            }

            @Override
            public void onCompleted() {
            }
        });
        return (events.size() == 1) ? events.get(0) : events.toString();
    }
}
