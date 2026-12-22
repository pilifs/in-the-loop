import java.lang.ref.WeakReference;
import java.util.Collections;
import java.util.List;
import java.util.logging.Level;
import java.util.logging.LogManager;
import java.util.logging.Logger;

import org.springframework.boot.logging.LogLevel;
import org.springframework.boot.logging.LoggerConfiguration;
import org.springframework.boot.logging.LoggingInitializationContext;
import org.springframework.boot.logging.LoggingSystem;
import org.springframework.boot.logging.java.JavaLoggingSystem;

public class PublicCaller {
    /** A lookup's answer as (name, configured level, effective level), or null. */
    static String record(LoggerConfiguration found) {
        return (found == null) ? "null"
                : "(" + found.getName() + ", " + found.getConfiguredLevel() + ", " + found.getEffectiveLevel() + ")";
    }

    /** The JDK's own root, read without Spring Boot. */
    static String nativeRoot() {
        return String.valueOf(LogManager.getLogManager().getLogger("").getLevel());
    }

    /** Whether the JDK's registry holds a logger of this name now. The lookup never creates one. */
    static String registered(String name) {
        return (LogManager.getLogManager().getLogger(name) == null) ? "absent" : "present";
    }

    /** The one entry of a list that has this name, or how many there are when it is not one. */
    static String entry(List<LoggerConfiguration> all, String name) {
        List<LoggerConfiguration> named = all.stream().filter((row) -> row != null && name.equals(row.getName())).toList();
        return (named.size() == 1) ? record(named.get(0)) : "entries:" + named.size();
    }

    static String listing(JavaLoggingSystem system, String name) {
        try {
            return "returned " + entry(system.getLoggerConfigurations(), name);
        }
        catch (RuntimeException ex) {
            Throwable cause = ex.getCause();
            return "threw " + ex.getClass().getName() + " cause=" + ((cause == null) ? "null" : cause.getClass().getName());
        }
    }

    static String history(JavaLoggingSystem system, String[] args) throws InterruptedException {
        switch (args[0]) {
            case "root": {
                String before = registered("ROOT");
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.valueOf(args[1]));
                String boot = record(system.getLoggerConfiguration("ROOT"));
                return "literalBefore=" + before + " / boot=" + boot + " / nativeRoot=" + nativeRoot();
            }
            case "empty-name": {
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);
                return "boot=" + record(system.getLoggerConfiguration("")) + " / nativeRoot=" + nativeRoot();
            }
            case "absent": {
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);
                String before = registered("brief.absent");
                String boot = record(system.getLoggerConfiguration("brief.absent"));
                return "before=" + before + " / boot=" + boot + " / after=" + registered("brief.absent");
            }
            case "literal-root": {
                Logger literal = Logger.getLogger("ROOT");
                literal.setLevel(Level.SEVERE);
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);
                String boot = record(system.getLoggerConfiguration("ROOT"));
                // The literal logger is read after the lookup, so it is still held while the lookup runs.
                return "boot=" + boot + " / literal=" + literal.getLevel() + " / nativeRoot=" + nativeRoot();
            }
            case "listed": {
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);
                List<LoggerConfiguration> all = system.getLoggerConfigurations();
                long named = all.stream().filter((row) -> row != null && "ROOT".equals(row.getName())).count();
                return "first=" + record(all.get(0)) + " / namedROOT=" + named + " / nativeRoot=" + nativeRoot();
            }
            case "every-level": {
                StringBuilder out = new StringBuilder();
                for (LogLevel level : LogLevel.values()) {
                    system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, level);
                    out.append(out.isEmpty() ? "" : " ").append(level).append(':')
                        .append(record(system.getLoggerConfiguration("ROOT"))).append('|').append(nativeRoot());
                }
                return out.toString();
            }
            case "reclaimed": {
                system.setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG);
                // A logger nobody holds. This reference does not keep it, and tells when the JVM has reclaimed it.
                WeakReference<Logger> own = new WeakReference<>(Logger.getLogger("brief.transient"));
                for (int i = 0; own.get() != null && i < 50; i++) {
                    System.gc();
                    Thread.sleep(20);
                }
                if (own.get() != null) {
                    throw new IllegalStateException("precondition: the JVM did not reclaim the logger nobody holds");
                }
                // Reading the names does not look a logger up, so it leaves the registry as it is.
                boolean listed = Collections.list(LogManager.getLogManager().getLoggerNames()).contains("brief.transient");
                String first = listing(system, "brief.transient");
                String second = listing(system, "brief.transient");
                return "reclaimed=true nameListed=" + listed + " / list " + first + " / again " + second;
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    public static String observe(String[] args) throws InterruptedException {
        try (JulState jul = JulState.capture()) {
            JavaLoggingSystem system = new JavaLoggingSystem(PublicCaller.class.getClassLoader());
            try {
                system.beforeInitialize();
                system.initialize(new LoggingInitializationContext(null), null, null);
                return history(system, args);
            }
            finally {
                system.getShutdownHandler().run();
                system.cleanUp();
            }
        }
    }
}
