import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.io.StringReader;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class P17 {
    static String descriptor(ClassLoader loader) throws Exception {
        URL entry = loader.getResource("META-INF/services/org.apache.maven.api.xml.XmlService");
        if (entry == null) return "absent";
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(entry.openStream(), StandardCharsets.UTF_8))) {
            return reader.lines().map(String::trim).filter(s -> !s.isEmpty() && !s.startsWith("#"))
                    .findFirst().orElse("empty");
        }
    }

    public static void main(String[] args) throws Exception {
        String topology = args[0];
        List<URL> api = new ArrayList<>(), providers = new ArrayList<>();
        for (String entry : args[1].split(File.pathSeparator)) {
            Path path = Path.of(entry);
            if (path.getFileName().toString().startsWith("maven-api-")) api.add(path.toUri().toURL());
            else providers.add(path.toUri().toURL());
        }
        if (topology.equals("api")) api.addAll(providers);
        try (URLClassLoader apiLoader = new URLClassLoader(api.toArray(URL[]::new), ClassLoader.getPlatformClassLoader());
             URLClassLoader context = new URLClassLoader(topology.equals("context") ? providers.toArray(URL[]::new) : new URL[0],
                     topology.equals("context") ? apiLoader : ClassLoader.getPlatformClassLoader())) {
            Thread.currentThread().setContextClassLoader(context);
            Class<?> service = apiLoader.loadClass("org.apache.maven.api.xml.XmlService");
            System.out.println("api-resource=" + descriptor(apiLoader));
            System.out.println("context-resource=" + descriptor(context));
            try {
                Object node = service.getMethod("read", java.io.Reader.class).invoke(null, new StringReader("<configuration/>"));
                System.out.println("element=" + apiLoader.loadClass("org.apache.maven.api.xml.XmlNode").getMethod("name").invoke(node));
                java.lang.reflect.Method selected = service.getDeclaredMethod("getService");
                selected.setAccessible(true);
                Class<?> impl = selected.invoke(null).getClass();
                System.out.println("provider=" + impl.getName());
                System.out.println("loader=" + (impl.getClassLoader() == apiLoader ? "api" : impl.getClassLoader() == context ? "context" : "other"));
                System.out.println("jar=" + Path.of(impl.getProtectionDomain().getCodeSource().getLocation().toURI()).getFileName());
            } catch (java.lang.reflect.InvocationTargetException x) {
                Throwable root = x;
                while (root.getCause() != null && root.getCause() != root) root = root.getCause();
                System.out.println("first-failure=XmlService.read");
                System.out.println("cause=" + root.getClass().getName());
            }
        }
    }
}
