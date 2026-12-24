import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.lang.invoke.MethodType;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/**
 * What a JVM gives for a static method of the JDK over primitives. A line is OWNER NAME DESCRIPTOR and the arguments
 * as decimal bits, and the answer is the result's bits or the class of the exception. With arguments, DIRECTORY and
 * class names of java.lang, it writes copies of those classes instead ({@link #copy}).
 */
public final class Reference {
    static Object argument(Class<?> type, long bits) {
        if (type == int.class) return (int) bits;
        if (type == long.class) return bits;
        if (type == short.class) return (short) bits;
        if (type == byte.class) return (byte) bits;
        if (type == char.class) return (char) bits;
        if (type == boolean.class) return bits != 0;
        if (type == float.class) return Float.intBitsToFloat((int) bits);
        return Double.longBitsToDouble(bits);
    }

    static String bits(Object value) {
        if (value instanceof Boolean b) return b ? "1" : "0";
        if (value instanceof Character c) return "" + (int) c;
        if (value instanceof Float f) return f.isNaN() ? "NaN" : "" + Float.floatToRawIntBits(f);
        if (value instanceof Double d) return d.isNaN() ? "NaN" : "" + Double.doubleToRawLongBits(d);
        return "" + ((Number) value).longValue();
    }

    /**
     * The JDK's own class file under the package {@code image}, so that a checker reads it as an application's. The
     * classes named call each other's copies. None has an initializer: what the methods compared compute needs none.
     */
    static void copy(Path out, String name, String[] names) throws Exception {
        try (var in = new DataInputStream(new ByteArrayInputStream(Object.class.getResourceAsStream(name + ".class").readAllBytes()));
             var to = new DataOutputStream(Files.newOutputStream(out.resolve(name + ".class")))) {
            to.writeLong(in.readLong());
            int count = in.readUnsignedShort();
            to.writeShort(count);
            for (int i = 1; i < count; i++) {
                int tag = in.readUnsignedByte();
                to.writeByte(tag);
                switch (tag) {
                    case 1 -> {
                        String text = in.readUTF();
                        for (String n : names) {
                            text = text.equals("java/lang/" + n) ? "image/" + n : text.replace("Ljava/lang/" + n + ";", "Limage/" + n + ";");
                        }
                        to.writeUTF(text.equals("<clinit>") ? "initializer" : text);
                    }
                    case 5, 6 -> {
                        to.writeLong(in.readLong());
                        i++;
                    }
                    case 7, 8, 16, 19, 20 -> to.writeShort(in.readUnsignedShort());
                    case 15 -> {
                        to.writeByte(in.readUnsignedByte());
                        to.writeShort(in.readUnsignedShort());
                    }
                    default -> to.writeInt(in.readInt());
                }
            }
            in.transferTo(to);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0) {
            Path out = Files.createDirectories(Path.of(args[0], "image"));
            String[] names = java.util.Arrays.copyOfRange(args, 1, args.length);
            for (String name : names) copy(out, name, names);
            return;
        }
        Map<String, Method> methods = new HashMap<>();
        var in = new BufferedReader(new InputStreamReader(System.in));
        var out = new PrintWriter(System.out);
        for (String line; (line = in.readLine()) != null; ) {
            String[] w = line.split(" ");
            Method m = methods.computeIfAbsent(w[0] + w[1] + w[2], k -> {
                try {
                    return Class.forName(w[0].replace('/', '.')).getMethod(w[1], MethodType.fromMethodDescriptorString(w[2], null).parameterArray());
                } catch (ReflectiveOperationException e) {
                    throw new AssertionError(e);
                }
            });
            Class<?>[] types = m.getParameterTypes();
            Object[] values = new Object[types.length];
            for (int i = 0; i < types.length; i++) values[i] = argument(types[i], Long.parseLong(w[i + 3]));
            try {
                out.println(bits(m.invoke(null, values)));
            } catch (InvocationTargetException e) {
                out.println(e.getCause().getClass().getName());
            }
        }
        out.flush();
    }
}
