import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.jar.JarFile;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import org.springframework.boot.Banner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.configurationmetadata.ConfigurationMetadataProperty;
import org.springframework.boot.configurationmetadata.ConfigurationMetadataRepositoryJsonBuilder;
import org.springframework.boot.context.properties.bind.BindResult;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.liquibase.autoconfigure.LiquibaseProperties;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

/**
 * Spring Boot #52810: a deprecated Liquibase label list under the properties migrator.
 *
 * Each history that starts an application starts one, from an empty configuration class, without a web server and
 * without auto-configuration. The migrator is on the class path and registers itself. What a history supplies are
 * default properties, command-line arguments or a variable of this JVM. The environment is read after the start, and
 * presence is recorded before a value is. No database is opened and Liquibase does not run.
 */
public class PublicCaller {

    static final String LEGACY = "spring.liquibase.labels";

    static final String CURRENT = "spring.liquibase.label-filter";

    static final String METADATA = "META-INF/spring-configuration-metadata.json";

    static final String DEFAULTS = "defaultProperties";

    @Configuration(proxyBeanMethods = false)
    static class Empty {

    }

    /** Reads something of a started application. */
    interface Reading {

        String of(ConfigurableEnvironment environment);

    }

    private static String started(Map<String, Object> defaults, Reading reading, String... arguments) {
        SpringApplication application = new SpringApplication(Empty.class);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setBannerMode(Banner.Mode.OFF);
        if (!defaults.isEmpty()) {
            application.setDefaultProperties(defaults);
        }
        try (ConfigurableApplicationContext context = application.run(arguments)) {
            return reading.of(context.getEnvironment());
        }
    }

    /** The replacement in the environment, the list a binder makes of it, and where a migrated value stands. */
    private static String replacement(ConfigurableEnvironment environment, String migratedFrom) {
        BindResult<List<String>> bound = Binder.get(environment).bind(CURRENT, Bindable.listOf(String.class));
        List<String> sources = new ArrayList<>();
        environment.getPropertySources().forEach((source) -> sources.add(source.getName()));
        String migrated = "migrate-" + migratedFrom;
        return "label-filter is " + environment.getProperty(CURRENT) + "; the binder gives "
                + (bound.isBound() ? bound.get().size() + " items " + bound.get() : "nothing bound") + "; sources " + sources
                + "; " + held(environment, migrated, CURRENT);
    }

    private static String held(ConfigurableEnvironment environment, String name, String key) {
        PropertySource<?> source = environment.getPropertySources().get(name);
        return name + ((source == null) ? " is absent"
                : " holds " + (source.containsProperty(key) ? key + "=" + source.getProperty(key) : "no " + key));
    }

    /** The built JAR of a module on this JVM's class path. */
    private static Path jar(String module) {
        List<Path> found = new ArrayList<>();
        for (String entry : System.getProperty("java.class.path").split(File.pathSeparator)) {
            Path path = Path.of(entry);
            if (path.getFileName().toString().matches("spring-boot-" + module + "-\\d.*\\.jar")) {
                found.add(path);
            }
        }
        if (found.size() != 1) {
            throw new IllegalStateException(module + " is on the class path " + found.size() + " times");
        }
        return found.get(0);
    }

    private static List<JsonNode> packaged(JarFile jar) throws IOException {
        try (InputStream stream = jar.getInputStream(jar.getEntry(METADATA))) {
            List<JsonNode> properties = new ArrayList<>();
            JsonMapper.shared().readTree(stream).path("properties").forEach(properties::add);
            return properties;
        }
    }

    private static String type(JsonNode property) {
        return property.has("type") ? property.path("type").asString() : "no type";
    }

    private static String named(JsonNode property) {
        return property.path("name").asString();
    }

    private static String replacedBy(JsonNode property) {
        return property.path("deprecation").path("replacement").asString();
    }

    private static String liquibaseMetadata() throws IOException {
        List<String> found = new ArrayList<>();
        try (JarFile jar = new JarFile(jar("liquibase").toFile())) {
            for (JsonNode property : packaged(jar)) {
                if (named(property).equals(LEGACY)) {
                    found.add("labels has " + type(property) + " and is replaced by " + replacedBy(property));
                }
                else if (named(property).equals(CURRENT)) {
                    found.add("label-filter has " + type(property));
                }
            }
        }
        found.sort(null);
        return "in the Liquibase JAR " + String.join(", ", found);
    }

