import java.io.File;
import java.io.IOException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import org.springframework.boot.configurationprocessor.ConfigurationMetadataAnnotationProcessor;
import org.springframework.boot.context.properties.bind.BindException;
import org.springframework.boot.context.properties.bind.BindHandler;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.bind.UnboundConfigurationPropertiesException;
import org.springframework.boot.context.properties.bind.handler.NoUnboundElementsBindHandler;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;

/**
 * Spring Boot #53001: which fields of a Lombok type become entries of the generated configuration metadata.
 *
 * Each history compiles one source type in this JVM. Boot's processor is given to the task as an instance and reads
 * the source annotations itself. Lombok is on the compile class path of every compilation and generates code only
 * where it is named on the processor path. Compiler inputs and the generated resource are kept apart, as in
 * examples/597-boot-gradle-incremental-descriptions, and every compilation has its own output directory. The JSON is
 * read with Jackson, which Boot's processor does not use.
 */
public class PublicCaller {

    private static final String STATIC_LIST = "    private static final List<String> defaults = List.of(\"sample\");\n";

    private static final String FINAL_LIST = "    private final List<String> defaults = List.of(\"sample\");\n";

    private static final String ITEMS = "    private final List<String> items = new ArrayList<>();\n";

    private static final String NAME = "    private String name;\n";

    /** A public type probe.Options with the given annotation line and members. */
    private static String options(String annotation, String members) {
        return "package probe;\n\nimport java.util.ArrayList;\nimport java.util.List;\nimport java.util.Map;\n\n"
                + "@org.springframework.boot.context.properties.ConfigurationProperties(\"data\")\n" + annotation
                + "public class Options {\n\n" + members + "\n}\n";
    }

    private static String data(String... members) {
        return options("@lombok.Data\n", String.join("\n", members));
    }

    private static String jar(String prefix) {
        List<String> found = Arrays.stream(System.getProperty("java.class.path").split(File.pathSeparator))
            .filter((entry) -> Path.of(entry).getFileName().toString().startsWith(prefix))
            .toList();
        if (found.size() != 1) {
            throw new IllegalStateException("one class path entry named " + prefix + ", found " + found.size());
        }
        return found.get(0);
    }

    private static String bootJar() {
        return jar("spring-boot-configuration-processor-");
    }

    private static String lombokJar() {
        return jar("lombok-");
    }

    /**
     * Compiles into a fresh directory. With a processor path the compiler finds its processors there and nowhere
     * else. Without one, Boot's processor is the only one, as an instance of this JVM's class.
     */
    private static Path compile(String folder, String source, String... processorPath) throws IOException {
        Path root = Files.createDirectory(Path.of(folder));
        Path file = Files.createDirectories(root.resolve("source/probe")).resolve("Options.java");
        Files.writeString(file, source);
        Path classes = Files.createDirectory(root.resolve("classes"));
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        try (StandardJavaFileManager files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            List<String> arguments = new ArrayList<>(
                    List.of("-proc:full", "-classpath", System.getProperty("java.class.path"), "-d", classes.toString()));
            if (processorPath.length > 0) {
                arguments.addAll(List.of("-processorpath", String.join(File.pathSeparator, processorPath)));
            }
            JavaCompiler.CompilationTask task = compiler.getTask(null, files, diagnostics, arguments, null, files.getJavaFileObjects(file));
            if (processorPath.length == 0) {
                task.setProcessors(List.of(new ConfigurationMetadataAnnotationProcessor()));
            }
            if (!task.call()) {
                throw new IllegalStateException("the compilation failed: " + diagnostics.getDiagnostics()
                    .stream()
                    .filter((diagnostic) -> diagnostic.getKind() == Diagnostic.Kind.ERROR)
                    .map((diagnostic) -> diagnostic.getMessage(Locale.ROOT))
                    .toList());
            }
        }
        return classes;
    }

    private static JsonNode metadata(Path classes) {
        return JsonMapper.shared().readTree(classes.resolve("META-INF/spring-configuration-metadata.json").toFile());
    }

    /** Every entry of one array of the metadata, in the order of the file, with all it says about the entry. */
    private static List<String> entries(JsonNode metadata, String array) {
        List<String> out = new ArrayList<>();
        for (JsonNode entry : metadata.path(array)) {
            StringBuilder line = new StringBuilder(entry.path("name").asString());
            line.append(": ").append(entry.path("type").asString()).append(" of ").append(entry.path("sourceType").asString());
            if (entry.has("defaultValue")) {
                line.append(", default ").append(entry.get("defaultValue"));
            }
            if (entry.has("description")) {
                line.append(", described ").append(entry.get("description"));
            }
            out.add(line.toString());
        }
        return out;
    }

    private static String generated(Path classes) {
        JsonNode metadata = metadata(classes);
        return "groups " + entries(metadata, "groups") + "; properties " + entries(metadata, "properties");
    }

    private static List<String> advertised(Path classes) {
        List<String> names = new ArrayList<>();
        for (JsonNode property : metadata(classes).path("properties")) {
            names.add(property.path("name").asString().substring("data.".length()));
        }
        return names;
    }

    private static Class<?> load(Path classes) throws Exception {
        URLClassLoader loader = new URLClassLoader(new URL[] { classes.toUri().toURL() }, PublicCaller.class.getClassLoader());
        return loader.loadClass("probe.Options");
    }

