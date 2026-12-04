import java.io.File;
import java.net.JarURLConnection;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

public final class PublicCaller {
    private static final String COLLECTIONS = "org.apache.commons.collections4.CollectionUtils";

    private static Path origin(Class<?> type) throws Exception {
        return Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
    }

    private static String identify(Path jar, Map<String, String> coordinates, String event,
                                   String name, URL url) throws Exception {
        String sha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(jar)));
        String coordinate = coordinates.getOrDefault(sha, "unregistered@" + sha);
        System.out.println(event + "\t" + name + "\t" + url + "\t" + sha + "\t" + coordinate);
        return coordinate;
    }

    private record Lookup(List<String> providers, Class<?> type, String outcome) {}

    private static Lookup lookup(String name, URLClassLoader loader, Map<String, String> coordinates) throws Exception {
        List<String> providers = new ArrayList<>();
        var resources = loader.getResources(name.replace('.', '/') + ".class");
        while (resources.hasMoreElements()) {
            URL resource = resources.nextElement();
            URL archive = ((JarURLConnection) resource.openConnection()).getJarFileURL();
            providers.add(identify(Path.of(archive.toURI()), coordinates, "resource", name, resource));
        }
        try {
            Class<?> type = Class.forName(name, false, loader);
            Path jar = origin(type);
            String coordinate = identify(jar, coordinates, "defined", name, jar.toUri().toURL());
            return new Lookup(providers, type, "loaded=" + coordinate);
        } catch (ClassNotFoundException missing) {
            System.out.println("missing\t" + name + "\t" + missing.getClass().getName());
            return new Lookup(providers, null, "load=" + missing.getClass().getName());
        }
    }

    public static String observe(String[] args) throws Exception {
        Map<String, String> coordinates = new HashMap<>();
        for (int i = 2; i < args.length; i++) {
            String[] binding = args[i].split("=", 2);
            coordinates.put(binding[0], binding[1]);
        }
        // The enclosing launcher checks this original project class on every trial.
        Path main = origin(Class.forName("org.apache.commons.collections4.FunctorException", false,
                                        PublicCaller.class.getClassLoader()));
        List<Path> launch = Arrays.stream(System.getProperty("java.class.path").split(Pattern.quote(File.pathSeparator)))
                .map(Path::of).map(Path::toAbsolutePath).toList();
        int project = launch.indexOf(main);
        if (project < 0) {
            throw new IllegalStateException("original main JAR missing from launch order");
        }
        boolean packageOnly = args[0].equals("main-jar");
        List<Path> paths = launch.subList(packageOnly ? project : project + 1, launch.size());
        if (packageOnly) {
            try (var files = Files.list(main.getParent())) {
                if (paths.size() != 1 || !files.toList().equals(List.of(main))) {
                    throw new IllegalStateException("the package challenge requires the main JAR alone");
                }
            }
        }
        URL[] urls = new URL[paths.size()];
        for (int i = 0; i < urls.length; i++) {
            urls[i] = paths.get(i).toUri().toURL();
            System.out.println("input\t" + urls[i]);
        }
        try (var loader = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
            String prefix = "";
            if (packageOnly) {
                Lookup collection = lookup(COLLECTIONS, loader, coordinates);
                if (collection.type() == null || collection.providers().size() != 1 ||
                        !origin(collection.type()).equals(main) || collection.type().getClassLoader() != loader) {
                    throw new IllegalStateException("CollectionUtils did not come from the isolated main JAR");
                }
                Object size = collection.type().getMethod("size", Object.class)
                        .invoke(null, Collections.singletonList("x"));
                prefix = "origin=main-jar,size=" + size + ",";
            }
            Lookup observed = lookup(args[1], loader, coordinates);
            return prefix + "providers=" + observed.providers() + "," + observed.outcome();
        }
    }
}
