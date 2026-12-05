import java.security.CodeSource;
import java.util.LinkedHashMap;
import java.util.Map;
import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHash32;
import net.jpountz.xxhash.XXHashFactory;

/**
 * Setup smoke of lz4-java's safe streaming XXH32 (step.py, xxh32-stream): the public API driven through
 * {@code XXHashFactory.safeInstance().newStreamingHash32(seed)}, on the official vector of the empty input
 * (XXH32 of no bytes with seed 0 is 0x02CC5D05), a reset back to it, and the origin of every class on that path.
 * It states no claim of the proof work: the brief's finite family and its oracle are the run's.
 * Prints one line of JSON.
 */
public final class Xxh32Smoke {
    static final int EMPTY_SEED0 = 0x02CC5D05;

    public static void main(String[] args) throws Exception {
        Map<String, Boolean> checks = new LinkedHashMap<>();
        Map<String, Map<String, String>> origins = new LinkedHashMap<>();
        Map<String, String> observed = new LinkedHashMap<>();
        XXHashFactory factory = XXHashFactory.safeInstance();
        StreamingXXHash32 fresh = factory.newStreamingHash32(0);
        observed.put("freshEmptySeed0", hex(fresh.getValue()));
        checks.put("official-vector-empty-seed0-streaming", fresh.getValue() == EMPTY_SEED0);
        XXHash32 oneShot = factory.hash32();
        observed.put("oneShotEmptySeed0", hex(oneShot.hash(new byte[0], 0, 0, 0)));
        checks.put("official-vector-empty-seed0-one-shot", oneShot.hash(new byte[0], 0, 0, 0) == EMPTY_SEED0);
        byte[] prefix = new byte[15];
        for (int i = 0; i < prefix.length; i++) prefix[i] = (byte) (0x80 + 73 * i);
        StreamingXXHash32 used = factory.newStreamingHash32(0);
        used.update(prefix, 0, prefix.length);
        observed.put("afterPrefix", hex(used.getValue()));
        used.reset();
        used.update(prefix, 1, 0);
        observed.put("afterResetAndEmptyUpdate", hex(used.getValue()));
        checks.put("reset-returns-to-official-empty-vector", used.getValue() == EMPTY_SEED0);
        origins.put("factory", origin(XXHashFactory.class));
        origins.put("safeFactoryInstance", origin(factory.getClass()));
        origins.put("streamingImplementation", origin(fresh.getClass()));
        Class<?> up = fresh.getClass().getSuperclass();
        for (int depth = 1; up != null && up != Object.class; depth++, up = up.getSuperclass()) origins.put("superclass" + depth, origin(up));
        origins.put("oneShotImplementation", origin(oneShot.getClass()));
        for (String name : new String[] {"net.jpountz.util.SafeUtils", "net.jpountz.util.Utils", "net.jpountz.xxhash.XXHashConstants"}) {
            try {
                origins.put(name.substring(name.lastIndexOf('.') + 1), origin(Class.forName(name)));
            } catch (ClassNotFoundException e) {
                observed.put("absent:" + name, "not in this release");
            }
        }
        StringBuilder json = new StringBuilder("{\"checks\":{");
        int n = 0;
        for (Map.Entry<String, Boolean> e : checks.entrySet()) json.append(n++ > 0 ? "," : "").append(q(e.getKey())).append(':').append(e.getValue());
        json.append("},\"observed\":{");
        n = 0;
        for (Map.Entry<String, String> e : observed.entrySet()) json.append(n++ > 0 ? "," : "").append(q(e.getKey())).append(':').append(q(e.getValue()));
        json.append("},\"origins\":{");
        n = 0;
        for (Map.Entry<String, Map<String, String>> e : origins.entrySet()) {
            json.append(n++ > 0 ? "," : "").append(q(e.getKey())).append(":{");
            int m = 0;
            for (Map.Entry<String, String> f : e.getValue().entrySet()) json.append(m++ > 0 ? "," : "").append(q(f.getKey())).append(':').append(q(f.getValue()));
            json.append('}');
        }
        System.out.println(json.append("}}"));
    }

    static Map<String, String> origin(Class<?> c) {
        Map<String, String> o = new LinkedHashMap<>();
        o.put("class", c.getName());
        CodeSource source = c.getProtectionDomain().getCodeSource();
        o.put("location", source == null || source.getLocation() == null ? "" : source.getLocation().toString());
        return o;
    }

    static String hex(int v) {
        return String.format("%08x", v);
    }

    static String q(String s) {
        return '"' + s.replace("\\", "\\\\").replace("\"", "\\\"") + '"';
    }
}
