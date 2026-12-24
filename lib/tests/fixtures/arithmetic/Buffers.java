import java.nio.BufferOverflowException;
import java.nio.BufferUnderflowException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;
import java.nio.LongBuffer;
import java.nio.ReadOnlyBufferException;

/** Words of a byte array through a buffer, beside the same bytes put together by hand. */
public class Buffers {
    static long word(byte[] b, int at, int width, boolean big) {
        long v = 0;
        for (int i = 0; i < width; i++) v |= (b[at + i] & 0xffL) << 8 * (big ? width - 1 - i : i);
        return v;
    }

    /** Ten bytes, the word between two sentinels. */
    static byte[] bytes(long x) {
        return new byte[] {9, (byte) x, (byte) (x >> 8), (byte) (x >> 16), (byte) (x >> 24), (byte) (x >> 32),
            (byte) (x >> 40), (byte) (x >> 48), (byte) (x >> 56), 7};
    }

    static ByteOrder order(boolean big) { return big ? ByteOrder.BIG_ENDIAN : ByteOrder.LITTLE_ENDIAN; }

    /** Every width at an odd place, by index and by position. */
    public static boolean read(long x, boolean big) {
        byte[] b = bytes(x);
        ByteBuffer buffer = ByteBuffer.wrap(b).order(order(big));
        if (buffer.getShort(1) != (short) word(b, 1, 2, big) || buffer.getChar(3) != (char) word(b, 3, 2, big)
            || buffer.getInt(1) != (int) word(b, 1, 4, big) || buffer.getLong(1) != word(b, 1, 8, big)) return false;
        buffer.position(1);
        return buffer.getInt() == (int) word(b, 1, 4, big) && buffer.getShort() == (short) word(b, 5, 2, big)
            && buffer.getChar() == (char) word(b, 7, 2, big) && buffer.position() == 9;
    }

    /** What is written lands in the order asked for and nowhere else. */
    public static boolean write(long x, boolean big) {
        byte[] b = new byte[16];
        b[0] = 3;
        ByteBuffer buffer = ByteBuffer.wrap(b, 1, 15).order(order(big));
        buffer.putLong(x).putInt((int) x).putShort((short) (x >> 32));
        return b[0] == 3 && b[15] == 0 && buffer.position() == 15 && word(b, 1, 8, big) == x
            && (int) word(b, 9, 4, big) == (int) x && (short) word(b, 13, 2, big) == (short) (x >> 32);
    }

    /** Views as ints and longs, from a place that is no multiple of their width. */
    public static boolean views(int x, long y, boolean big) {
        ByteBuffer buffer = ByteBuffer.allocate(21).order(order(big));
        buffer.position(1);
        IntBuffer ints = buffer.asIntBuffer();
        ints.put(x).put(~x);
        buffer.position(9);
        LongBuffer longs = buffer.asLongBuffer();
        longs.put(0, y);
        byte[] b = buffer.array();
        return ints.capacity() == 5 && longs.capacity() == 1 && b[0] == 0 && (int) word(b, 1, 4, big) == x
            && (int) word(b, 5, 4, big) == ~x && word(b, 9, 8, big) == y && ints.get(1) == ~x && longs.get() == y;
    }

    /** The words of a slice start where the slice does. */
    public static boolean slice(long x) {
        byte[] b = bytes(x);
        ByteBuffer slice = ByteBuffer.wrap(b, 3, 6).slice();
        return slice.getInt(1) == (int) word(b, 4, 4, true) && slice.order(ByteOrder.LITTLE_ENDIAN).getShort() == (short) word(b, 3, 2, false);
    }

    /** Any place in the array. */
    public static boolean anywhere(long x, int at, boolean big) {
        byte[] b = bytes(x);
        ByteBuffer buffer = ByteBuffer.wrap(b).order(order(big));
        if (at < 0 || at > 6) {
            try {
                buffer.getInt(at);
                return false;
            } catch (IndexOutOfBoundsException expected) {
                return true;
            }
        }
        int read = buffer.getInt(at);
        buffer.putInt(at, ~read);
        return read == (int) word(bytes(x), at, 4, big) && ~read == (int) word(b, at, 4, big);
    }

    /** One byte too few, on every side. */
    public static boolean refused(int x) {
        ByteBuffer three = ByteBuffer.allocate(3);
        try { three.getInt(); return false; } catch (BufferUnderflowException expected) { }
        try { three.putInt(x); return false; } catch (BufferOverflowException expected) { }
        IntBuffer none = three.asIntBuffer();
        try { none.get(); return false; } catch (BufferUnderflowException expected) { }
        try { none.put(x); return false; } catch (BufferOverflowException expected) { }
        try { ByteBuffer.allocate(4).asReadOnlyBuffer().asIntBuffer().put(x); return false; } catch (ReadOnlyBufferException expected) { }
        return three.position() == 0 && none.capacity() == 0;
    }

    /** A float is the int of its bytes, whatever the encoding of a NaN. */
    public static boolean floats(int x, boolean big) {
        ByteBuffer buffer = ByteBuffer.allocate(8).order(order(big));
        buffer.putInt(x).putFloat(Float.intBitsToFloat(x)).flip();
        float a = buffer.getFloat(), b = buffer.getFloat();
        return a == b || a != a && b != b;
    }

    /** The native order is one of the two. */
    public static boolean nativeOrder(int x) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes(x)).order(ByteOrder.nativeOrder());
        return buffer.getInt(1) == x || buffer.getInt(1) == Integer.reverseBytes(x);
    }

    /** False: which one it is depends on the machine. */
    public static boolean nativeIsLittle(int x) {
        return ByteBuffer.wrap(bytes(x)).order(ByteOrder.nativeOrder()).getInt(1) == x;
    }

    /** False: a new buffer reads big-endian words. */
    public static boolean littleByDefault(int x) { return ByteBuffer.wrap(bytes(x)).getInt(1) == x; }

    /** False: the view keeps the order the buffer had when it was made. */
    public static boolean viewFollowsTheOrder(int x) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes(x)).order(ByteOrder.LITTLE_ENDIAN);
        buffer.position(1);
        IntBuffer view = buffer.asIntBuffer();
        buffer.order(ByteOrder.BIG_ENDIAN);
        return view.get(0) == Integer.reverseBytes(x);
    }

    public static void main(String[] args) {
        java.util.Random random = new java.util.Random(7);
        for (int i = 0; i < 20_000; i++) {
            long x = random.nextLong(), y = random.nextLong();
            boolean big = random.nextBoolean();
            if (!read(x, big) || !write(x, big) || !views((int) x, y, big) || !slice(x) || !anywhere(x, random.nextInt(12) - 3, big)
                || !refused((int) x) || !floats((int) x, big) || !nativeOrder((int) x)) throw new AssertionError(x + " " + y + " " + big);
        }
        if (littleByDefault(1) || viewFollowsTheOrder(1)) throw new AssertionError();
    }
}
