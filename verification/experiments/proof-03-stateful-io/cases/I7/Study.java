import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import org.apache.avro.Conversions;

/** I7 · Equal remaining bytes at different backing offsets. One-byte magnitudes and one-byte scales, encoded here by hand. */
public class Study {
    static byte zigzag(int value) {
        return (byte) (value << 1 ^ value >> 31);
    }

    /** k bytes in front, then length 1, the unscaled byte and the scale, then t bytes behind. */
    static byte[] laid(byte[] front, int unscaled, int scale, byte[] behind) {
        byte[] all = new byte[front.length + 3 + behind.length];
        for (int i = 0; i < front.length; i++) all[i] = front[i];
        all[front.length] = 2;
        all[front.length + 1] = (byte) unscaled;
        all[front.length + 2] = zigzag(scale);
        for (int i = 0; i < behind.length; i++) all[front.length + 3 + i] = behind[i];
        return all;
    }

    static boolean decodes(ByteBuffer view, int unscaled, int scale) {
        BigDecimal d = new Conversions.BigDecimalConversion().fromBytes(view, null, null);
        return d.scale() == scale && d.unscaledValue().equals(BigInteger.valueOf(unscaled));
    }

    /** I7.1, the safe region: a heap buffer that starts at its array's first byte, whatever follows the value. */
    public static boolean fromStart(int unscaled, int scale, byte[] behind) {
        return decodes(ByteBuffer.wrap(laid(new byte[0], unscaled, scale, behind)), unscaled, scale);
    }

    /** I7.2: the same visible bytes behind a nonzero position. */
    public static boolean positioned(byte[] front, int unscaled, int scale) {
        return decodes(ByteBuffer.wrap(laid(front, unscaled, scale, new byte[0]), front.length, 3), unscaled, scale);
    }

    /** I7.3: the same visible bytes in a slice, whose position is zero and whose backing offset is not. */
    public static boolean sliced(byte[] front, int unscaled, int scale) {
        return decodes(ByteBuffer.wrap(laid(front, unscaled, scale, new byte[0]), front.length, 3).slice(), unscaled, scale);
    }

    /** I7.4: a view cut short of the value does not decode to it. The bytes past the limit are not the caller's to see. */
    public static boolean cutShort(int unscaled, int scale, int visible) {
        try {
            return !decodes(ByteBuffer.wrap(laid(new byte[0], unscaled, scale, new byte[0]), 0, visible), unscaled, scale);
        } catch (RuntimeException refused) {
            return true;
        }
    }

    static String outcome(ByteBuffer view) {
        try {
            BigDecimal d = new Conversions.BigDecimalConversion().fromBytes(view, null, null);
            return d.unscaledValue() + "@" + d.scale();
        } catch (RuntimeException e) {
            return e.getClass().getName();
        }
    }

    /** I7.5, the mechanism: what a heap view decodes to is what its whole backing array decodes to, exceptions included. */
    public static boolean viewIgnored(byte[] all, int off, int len) {
        return outcome(ByteBuffer.wrap(all, off, len).slice()).equals(outcome(ByteBuffer.wrap(all)));
    }

    /** Positive control: 12.30 keeps its scale. */
    public static boolean control(int scale) {
        return fromStart(123, scale, new byte[0]);
    }

    /** False control: numeric equality cannot tell 12.3 from 12.30, so a check by compareTo alone accepts another scale. */
    public static boolean scaleFree(int scale) {
        BigDecimal d = new Conversions.BigDecimalConversion().fromBytes(ByteBuffer.wrap(laid(new byte[0], 120, 2, new byte[0])), null, null);
        return d.compareTo(new BigDecimal(BigInteger.valueOf(12), scale)) == 0 && d.scale() == scale;
    }
}
