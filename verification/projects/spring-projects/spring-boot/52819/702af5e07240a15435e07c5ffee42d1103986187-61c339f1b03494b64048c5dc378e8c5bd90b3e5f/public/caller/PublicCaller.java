import java.net.URI;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

import com.rabbitmq.client.amqp.AmqpException;
import com.rabbitmq.client.amqp.ConnectionBuilder;
import com.rabbitmq.client.amqp.Environment;

import org.springframework.boot.amqp.rabbitmq.autoconfigure.AmqpEnvironmentCustomizer;
import org.springframework.boot.amqp.rabbitmq.autoconfigure.AmqpRabbitAutoConfiguration;
import org.springframework.boot.amqp.rabbitmq.autoconfigure.AmqpRabbitConnectionDetails;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

/**
 * Spring Boot #52819: the virtual host of an AMQP address that leaves its port out.
 *
 * Each history starts one context with the AMQP 1.0 auto-configuration, {@code fallback} as the configured virtual
 * host and one address. It reads the connection details bean twice through its public interface. A recording double
 * stands in for the client's environment, so nothing connects, and any call on it is shown. One history lets Boot
 * build the real environment and points it at a peer on loopback, to read the virtual host the client asks for.
 */
public class PublicCaller {

    private static final String BEFORE_PORT = "amqp://mq.example";

    private static ApplicationContextRunner runner(String address) {
        return new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(AmqpRabbitAutoConfiguration.class))
            .withPropertyValues("spring.amqp.rabbitmq.virtual-host=fallback", "spring.amqp.rabbitmq.address=" + address);
    }

    private interface Reading {
        String read(AssertableApplicationContext context) throws Exception;
    }

    private static String in(ApplicationContextRunner runner, Reading reading) {
        AtomicReference<String> answer = new AtomicReference<>();
        runner.run((context) -> answer.set((context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : reading.read(context)));
        return answer.get();
    }

    /**
     * Starts a context whose client environment is a double, and adds the calls that double received. Spring AMQP's
     * connection factory asks the environment for a connection builder when it is created. A connection would show as
     * {@code builder.build} after it.
     */
    private static String withDouble(String address, Reading reading) {
        List<String> calls = Collections.synchronizedList(new ArrayList<>());
        ConnectionBuilder builder = Doubles.of(ConnectionBuilder.class, "builder", (self, method, arguments) -> {
            calls.add("builder." + method.getName());
            return Doubles.UNSET;
        });
        Environment environment = Doubles.of(Environment.class, "environment", (self, method, arguments) -> {
            calls.add("environment." + method.getName());
            return method.getName().equals("connectionBuilder") ? builder : Doubles.UNSET;
        });
        return in(runner(address).withBean(Environment.class, () -> environment),
                (context) -> reading.read(context) + "; calls on the client " + calls);
    }

    private static String value(Supplier<?> supplier) {
        try {
            return String.valueOf(supplier.get());
        }
        catch (RuntimeException ex) {
            return "throws " + ex.getClass().getName() + "(" + ex.getMessage() + ")";
        }
    }

    private static String endpoint(AmqpRabbitConnectionDetails details) {
        return "host " + value(() -> details.getAddress().host()) + ", port " + value(() -> details.getAddress().port())
                + ", virtual host " + value(details::getVirtualHost);
    }

    /** Two reads of the context's one connection details bean. */
    private static String twice(AssertableApplicationContext context) {
        AmqpRabbitConnectionDetails details = context.getBean(AmqpRabbitConnectionDetails.class);
        return "first read: " + endpoint(details) + "; second read: " + endpoint(details);
    }

    private static String details(String address) {
        return withDouble(address, PublicCaller::twice);
    }

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "address":
                return details(args[1]);
            case "address beside its URI path": {
                String path = URI.create(args[1]).getPath().substring(1);
                return "java.net.URI's path is " + path + "; " + details(args[1]);
            }
            case "stray percent, port omitted and given":
                return "port omitted: " + details(BEFORE_PORT + "/100%") + " | port given: "
                        + details(BEFORE_PORT + ":5672/100%");
            case "escaped user and password": {
                // The address is put together here, so that no text of this repository looks like a credential.
                String rawUser = "us%3Aer";
                String rawSecret = String.join("%40", "p", "ss");
                String secret = String.join("@", "p", "ss");
                String address = "amqp://" + rawUser + ":" + rawSecret + "@" + "mq.example/shop%2Fwest";
                return withDouble(address, (context) -> {
                    AmqpRabbitConnectionDetails details = context.getBean(AmqpRabbitConnectionDetails.class);
                    String read = details.getPassword();
                    return "user " + details.getUsername() + "; password is "
                            + (secret.equals(read) ? "the decoded text" : rawSecret.equals(read) ? "the escaped text" : "another text")
                            + "; " + endpoint(details);
                });
            }
            case "at sign in the path": {
                URI uri = URI.create(args[1]);
                return "java.net.URI reads host " + uri.getHost() + ", user " + uri.getUserInfo() + ", path "
                        + uri.getPath() + "; " + withDouble(args[1], (context) -> {
                            AmqpRabbitConnectionDetails details = context.getBean(AmqpRabbitConnectionDetails.class);
                            return endpoint(details) + ", user " + details.getUsername();
                        });
            }
            case "what the client asks for":
                return asked(args[1]);
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    /**
     * Boot builds the client's environment from the address. A customizer then changes where it connects, and nothing
     * else, to a peer on loopback that keeps the host name of the client's open frame and hangs up.
     */
    private static String asked(String address) throws Exception {
        try (AmqpPeer peer = new AmqpPeer()) {
            int port = peer.port();
            AmqpEnvironmentCustomizer redirect = (builder) -> builder.connectionSettings().host("127.0.0.1").port(port);
            return in(runner(address).withBean(AmqpEnvironmentCustomizer.class, () -> redirect), (context) -> {
                String end;
                try {
                    context.getBean(Environment.class).connectionBuilder().build();
                    end = "opened";
                }
                catch (AmqpException ex) {
                    end = "refused by the peer";
                }
                return endpoint(context.getBean(AmqpRabbitConnectionDetails.class))
                        + "; the client's open frames name " + peer.opened() + "; the connection was " + end;
            });
        }
    }

}
