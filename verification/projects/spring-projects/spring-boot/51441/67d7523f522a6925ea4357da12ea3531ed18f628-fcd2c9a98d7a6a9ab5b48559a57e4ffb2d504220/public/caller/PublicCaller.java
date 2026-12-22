import java.util.ArrayList;
import java.util.Hashtable;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import javax.naming.directory.DirContext;

import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.ldap.health.LdapHealthIndicator;
import org.springframework.ldap.core.ContextExecutor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapTemplate;

/**
 * Spring Boot #51441: LDAP health when the directory context reports no protocol version.
 *
 * Each history passes a provider double to {@code new LdapHealthIndicator(operations)} and calls {@code health()}. A
 * result is printed as its status and its details separately, and the calls the double received are printed in the
 * order they arrived. No directory server takes part.
 */
public class PublicCaller {

    /** What the double's read does with the executor the indicator hands it. */
    interface Read {
        Object with(ContextExecutor<?> executor) throws Exception;
    }

    public static String observe(String[] args) throws Exception {
        List<String> calls = new ArrayList<>();
        switch (args[0]) {
            case "null":
                return once(operations(calls, (executor) -> null), calls);
            case "version 3":
                return once(operations(calls, (executor) -> "3"), calls);
            case "communication failure":
                return once(operations(calls, (executor) -> {
                    throw new org.springframework.ldap.CommunicationException(new javax.naming.CommunicationException("Connection failed"));
                }), calls);
            case "environment twice": {
                List<Hashtable<String, Object>> environments = new ArrayList<>();
                environments.add(environment("3"));
                environments.add(environment(null));
                DirContext context = context(calls, environments);
                LdapHealthIndicator indicator = new LdapHealthIndicator(operations(calls, (executor) -> executor.executeWithContext(context)));
                String first = read(indicator.health(), calls);
                String second = read(indicator.health(), calls);
                return "first call: " + first + " | second call: " + second;
            }
            case "template without version": {
                List<Hashtable<String, Object>> environments = new ArrayList<>();
                environments.add(environment(null));
                return once(new LdapTemplate(source(calls, context(calls, environments))), calls);
            }
            case "template naming failure":
                return once(new LdapTemplate(source(calls, context(calls, new ArrayList<>()))), calls);
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    private static String once(LdapOperations operations, List<String> calls) {
        return read(new LdapHealthIndicator(operations).health(), calls);
    }

    /** Status and details apart, then the provider calls since the last reading. */
    private static String read(Health health, List<String> calls) {
        TreeMap<String, String> details = new TreeMap<>();
        for (Map.Entry<String, Object> detail : health.getDetails().entrySet()) {
            details.put(Recorder.text(detail.getKey()), Recorder.scalar(detail.getValue()));
        }
        String text = "status " + health.getStatus().getCode() + "; details " + details + "; version key "
                + (health.getDetails().containsKey("version") ? "present" : "absent") + "; provider calls " + calls;
        calls.clear();
        return text;
    }

    private static Hashtable<String, Object> environment(String version) {
        Hashtable<String, Object> environment = new Hashtable<>();
        environment.put("java.naming.provider.url", "ldap://directory.invalid:389");
        if (version != null) {
            environment.put("java.naming.ldap.version", version);
        }
        return environment;
    }

    /** An {@code LdapOperations} double: every read-only execution is recorded and answered by {@code read}. */
    private static LdapOperations operations(List<String> calls, Read read) {
        return Doubles.of(LdapOperations.class, "operations", (self, method, arguments) -> {
            calls.add("operations." + method.getName());
            if (method.getName().equals("executeReadOnly")) {
                return read.with((ContextExecutor<?>) arguments[0]);
            }
            return Doubles.UNSET;
        });
    }

    /** A context source double that hands out one directory context for reading. */
    private static ContextSource source(List<String> calls, DirContext context) {
        return Doubles.of(ContextSource.class, "source", (self, method, arguments) -> {
            calls.add("source." + method.getName());
            return method.getName().equals("getReadOnlyContext") ? context : Doubles.UNSET;
        });
    }

    /**
     * A directory context double. Each {@code getEnvironment()} takes the next environment of the list; with none left
     * it fails as JNDI does when the connection is lost.
     */
    private static DirContext context(List<String> calls, List<Hashtable<String, Object>> environments) {
        return Doubles.of(DirContext.class, "context", (self, method, arguments) -> {
            calls.add("context." + method.getName());
            if (method.getName().equals("getEnvironment")) {
                if (environments.isEmpty()) {
                    throw new javax.naming.CommunicationException("Connection failed");
                }
                return environments.remove(0);
            }
            return Doubles.UNSET;
        });
    }
}
