import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.springframework.batch.core.repository.JobRepository;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.batch.mongodb.autoconfigure.BatchDataMongoAutoConfiguration;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.transaction.autoconfigure.TransactionManagerCustomizationAutoConfiguration;
import org.springframework.boot.transaction.autoconfigure.TransactionManagerCustomizer;
import org.springframework.core.Ordered;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;
import org.springframework.data.mongodb.core.MongoExceptionTranslator;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.support.AbstractPlatformTransactionManager;

/**
 * U28: what the application's own transaction manager customizers see of the MongoDB manager that Boot builds for
 * Spring Batch and never registers as a bean. Customizer B is registered before customizer A in every history.
 */
public class PublicCaller {
    /** The object each customizer call received, in call order. */
    static final List<Object> RECEIVERS = new ArrayList<>();

    /** A customizer for MongoDB managers: it records its label and its receiver, then sets its timeout. */
    public static final class MongoCustomizer implements TransactionManagerCustomizer<MongoTransactionManager>, Ordered {
        private final String label;

        private final int order;

        private final int timeout;

        public MongoCustomizer(String label, int order, int timeout) {
            this.label = label;
            this.order = order;
            this.timeout = timeout;
        }

        @Override
        public int getOrder() {
            return this.order;
        }

        @Override
        public void customize(MongoTransactionManager manager) {
            Callbacks.log(this.label);
            RECEIVERS.add(manager);
            manager.setDefaultTimeout(this.timeout);
        }
    }

    /** U28.6: a customizer for JDBC managers, which no MongoDB manager is. It is first in order. */
    public static final class JdbcCustomizer implements TransactionManagerCustomizer<JdbcTransactionManager>, Ordered {
        @Override
        public int getOrder() {
            return 1;
        }

        @Override
        public void customize(JdbcTransactionManager manager) {
            Callbacks.log("C");
            RECEIVERS.add(manager);
        }
    }

    /** U28.6: a customizer for the common base class of the managers. It is last of the ordered ones and sets nothing. */
    public static final class AnyCustomizer implements TransactionManagerCustomizer<AbstractPlatformTransactionManager>, Ordered {
        @Override
        public int getOrder() {
            return 30;
        }

        @Override
        public void customize(AbstractPlatformTransactionManager manager) {
            Callbacks.log("D");
            RECEIVERS.add(manager);
        }
    }

    public static String observe(String[] args) {
        String history = args[0];
        MongoDatabaseFactory factory = Doubles.of(MongoDatabaseFactory.class, "F",
                (self, method, arguments) -> method.getName().equals("getExceptionTranslator")
                        ? MongoExceptionTranslator.DEFAULT_EXCEPTION_TRANSLATOR : Doubles.UNSET);
        MongoCustomizer a = new MongoCustomizer("A", 10, 11);
        MongoCustomizer b = new MongoCustomizer("B", history.equals("reversed") ? 5 : 20, 29);
        Callbacks.Listener listener = new Callbacks.Listener("L", 0);
        MongoTransactionManager own = new MongoTransactionManager(factory);
        own.setDefaultTimeout(47);
        ApplicationContextRunner runner = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(BatchDataMongoAutoConfiguration.class,
                    TransactionManagerCustomizationAutoConfiguration.class))
            .withBean("mongoDatabaseFactory", MongoDatabaseFactory.class, () -> factory)
            .withBean("customizerB", MongoCustomizer.class, () -> b)
            .withBean("customizerA", MongoCustomizer.class, () -> a);
        switch (history) {
            case "ordered", "reversed" -> {
            }
            case "own-manager" -> runner = runner.withBean("ordersTransactionManager", MongoTransactionManager.class, () -> own);
            case "listener" -> runner = runner.withBean("listenerL", Callbacks.Listener.class, () -> listener);
            case "property" -> runner = runner.withPropertyValues("spring.transaction.default-timeout=17s");
            case "types" -> runner = runner.withBean("customizerC", JdbcCustomizer.class, JdbcCustomizer::new)
                .withBean("customizerD", AnyCustomizer.class, AnyCustomizer::new);
            default -> throw new IllegalArgumentException(history);
        }
        String[] result = new String[1];
        runner.run((context) -> result[0] = (context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : read(context, factory, own));
        return result[0];
    }

    private static String read(AssertableApplicationContext context, MongoDatabaseFactory factory, MongoTransactionManager own) {
        String[] names = context.getBeanNamesForType(MongoTransactionManager.class);
        StringBuilder out = new StringBuilder("JobRepository beans=" + context.getBeanNamesForType(JobRepository.class).length
                + " / MongoTransactionManager beans=" + names.length + " " + Arrays.toString(names));
        if (names.length == 1) {
            MongoTransactionManager bean = context.getBean(MongoTransactionManager.class);
            out.append(" / the application's own instance=").append((bean == own) ? "yes" : "no").append(" / ")
                .append(Callbacks.state(bean));
        }
        out.append(" / customizer calls=").append(Callbacks.trace());
        if (RECEIVERS.isEmpty()) {
            return out.append(" / no receiver").toString();
        }
        Object first = RECEIVERS.get(0);
        long others = RECEIVERS.stream().filter((receiver) -> receiver != first).count();
        out.append(" / receivers=").append((others == 0) ? "one object" : (others + 1) + " or more objects");
        out.append(" / receiver is the application's own instance=").append((first == own) ? "yes" : "no");
        if (first instanceof MongoTransactionManager manager) {
            out.append(" / type=").append(manager.getClass().getName()).append(" / database factory=")
                .append((manager.getDatabaseFactory() == factory) ? "F" : "another").append(" / ").append(Callbacks.state(manager));
        }
        return out.toString();
    }
}
