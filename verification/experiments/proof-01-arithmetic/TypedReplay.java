import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

/**
 * {@link Replay} for a method that has overloads: one request a line, CLASS METHOD TYPE,TYPE ARGUMENT..., with the same
 * answers. Replay takes the first overload that can hold the arguments, so it ran pow(long, int) for pow(int, int).
 */
public final class TypedReplay {
    static Class<?> type(String name) {
        return switch (name) {
            case "int" -> int.class;
            case "long" -> long.class;
            default -> throw new IllegalArgumentException("not an integer type: " + name);
        };
    }

    static String run(String[] words) throws Exception {
        String[] names = words[2].split(",");
        Class<?>[] types = new Class<?>[names.length];
        Object[] arguments = new Object[names.length];
        for (int i = 0; i < names.length; i++) {
            types[i] = type(names[i]);
            arguments[i] = Replay.value(types[i], words[i + 3]);
        }
        Method m = Class.forName(words[0]).getDeclaredMethod(words[1], types);
        m.setAccessible(true);
        try {
            return "return " + m.invoke(null, arguments);
        } catch (InvocationTargetException e) {
            return "throws " + e.getCause().getClass().getName();
        }
    }

    public static void main(String[] args) throws Exception {
        var in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) System.out.println(run(line.trim().split(" ")));
    }
}
