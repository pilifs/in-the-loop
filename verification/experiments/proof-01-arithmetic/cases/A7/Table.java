import java.math.BigInteger;
import org.apache.commons.numbers.core.ArithmeticUtils;

/** The deployed powers against BigInteger: the exact value where it fits, else ArithmeticException. */
public class Table {
    static int calls, wrong;
    static String first = "-";

    static String expected(long k, int e, int bits) {
        if (e < 0) return "IllegalArgumentException";
        BigInteger r = BigInteger.valueOf(k).abs().compareTo(BigInteger.ONE) <= 0 ? BigInteger.valueOf(k == 0 ? (e == 0 ? 1 : 0) : k == 1 || (e & 1) == 0 ? 1 : -1)
            : e > 64 ? BigInteger.ONE.shiftLeft(200) : BigInteger.valueOf(k).pow(e);
        return r.bitLength() < bits ? r.toString() : "ArithmeticException";
    }

    static void check(boolean wide, long k, int e) {
        calls++;
        String actual;
        try {
            actual = wide ? Long.toString(ArithmeticUtils.pow(k, e)) : Integer.toString(ArithmeticUtils.pow((int) k, e));
        } catch (ArithmeticException | IllegalArgumentException x) {
            actual = x.getClass().getSimpleName();
        }
        if (!actual.equals(expected(k, e, wide ? 64 : 32)) && wrong++ == 0) first = k + "^" + e + "=" + actual;
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first);
        calls = wrong = 0;
        first = "-";
    }

    public static void main(String[] args) {
        int[] exponents = new int[75];
        for (int i = 0; i < 70; i++) exponents[i] = i;
        exponents[70] = -1; exponents[71] = Integer.MIN_VALUE; exponents[72] = Integer.MAX_VALUE; exponents[73] = 1 << 30; exponents[74] = 127;
        for (int e : exponents) {
            for (long k = -300; k <= 300; k++) { check(true, k, e); }
            for (int s = 0; s < 64; s++) for (long d = -2; d <= 2; d++) { check(true, (1L << s) + d, e); check(true, -(1L << s) + d, e); }
            if (e > 1 && e < 64) {
                long root = (long) Math.pow(2, 63.0 / e);
                for (long d = -3; d <= 3; d++) { check(true, root + d, e); check(true, -root + d, e); }
            }
        }
        report("long");
        for (int e : exponents) {
            for (int k = -300; k <= 300; k++) check(false, k, e);
            for (int s = 0; s < 32; s++) for (int d = -2; d <= 2; d++) { check(false, (1 << s) + d, e); check(false, -(1 << s) + d, e); }
        }
        report("int");
    }
}
