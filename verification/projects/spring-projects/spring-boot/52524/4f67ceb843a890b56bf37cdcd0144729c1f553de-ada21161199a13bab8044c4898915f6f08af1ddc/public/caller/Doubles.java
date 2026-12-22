import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

/**
 * Hand-written doubles for the provider interfaces of the brief (a producer, a client, a database factory, a data source
 * and its connection). Each is a JDK dynamic proxy: no mocking library and no agent runs in the observation JVM, and no
 * class of the module under review decides what a double answers.
 */
public final class Doubles {
    private Doubles() {
    }

    /** What a double does for one call. Returning {@link #UNSET} asks for the plain answer of the method's return type. */
    public interface Behaviour {
        Object call(Object self, Method method, Object[] arguments) throws Throwable;
    }

    /** The answer of a behaviour that leaves the call to {@link #plain(Object, Method)}. */
    public static final Object UNSET = new Object();

    /** A double of one interface. It is equal only to itself, and its text is its label. */
    public static <T> T of(Class<T> type, String label, Behaviour behaviour) {
        InvocationHandler handler = (self, method, arguments) -> {
            if (method.getDeclaringClass() == Object.class) {
                switch (method.getName()) {
                    case "equals":
                        return self == arguments[0];
                    case "hashCode":
                        return System.identityHashCode(self);
                    default:
                        return label;
                }
            }
            Object answer = behaviour.call(self, method, (arguments != null) ? arguments : new Object[0]);
            return (answer != UNSET) ? answer : plain(self, method);
        };
        return type.cast(Proxy.newProxyInstance(Doubles.class.getClassLoader(), new Class<?>[] { type }, handler));
    }

    /**
     * The plain answer: false, zero, an empty container or a completed future, the double itself where a method hands
     * back its own interface (a builder), and otherwise null.
     */
    static Object plain(Object self, Method method) {
        Class<?> type = method.getReturnType();
        if (type == void.class) {
            return null;
        }
        if (type == boolean.class) {
            return false;
        }
        if (type == char.class) {
            return (char) 0;
        }
        if (type == byte.class) {
            return (byte) 0;
        }
        if (type == short.class) {
            return (short) 0;
        }
        if (type == int.class) {
            return 0;
        }
        if (type == long.class) {
            return 0L;
        }
        if (type == float.class) {
            return 0f;
        }
        if (type == double.class) {
            return 0d;
        }
        if (type == Optional.class) {
            return Optional.empty();
        }
        if (type == CompletableFuture.class) {
            return CompletableFuture.completedFuture(null);
        }
        if (type == java.util.List.class || type == java.util.Collection.class || type == Iterable.class) {
            return new ArrayList<>();
        }
        if (type == java.util.Set.class) {
            return new HashSet<>();
        }
        if (type == java.util.Map.class) {
            return new HashMap<>();
        }
        if (type != Object.class && type.isInterface() && type.isInstance(self)) {
            return self;
        }
        return null;
    }
}