    /** The 30 changed keys, each looked for in every one of the eight JARs, by a JSON parser and by the migrator's reader. */
    private static String packagedTypes() throws IOException {
        List<String> modules = List.of(ChangedKeys.ALL).stream().map((row) -> row[0]).distinct().toList();
        Map<String, List<String>> found = new LinkedHashMap<>();
        for (String[] row : ChangedKeys.ALL) {
            found.put(row[1], new ArrayList<>());
        }
        int typed = 0;
        int agreed = 0;
        for (String module : modules) {
            try (JarFile jar = new JarFile(jar(module).toFile());
                    InputStream stream = jar.getInputStream(jar.getEntry(METADATA))) {
                Map<String, ConfigurationMetadataProperty> read = ConfigurationMetadataRepositoryJsonBuilder.create(stream)
                    .build()
                    .getAllProperties();
                for (JsonNode property : packaged(jar)) {
                    List<String> places = found.get(named(property));
                    if (places == null) {
                        continue;
                    }
                    places.add(module + " " + named(property) + " : " + type(property) + " > " + replacedBy(property));
                    typed += property.has("type") ? 1 : 0;
                    ConfigurationMetadataProperty same = read.get(named(property));
                    agreed += Objects.equals(same.getType(), property.has("type") ? type(property) : null)
                            && same.getDeprecation().getReplacement().equals(replacedBy(property)) ? 1 : 0;
                }
            }
        }
        long once = found.values().stream().filter((places) -> places.size() == 1).count();
        List<String> lines = new ArrayList<>();
        found.values().forEach(lines::addAll);
        return found.size() + " keys, " + once + " of them packaged once in the " + modules.size() + " JARs, " + typed
                + " with a type; the metadata reader agrees on " + agreed + ": " + String.join("; ", lines);
    }

    /** The packaged type of each replacement key, in whichever Boot JAR of the class path defines it, by a JSON parser and by the migrator's reader. */
    private static String replacementTypes() throws IOException {
        Map<String, List<String>> found = new TreeMap<>();
        for (String[] row : ChangedKeys.ALL) {
            found.put(row[2], new ArrayList<>());
        }
        for (String entry : System.getProperty("java.class.path").split(File.pathSeparator)) {
            String file = Path.of(entry).getFileName().toString();
            if (!file.matches("spring-boot-.*\\.jar")) {
                continue;
            }
            try (JarFile jar = new JarFile(entry)) {
                if (jar.getEntry(METADATA) == null) {
                    continue;
                }
                Map<String, ConfigurationMetadataProperty> read;
                try (InputStream stream = jar.getInputStream(jar.getEntry(METADATA))) {
                    read = ConfigurationMetadataRepositoryJsonBuilder.create(stream).build().getAllProperties();
                }
                for (JsonNode property : packaged(jar)) {
                    if (found.containsKey(named(property))) {
                        if (!type(property).equals(Objects.requireNonNullElse(read.get(named(property)).getType(), "no type"))) {
                            throw new IllegalStateException("the metadata reader gives " + named(property) + " another type");
                        }
                        found.get(named(property)).add(named(property) + " : " + type(property) + " in " + file.replaceFirst("-\\d.*", ""));
                    }
                }
            }
        }
        long once = found.values().stream().filter((places) -> places.size() == 1).count();
        List<String> lines = new ArrayList<>();
        found.values().forEach(lines::addAll);
        return found.size() + " replacement keys, " + once + " of them packaged once on the class path: " + String.join("; ", lines);
    }

