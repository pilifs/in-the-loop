import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.ssl.SslAutoConfiguration;
import org.springframework.boot.grpc.client.autoconfigure.GrpcChannelFactoryCustomizer;
import org.springframework.boot.grpc.client.autoconfigure.GrpcClientAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.grpc.client.InProcessGrpcChannelFactory;

public class OwnMapping {
    public static void main(String[] args) {
        new ApplicationContextRunner()
                .withConfiguration(AutoConfigurations.of(SslAutoConfiguration.class, GrpcClientAutoConfiguration.class))
                .withBean(GrpcChannelFactoryCustomizer.class, () -> factory -> {
                    if (factory instanceof InProcessGrpcChannelFactory inProcess) {
                        inProcess.setVirtualTargets(name -> "in-process:test");    // every channel goes to the server of the test
                    }
                })
                .run(context -> {
                    InProcessGrpcChannelFactory factory = context.getBean(InProcessGrpcChannelFactory.class);
                    System.out.println("supports orders: " + factory.supports("orders"));
                    try {
                        factory.createChannel("orders").shutdownNow();
                        System.out.println("created");
                    } catch (IllegalStateException refused) {
                        System.out.println(refused);
                    }
                });
    }
}
