import org.apache.avro.Conversions;
import org.apache.avro.generic.GenericFixed;
import org.apache.avro.util.TimePeriod;

/** The duration conversion of the landing. The parent has neither the class nor the logical type. */
public class Study {
    static final int A = 0x01020304, B = 0x7f0000f1, C = 0x40506070;

    static TimePeriod decode(int months, int days, int millis) {
        return new Conversions.DurationConversion().fromFixed(new Bytes.Word(Bytes.pack(months, days, millis)), null, null);
    }

    static boolean holds(int months, int days, int millis) {
        TimePeriod t = decode(months, days, millis);
        return t.getMonths() == (months & 0xffffffffL) && t.getDays() == (days & 0xffffffffL)
            && t.getMillis() == (millis & 0xffffffffL);
    }

    /** One arbitrary word at a time, with sentinels in the other two fields. */
    public static boolean months(int w) { return holds(w, B, C); }
    public static boolean days(int w) { return holds(A, w, C); }
    public static boolean millis(int w) { return holds(A, B, w); }

    /** Three arbitrary words together. */
    public static boolean all(int months, int days, int millis) { return holds(months, days, millis); }

    /** The other direction, read back byte by byte. No reader of the library takes part. */
    public static boolean reverse(int months, int days, int millis) {
        TimePeriod t = TimePeriod.of(months & 0xffffffffL, days & 0xffffffffL, millis & 0xffffffffL);
        byte[] b = new Conversions.DurationConversion().toFixed(t, null, null).bytes();
        return b.length == 12 && Bytes.word(b, 0) == (months & 0xffffffffL) && Bytes.word(b, 4) == (days & 0xffffffffL)
            && Bytes.word(b, 8) == (millis & 0xffffffffL);
    }

    /** Swapped fields, which a matching writer would undo. */
    public static boolean swapped(int months, int days) {
        TimePeriod t = decode(months, days, C);
        return t.getMonths() == (days & 0xffffffffL) && t.getDays() == (months & 0xffffffffL);
    }

    /** A word read with its sign. */
    public static boolean signed(int w) { return decode(A, B, w).getMillis() == w; }
}
