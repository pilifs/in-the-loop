import java.util.ArrayList;
import java.util.Collection;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.core.Ordered;
import org.springframework.transaction.TransactionExecution;
import org.springframework.transaction.TransactionExecutionListener;
import org.springframework.transaction.support.AbstractPlatformTransactionManager;

/**
 * The callback recorder of the brief (EW-1): one ordered log for a history, and transaction listeners that are told
 * apart by object identity. It uses Spring Framework's transaction interfaces and nothing of Spring Boot.
 */
public final class Callbacks {
    private Callbacks() {
    }

    /** Every listener, customizer and double of one history appends here, in the order the calls arrive. */
    static final List<String> LOG = new ArrayList<>();

    /** The label of each listener this history made, keyed by the object itself. */
    static final Map<Object, String> KNOWN = new IdentityHashMap<>();

    static void log(String entry) {
        LOG.add(entry);
    }

    /** The log in order, or the word none. */
    static String trace() {
        return LOG.isEmpty() ? "none" : String.join(", ", LOG);
    }

    /** A transaction listener with a label and a declared order. It records every callback it receives. */
    public static final class Listener implements TransactionExecutionListener, Ordered {
        private final String label;

        private final int order;

        public Listener(String label, int order) {
            this.label = label;
            this.order = order;
            KNOWN.put(this, label);
        }

        @Override
        public int getOrder() {
            return this.order;
        }

        @Override
        public void beforeBegin(TransactionExecution transaction) {
            log(this.label + ".beforeBegin");
        }

        @Override
        public void afterBegin(TransactionExecution transaction, Throwable beginFailure) {
            log(this.label + ".afterBegin" + failed(beginFailure));
        }

        @Override
        public void beforeCommit(TransactionExecution transaction) {
            log(this.label + ".beforeCommit");
        }

        @Override
        public void afterCommit(TransactionExecution transaction, Throwable commitFailure) {
            log(this.label + ".afterCommit" + failed(commitFailure));
        }

        @Override
        public void beforeRollback(TransactionExecution transaction) {
            log(this.label + ".beforeRollback");
        }

        @Override
        public void afterRollback(TransactionExecution transaction, Throwable rollbackFailure) {
            log(this.label + ".afterRollback" + failed(rollbackFailure));
        }

        private static String failed(Throwable failure) {
            return (failure != null) ? "(failed: " + failure.getClass().getName() + ")" : "";
        }
    }

    /**
     * The listeners a manager holds, in iteration order: a listener of this history by its label, found by identity, and
     * any other object by its class. A listener held twice is listed twice.
     */
    static String names(Collection<TransactionExecutionListener> listeners) {
        List<String> names = new ArrayList<>();
        for (TransactionExecutionListener listener : listeners) {
            String label = KNOWN.get(listener);
            names.add((label != null) ? label : "?" + listener.getClass().getName());
        }
        return names.toString();
    }

    /** The two settings every row reads from a manager: its default timeout in seconds and its listeners in order. */
    static String state(AbstractPlatformTransactionManager manager) {
        return "timeout=" + manager.getDefaultTimeout() + " / listeners=" + names(manager.getTransactionExecutionListeners());
    }
}
