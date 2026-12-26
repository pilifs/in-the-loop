import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import org.apache.avro.Conversions;

/** I7 · What a view decodes to beside what its whole backing array decodes to, compared by value and by exception class. */
public class Viewed {
    /** The decoded value, or the exception that decoding ended in. */
    static Object outcome(ByteBuffer view) {
        try {
            return new Conversions.BigDecimalConversion().fromBytes(view, null, null);
        } catch (RuntimeException e) {
            return e;
        }
    }

    static boolean alike(Object a, Object b) {
        if (a instanceof BigDecimal && b instanceof BigDecimal) {
            BigDecimal d = (BigDecimal) a, e = (BigDecimal) b;
            return d.scale() == e.scale() && d.unscaledValue().equals(e.unscaledValue());
        }
        return a.getClass() == b.getClass();
    }

    /** I7.15, the mechanism: position, limit and offset of the view decide nothing. */
    public static boolean viewIgnored(byte[] all, int off, int len) {
        return alike(outcome(ByteBuffer.wrap(all, off, len).slice()), outcome(ByteBuffer.wrap(all)));
    }

    /** Positive control: one byte of magnitude and a scale of 2 decode to a value, and nothing at all to an exception. */
    public static boolean control(int unscaled) {
        Object value = outcome(ByteBuffer.wrap(new byte[] {2, (byte) unscaled, 4}));
        return value instanceof BigDecimal && ((BigDecimal) value).scale() == 2 && outcome(ByteBuffer.wrap(new byte[0])) instanceof RuntimeException;
    }

    /** False control: every array decodes to a value. */
    public static boolean alwaysDecodes(int unscaled) {
        return outcome(ByteBuffer.wrap(new byte[] {2, (byte) unscaled})) instanceof BigDecimal;
    }
}
