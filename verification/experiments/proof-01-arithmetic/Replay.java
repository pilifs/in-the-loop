import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.security.MessageDigest;
import java.util.HexFormat;

/**
 * Runs static methods over primitives on the deployed classes, one request a line: CLASS METHOD ARGUMENT...
 * It answers "return VALUE" or "throws CLASS". A first word of "origin" gives where a class was loaded from and the
 * SHA-256 of its bytes. No verifier library is on this class path.
 */
public final class Replay {
    static Object value(Class<?> type, String text) {
        if (type == int.class) return Integer.valueOf(text);
        if (type == long.class) return Long.valueOf(text);
        throw new IllegalArgumentException("not an integer argument: " + type);
    }

    static String run(String[] words) throws Exception {
        for (Method m : Class.forName(words[0]).getDeclaredMethods()) {
            if (!m.getName().equals(words[1]) || m.getParameterCount() != words.length - 2) continue;
            Class<?>[] types = m.getParameterTypes();
            Object[] arguments = new Object[types.length];
            boolean primitive = true;
            for (Class<?> t : types) primitive &= t == int.class || t == long.class;
            if (!primitive) continue;
            // A long that does not fit an int parameter names the other overload.
            try {
                for (int i = 0; i < types.length; i++) arguments[i] = value(types[i], words[i + 2]);
            } catch (NumberFormatException e) {
                continue;
            }
            m.setAccessible(true);
            try {
                return "return " + m.invoke(null, arguments);
            } catch (InvocationTargetException e) {
                return "throws " + e.getCause().getClass().getName();
            }
        }
        throw new NoSuchMethodException(String.join(" ", words));
    }

    static String origin(String name) throws Exception {
        Class<?> c = Class.forName(name);
        var source = c.getProtectionDomain().getCodeSource();
        try (InputStream in = c.getResourceAsStream("/" + name.replace('.', '/') + ".class")) {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(in.readAllBytes());
            return "origin " + (source == null ? "the runtime image" : source.getLocation().getPath()) + " " + HexFormat.of().formatHex(digest);
        }
    }

    public static void main(String[] args) throws Exception {
        var in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) {
            String[] words = line.trim().split(" ");
            System.out.println(words[0].equals("origin") ? origin(words[1]) : run(words));
        }
    }
}
