import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;

/** Exact primitive witness handoff. No verifier libraries on this classpath. */
public final class Replay {
    static Object run(String name, String[] values) throws Exception {
        if (name.equals("observe")) return PublicCaller.observe(values);
        for (Method m : Study.class.getDeclaredMethods()) {
            if (!m.getName().equals(name) || m.getParameterCount() != values.length) continue;
            Class<?>[] types = m.getParameterTypes();
            Object[] args = new Object[values.length];
            for (int i=0; i<values.length; i++) {
                if (types[i] == int.class) args[i] = Integer.valueOf(values[i]);
                else if (types[i] == long.class) args[i] = Long.valueOf(values[i]);
                else throw new IllegalArgumentException("not an integer slot");
            }
            try { return m.invoke(null,args); }
            catch (InvocationTargetException e) { throw (Exception)e.getCause(); }
        }
        throw new NoSuchMethodException(name);
    }
    public static void main(String[] args) throws Exception {
        try {
            Object value = run(args[0],Arrays.copyOfRange(args,1,args.length));
            System.out.println("return " + value);
        } catch (Exception e) {
            if (e instanceof ReflectiveOperationException) throw e;
            System.out.println("throws " + e.getClass().getName());
        }
    }
}
