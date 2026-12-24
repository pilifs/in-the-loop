import io.grpc.health.v1.HealthCheckRequest;
import io.grpc.health.v1.HealthCheckResponse;
import io.grpc.health.v1.HealthGrpc;
import io.grpc.protobuf.services.HealthStatusManager;
import io.grpc.stub.StreamObserver;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.grpc.server.autoconfigure.health.GrpcServerHealthAutoConfiguration;
import org.springframework.boot.grpc.server.health.GrpcServerHealth;
import org.springframework.boot.health.autoconfigure.registry.HealthContributorRegistryAutoConfiguration;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

public class OverallHealth {
    public static void main(String[] args) {
        for (boolean overall : new boolean[] {true, false}) {
            new ApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(HealthContributorRegistryAutoConfiguration.class, GrpcServerHealthAutoConfiguration.class))
                    .withPropertyValues("spring.grpc.server.health.enabled=true", "spring.grpc.server.health.include-overall-health=" + overall)
                    .withBean("database", HealthIndicator.class, () -> () -> Health.down().build())
                    .run(context -> {
                        HealthStatusManager manager = context.getBean(HealthStatusManager.class);
                        context.getBean(GrpcServerHealth.class).update(manager);    // the scheduler does this every few seconds
                        System.out.println("include-overall-health=" + overall + ": " + probe((HealthGrpc.HealthImplBase) manager.getHealthService()));
                    });
        }
    }

    /** What a client gets that names no service, like the gRPC probe of Kubernetes by default. */
    private static String probe(HealthGrpc.HealthImplBase service) {
        StringBuilder answer = new StringBuilder();
        service.check(HealthCheckRequest.getDefaultInstance(), new StreamObserver<>() {
            @Override
            public void onNext(HealthCheckResponse response) {
                answer.append(response.getStatus());
            }

            @Override
            public void onError(Throwable error) {
                answer.append(error);
            }

            @Override
            public void onCompleted() {
            }
        });
        return answer.toString();
    }
}
