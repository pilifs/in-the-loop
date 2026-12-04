import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

import org.apache.commons.imaging.common.AllocationRequestException;
import org.apache.commons.imaging.common.Allocator;

public final class PublicCaller {
    private static final String CANONICAL = "org.apache.commons.imaging.common.Allocator";
    private static final String DOCUMENTED = "org.apache.commons.imaging.common.mylzw.AllocationChecker";

    private static String rejection(RuntimeException failure) {
        if (failure.getClass() != AllocationRequestException.class) {
            return failure.getClass().getName();
        }
        AllocationRequestException error = (AllocationRequestException) failure;
        Throwable cause = error.getCause();
        String type = "none";
        if (cause != null) {
            type = cause.getClass() == ArithmeticException.class ? "ArithmeticException" : cause.getClass().getName();
        }
        return "E(" + error.getLimit() + "," + error.getRequest() + "," + type + ")";
    }

    private static String array(int count, int width) {
        Object[] fixture = new Object[count];
        List<Integer> calls = new ArrayList<>();
        String outcome;
        try {
            Object[] actual = Allocator.array(count, argument -> {
                calls.add(argument);
                return fixture;
            }, width);
            outcome = actual == null ? "return=null" :
                    "return=" + (actual == fixture ? "same" : "different") + " length=" + actual.length;
        } catch (RuntimeException failure) {
            outcome = rejection(failure);
        }
        return outcome + " calls=" + calls;
    }

    private static String ints(int count) {
        try {
            int[] actual = Allocator.intArray(count);
            return "int[" + actual.length + "] allZero=" + Arrays.equals(actual, new int[actual.length]);
        } catch (RuntimeException failure) {
            return rejection(failure);
        }
    }

    private static String regrouped() {
        String first = array(4, 1_500_000_000);
        String second;
        try {
            second = "return=" + Allocator.check(4, 1_500_000_000);
        } catch (RuntimeException failure) {
            second = rejection(failure);
        }
        return first + " / " + second;
    }

    private static String list(int capacity) {
        List<String> values;
        try {
            values = Allocator.<String>arrayList(capacity);
        } catch (RuntimeException failure) {
            return rejection(failure);
        }
        int before = values.size();
        boolean added = values.add("x");
        return "size=" + before + " add=" + added + " get(0)=" + values.get(0) + " size=" + values.size();
    }

    private static String member(String name) throws Exception {
        // The launcher checks the origin of this unchanged third class independently of either lookup.
        Class<?> anchor = Class.forName("org.apache.commons.imaging.common.RgbBufferedImageFactoryTest",
                false, PublicCaller.class.getClassLoader());
        File source = new File(anchor.getProtectionDomain().getCodeSource().getLocation().toURI());
        try (JarFile jar = new JarFile(source)) {
            JarEntry entry = jar.getJarEntry(name);
            if (entry == null) {
                return "absent";
            }
            return entry.isDirectory() ? "directory" : "present";
        }
    }

    public static String observe(String[] args) throws Exception {
        if ("member".equals(args[0])) {
            return member(args[1]);
        }
        // Each input starts a fresh JVM. Install the fixture before the first active use of Allocator.
        if ("documented".equals(args[0])) {
            System.clearProperty(CANONICAL);
            System.setProperty(DOCUMENTED, "32");
            try {
                return "byte[" + Allocator.byteArray(33).length + "]";
            } catch (RuntimeException failure) {
                return rejection(failure);
            }
        }
        System.clearProperty(DOCUMENTED);
        System.setProperty(CANONICAL, "32");
        switch (args[0]) {
            case "array-overflow": return array(3, 2_000_000_000);
            case "array-admitted": return array(3, 8);
            case "int-boundary": return ints(8) + " / " + ints(9);
            case "regrouped": return regrouped();
            case "list-three": return list(3);
            case "list-two": return list(2);
            case "array-over-limit": return array(3, 12);
            default: throw new IllegalArgumentException(args[0]);
        }
    }
}
