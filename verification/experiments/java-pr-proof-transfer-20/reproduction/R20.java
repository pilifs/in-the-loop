import com.google.common.primitives.Ints;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class R20 {
    private int legacyCalls;
    private int rangedCalls;
    private int intervals;
    private int aliasIntervals;
    private int found;
    private int rangeBlindDifferences;
    private final Method ranged;

    private R20(Method ranged) {
        this.ranged = ranged;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !(args[0].equals("merge") || args[0].equals("parent"))) {
            throw new IllegalArgumentException("R20 merge|parent");
        }
        Method method;
        try {
            method = Ints.class.getMethod("indexOf", int[].class, int[].class, int.class, int.class);
        } catch (NoSuchMethodException absent) {
            method = null;
        }
        boolean onMerge = args[0].equals("merge");
        if ((method != null) != onMerge) {
            throw new AssertionError("unexpected availability of the ranged sub-array signature");
        }
        R20 run = new R20(method);
        for (int n = 0; n <= 4; n++) {
            for (int pattern = 0; pattern < (1 << n); pattern++) {
                int[] haystack = binary(n, pattern);
                for (int m = 0; m <= 3; m++) {
                    for (int targetPattern = 0; targetPattern < (1 << m); targetPattern++) {
                        run.checkPair(haystack, binary(m, targetPattern));
                    }
                }
                if (n <= 3) {
                    run.checkPair(haystack, haystack);
                }
            }
        }
        if (run.legacyCalls != 480 || run.intervals != 5376 || run.aliasIntervals != 111
                || run.rangedCalls != (onMerge ? 5376 : 0) || run.found != 912 || run.rangeBlindDifferences != 1784) {
            throw new AssertionError("incomplete workload " + run.counts());
        }
        System.out.println("R20 side=" + args[0] + " rangedSignature=" + (onMerge ? "present" : "absent")
                + " " + run.counts() + " frames=preserved");
    }

    private void checkPair(int[] haystack, int[] target) throws Exception {
        int[] savedHaystack = haystack.clone();
        int[] savedTarget = target.clone();
        List<Integer> sequence = numbers(savedHaystack);
        List<Integer> sought = numbers(savedTarget);
        int legacyExpected = Collections.indexOfSubList(sequence, sought);
        int legacy = Ints.indexOf(haystack, target);
        if (legacy != legacyExpected) {
            throw new AssertionError("legacy " + sequence + " " + sought + " expected=" + legacyExpected + " got=" + legacy);
        }
        checkFrame(haystack, target, savedHaystack, savedTarget);
        legacyCalls++;
        for (int from = 0; from <= haystack.length; from++) {
            for (int to = from; to <= haystack.length; to++) {
                int relative = Collections.indexOfSubList(sequence.subList(from, to), sought);
                int expected = relative < 0 ? -1 : from + relative;
                intervals++;
                if (haystack == target) {
                    aliasIntervals++;
                }
                if (expected >= 0) {
                    found++;
                }
                if (expected != legacyExpected) {
                    rangeBlindDifferences++;
                }
                if (ranged != null) {
                    int result = (Integer) ranged.invoke(null, haystack, target, from, to);
                    if (result != expected) {
                        throw new AssertionError("ranged " + sequence + " " + sought + " [" + from + "," + to
                                + ") expected=" + expected + " got=" + result);
                    }
                    checkFrame(haystack, target, savedHaystack, savedTarget);
                    rangedCalls++;
                    if (from == 1 && to == 3 && sequence.equals(List.of(0, 1, 0)) && sought.equals(List.of(0))) {
                        System.out.println("R20 witness hay=010 target=0 from=1 to=3 legacy=" + legacy + " ranged=" + result);
                    }
                }
            }
        }
    }

    private String counts() {
        return "legacyCalls=" + legacyCalls + " rangedCalls=" + rangedCalls + " oracleIntervals=" + intervals
                + " aliasIntervals=" + aliasIntervals + " oracleFound=" + found
                + " rangeBlindDifferences=" + rangeBlindDifferences;
    }

    private static void checkFrame(int[] haystack, int[] target, int[] savedHaystack, int[] savedTarget) {
        if (!Arrays.equals(haystack, savedHaystack) || !Arrays.equals(target, savedTarget)) {
            throw new AssertionError("input array changed");
        }
    }

    private static int[] binary(int length, int pattern) {
        int[] word = new int[length];
        for (int i = 0; i < length; i++) {
            word[i] = (pattern >> i) & 1;
        }
        return word;
    }

    private static List<Integer> numbers(int[] word) {
        List<Integer> result = new ArrayList<>(word.length);
        for (int digit : word) {
            result.add(digit);
        }
        return result;
    }
}
