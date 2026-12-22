import java.sql.Connection;
import java.sql.SQLTimeoutException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import javax.sql.DataSource;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.jdbc.autoconfigure.DataSourceTransactionManagerAutoConfiguration;
import org.springframework.boot.test.context.assertj.AssertableApplicationContext;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.support.DefaultTransactionDefinition;

/**
 * U29: which JDBC transaction manager an application gets under the two spellings of the exception translation
 * setting, what it catches when a commit fails, and what the connection was asked to do before it was given back.
 */
public class PublicCaller {
    /** The failure E of the brief: every connection of this history throws this one object from commit(). */
    static final SQLTimeoutException E = new SQLTimeoutException("commit timed out");

    /** Every call that changes a connection, in order. A method whose name starts with get or is is not listed. */
    static final List<String> CALLS = new ArrayList<>();

    /** A data source double: each getConnection() hands out a new connection double with auto-commit on. */
    static DataSource dataSource() {
        return Doubles.of(DataSource.class, "dataSource",
                (self, method, arguments) -> method.getName().equals("getConnection") ? connection() : Doubles.UNSET);
    }

    private static Connection connection() {
        boolean[] autoCommit = { true };
        return Doubles.of(Connection.class, "connection", (self, method, arguments) -> {
            String name = method.getName();
            if (name.equals("getAutoCommit")) {
                return autoCommit[0];
            }
            if (name.startsWith("get") || name.startsWith("is")) {
                return Doubles.UNSET;
            }
            if (name.equals("setAutoCommit")) {
                autoCommit[0] = (Boolean) arguments[0];
                CALLS.add("setAutoCommit(" + arguments[0] + ")");
                return Doubles.UNSET;
            }
            CALLS.add(name);
            if (name.equals("commit")) {
                throw E;
            }
            return Doubles.UNSET;
        });
    }

    public static String observe(String[] args) {
        List<String> settings = Arrays.asList(args);
        DataSource dataSource = dataSource();
        DataSourceTransactionManager own = new DataSourceTransactionManager(dataSource);
        ApplicationContextRunner runner = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(DataSourceTransactionManagerAutoConfiguration.class))
            .withBean("dataSource", DataSource.class, () -> dataSource);
        for (String setting : settings) {
            switch (setting) {
                case "defaults" -> {
                }
                case "persistence=false", "persistence=true" -> runner = runner
                    .withPropertyValues("spring.persistence.exceptiontranslation.enabled=" + setting.substring(12));
                case "dao=false" -> runner = runner.withPropertyValues("spring.dao.exceptiontranslation.enabled=false");
                case "own-manager" -> runner = runner.withBean("ordersTransactionManager", DataSourceTransactionManager.class,
                        () -> own);
                default -> throw new IllegalArgumentException(setting);
            }
        }
        String[] result = new String[1];
        runner.run((context) -> result[0] = (context.getStartupFailure() != null)
                ? Starts.failure(context.getStartupFailure()) : read(context, own, settings.contains("own-manager")));
        return result[0];
    }

    private static String read(AssertableApplicationContext context, DataSourceTransactionManager own, boolean supplied) {
        String[] names = context.getBeanNamesForType(PlatformTransactionManager.class);
        String beans = "PlatformTransactionManager beans=" + names.length + " " + Arrays.toString(names);
        if (names.length != 1) {
            return beans;
        }
        PlatformTransactionManager manager = context.getBean(PlatformTransactionManager.class);
        CALLS.clear();
        TransactionStatus status = manager.getTransaction(new DefaultTransactionDefinition());
        String thrown = "nothing";
        String cause = "none";
        try {
            manager.commit(status);
        }
        catch (RuntimeException ex) {
            thrown = ex.getClass().getName();
            cause = (ex.getCause() == E) ? "E" : String.valueOf(ex.getCause());
        }
        return beans + (supplied ? " / the application's own instance=" + ((manager == own) ? "yes" : "no") : "") + " / class="
                + manager.getClass().getName() + " / commit threw " + thrown + " / cause=" + cause + " / status completed="
                + status.isCompleted() + " / connection calls: " + String.join(", ", CALLS);
    }
}
