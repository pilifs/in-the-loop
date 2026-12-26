package claims;

import java.math.BigDecimal;
import java.math.BigInteger;

public final class DecimalBytes {
    public static boolean exact(boolean negative, boolean wide) {
        byte high = negative ? (byte)-128 : 127;
        byte[] bytes = wide ? new byte[]{high, (byte)255} : new byte[]{high};
        BigInteger integer = new BigInteger(bytes);
        BigDecimal decimal = new BigDecimal(integer, negative ? 2 : 0);
        int expected = wide ? high * 256 + 255 : high;
        bytes[0] = 0;
        return decimal.unscaledValue().intValueExact() == expected && decimal.scale() == (negative ? 2 : 0);
    }

    public static boolean empty() {
        try {
            new BigInteger(new byte[0]);
            return false;
        } catch (NumberFormatException expected) {
            return true;
        }
    }

    /** The class keeps one object for each value from -16 to 16, the same one its named constants are. */
    public static boolean small(int n) {
        BigInteger value = BigInteger.valueOf(n);
        boolean kept = n >= -16 && n <= 16;
        return value == BigInteger.valueOf(n) == kept
            && value.equals(new BigInteger(new byte[]{(byte)n})) && value.intValueExact() == n && value.signum() == Integer.signum(n)
            && value == BigInteger.ZERO == (n == 0) && value == BigInteger.ONE == (n == 1)
            && value == BigInteger.TWO == (n == 2) && value == BigInteger.TEN == (n == 10);
    }

    /** The decimal digits of a value and none of its scale. */
    public static boolean digits(int n) {
        return new BigDecimal(BigInteger.valueOf(n), 3).precision() == (n > -10 && n < 10 ? 1 : n > -100 && n < 100 ? 2 : 3);
    }

    public static boolean wrongSign() {
        return new BigDecimal(new BigInteger(new byte[]{(byte)128}), 2).unscaledValue().intValueExact() == 128;
    }

    public static void main(String[] args) {
        for (boolean negative : new boolean[]{false, true})
            for (boolean wide : new boolean[]{false, true})
                if (!exact(negative, wide)) throw new AssertionError();
        if (!empty() || wrongSign()) throw new AssertionError();
        for (int n = -128; n < 128; n++) if (!small(n) || !digits(n)) throw new AssertionError(n);
    }
}
