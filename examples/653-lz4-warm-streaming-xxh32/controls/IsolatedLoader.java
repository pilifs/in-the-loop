import java.io.File;
import java.net.URL;
import java.net.URLClassLoader;

/** Run the same prologue with the caller and the library defined by a loader of their own. */
public final class IsolatedLoader {
    public static void main(String[] args) throws Exception {
        URL[] path = new URL[args.length];
        for (int i = 0; i < args.length; i++) path[i] = new File(args[i]).toURI().toURL();
        try (URLClassLoader own = new URLClassLoader(path, ClassLoader.getPlatformClassLoader())) {
            own.loadClass("WarmPrologue").getMethod("main", String[].class).invoke(null, (Object) new String[0]);
        }
    }
}
