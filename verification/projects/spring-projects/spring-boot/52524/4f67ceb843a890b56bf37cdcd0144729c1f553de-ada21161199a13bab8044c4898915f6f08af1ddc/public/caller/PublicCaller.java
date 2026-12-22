import java.util.Arrays;

import org.apache.kafka.clients.producer.Producer;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.transaction.autoconfigure.TransactionManagerCustomizationAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ProducerFactory;
import org.springframework.kafka.transaction.KafkaAwareTransactionManager;
import org.springframework.kafka.transaction.KafkaTransactionManager;
import org.springframework.transaction.TransactionManager;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.support.DefaultTransactionDefinition;

/**
 * U26: what an application reads from the Kafka transaction manager Boot configures, and from the manager its listener
 * container factory holds. Listener B is registered before listener A in every history.
 */
public class PublicCaller {
    static final String PREFIX = "spring.kafka.producer.transaction-id-prefix=orders-";

    static final String TIMEOUT = "spring.transaction.default-timeout=17s";

    /** U26.5: a manager of the application's own, built on the producer factory Boot configured. */
    @Configuration(proxyBeanMethods = false)
    public static class OwnManager {
        static KafkaTransactionManager<Object, Object> made;

        @Bean
        KafkaTransactionManager<Object, Object> ordersTransactionManager(ProducerFactory<Object, Object> producerFactory) {
            made = new KafkaTransactionManager<>(producerFactory);
            made.setDefaultTimeout(43);
            return made;
        }
    }

    /** U26.7: a producer factory of the application's that supports transactions and hands out a recording producer. */
    public static final class RecordingProducerFactory implements ProducerFactory<Object, Object> {
        @Override
        public Producer<Object, Object> createProducer() {
            Callbacks.log("factory.createProducer()");
            return producer();
        }

        @Override
        public Producer<Object, Object> createProducer(String transactionIdPrefix) {
            Callbacks.log("factory.createProducer(" + transactionIdPrefix + ")");
            return producer();
        }

        @Override
        public boolean transactionCapable() {
            return true;
        }

        @SuppressWarnings("unchecked")
        private static Producer<Object, Object> producer() {
            return Doubles.of(Producer.class, "producer", (self, method, arguments) -> {
                Callbacks.log("producer." + method.getName());
                return Doubles.UNSET;
            });
        }
    }

    @Configuration(proxyBeanMethods = false)
    public static class OwnProducerFactory {
        static final RecordingProducerFactory FACTORY = new RecordingProducerFactory();

        @Bean
        ProducerFactory<Object, Object> ordersProducerFactory() {
            return FACTORY;
        }
    }

    public static String observe(String[] args) {
        String history = args[0];
        Callbacks.Listener a = new Callbacks.Listener("A", 10);
        Callbacks.Listener b = new Callbacks.Listener("B", history.equals("reversed") ? 5 : 20);
        ApplicationContextRunner runner = KafkaContexts.runner()
            .withConfiguration(AutoConfigurations.of(TransactionManagerCustomizationAutoConfiguration.class))
            .withBean("listenerB", Callbacks.Listener.class, () -> b)
            .withBean("listenerA", Callbacks.Listener.class, () -> a);
        switch (history) {
            case "ordered", "reversed", "container" -> runner = runner.withPropertyValues(PREFIX);
            case "no-prefix" -> {
            }
            case "own-manager" -> runner = runner.withPropertyValues(PREFIX, TIMEOUT).withUserConfiguration(OwnManager.class);
            case "timeout" -> runner = runner.withPropertyValues(PREFIX, TIMEOUT);
            case "deliver" -> runner = runner.withPropertyValues(PREFIX).withUserConfiguration(OwnProducerFactory.class);
            default -> throw new IllegalArgumentException(history);
        }
        String[] result = new String[1];
        runner.run((context) -> result[0] = (context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : read(history, context));
        return result[0];
    }

    private static String read(String history, AssertableApplicationContext context) {
        String[] names = context.getBeanNamesForType(KafkaTransactionManager.class);
        String beans = "KafkaTransactionManager beans=" + names.length + " " + Arrays.toString(names);
        ConcurrentKafkaListenerContainerFactory<?, ?> factory = context.getBean(ConcurrentKafkaListenerContainerFactory.class);
        KafkaAwareTransactionManager<?, ?> held = factory.getContainerProperties().getKafkaAwareTransactionManager();
        if (names.length != 1) {
            return "listener beans=" + context.getBeanNamesForType(Callbacks.Listener.class).length + " / " + beans
                    + " / TransactionManager beans of any kind=" + context.getBeanNamesForType(TransactionManager.class).length
                    + " / container factory manager=" + ((held != null) ? held.getClass().getName() : "none");
        }
        KafkaTransactionManager<?, ?> manager = context.getBean(KafkaTransactionManager.class);
        String same = (held == manager) ? "the KafkaTransactionManager bean"
                : (held != null) ? "another object, " + held.getClass().getName() : "none";
        switch (history) {
            case "container":
                return "container factory=" + factory.getClass().getName() + " / its manager=" + same + " / "
                        + ((held instanceof KafkaTransactionManager<?, ?> followed) ? Callbacks.state(followed) : "not read");
            case "own-manager":
                return beans + " / the application's own instance=" + ((manager == OwnManager.made) ? "yes" : "no") + " / "
                        + Callbacks.state(manager) + " / container factory manager=" + same;
            case "deliver":
                Callbacks.LOG.clear();
                TransactionStatus status = manager.getTransaction(new DefaultTransactionDefinition());
                Callbacks.log("body");
                manager.commit(status);
                return beans + " / producer factory="
                        + ((manager.getProducerFactory() == OwnProducerFactory.FACTORY) ? "the application's" : "another")
                        + " / one transaction: " + Callbacks.trace() + " / completed=" + status.isCompleted();
            default:
                return beans + " / type=" + manager.getClass().getName() + " / " + Callbacks.state(manager);
        }
    }
}
