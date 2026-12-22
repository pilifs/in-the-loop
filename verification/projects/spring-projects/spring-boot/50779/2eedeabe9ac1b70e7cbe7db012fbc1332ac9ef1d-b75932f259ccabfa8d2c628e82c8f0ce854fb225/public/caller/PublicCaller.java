import java.util.logging.Handler;

import org.springframework.boot.logging.LoggingSystem;

public class PublicCaller {
    /**
     * The application's own installation call. It is made by name because each backend's class path holds its own
     * bridge and not the other's: SLF4JBridgeHandler.install() and Log4jBridgeHandler.install(false, null, true).
     */
    static void install(String backend) throws ReflectiveOperationException {
        if (backend.equals("logback")) {
            Class.forName("org.slf4j.bridge.SLF4JBridgeHandler").getMethod("install").invoke(null);
        }
        else {
            Class.forName("org.apache.logging.log4j.jul.Log4jBridgeHandler")
                .getMethod("install", boolean.class, String.class, boolean.class)
                .invoke(null, false, null, true);
        }
    }

    /** One history on one new logging system. Every step reads the root's handlers by count, class and identity. */
    public static String observe(String[] args) throws Exception {
        String backend = args[0];
        ClassLoader loader = PublicCaller.class.getClassLoader();
        try (JulState jul = JulState.capture()) {
            LoggingSystem system = Backends.of(backend, loader);
            try {
                jul.emptyRoot();
                StringBuilder out = new StringBuilder(jul.step("empty", "found"));
                switch (args[1]) {
                    case "application-first" -> {
                        install(backend);
                        out.append(" / ").append(jul.step("install", "app"));
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                    }
                    case "boot-first" -> {
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        install(backend);
                        out.append(" / ").append(jul.step("install", "app"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                    }
                    case "boot-alone" -> {
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                    }
                    case "replaced" -> {
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        Handler[] installed = jul.root().getHandlers();
                        if (installed.length != 1) {
                            throw new IllegalStateException("precondition: Boot left " + installed.length + " handlers, not its one bridge");
                        }
                        jul.root().removeHandler(installed[0]);
                        install(backend);
                        out.append(" / ").append(jul.step("replace", "replacement"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                    }
                    case "second-lifecycle" -> {
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                        install(backend);
                        out.append(" / ").append(jul.step("install", "app"));
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize2", "boot2"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp2", "late"));
                    }
                    case "other-instance" -> {
                        system.beforeInitialize();
                        out.append(" / ").append(jul.step("beforeInitialize", "boot"));
                        Backends.of(backend, loader).cleanUp();
                        out.append(" / ").append(jul.step("cleanUpByOther", "late"));
                        system.cleanUp();
                        out.append(" / ").append(jul.step("cleanUp", "late"));
                    }
                    default -> throw new IllegalArgumentException(args[1]);
                }
                return out.toString();
            }
            finally {
                Backends.stop(system);
            }
        }
    }
}
