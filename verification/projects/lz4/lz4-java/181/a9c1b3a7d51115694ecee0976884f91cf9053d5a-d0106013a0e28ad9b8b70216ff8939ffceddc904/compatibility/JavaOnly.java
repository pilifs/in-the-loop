import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

/** The public factories select their Java variants under a non-system loader. */
public final class JavaOnly {
    public static void main(String[] args) throws Exception {
        URL[] urls = {JavaOnly.class.getProtectionDomain().getCodeSource().getLocation(),
                      Path.of(args[0]).toUri().toURL()};
        try (URLClassLoader loader = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
            loader.loadClass("Matrix").getMethod("main", String[].class).invoke(null, (Object) args);
        }
    }
}
