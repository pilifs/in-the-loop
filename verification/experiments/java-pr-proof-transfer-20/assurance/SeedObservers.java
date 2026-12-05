import java.io.InputStream;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.List;
import java.util.ListIterator;

public final class SeedObservers {
    private static String digest(InputStream input) throws Exception {
        try (InputStream stream = input) {
            if (stream == null) {
                throw new AssertionError("Missing class resource");
            }
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] chunk = new byte[16384];
            int read;
            while ((read = stream.read(chunk)) != -1) {
                digest.update(chunk, 0, read);
            }
            StringBuilder hex = new StringBuilder();
            for (byte value : digest.digest()) {
                hex.append(Character.forDigit((value & 255) >>> 4, 16));
                hex.append(Character.forDigit(value & 15, 16));
            }
            return hex.toString();
        }
    }

    private static String classDigest(Class<?> type) throws Exception {
        return digest(type.getResourceAsStream("/" + type.getName().replace('.', '/') + ".class"));
    }

    private static String runtimeLibrary(String name) throws Exception {
        Path path = Path.of(System.getProperty("java.home"), "lib", name);
        return Files.isRegularFile(path) ? digest(Files.newInputStream(path)) : "unavailable";
    }

    private static final class Reading {
        final boolean weak, strong, preserved;
        final String observed;

        Reading(boolean weak, boolean strong, boolean preserved, String observed) {
            this.weak = weak;
            this.strong = strong;
            this.preserved = preserved;
            this.observed = observed;
        }
    }

    @SuppressWarnings("unchecked")
    private static Reading tree() throws Exception {
        List<Integer> list = (List<Integer>) Class.forName("org.apache.commons.collections4.list.TreeList")
                .getConstructor().newInstance();
        list.add(11);
        list.add(22);
        ListIterator<Integer> it = list.listIterator(0);
        boolean rejected = false;
        try {
            list.add(3, 99);
        } catch (IndexOutOfBoundsException expected) {
            rejected = true;
        }
        boolean weak = rejected && list.size() == 2 && list.get(0) == 11 && list.get(1) == 22;
        String afterAdd;
        try {
            afterAdd = String.valueOf(it.next());
        } catch (ConcurrentModificationException invalid) {
            afterAdd = invalid.getClass().getSimpleName();
        }
        ListIterator<Integer> after = list.listIterator(0);
        boolean rejectedRemove = false;
        try {
            list.remove(3);
        } catch (IndexOutOfBoundsException expected) {
            rejectedRemove = true;
        }
        boolean preserved;
        try {
            preserved = rejectedRemove && after.next() == 11 && after.next() == 22;
        } catch (ConcurrentModificationException invalid) {
            preserved = false;
        }
        return new Reading(weak, afterAdd.equals("11"), preserved, afterAdd);
    }

    private static int[] concat(int[][] rows) throws Exception {
        Method method = Class.forName("org.apache.commons.lang3.ArrayUtils")
                .getMethod("concat", int[][].class);
        return (int[]) method.invoke(null, (Object) rows);
    }

    private static Reading offset() throws Exception {
        int[] head = {11, 22}, tail = {33};
        int[][] rows = {head, tail};
        int[] result = concat(rows);
        boolean weak = result.length == 3 && result != head && result != tail;
        boolean preserved = rows[0] == head && rows[1] == tail
                && Arrays.equals(head, new int[]{11, 22}) && Arrays.equals(tail, new int[]{33})
                && Arrays.equals(concat(new int[][] {null, head}), new int[]{11, 22});
        return new Reading(weak, Arrays.equals(result, new int[]{11, 22, 33}), preserved,
                Arrays.toString(result));
    }

    private static Reading emptyAlias() throws Exception {
        int[] head = {11, 22}, tail = {};
        int[][] rows = {head, tail};
        int[] result = concat(rows);
        boolean weak = Arrays.equals(result, new int[] {11, 22});
        boolean fresh = result != head && result != tail;
        result[0] = 91;
        boolean strong = fresh && head[0] == 11;
        boolean preserved = rows[0] == head && rows[1] == tail && head[1] == 22 && tail.length == 0
                && Arrays.equals(concat(new int[][] {null, head}), head);
        return new Reading(weak, strong, preserved, "fresh=" + fresh + ",head[0]=" + head[0]);
    }

    private static Reading lastCandidate() throws Exception {
        Method method = Class.forName("com.google.common.primitives.Ints")
                .getMethod("indexOf", int[].class, int[].class, int.class, int.class);
        int[] haystack = {99, 7, 8}, target = {7, 8};
        int result = (Integer) method.invoke(null, haystack, target, 1, 3);
        boolean weak = result == -1 || result == 1 && haystack[1] == target[0] && haystack[2] == target[1];
        boolean preserved = (Integer) method.invoke(null, new int[] {7, 8, 7, 8}, target, 0, 4) == 0
                && (Integer) method.invoke(null, haystack, new int[0], 2, 3) == 2
                && Arrays.equals(haystack, new int[]{99, 7, 8}) && Arrays.equals(target, new int[]{7, 8});
        return new Reading(weak, result == 1, preserved, Integer.toString(result));
    }

    private static int[] values(int length, int mask) {
        int[] result = new int[length];
        for (int i = 0; i < length; i++) {
            result[i] = (mask >>> i) & 1;
        }
        return result;
    }

    // Each expected cell is read by its index from PRE-state arrays; this oracle never calls arraycopy.
    private static boolean agrees(int[] previousSource, int[] previousDestination, int[] source, int[] destination,
            int read, int write, int length, boolean same) {
        if (!same && !Arrays.equals(previousSource, source)) {
            return false;
        }
        for (int i = 0; i < destination.length; i++) {
            int expected = i >= write && i < write + length
                    ? previousSource[read + i - write] : previousDestination[i];
            if (destination[i] != expected) {
                return false;
            }
        }
        return true;
    }

    private static long checkCopies(int[] beforeSource, int[] beforeDestination, boolean same) {
        long count = 0;
        for (int read = 0; read <= beforeSource.length; read++) {
            for (int write = 0; write <= beforeDestination.length; write++) {
                int max = Math.min(beforeSource.length - read, beforeDestination.length - write);
                for (int length = 0; length <= max; length++) {
                    int[] source = beforeSource.clone();
                    int[] destination = same ? source : beforeDestination.clone();
                    System.arraycopy(source, read, destination, write, length);
                    if (!agrees(beforeSource, beforeDestination, source, destination, read, write, length, same)) {
                        throw new AssertionError("Range, frame or overlap mismatch");
                    }
                    count++;
                }
            }
        }
        return count;
    }

    private static void copyDomain() throws Exception {
        long separate = 0, shared = 0;
        for (int srcLength = 0; srcLength <= 3; srcLength++) {
            for (int srcMask = 0; srcMask < 1 << srcLength; srcMask++) {
                int[] source = values(srcLength, srcMask);
                shared += checkCopies(source, source, true);
                for (int dstLength = 0; dstLength <= 3; dstLength++) {
                    for (int dstMask = 0; dstMask < 1 << dstLength; dstMask++) {
                        separate += checkCopies(source, values(dstLength, dstMask), false);
                    }
                }
            }
        }
        // Evaluate the SAME oracle against one deliberately wrong destination position.
        int[] source = {1}, before = {0, 0}, after = before.clone();
        System.arraycopy(source, 0, after, 0, 1);
        boolean controlRejected = !agrees(source, before, source, after, 0, 1, 1, false);
        System.out.println("{\"scope\":\"actual JVM int[] lengths 0..3, elements 0 or 1, valid ranges\","
                + "\"distinct\":" + separate + ",\"aliased\":" + shared
                + ",\"wrongPositionRejected\":" + controlRejected
                + ",\"systemClassSha256\":\"" + classDigest(System.class)
                + "\",\"libjvmSha256\":\"" + runtimeLibrary("server/libjvm.so")
                + "\",\"libjavaSha256\":\"" + runtimeLibrary("libjava.so")
                + "\",\"runtime\":\"" + System.getProperty("java.runtime.version")
                + "\",\"arch\":\"" + System.getProperty("os.arch") + "\"}");
        if (!controlRejected || separate != 4021 || shared != 307) {
            throw new AssertionError("Insufficient coverage");
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("arraycopy-bounded")) {
            copyDomain();
            return;
        }
        if (args.length != 2 || !(args[1].equals("original") || args[1].equals("mutant")
                || args[1].equals("parent") && args[0].equals("p14-early-modcount"))) {
            throw new IllegalArgumentException("give a registered variant ID and original|mutant, or arraycopy-bounded");
        }
        Reading r;
        switch (args[0]) {
            case "p14-early-modcount": r = tree(); break;
            case "p15-shift-second": r = offset(); break;
            case "p15-empty-alias": r = emptyAlias(); break;
            case "p20-omit-last": r = lastCandidate(); break;
            default: throw new IllegalArgumentException(args[0]);
        }
        Class<?> loaded = Class.forName(args[0].startsWith("p14-") ? "org.apache.commons.collections4.list.TreeList"
                : args[0].startsWith("p15-") ? "org.apache.commons.lang3.ArrayUtils" : "com.google.common.primitives.Ints");
        boolean original = args[1].equals("original");
        String expectedReading;
        switch (args[0]) {
            case "p14-early-modcount": expectedReading = original ? "11" : "ConcurrentModificationException"; break;
            case "p15-shift-second": expectedReading = original ? "[11, 22, 33]" : "[11, 33, 0]"; break;
            case "p15-empty-alias": expectedReading = original ? "fresh=true,head[0]=11" : "fresh=false,head[0]=91"; break;
            default: expectedReading = original ? "1" : "-1";
        }
        boolean expectedPreserved = !args[1].equals("parent");
        boolean asRegistered = r.weak && r.preserved == expectedPreserved && r.strong == original
                && r.observed.equals(expectedReading);
        System.out.println("{\"variant\":\"" + args[0] + "\",\"side\":\"" + args[1] + "\",\"weak\":"
                + r.weak + ",\"strong\":" + r.strong + ",\"preserved\":" + r.preserved
                + ",\"observed\":\"" + r.observed + "\",\"loadedClassSha256\":\"" + classDigest(loaded)
                + "\",\"driverSha256\":\"" + classDigest(SeedObservers.class) + "\",\"asRegistered\":" + asRegistered + "}");
        if (!asRegistered) {
            throw new AssertionError("Observer outcome differs from registration");
        }
    }
}
