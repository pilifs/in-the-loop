import java.math.BigInteger;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import org.springframework.boot.convert.DurationStyle;

public class Study {
    static BigInteger oracle(long m, int r) {
        BigInteger thousand = BigInteger.valueOf(1000);
        return BigInteger.valueOf(m).multiply(thousand).add(BigInteger.valueOf(r)).divide(thousand);
    }
    public static boolean print(long m, int r) {
        Duration d = Duration.of(m,ChronoUnit.MICROS).plusNanos(r);
        BigInteger q = oracle(m,r);
        boolean overflow = q.bitLength() > 63;
        String text;
        try { text = DurationStyle.SIMPLE.print(d,ChronoUnit.MICROS); }
        catch (ArithmeticException ex) { return overflow; }
        return !overflow && text.equals(q.toString()+"us");
    }
    public static boolean parse(long m, int r) {
        Duration d = Duration.of(m,ChronoUnit.MICROS).plusNanos(r);
        String text;
        try { text = DurationStyle.SIMPLE.print(d,ChronoUnit.MICROS); }
        catch (ArithmeticException ex) { return true; }
        Duration actual = DurationStyle.SIMPLE.parse(text);
        return actual.equals(Duration.of(oracle(m,r).longValueExact(), ChronoUnit.MICROS));
    }
    public static boolean control(int r) { return print(-1L,r) && parse(-1L,r); }
    public static boolean wrong(int r) {
        return DurationStyle.SIMPLE.print(Duration.of(-1,ChronoUnit.MICROS).plusNanos(r),ChronoUnit.MICROS).equals("-2us");
    }
}
