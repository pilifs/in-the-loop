import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class Providers {
    private static String origin(Class<?> cls) throws Exception {
        return Path.of(cls.getProtectionDomain().getCodeSource().getLocation().toURI()).getFileName().toString();
    }

    public static void main(String[] args) throws Exception {
        String name = "org.apache.spark.sql.sources.DataSourceRegister";
        String resource = "META-INF/services/" + name;
        try (URLClassLoader loader = new URLClassLoader(new URL[]{Path.of(args[0]).toUri().toURL()}, ClassLoader.getPlatformClassLoader())) {
            Thread.currentThread().setContextClassLoader(loader);
            List<URL> resources = Collections.list(loader.getResources(resource));
            if (resources.size() != 1) throw new IllegalStateException("expected one bundled service descriptor: " + resources);
            Class<?> api = Class.forName(name, false, loader);
            System.out.println("interface\t" + origin(api));
            Set<String> advertised = new LinkedHashSet<>();
            try (var stream = resources.get(0).openStream()) {
                for (String line : new String(stream.readAllBytes(), StandardCharsets.UTF_8).split("\\R")) {
                    String provider = line.split("#", -1)[0].trim();
                    if (!provider.isEmpty()) advertised.add(provider);
                }
            }
            for (String provider : advertised) System.out.println("declared\t" + provider);
            try {
                var providers = ServiceLoader.load(api, loader).stream().iterator();
                while (providers.hasNext()) {
                    Class<?> type = providers.next().type();
                    System.out.println("enumerated\t" + type.getName() + "\t" + origin(type));
                }
            } catch (ServiceConfigurationError | LinkageError e) {
                System.out.println("enumeration-stop\t" + e.getClass().getName() + "\t" + e.getMessage());
            }
            for (int i = 1; i < args.length; i++) {
                String target = args[i];
                if (!advertised.contains(target)) {
                    System.out.println("selected\t" + target + "\tabsent");
                    continue;
                }
                try {
                    Class<?> type = Class.forName(target, true, loader).asSubclass(api);
                    Object instance = type.getConstructor().newInstance();
                    System.out.println("selected\t" + target + "\t" + api.getMethod("shortName").invoke(instance) + "\t" + origin(type));
                } catch (ReflectiveOperationException | LinkageError e) {
                    System.out.println("selection-stop\t" + target + "\t" + e.getClass().getName() + "\t" + e.getMessage());
                }
            }
        }
    }
}
