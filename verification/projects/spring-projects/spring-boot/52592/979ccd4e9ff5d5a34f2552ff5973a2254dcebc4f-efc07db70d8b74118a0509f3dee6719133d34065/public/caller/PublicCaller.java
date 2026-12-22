import java.util.Arrays;
import java.util.concurrent.CompletableFuture;

import org.apache.pulsar.client.api.PulsarClient;
import org.apache.pulsar.client.api.transaction.Transaction;
import org.apache.pulsar.client.api.transaction.TransactionBuilder;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.pulsar.autoconfigure.PulsarAutoConfiguration;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.transaction.autoconfigure.TransactionManagerCustomizationAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.pulsar.config.ConcurrentPulsarListenerContainerFactory;
import org.springframework.pulsar.listener.PulsarContainerProperties.TransactionSettings;
import org.springframework.pulsar.transaction.PulsarAwareTransactionManager;
import org.springframework.pulsar.transaction.PulsarTransactionManager;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.support.DefaultTransactionDefinition;

/**
 * U27: what an application reads from the Pulsar transaction manager Boot configures, from the manager its listener
 * container factory holds, and what a client double is asked when that manager begins a transaction.
 */
public class PublicCaller {
    static final String ENABLED = "spring.pulsar.transaction.enabled=true";

    /** The client C of the brief: a double that hands out a recording transaction builder and connects to nothing. */
    static final PulsarClient CLIENT = Doubles.of(PulsarClient.class, "C", (self, method, arguments) -> {
        if (method.getName().equals("newTransaction")) {
            Callbacks.log("client.newTransaction");
            return builder();
        }
        return Doubles.UNSET;
    });

    private static TransactionBuilder builder() {
        Transaction transaction = Doubles.of(Transaction.class, "transaction", (self, method, arguments) -> {
            if (method.getName().equals("commit") || method.getName().equals("abort")) {
                Callbacks.log("transaction." + method.getName());
            }
            return Doubles.UNSET;
        });
        return Doubles.of(TransactionBuilder.class, "builder", (self, method, arguments) -> {
            if (method.getName().equals("withTransactionTimeout")) {
                Callbacks.log("builder.withTransactionTimeout(" + arguments[0] + " " + arguments[1] + ")");
                return Doubles.UNSET;
            }
            if (method.getName().equals("build")) {
                Callbacks.log("builder.build");
                return CompletableFuture.completedFuture(transaction);
            }
            return Doubles.UNSET;
        });
    }

    /** U27.3: a manager of the application's own on the same client. */
    @Configuration(proxyBeanMethods = false)
    public static class OwnManager {
        static PulsarTransactionManager made;

        @Bean
        PulsarTransactionManager ordersTransactionManager(PulsarClient client) {
            made = new PulsarTransactionManager(client);
            made.setDefaultTimeout(43);
            return made;
        }
    }

    public static String observe(String[] args) {
        String history = args[0];
        Callbacks.Listener listener = new Callbacks.Listener("L", 0);
        ApplicationContextRunner runner = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(PulsarAutoConfiguration.class,
                    TransactionManagerCustomizationAutoConfiguration.class))
            .withBean("client", PulsarClient.class, () -> CLIENT)
            .withBean("listenerL", Callbacks.Listener.class, () -> listener);
        String timeout = "spring.transaction.default-timeout=" + ((args.length > 1) ? args[1] : "17s");
        switch (history) {
            case "auto", "container", "begin" -> runner = runner.withPropertyValues(ENABLED, timeout);
            case "own-manager" -> runner = runner.withPropertyValues(ENABLED, timeout).withUserConfiguration(OwnManager.class);
            case "disabled" -> runner = runner.withPropertyValues(timeout);
            case "defaults" -> runner = runner.withPropertyValues(ENABLED, timeout,
                    "spring.transaction.rollback-on-commit-failure=true");
            default -> throw new IllegalArgumentException(history);
        }
        String[] result = new String[1];
        runner.run((context) -> result[0] = (context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : read(history, context));
        return result[0];
    }

    private static String read(String history, AssertableApplicationContext context) {
        String[] names = context.getBeanNamesForType(PulsarAwareTransactionManager.class);
        String beans = "PulsarAwareTransactionManager beans=" + names.length + " " + Arrays.toString(names);
        ConcurrentPulsarListenerContainerFactory<?> factory = context.getBean(ConcurrentPulsarListenerContainerFactory.class);
        TransactionSettings settings = factory.getContainerProperties().transactions();
        PulsarAwareTransactionManager held = settings.getTransactionManager();
        String enabled = "container factory transactions enabled=" + settings.isEnabled();
        if (names.length != 1) {
            return beans + " / " + enabled + " / its manager=" + ((held != null) ? held.getClass().getName() : "none");
        }
        PulsarTransactionManager manager = context.getBean(PulsarTransactionManager.class);
        String client = "client=" + ((manager.getPulsarClient() == CLIENT) ? "C" : "another");
        String same = (held == manager) ? "the PulsarTransactionManager bean"
                : (held != null) ? "another object, " + held.getClass().getName() : "none";
        switch (history) {
            case "container":
                return enabled + " / its manager=" + same + " / "
                        + ((held instanceof PulsarTransactionManager followed) ? Callbacks.state(followed) : "not read");
            case "own-manager":
                return beans + " / the application's own instance=" + ((manager == OwnManager.made) ? "yes" : "no") + " / "
                        + client + " / " + Callbacks.state(manager) + " / container factory manager=" + same;
            case "begin":
                Callbacks.LOG.clear();
                TransactionStatus status = manager.getTransaction(new DefaultTransactionDefinition());
                Callbacks.log("body");
                manager.commit(status);
                return client + " / one transaction: " + Callbacks.trace() + " / completed=" + status.isCompleted();
            case "defaults":
                return "timeout=" + manager.getDefaultTimeout() + " / rollbackOnCommitFailure="
                        + manager.isRollbackOnCommitFailure() + " / listeners="
                        + Callbacks.names(manager.getTransactionExecutionListeners());
            default:
                return beans + " / type=" + manager.getClass().getName() + " / " + client + " / " + Callbacks.state(manager)
                        + " / a manager made directly from C: " + Callbacks.state(new PulsarTransactionManager(CLIENT));
        }
    }
}