    /** One application that sets all 30 changed keys. Keys with one replacement in common get one value. */
    private static String everyKey() {
        Map<String, String> expected = new TreeMap<>();
        for (String[] row : ChangedKeys.ALL) {
            expected.put(row[2], null);
        }
        int next = 0;
        for (Map.Entry<String, String> entry : expected.entrySet()) {
            entry.setValue("v%02d".formatted(++next));
        }
        Map<String, Object> defaults = new LinkedHashMap<>();
        for (String[] row : ChangedKeys.ALL) {
            defaults.put(row[1], expected.get(row[2]));
        }
        return started(defaults, (environment) -> {
            Map<String, String> resolved = new TreeMap<>();
            Map<String, String> migrated = new TreeMap<>();
            PropertySource<?> source = environment.getPropertySources().get("migrate-" + DEFAULTS);
            for (String key : expected.keySet()) {
                if (environment.getProperty(key) != null) {
                    resolved.put(key, environment.getProperty(key));
                }
                if (source != null && source.containsProperty(key)) {
                    migrated.put(key, String.valueOf(source.getProperty(key)));
                }
            }
            return defaults.size() + " old keys set; migrate-" + DEFAULTS + ((source == null) ? " is absent" : " is present") + "; "
                    + resolved.size() + " of " + expected.size() + " replacements resolve"
                    + (resolved.equals(migrated) ? "" : ", not all from the migrated source")
                    + (resolved.isEmpty() ? "" : ": " + resolved);
        });
    }

    /** Starts an application and returns the reading with what the migrator reported on the console, level first. */
    private static String withReport(Map<String, Object> defaults, Reading reading) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        PrintStream out = System.out;
        PrintStream err = System.err;
        String answer;
        try (PrintStream console = new PrintStream(bytes, true, StandardCharsets.UTF_8)) {
            System.setOut(console);
            System.setErr(console);
            answer = started(defaults, reading);
        }
        finally {
            System.setOut(out);
            System.setErr(err);
        }
        List<String> report = new ArrayList<>();
        for (String line : bytes.toString(StandardCharsets.UTF_8).lines().map(String::strip).toList()) {
            if (line.contains("PropertiesMigrationListener")) {
                report.add(line.contains(" SEVERE ") ? "SEVERE" : line.contains(" WARNING ") ? "WARNING" : line);
            }
            else if (line.startsWith("Property source '") || line.startsWith("Key: ") || line.startsWith("Line: ")
                    || line.startsWith("Reason: ") || line.startsWith("Replacement: ")) {
                report.add(line);
            }
        }
        return answer + "; the migrator reports " + (report.isEmpty() ? "nothing" : String.join(" | ", report));
    }

    public static String observe(String[] args) throws Exception {
        switch (args[0]) {
            case "metadata and legacy key":
                return liquibaseMetadata() + "; " + started(Map.of(LEGACY, args[1]), (environment) -> replacement(environment, DEFAULTS));
            case "legacy key":
                return started(Map.of(LEGACY, args[1]), (environment) -> replacement(environment, DEFAULTS));
            case "current key":
                return started(Map.of(CURRENT, args[1]), (environment) -> replacement(environment, DEFAULTS));
            case "legacy key and command line":
                return started(Map.of(LEGACY, args[1]), (environment) -> replacement(environment, DEFAULTS),
                        "--" + CURRENT + "=" + args[2]);
            case "both keys in one map":
                return started(Map.of(LEGACY, args[1], CURRENT, args[2]), (environment) -> replacement(environment, DEFAULTS) + "; "
                        + held(environment, DEFAULTS, CURRENT) + "; " + held(environment, DEFAULTS, LEGACY));
            case "packaged types":
                return packagedTypes();
            case "replacement types":
                return replacementTypes();
            case "every changed key":
                return everyKey();
            case "report":
                return withReport(Map.of(LEGACY, args[1]), (environment) -> "label-filter is " + environment.getProperty(CURRENT));
            case "indexed list":
                return withReport(Map.of(LEGACY + "[0]", args[1], LEGACY + "[1]", args[2]),
                        (environment) -> "the binder reads " + Binder.get(environment).bind(LEGACY, Bindable.listOf(String.class)).get()
                                + " under the old key; " + replacement(environment, DEFAULTS));
            case "environment variable":
                return "SPRING_LIQUIBASE_LABELS=" + System.getenv("SPRING_LIQUIBASE_LABELS") + "; "
                        + started(Map.of(), (environment) -> replacement(environment, "systemEnvironment"));
            case "LiquibaseProperties":
                return started(Map.of(LEGACY, args[1]), (environment) -> "getLabelFilter() is "
                        + Binder.get(environment).bindOrCreate("spring.liquibase", LiquibaseProperties.class).getLabelFilter());
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
