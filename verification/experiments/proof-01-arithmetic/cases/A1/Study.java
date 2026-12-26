import org.apache.commons.lang3.BitField;

/** Unsigned fields read out of signed holders, and the bit count the constructor of BitField needs. */
public class Study {
    /** floor(unsigned32(x) / 2^24): the holder is widened as an unsigned value first. */
    public static boolean highByte(int x) {
        return new BitField(0xFF000000).getValue(x) == (x & 0xffffffffL) / 16777216L;
    }

    /** floor(unsigned64(x) / 2^60). Unsigned x is (x mod 2^63) + (x < 0 ? 2^63 : 0). Each term is divided by 2^60. */
    public static boolean highNibble(long x) {
        long q = (x & Long.MAX_VALUE) / 1152921504606846976L + (x < 0 ? 8 : 0);
        return new BitField(0xF000000000000000L).getValue(x) == q;
    }

    /** Only the low 24 bits of the holder differ, so the field reads the same. */
    public static boolean lowBitsIgnored(int x, int low) {
        BitField field = new BitField(0xFF000000);
        return field.getValue(x) == field.getValue((x & 0xFF000000) | (low & 0x00FFFFFF));
    }

    public static boolean isMinusOne(int x) { return new BitField(0xFF000000).getValue(x) == -1; }
    public static boolean is255(int x) { return new BitField(0xFF000000).getValue(x) == 255; }
    public static boolean is127(int x) { return new BitField(0xFF000000).getValue(x) == 127; }

    /** A mask of one arbitrary bit reads that bit. The shift is then an arbitrary count. */
    public static boolean singleBit(long x, int bit) {
        long mask = 1L << bit;
        return new BitField(mask).getValue(x) == ((x & mask) == 0 ? 0L : 1L);
    }

    /** The mutant an unsigned field must exclude: a sign-extending shift. */
    public static boolean arithmeticShift(int x) {
        return ((x & 0xFF000000) >> 24) == (x & 0xffffffffL) / 16777216L;
    }
}
