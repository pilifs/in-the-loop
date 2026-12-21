import org.apache.commons.lang3.BitField;

public class Study {
    public static boolean highByte(int x) {
        return new BitField(0xFF000000).getValue(x) == (x & 0xffffffffL) / 16777216L;
    }
    public static boolean highNibble(long x) {
        // Unsigned x = (x mod 2^63) + (x < 0 ? 2^63 : 0). Divide each term by 2^60.
        long q = (x & Long.MAX_VALUE) / 1152921504606846976L + (x < 0 ? 8 : 0);
        return new BitField(0xF000000000000000L).getValue(x) == q;
    }
    public static boolean control(int x) {
        return new BitField(0xFF000000).getValue(x) == 127;
    }
    public static boolean wrong(int x) {
        return new BitField(0xFF000000).getValue(x) == 255;
    }
}
