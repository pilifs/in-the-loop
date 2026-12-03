import java.io.File;
import java.io.InputStream;
import java.net.*;
import java.nio.file.Path;
import java.util.*;
import org.springframework.boot.configurationmetadata.*;

public class PublicCaller {
    static final String FILE = "META-INF/spring-configuration-metadata.json";

    public static String observe(String[] args) throws Exception {
        String mode = args[0];
        List<URL> modules = new ArrayList<>();
        Map<URI, String> origins = new HashMap<>();
        for (String entry : System.getProperty("java.class.path").split(File.pathSeparator)) {
            Path p = Path.of(entry);
            for (String m : List.of("mongodb", "data-mongodb", "hazelcast", "r2dbc")) {
                if (p.getFileName().toString().startsWith("spring-boot-" + m + "-4.") &&
                    (!m.equals("data-mongodb") || mode.equals("both"))) {
                    modules.add(p.toUri().toURL());
                    origins.put(p.toUri(), m);
                }
            }
        }
        if (modules.size() != (mode.equals("both") ? 4 : 3)) throw new IllegalStateException("resource classpath");
        List<String> values = new ArrayList<>();
        // A fresh loader without a parent keeps the optional data module physically out of the lookup.
        try (URLClassLoader loader = new URLClassLoader(modules.toArray(URL[]::new), null)) {
            for (URL u : Collections.list(loader.getResources(FILE))) {
                var origin = origins.get(((JarURLConnection) u.openConnection()).getJarFileURL().toURI());
                if (origin == null) throw new IllegalStateException("resource origin");
                try (InputStream stream = u.openStream()) {
                    var properties = ConfigurationMetadataRepositoryJsonBuilder.create(stream).build().getAllProperties();
                    for (String key : switch (mode) {
                        case "extra" -> List.of("management.health.hazelcast.enabled", "management.health.r2dbc.enabled");
                        case "control" -> List.of("management.metrics.mongo.command.enabled");
                        default -> List.of("management.health.mongodb.enabled", "management.health.mongo.enabled");
                    }) {
                        var prop = properties.get(key);
                        if (prop == null) continue;
                        String replacement = prop.getDeprecation() == null ? null : prop.getDeprecation().getReplacement();
                        values.add(origin + "|" + key + "|" + prop.getType() + "|" + prop.getDefaultValue() + "|" + replacement);
                    }
                }
            }
        }
        Collections.sort(values);
        return values.toString();
    }
}
