import java.lang.reflect.Method;
import java.security.CodeSource;

/**
 * Setup record of the providers an lz4-java build selects (proof-follow-ups setup, step lz4-pr181).
 *
 * Prints one JSON line: whether the JNI library loaded, which class each factory's streaming XXH32 and the default
 * block streams' factories resolve to, the class origin of each class on that path, and whether the build holds the
 * backward-compatibility checksum of lz4-java #181 ({@code LZ4BlockOutputStream$Drop4BitsChecksum}). It hashes
 * nothing and asserts nothing about checksum values: those observations are the proof work's.
 */
public final class Lz4Providers {
    static String origin(Class<?> c) {
        CodeSource s = c.getProtectionDomain().getCodeSource();
        return "{\"class\":\"" + c.getName() + "\",\"location\":\"" + (s == null ? "bootstrap" : s.getLocation()) + "\"}";
    }

    static String quote(String s) {
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
    }

    public static void main(String[] args) throws Exception {
        StringBuilder out = new StringBuilder("{");
        Class<?> nativeClass = Class.forName("net.jpountz.util.Native");
        boolean loaded;
        String loadError = null;
        try {
            Method load = nativeClass.getMethod("load");
            load.invoke(null);
            loaded = (Boolean) nativeClass.getMethod("isLoaded").invoke(null);
        } catch (java.lang.reflect.InvocationTargetException e) {
            loaded = false;
            loadError = String.valueOf(e.getCause());
        }
        out.append("\"nativeLoaded\":").append(loaded);
        if (loadError != null) out.append(",\"nativeError\":").append(quote(loadError));
        Class<?> xf = Class.forName("net.jpountz.xxhash.XXHashFactory");
        Class<?> lf = Class.forName("net.jpountz.lz4.LZ4Factory");
        Object safe = xf.getMethod("safeInstance").invoke(null);
        Object fastest = xf.getMethod("fastestInstance").invoke(null);
        Object lz4Fastest = lf.getMethod("fastestInstance").invoke(null);
        Object safeStream = xf.getMethod("newStreamingHash32", int.class).invoke(safe, 0);
        Object fastestStream = xf.getMethod("newStreamingHash32", int.class).invoke(fastest, 0);
        Object view = fastestStream.getClass().getMethod("asChecksum").invoke(fastestStream);
        out.append(",\"xxhashSafe\":").append(quote(String.valueOf(safe)));
        out.append(",\"xxhashFastest\":").append(quote(String.valueOf(fastest)));
        out.append(",\"lz4Fastest\":").append(quote(String.valueOf(lz4Fastest)));
        boolean compat;
        try {
            Class.forName("net.jpountz.lz4.LZ4BlockOutputStream$Drop4BitsChecksum");
            compat = true;
        } catch (ClassNotFoundException e) {
            compat = false;
        }
        out.append(",\"hasDrop4BitsChecksum\":").append(compat);
        out.append(",\"origins\":{");
        out.append("\"safeStreaming\":").append(origin(safeStream.getClass()));
        out.append(",\"safeStreamingSuper\":").append(origin(safeStream.getClass().getSuperclass()));
        out.append(",\"fastestStreaming\":").append(origin(fastestStream.getClass()));
        out.append(",\"checksumView\":").append(origin(view.getClass()));
        out.append(",\"streamingXXHash32\":").append(origin(Class.forName("net.jpountz.xxhash.StreamingXXHash32")));
        out.append(",\"xxhashFactory\":").append(origin(xf));
        out.append(",\"blockOutput\":").append(origin(Class.forName("net.jpountz.lz4.LZ4BlockOutputStream")));
        out.append(",\"blockInput\":").append(origin(Class.forName("net.jpountz.lz4.LZ4BlockInputStream")));
        out.append(",\"native\":").append(origin(nativeClass));
        out.append("},\"java\":").append(quote(System.getProperty("java.runtime.version"))).append("}");
        System.out.println(out);
    }
}
