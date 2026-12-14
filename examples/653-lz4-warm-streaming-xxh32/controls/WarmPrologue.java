import java.lang.reflect.Field;
import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHashFactory;
import streams.Partitions;

/** Call the safe factory once, say what the JVM then holds, and run every registered history after it. */
public final class WarmPrologue {
    static String where(Class<?> c) {
        ClassLoader loader = c.getClassLoader();
        String by = loader == null ? "boot" : loader == ClassLoader.getSystemClassLoader() ? "application"
                : loader.getClass().getName();
        return c.getName() + " " + c.getProtectionDomain().getCodeSource().getLocation() + " " + by;
    }

    static Object held(Object owner, String name) throws ReflectiveOperationException {
        Field field = XXHashFactory.class.getDeclaredField(name);
        field.setAccessible(true);
        return field.get(owner);
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        XXHashFactory first = XXHashFactory.safeInstance();
        System.out.println("singleton " + (held(null, "JAVA_SAFE_INSTANCE") == first) + " " + where(first.getClass()));
        for (String name : new String[]{"impl", "hash32", "hash64", "streamingHash32Factory", "streamingHash64Factory"}) {
            Object value = held(first, name);
            System.out.println("field " + name + " " + (value instanceof String ? "string " + value : where(value.getClass())));
        }
        Class<?> factory = Class.forName("net.jpountz.xxhash.StreamingXXHash32JavaSafe$Factory", true,
                XXHashFactory.class.getClassLoader());
        Field instance = factory.getDeclaredField("INSTANCE");
        instance.setAccessible(true);
        System.out.println("factory-instance " + (instance.get(null) == held(first, "streamingHash32Factory")));
        StreamingXXHash32 receiver = first.newStreamingHash32(0);
        for (Class<?> c = receiver.getClass(); c != Object.class; c = c.getSuperclass())
            System.out.println("receiver " + where(c));
        System.out.println("caller " + where(Partitions.class));
        System.out.println("second " + (XXHashFactory.safeInstance() == first));
        int failed = 0, firstFailure = -1, result = 0;
        for (int code = 0; code < 262144; code++) {
            int observed = Partitions.history(code);
            if (observed != 1 && failed++ == 0) {
                firstFailure = code;
                result = observed;
            }
        }
        System.out.println("histories 262144 failures " + failed + (failed == 0 ? "" : " first " + firstFailure + " " + result));
    }
}
