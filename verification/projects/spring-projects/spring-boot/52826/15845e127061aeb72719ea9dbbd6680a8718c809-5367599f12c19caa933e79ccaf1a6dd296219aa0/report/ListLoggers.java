import java.util.logging.Logger;

import org.springframework.boot.logging.LoggingInitializationContext;
import org.springframework.boot.logging.java.JavaLoggingSystem;

public class ListLoggers {
    public static void main(String[] args) {
        JavaLoggingSystem system = new JavaLoggingSystem(ListLoggers.class.getClassLoader());
        system.beforeInitialize();
        system.initialize(new LoggingInitializationContext(null), null, null);
        Logger.getLogger("com.example.Unused");    // nobody keeps this logger
        System.gc();
        System.out.println(system.getLoggerConfigurations());
    }
}
