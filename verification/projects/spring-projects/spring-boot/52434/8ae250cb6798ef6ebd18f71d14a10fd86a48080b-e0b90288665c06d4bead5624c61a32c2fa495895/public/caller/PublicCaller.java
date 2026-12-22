import java.util.List;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;

import org.springframework.boot.logging.LogLevel;
import org.springframework.boot.logging.LoggerConfiguration;
import org.springframework.boot.logging.LoggingInitializationContext;
import org.springframework.boot.logging.LoggingSystem;
import org.springframework.core.env.StandardEnvironment;

public class PublicCaller {
    /** A lookup's answer as (name, configured level, effective level), or null. */
    static String record(LoggerConfiguration found) {
        return (found == null) ? "null"
                : "(" + found.getName() + ", " + found.getConfiguredLevel() + ", " + found.getEffectiveLevel() + ")";
    }

    /** The one entry of the ordered list that has this name, or how many there are when it is not one. */
    static String entry(List<LoggerConfiguration> all, String name) {
        List<LoggerConfiguration> named = all.stream().filter((row) -> row != null && name.equals(row.getName())).toList();
        return (named.size() == 1) ? record(named.get(0)) : "entries:" + named.size();
    }

    /** The individual record by Boot's root name, then the first record of the ordered list. */
    static String views(LoggingSystem system) {
        String single = record(system.getLoggerConfiguration("ROOT"));
        return "single=" + single + " / first=" + record(system.getLoggerConfigurations().get(0));
    }

    static String history(LoggingSystem system, ClassLoader loader, String[] args) {
        switch (args[0]) {
            case "root": {
                if (args.length > 1) {
                    system.setLogLevel("ROOT", LogLevel.valueOf(args[1]));
                }
                return views(system);
            }
            case "named": {
                system.setLogLevel("brief.named", LogLevel.WARN);
                String single = record(system.getLoggerConfiguration("brief.named"));
                return "single=" + single + " / listed=" + entry(system.getLoggerConfigurations(), "brief.named");
            }
            case "child": {
                Logger child = LogManager.getLogger("brief.child");
                if (!LogManager.getContext(loader, false).hasLogger("brief.child")) {
                    throw new IllegalStateException("precondition: the child is not in the context the logging system reads");
                }
                String first = record(system.getLoggerConfiguration("brief.child"));
                system.setLogLevel("ROOT", LogLevel.DEBUG);
                String second = record(system.getLoggerConfiguration("brief.child"));
                // The live child is read after both lookups: it is held throughout, and gives the backend's own answer.
                return "rootInfo=" + first + " / rootDebug=" + second + " / childLevel=" + child.getLevel();
            }
            case "empty-name": {
                return "single=" + record(system.getLoggerConfiguration(""));
            }
            case "every-level": {
                StringBuilder out = new StringBuilder();
                for (LogLevel level : LogLevel.values()) {
                    system.setLogLevel("ROOT", level);
                    String single = record(system.getLoggerConfiguration("ROOT"));
                    out.append(out.isEmpty() ? "" : " ").append(level).append(':').append(single).append('|')
                        .append(record(system.getLoggerConfigurations().get(0)));
                }
                return out.toString();
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    public static String observe(String[] args) {
        ClassLoader loader = PublicCaller.class.getClassLoader();
        try (JulState jul = JulState.capture()) {
            LoggingSystem system = Backends.log4j2(loader);
            try {
                system.beforeInitialize();
                system.initialize(new LoggingInitializationContext(new StandardEnvironment()), null, null);
                return history(system, loader, args);
            }
            finally {
                system.cleanUp();
                Backends.stop(system);
            }
        }
    }
}
