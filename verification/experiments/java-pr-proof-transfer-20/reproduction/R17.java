import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.io.Reader;
import java.io.StringReader;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Pattern;

public final class R17 {
    private static final String API = "org.apache.maven.api.xml.XmlService";
    private static final String PROVIDER = "org.apache.maven.internal.xml.DefaultXmlService";
    private static final String DESCRIPTOR = "META-INF/services/" + API;

    public static void main(String[] args) throws Exception {
        if (args.length != 4 || !List.of("merge", "parent").contains(args[0])
                || !List.of("api", "context", "neither").contains(args[1])) {
            throw new IllegalArgumentException("R17 merge|parent api|context|neither API_CP IMPL_CP");
        }
        String side = args[0];
        String mode = args[1];
        boolean apiVisible = mode.equals("api");
        boolean contextVisible = mode.equals("context");
        ClassLoader application = R17.class.getClassLoader();
        if (application.getResource(API.replace('.', '/') + ".class") != null
                || application.getResource(DESCRIPTOR) != null) {
            throw new AssertionError("launch with the independently compiled harness alone on the application path");
        }
        List<URL> apiEntries = classPath(args[2]);
        List<URL> providerEntries = classPath(args[3]);
        if (apiVisible) {
            apiEntries.addAll(providerEntries);
        }
        URL[] contextEntries = contextVisible ? providerEntries.toArray(new URL[0]) : new URL[0];
        ClassLoader platform = ClassLoader.getPlatformClassLoader();
        try (URLClassLoader api = new URLClassLoader(apiEntries.toArray(new URL[0]), platform);
             URLClassLoader context = new URLClassLoader(contextEntries, apiVisible ? platform : api)) {
            List<String> atApi = configuredProviders(api);
            List<String> atContext = configuredProviders(context);
            if (!atApi.equals(apiVisible ? List.of(PROVIDER) : List.of())
                    || !atContext.equals(contextVisible ? List.of(PROVIDER) : List.of())) {
                throw new AssertionError("unexpected provider visibility api=" + atApi + " context=" + atContext);
            }
            Class<?> service = Class.forName(API, false, api);
            if (service.getClassLoader() != api) {
                throw new AssertionError("wrong defining loader for the API");
            }
            Thread thread = Thread.currentThread();
            ClassLoader originalContext = thread.getContextClassLoader();
            thread.setContextClassLoader(context);
            try {
                boolean expectMissing = mode.equals("neither") || (side.equals("parent") && apiVisible);
                Object root;
                try {
                    root = service.getMethod("read", Reader.class).invoke(null,
                            new StringReader("<configuration>independent-replay</configuration>"));
                } catch (InvocationTargetException error) {
                    Throwable initialization = error.getCause();
                    Throwable reason = initialization.getCause();
                    if (!expectMissing || !(initialization instanceof ExceptionInInitializerError)
                            || !(reason instanceof IllegalStateException)
                            || !"No XmlService implementation found".equals(reason.getMessage())) {
                        throw error;
                    }
                    System.out.println("R17 side=" + side + " mode=" + mode + " apiDescriptors=" + atApi.size()
                            + " contextDescriptors=" + atContext.size() + " root=absent providerLoader=none"
                            + " failure=ExceptionInInitializerError/IllegalStateException");
                    return;
                }
                if (expectMissing) {
                    throw new AssertionError("expected provider lookup to fail in " + side + " " + mode);
                }
                Class<?> node = Class.forName("org.apache.maven.api.xml.XmlNode", false, api);
                Object name = node.getMethod("name").invoke(root);
                Object value = node.getMethod("value").invoke(root);
                if (!"configuration".equals(name) || !"independent-replay".equals(value)) {
                    throw new AssertionError("wrong XML readback " + name + " " + value);
                }
                Field selected = Class.forName(API + "$Holder", false, api).getDeclaredField("INSTANCE");
                selected.setAccessible(true);
                Class<?> provider = selected.get(null).getClass();
                ClassLoader wanted = apiVisible ? api : context;
                if (!provider.getName().equals(PROVIDER) || provider.getClassLoader() != wanted) {
                    throw new AssertionError("wrong selected provider or defining classloader " + provider);
                }
                System.out.println("R17 side=" + side + " mode=" + mode + " apiDescriptors=" + atApi.size()
                        + " contextDescriptors=" + atContext.size() + " root=" + name + " value=" + value
                        + " provider=" + provider.getName() + " providerLoader=" + mode);
            } finally {
                thread.setContextClassLoader(originalContext);
            }
        }
    }

    private static List<URL> classPath(String operand) throws Exception {
        List<URL> entries = new ArrayList<>();
        for (String element : operand.split(Pattern.quote(File.pathSeparator), -1)) {
            if (element.isEmpty() || !Files.exists(Path.of(element))) {
                throw new IllegalArgumentException("missing classpath entry [" + element + "]");
            }
            entries.add(Path.of(element).toRealPath().toUri().toURL());
        }
        return entries;
    }

    private static List<String> configuredProviders(ClassLoader loader) throws Exception {
        List<String> names = new ArrayList<>();
        for (URL serviceFile : Collections.list(loader.getResources(DESCRIPTOR))) {
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(serviceFile.openStream(), StandardCharsets.UTF_8))) {
                for (String line; (line = reader.readLine()) != null;) {
                    String provider = line.split("#", 2)[0].strip();
                    if (!provider.isEmpty()) {
                        names.add(provider);
                    }
                }
            }
        }
        return names;
    }
}
