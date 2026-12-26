package claims;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PushbackInputStream;
import java.nio.charset.StandardCharsets;

/** What the wrappers of {@code java.io} leave of a stream: the bytes in order, a mark, a value put together from bytes. */
public final class Wrappers {
    /** A buffer of two between the caller and the bytes changes neither them nor their order. */
    public static boolean buffered(byte[] all) throws IOException {
        BufferedInputStream in = new BufferedInputStream(new ByteArrayInputStream(all), 2);
        for (byte b : all) if (in.read() != (b & 0xff)) return false;
        return in.read() == -1;
    }

    /** After a reset the bytes come again, up to the limit of the mark. */
    public static boolean marked(byte[] all) throws IOException {
        if (all.length < 3) return true;
        BufferedInputStream in = new BufferedInputStream(new ByteArrayInputStream(all), 2);
        in.read();
        in.mark(2);
        int second = in.read(), third = in.read();
        in.reset();
        return in.read() == second && in.read() == third;
    }

    /** Wrong: a mark is given up once more is read than its limit and the buffer hold. */
    public static boolean marksForever(byte[] all) {
        BufferedInputStream in = new BufferedInputStream(new ByteArrayInputStream(all), 2);
        in.mark(1);
        try {
            for (int i = 0; i < 4; i++) in.read();
            in.reset();
            return true;
        } catch (IOException given) {
            return false;
        }
    }

    /** What is written through a buffer is all there after a flush, and not before. */
    public static boolean drained(byte[] all) throws IOException {
        ByteArrayOutputStream to = new ByteArrayOutputStream();
        BufferedOutputStream out = new BufferedOutputStream(to, 4);
        for (byte b : all) out.write(b);
        if (all.length <= 4 && to.size() != 0) return false;
        out.flush();
        return to.size() == all.length;
    }

    /** A long is its eight bytes, the first the highest, read and written again. */
    public static boolean longs(byte[] all) throws IOException {
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(all));
        long value;
        try {
            value = in.readLong();
        } catch (EOFException cut) {
            return all.length < 8;
        }
        ByteArrayOutputStream to = new ByteArrayOutputStream();
        new DataOutputStream(to).writeLong(value);
        byte[] again = to.toByteArray();
        for (int i = 0; i < 8; i++) if (again[i] != all[i]) return false;
        return again.length == 8 && (value < 0) == (all[0] < 0);
    }

    /** An unsigned short is no negative number, and an int is one where its first byte is. */
    public static boolean ints(byte[] all) throws IOException {
        if (all.length < 6) return true;
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(all));
        int low = in.readUnsignedShort(), value = in.readInt();
        return low == ((all[0] & 0xff) << 8 | all[1] & 0xff) && (value & 0xff) == (all[5] & 0xff) && value >>> 24 == (all[2] & 0xff);
    }

    /** A byte put back is the next one read. */
    public static boolean pushedBack(byte[] all) throws IOException {
        PushbackInputStream in = new PushbackInputStream(new ByteArrayInputStream(all));
        int first = in.read();
        if (first < 0) return all.length == 0;
        in.unread(first);
        return in.read() == first && in.read() == (all.length > 1 ? all[1] & 0xff : -1);
    }

    /** Through a decoder an ASCII byte is its character, and a byte above it is no single character of UTF-8. */
    public static boolean decoded(byte[] all) throws IOException {
        if (all.length != 1) return true;
        InputStreamReader in = new InputStreamReader(new ByteArrayInputStream(all), StandardCharsets.UTF_8);
        return in.read() == (all[0] >= 0 ? all[0] : 0xfffd) && in.read() == -1;
    }

    public static void main(String[] args) throws IOException {
        for (byte[] all : new byte[][] {{}, {1}, {-1}, {1, -2}, {1, 2, 3}, {5, 6, 7, 8, 9}, {-1, 2, -3, 4, 5, 6}, {1, 2, 3, 4, 5, 6, 7, 8}, {-128, 0, 0, 0, 0, 0, 0, 1, 9}})
            if (!buffered(all) || !marked(all) || !drained(all) || !longs(all) || !ints(all) || !pushedBack(all) || !decoded(all)) throw new AssertionError(java.util.Arrays.toString(all));
        if (marksForever(new byte[4]) || !marksForever(new byte[1])) throw new AssertionError();
    }
}
