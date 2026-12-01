import java.lang.reflect.Method;
import java.net.*;
import java.security.Permission;
import java.util.*;

@SuppressWarnings({"removal", "deprecation"})
public class PublicCaller {
    private static final class Counter extends SecurityManager {
        final Thread owner = Thread.currentThread();
        int count;
        @Override public void checkPermission(Permission p) {
            if (Thread.currentThread() != owner || !(p instanceof RuntimePermission) || !p.getName().equals("getClassLoader")) return;
            StackTraceElement[] frames = new Throwable().getStackTrace();
            for (int i = 1; i < frames.length; ++i) {
                if (frames[i-1].getClassName().equals("java.lang.Class") && frames[i-1].getMethodName().equals("forName")
                    && frames[i].getClassName().startsWith("com.google.common.base.Throwables") && frames[i].getMethodName().equals("getJla")) {
                    ++count;
                    break;
                }
            }
        }
    }

    public static String observe(String[] args) throws Exception {
        if (args[0].equals("5")) {
            List<String> matches = new ArrayList<>();
            for (int links = 0; links <= 8; ++links) matches.add(links + "=" + terminalIsRoot(links));
            return String.join(",", matches);
        }
        String type = "com.google.common.base.Throwables";
        URL jar = Class.forName(type, false, PublicCaller.class.getClassLoader()).getProtectionDomain().getCodeSource().getLocation();
        try (URLClassLoader loader = new URLClassLoader(new URL[]{jar}, ClassLoader.getPlatformClassLoader())) {
            Class<?> target = Class.forName(type, false, loader);
            if (target.getClassLoader() != loader) throw new IllegalStateException("unexpected defining loader");
            Method root = target.getMethod("getRootCause", Throwable.class);
            Method lazy = target.getMethod("lazyStackTraceIsLazy");
            Throwable cause = new Exception("root");
            Throwable outer = new Exception("outer", cause);
            if (args[0].equals("3")) return "same=" + (root.invoke(null, cause) == cause);
            if (args[0].equals("4")) {
                Method stack = target.getMethod("lazyStackTrace", Throwable.class);
                StackTraceElement a = new StackTraceElement("A","a","A.java",1);
                StackTraceElement b = new StackTraceElement("B","b","B.java",2);
                cause.setStackTrace(new StackTraceElement[]{a,b});
                @SuppressWarnings("unchecked") List<StackTraceElement> first = (List<StackTraceElement>) stack.invoke(null, cause);
                String before = names(first);
                cause.setStackTrace(new StackTraceElement[]{b,a});
                @SuppressWarnings("unchecked") List<StackTraceElement> second = (List<StackTraceElement>) stack.invoke(null, cause);
                String state = before + "|" + names(second) + "|" + names(first);
                try { first.set(0,b); return state + "|mutable"; }
                catch (UnsupportedOperationException expected) { return state + "|" + expected.getClass().getSimpleName(); }
            }
            SecurityManager initial = System.getSecurityManager();
            if (initial != null) throw new IllegalStateException("history requires an initially unconfigured VM");
            Counter counts = new Counter();
            List<String> seen = new ArrayList<>();
            System.setSecurityManager(counts);
            try {
                for (char op : (args[0].equals("1") ? "GL" : "LG").toCharArray()) {
                    int start = counts.count;
                    String value = op == 'G' ? "root=" + (root.invoke(null,outer) == cause) : "lazy=" + lazy.invoke(null);
                    seen.add(value + "@" + (counts.count - start));
                }
            } finally { System.setSecurityManager(initial); }
            return String.join("|", seen);
        }
    }

    public static boolean terminalIsRoot(int links) {
        Throwable terminal = new Exception("terminal");
        Throwable head = terminal;
        for (int i = 0; i < links; ++i) head = new Exception("link", head);
        return com.google.common.base.Throwables.getRootCause(head) == terminal;
    }

    public static void main(String[] args) {
        System.out.println(terminalIsRoot(Integer.parseInt(args[0])));
    }

    private static String names(List<StackTraceElement> frames) {
        List<String> names = new ArrayList<>();
        for (StackTraceElement frame : frames) names.add(frame.getClassName());
        return String.join(",", names);
    }
}
