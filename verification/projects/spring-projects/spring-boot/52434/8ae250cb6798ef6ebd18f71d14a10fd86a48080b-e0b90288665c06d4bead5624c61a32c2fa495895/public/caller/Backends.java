import org.springframework.boot.logging.LoggingSystem;
import org.springframework.boot.logging.log4j2.Log4J2LoggingSystem;
import org.springframework.boot.logging.logback.LogbackLoggingSystem;

/**
 * One logging system on the class path of its own backend (EW-1 and EW-3 of the brief), shared byte for byte by the
 * U16 and U18 callers. It names Spring Boot's own types alone, so one source compiles where a single backend is present.
 */
public final class Backends {
    private Backends() {
    }

    static LoggingSystem logback(ClassLoader loader) {
        return new LogbackLoggingSystem(loader);
    }

    /** Log4J2LoggingSystem's constructor is package-private. Its public factory is the way in, and gives null without Log4j Core. */
    static LoggingSystem log4j2(ClassLoader loader) {
        LoggingSystem system = new Log4J2LoggingSystem.Factory().getLoggingSystem(loader);
        if (system == null) {
            throw new IllegalStateException("precondition: no Log4j Core provider on this class path");
        }
        return system;
    }

    static LoggingSystem of(String backend, ClassLoader loader) {
        return switch (backend) {
            case "logback" -> logback(loader);
            case "log4j2" -> log4j2(loader);
            default -> throw new IllegalArgumentException(backend);
        };
    }

    /** Stop the backend's context. Callers reach this after the last observation of a history. */
    static void stop(LoggingSystem system) {
        system.getShutdownHandler().run();
    }
}
