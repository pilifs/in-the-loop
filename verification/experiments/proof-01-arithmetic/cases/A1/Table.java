import java.math.BigInteger;
import java.util.Random;
import org.apache.commons.lang3.BitField;

/** The JDK's own counts and the deployed fields against BigInteger, on every single bit and on mixed patterns. */
public class Table {
    static int calls, wrong;
    static String first = "-";

    static void check(boolean ok, String at) {
        calls++;
        if (!ok && wrong++ == 0) first = at;
    }

    static void report(String name) {
        System.out.println(name + " " + calls + " " + wrong + " " + first);
        calls = wrong = 0;
        first = "-";
    }

    static int lowest(BigInteger unsigned, int width) { return unsigned.signum() == 0 ? width : unsigned.getLowestSetBit(); }

    public static void main(String[] args) {
        BigInteger two64 = BigInteger.ONE.shiftLeft(64), two32 = BigInteger.ONE.shiftLeft(32);
        long[] seeds = new long[20000];
        Random random = new Random(1749);
        int n = 0;
        seeds[n++] = 0;
        for (int i = 0; i < 64; i++) seeds[n++] = 1L << i;
        for (int i = 0; i < 64; i++) seeds[n++] = -1L << i;
        for (int i = 0; i < 64; i++) seeds[n++] = Long.MIN_VALUE | 1L << i;
        while (n < seeds.length) seeds[n++] = random.nextLong() << random.nextInt(64);
        // Two passes, so that the second runs compiled code and its intrinsic.
        for (int pass = 0; pass < 2; pass++) {
            for (long x : seeds) check(Long.numberOfTrailingZeros(x) == lowest(BigInteger.valueOf(x).mod(two64), 64), "" + x);
        }
        report("longZeros");
        for (int pass = 0; pass < 2; pass++) {
            for (long s : seeds) { int x = (int) s; check(Integer.numberOfTrailingZeros(x) == lowest(BigInteger.valueOf(x).mod(two32), 32), "" + x); }
        }
        report("intZeros");
        for (long s : seeds) {
            for (int x : new int[] {(int) s, (int) (s >>> 32)}) {
                check(new BitField(0xFF000000).getValue(x) == BigInteger.valueOf(x).mod(two32).shiftRight(24).intValueExact(), "" + x);
            }
        }
        report("highByte");
        for (long x : seeds) check(new BitField(0xF000000000000000L).getValue(x) == BigInteger.valueOf(x).mod(two64).shiftRight(60).longValueExact(), "" + x);
        report("highNibble");
    }
}
