import org.apache.avro.Schema;
import org.apache.avro.generic.GenericFixed;

/** What both pins have: a fixed value of twelve bytes, written by hand in little-endian order. */
public class Bytes {
    /** A caller's own GenericFixed. The conversion reads its bytes alone. */
    static final class Word implements GenericFixed {
        private final byte[] bytes;
        Word(byte[] bytes) { this.bytes = bytes; }
        @Override public byte[] bytes() { return bytes; }
        @Override public Schema getSchema() { return null; }
    }

    static byte[] pack(int months, int days, int millis) {
        return new byte[] {
            (byte) months, (byte) (months >> 8), (byte) (months >> 16), (byte) (months >> 24),
            (byte) days, (byte) (days >> 8), (byte) (days >> 16), (byte) (days >> 24),
            (byte) millis, (byte) (millis >> 8), (byte) (millis >> 16), (byte) (millis >> 24)};
    }

    /** The word at a byte offset, assembled byte by byte. */
    static long word(byte[] b, int at) {
        return (b[at] & 0xffL) | (b[at + 1] & 0xffL) << 8 | (b[at + 2] & 0xffL) << 16 | (b[at + 3] & 0xffL) << 24;
    }

    /** The physical record round-trips on either pin. */
    public static boolean physical(int months, int days, int millis) {
        GenericFixed fixed = new Word(pack(months, days, millis));
        byte[] b = fixed.bytes();
        return b.length == 12 && word(b, 0) == (months & 0xffffffffL) && word(b, 4) == (days & 0xffffffffL)
            && word(b, 8) == (millis & 0xffffffffL);
    }
}
