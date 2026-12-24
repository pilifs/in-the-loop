import java.math.BigInteger;
import java.util.Random;
import org.apache.commons.lang3.math.Fraction;

/** All 1,024 registered pairs, then random numerators, against the rational quotient over BigInteger. */
public class Table {
    static int calls, wrong, exceptions;
    static String first = "-";

    static String expected(int a, int b, int c, int d) {
        if (c == 0) return "ArithmeticException";
        BigInteger num = BigInteger.valueOf(a).multiply(BigInteger.valueOf(d)), den = BigInteger.valueOf(b).multiply(BigInteger.valueOf(c));
        if (den.signum() < 0) { num = num.negate(); den = den.negate(); }
        BigInteger g = num.gcd(den);
        num = num.divide(g);
        den = den.divide(g);
        if (num.bitLength() > 31 || den.bitLength() > 31) return "ArithmeticException";
        return num + "/" + den;
    }

    static String actual(int a, int b, int c, int d) {
        try {
            Fraction r = Fraction.getFraction(a, b).divideBy(Fraction.getFraction(c, d));
            return r.getNumerator() + "/" + r.getDenominator();
        } catch (ArithmeticException e) {
            return "ArithmeticException";
        }
    }

    static void check(int a, int b, int c, int d) {
        calls++;
        String e = expected(a, b, c, d);
        if (e.startsWith("A")) exceptions++;
        if (!e.equals(actual(a, b, c, d)) && wrong++ == 0) first = a + "/" + b + ":" + c + "/" + d;
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first + " " + exceptions);
        calls = wrong = exceptions = 0;
        first = "-";
    }

    public static void main(String[] args) {
        int[] tops = {Integer.MIN_VALUE, Integer.MIN_VALUE + 1, -2, -1, 0, 1, 2, Integer.MAX_VALUE}, unders = {1, 2, 3, Integer.MAX_VALUE};
        for (int a : tops) for (int b : unders) for (int c : tops) for (int d : unders) check(a, b, c, d);
        report("grid");
        Random random = new Random(1865);
        for (int i = 0; i < 20000; i++) {
            int n = random.nextInt() << random.nextInt(32);
            for (int c : tops) check(n, unders[i & 3], c, unders[i >> 2 & 3]);
        }
        report("free");
    }
}