    private static String getter(String property) {
        return "get" + Character.toUpperCase(property.charAt(0)) + property.substring(1);
    }

    /** What a consumer can call, by Class.getMethod: absent, or present on an instance or on the class. */
    private static String accessor(Class<?> type, String property) {
        try {
            Method method = type.getMethod(getter(property));
            return Modifier.isStatic(method.getModifiers()) ? "present and static" : "present";
        }
        catch (NoSuchMethodException ex) {
            return "absent";
        }
    }

    private static String accessors(Class<?> type) {
        List<String> out = new ArrayList<>();
        for (String property : List.of("defaults", "items", "name")) {
            out.add(getter(property) + " " + accessor(type, property));
        }
        return out.toString();
    }

    private static String advertisedAndCallable(String source) throws Exception {
        List<String> advertised = advertised(compile("boot", source));
        Class<?> type = load(compile("lombok", source, lombokJar()));
        List<String> withoutAccessor = advertised.stream().filter((property) -> accessor(type, property).equals("absent")).toList();
        List<String> withoutEntry = List.of("defaults", "items", "name")
            .stream()
            .filter((property) -> !accessor(type, property).equals("absent") && !advertised.contains(property))
            .toList();
        return "Lombok's class: " + accessors(type) + "; Boot advertises " + advertised + "; advertised without an accessor " + withoutAccessor
                + "; accessor without an entry " + withoutEntry;
    }

    /** Sets one property alone and binds it twice: with the handler that refuses unknown elements, and without. */
    private static String bound(Class<?> type, String property) throws Exception {
        boolean list = List.class.isAssignableFrom(type.getDeclaredField(property).getType());
        String key = "data." + property + (list ? "[0]" : "");
        Binder binder = new Binder(new MapConfigurationPropertySource(Map.of(key, "7")));
        boolean lenient = binder.bind("data", Bindable.of(type)).isBound();
        String strict;
        try {
            Object target = binder.bind("data", Bindable.of(type), new NoUnboundElementsBindHandler(BindHandler.DEFAULT)).get();
            strict = "bound, " + getter(property) + "() gives " + type.getMethod(getter(property)).invoke(target);
        }
        catch (BindException ex) {
            if (!(ex.getCause() instanceof UnboundConfigurationPropertiesException unbound)) {
                throw ex;
            }
            strict = "refused, left unbound " + unbound.getUnboundProperties().stream().map((element) -> element.getName().toString()).toList();
        }
        return key + " " + strict + (lenient ? "" : ", and ignored without the strict handler");
    }

    private static String binding(Class<?> type, List<String> properties) throws Exception {
        List<String> out = new ArrayList<>();
        for (String property : properties) {
            out.add(bound(type, property));
        }
        return String.join(" | ", out);
    }

    private static String bothProcessors(String folder, String source, String... processorPath) throws Exception {
        Path classes = compile(folder, source, processorPath);
        return "properties " + entries(metadata(classes), "properties") + ", " + accessors(load(classes));
    }

    public static String observe(String[] args) throws Exception {
        String original = data(STATIC_LIST, ITEMS, NAME);
        switch (args[0]) {
            case "defaults, items, name":
                return generated(compile("boot", original));
            case "name, items, defaults":
                return generated(compile("boot", data(NAME, ITEMS, STATIC_LIST)));
            case "defaults without static":
                return generated(compile("boot", data(FINAL_LIST, ITEMS, NAME)));
            case "advertised and callable":
                return advertisedAndCallable(original);
            case "bind each advertised property":
                return binding(load(compile("lombok", original, lombokJar())), advertised(compile("boot", original)));
            case "other static members":
                return generated(compile("boot", data("    private static String shared = \"s\";\n",
                        "    private static final Map<String, String> lookup = Map.of();\n",
                        "    private static final Nested nested = new Nested();\n", ITEMS, NAME,
                        "    @lombok.Data\n    public static class Nested {\n\n        private int depth = 2;\n\n    }\n")));
            case "both processors, in both orders":
                return "Boot first: " + bothProcessors("boot-first", original, bootJar(), lombokJar()) + " | Lombok first: "
                        + bothProcessors("lombok-first", original, lombokJar(), bootJar());
            case "instance accessors over static fields": {
                Path classes = compile("boot", options("", "    /** Names tried first. */\n"
                        + "    private static List<String> defaults = new ArrayList<>();\n\n"
                        + "    /** Attempts before giving up. */\n    private static int attempts = 3;\n\n"
                        + "    public List<String> getDefaults() {\n        return defaults;\n    }\n\n"
                        + "    public int getAttempts() {\n        return attempts;\n    }\n\n"
                        + "    public void setAttempts(int value) {\n        attempts = value;\n    }\n"));
                return "properties " + entries(metadata(classes), "properties") + "; " + binding(load(classes), advertised(classes));
            }
            case "getter requested for the static field": {
                String requested = data("    @lombok.Getter\n" + STATIC_LIST, ITEMS, NAME);
                Class<?> type = load(compile("lombok", requested, lombokJar()));
                return "Lombok's class: " + accessors(type) + "; Boot advertises " + advertised(compile("boot", requested)) + "; "
                        + bound(type, "defaults");
            }
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

}
