import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

/**
 * Runs a predicate on every point of a finite domain in one JVM and prints one line: how many points it was asked at, on how many
 * it was false or threw, and the first few of those. The domain is a list of dimensions, each a list of values; `n<=m` and the like
 * restrict it. A point count that differs from the registered one is a domain error, never a pass.
 */
public class Sweep {
    static Object value(Class<?> type, String text) {
        if (type == int.class) return Integer.parseInt(text);
        if (type == long.class) return Long.parseLong(text);
        String[] parts = text.isEmpty() ? new String[0] : text.split("\\.");
        if (type == char[].class) {
            char[] units = new char[parts.length];
            for (int i = 0; i < parts.length; i++) units[i] = (char) Integer.parseInt(parts[i]);
            return units;
        }
        byte[] bytes = new byte[parts.length];
        for (int i = 0; i < parts.length; i++) bytes[i] = (byte) Integer.parseInt(parts[i]);
        return bytes;
    }

    static String show(Object v) {
        if (v instanceof char[] c) return '"' + new String(c) + '"';
        if (v instanceof byte[] b) {
            List<String> out = new ArrayList<>();
            for (byte x : b) out.add(String.valueOf(x & 255));
            return out.toString().replace(" ", "");
        }
        return String.valueOf(v);
    }

    /** Args: class, method, then each point as its arguments joined by commas, read from standard input. */
    public static void main(String[] args) throws Exception {
        Method method = null;
        for (Method m : Class.forName(args[0]).getMethods()) if (m.getName().equals(args[1])) method = m;
        Class<?>[] types = method.getParameterTypes();
        long points = 0, no = 0, threw = 0;
        List<String> first = new ArrayList<>();
        var in = new java.io.BufferedReader(new java.io.InputStreamReader(System.in, java.nio.charset.StandardCharsets.UTF_8));
        for (String line; (line = in.readLine()) != null; ) {
            String[] cells = line.split(",", -1);
            Object[] values = new Object[types.length];
            for (int i = 0; i < types.length; i++) values[i] = value(types[i], cells[i]);
            points++;
            String outcome;
            try {
                if ((Boolean) method.invoke(null, values)) continue;
                no++;
                outcome = "false";
            } catch (InvocationTargetException e) {
                threw++;
                outcome = "throws " + e.getCause().getClass().getName();
            }
            if (first.size() < 5) {
                List<String> shown = new ArrayList<>();
                for (Object v : values) shown.add(show(v));
                first.add(String.join(" ", shown) + " -> " + outcome);
            }
        }
        System.out.println(points + "\t" + no + "\t" + threw + "\t" + String.join(" | ", first));
    }
}
