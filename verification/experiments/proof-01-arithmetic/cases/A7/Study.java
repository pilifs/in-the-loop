import org.apache.commons.numbers.core.ArithmeticUtils;

/** The long power at its one changed input, its neighbours and its special bases. */
public class Study {
    /** The outcome as a class: 0 a value, 1 ArithmeticException, 2 IllegalArgumentException. */
    static int outcome(long k, int e) {
        try {
            ArithmeticUtils.pow(k, e);
            return 0;
        } catch (ArithmeticException x) {
            return 1;
        } catch (IllegalArgumentException x) {
            return 2;
        }
    }

    public static boolean minimum(int s) { return outcome(-2L, 63) == 0 && ArithmeticUtils.pow(-2L, 63) == Long.MIN_VALUE; }
    public static boolean overflows(int s) { return outcome(-2L, 63) == 1; }

    /** (+2,63) and (-2,64) overflow, (-2,62) is 2^62. */
    public static boolean neighbours(int s) {
        switch (s) {
            case 0: return outcome(2L, 63) == 1;
            case 1: return outcome(-2L, 64) == 1;
            default: return outcome(-2L, 62) == 0 && ArithmeticUtils.pow(-2L, 62) == 1L << 62;
        }
    }

    /** Bases -1, 0 and 1 at every nonnegative exponent. */
    public static boolean specialBases(int s, int e) {
        switch (s) {
            case 0: return ArithmeticUtils.pow(0L, e) == (e == 0 ? 1L : 0L);
            case 1: return ArithmeticUtils.pow(1L, e) == 1L;
            default: return ArithmeticUtils.pow(-1L, e) == ((e & 1) == 0 ? 1L : -1L);
        }
    }

    /** Every base with a negative exponent, registered apart from the rest. */
    public static boolean negativeExponent(long k, int e) { return outcome(k, e) == 2; }

    /** Every base of magnitude two or more overflows past exponent 63. */
    public static boolean largeExponent(long k, int e) { return outcome(k, e) == 1; }
}
