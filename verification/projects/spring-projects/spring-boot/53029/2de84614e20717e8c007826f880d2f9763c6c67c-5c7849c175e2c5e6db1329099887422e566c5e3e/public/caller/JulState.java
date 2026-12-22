import java.io.IOException;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.Properties;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogManager;
import java.util.logging.Logger;

/**
 * The JUL root and the system properties as one history found them, and their return (EW-2 of the brief).
 * The U16 to U19 callers share it byte for byte. It uses the JDK alone, so it compiles on every backend's class path
 * and no class of the module under review decides what is shown.
 */
public final class JulState implements AutoCloseable {
    private final Logger root = LogManager.getLogManager().getLogger("");
    private final Handler[] handlers = root.getHandlers();
    private final Level level = root.getLevel();
    private final Properties system = (Properties) System.getProperties().clone();
    private final Map<Handler, String> names = new IdentityHashMap<>();

    private JulState() {
    }

    /** Read the root before the history touches it. */
    static JulState capture() {
        return new JulState();
    }

    Logger root() {
        return root;
    }

    /** Take every handler off the root: the bridge histories start from an empty list. */
    void emptyRoot() {
        for (Handler handler : root.getHandlers()) {
            root.removeHandler(handler);
        }
    }

    /**
     * The root's handlers now, in their order, as {@code step=count[owner:Class,...]}. A handler seen for the first
     * time is named after {@code owner}. One seen before keeps its first name, so one object reads alike at every
     * step and a new object of the same class does not.
     */
    String step(String step, String owner) {
        Handler[] now = root.getHandlers();
        StringBuilder out = new StringBuilder(step).append('=').append(now.length).append('[');
        for (int i = 0; i < now.length; i++) {
            String name = names.computeIfAbsent(now[i], (handler) -> owner + ":" + handler.getClass().getSimpleName());
            out.append(i == 0 ? "" : ",").append(name);
        }
        return out.append(']').toString();
    }

    /** Put back what was found. Callers reach this after the last observation of a history, also when it failed. */
    @Override
    public void close() {
        try {
            LogManager.getLogManager().readConfiguration();
        }
        catch (IOException ex) {
            throw new IllegalStateException("cleanup: the JDK's own logging configuration could not be read again", ex);
        }
        for (Handler handler : root.getHandlers()) {
            root.removeHandler(handler);
        }
        for (Handler handler : handlers) {
            root.addHandler(handler);
        }
        root.setLevel(level);
        System.setProperties(system);
        Handler[] now = root.getHandlers();
        boolean same = now.length == handlers.length && root.getLevel() == level;
        for (int i = 0; same && i < now.length; i++) {
            same = now[i] == handlers[i];
        }
        if (!same) {
            throw new IllegalStateException("cleanup: the JUL root is not as it was found");
        }
    }
}
