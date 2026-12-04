import java.io.File;
import java.lang.reflect.InvocationTargetException;
import java.net.JarURLConnection;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

public final class PublicCaller {
    private static final String IMAGING = "org.apache.commons.imaging.Imaging";
    private static final String LANG = "org.apache.commons.lang3.StringUtils";
    private static final Map<String, String> COMPONENTS = Map.of(
        IMAGING, "org.apache.commons:commons-imaging", LANG, "org.apache.commons:commons-lang3",
        "org.apache.commons.io.IOUtils", "commons-io:commons-io");

    private static String digest(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static Path origin(Class<?> type) throws Exception {
        return Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
    }

    private static String identify(Path archive, Map<String, String> bindings, String event,
                                   String name, URL url) throws Exception {
        String sha = digest(Files.readAllBytes(archive));
        String coordinate = bindings.getOrDefault("jar:" + sha, "unregistered@" + sha);
        System.out.println(event + "\t" + name + "\t" + url + "\t" + sha + "\t" + coordinate);
        return coordinate;
    }

    private record Lookup(String resolved, List<String> providers, String loaded, Class<?> type) {
        String result() {
            return "resolved=" + resolved + ",providers=" + providers + ",loaded=" + loaded;
        }

        void requireSelectedProvider() {
            if (!providers.equals(List.of(resolved)) || !loaded.equals(resolved)) {
                throw new IllegalStateException(result());
            }
        }
    }

    private static Lookup lookup(String name, URLClassLoader loader, List<String> graph,
                                 Map<String, String> bindings) throws Exception {
        var selected = graph.stream().filter(c -> c.startsWith(COMPONENTS.get(name) + ":")).toList();
        if (selected.size() != 1) {
            throw new IllegalStateException("Maven selected " + selected + " for " + name);
        }
        System.out.println("resolved\t" + name + "\t" + selected.getFirst());
        List<String> providers = new ArrayList<>();
        var resources = loader.getResources(name.replace('.', '/') + ".class");
        while (resources.hasMoreElements()) {
            URL resource = resources.nextElement();
            URL jar = ((JarURLConnection) resource.openConnection()).getJarFileURL();
            providers.add(identify(Path.of(jar.toURI()), bindings, "resource", name, resource));
        }
        Class<?> type = Class.forName(name, false, loader);
        Path jar = origin(type);
        String loaded = identify(jar, bindings, "defined", name, jar.toUri().toURL());
        if (type.getClassLoader() != loader) {
            throw new IllegalStateException("A different loader defined " + name);
        }
        return new Lookup(selected.getFirst(), providers, loaded, type);
    }

    public static String observe(String[] args) throws Exception {
        Map<String, String> bindings = new HashMap<>();
        for (int i = 2; i < args.length; i++) {
            String[] pair = args[i].split("=", 2);
            bindings.put(pair[0], pair[1]);
        }
        // The harness precedes Maven's classpath. Its first consumer entry is the installed Imaging JAR.
        Path main = origin(Class.forName(IMAGING, false, PublicCaller.class.getClassLoader()));
        List<Path> launch = Arrays.stream(System.getProperty("java.class.path").split(Pattern.quote(File.pathSeparator)))
                                  .map(Path::of).map(Path::toAbsolutePath).toList();
        int start = launch.indexOf(main);
        if (start < 0) {
            throw new IllegalStateException("The original Imaging JAR is missing from the launch");
        }
        List<Path> paths = launch.subList(start, launch.size());
        URL[] urls = new URL[paths.size()];
        List<String> digests = new ArrayList<>();
        for (int i = 0; i < paths.size(); i++) {
            urls[i] = paths.get(i).toUri().toURL();
            digests.add(digest(Files.readAllBytes(paths.get(i))));
            System.out.println("input\t" + urls[i] + "\t" + digests.get(i));
        }
        // Select the separate dependency:tree output for these exact build-classpath bytes in order.
        String key = digest(String.join(",", digests).getBytes(StandardCharsets.US_ASCII));
        String tree = bindings.get("graph:" + key);
        if (tree == null) {
            throw new IllegalStateException("No Maven graph registered for classpath " + key);
        }
        List<String> graph = Arrays.asList(tree.split(","));
        try (var loader = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
            if (args[0].equals("lookup")) {
                return lookup(args[1], loader, graph, bindings).result();
            }
            if (!args[0].equals("filename")) {
                throw new IllegalArgumentException(args[0]);
            }
            Lookup imaging = lookup(IMAGING, loader, graph, bindings);
            imaging.requireSelectedProvider();
            lookup(LANG, loader, graph, bindings).requireSelectedProvider();
            if (!origin(imaging.type()).equals(main)) {
                throw new IllegalStateException("Imaging came from a different main JAR");
            }
            try {
                return imaging.type().getMethod("hasImageFileExtension", String.class).invoke(null, args[1]).toString();
            } catch (InvocationTargetException wrapped) {
                if (wrapped.getCause() instanceof Error error) {
                    throw error;
                }
                if (wrapped.getCause() instanceof Exception exception) {
                    throw exception;
                }
                throw wrapped;
            }
        }
    }
}
