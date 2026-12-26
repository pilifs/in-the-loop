import java.io.IOException;
import org.apache.commons.io.output.ByteArrayOutputStream;

/** T4 · A byte written count times stands count times behind what was there, across the buffers the stream grows by. */
public class Study {
    /** T4.1: any bytes in front, any first buffer and any byte, up to five times. A negative count writes nothing. */
    public static boolean repeated(byte[] front, int size, int b, int count) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(size);
        out.write(front, 0, front.length);
        if (out.writeRepeat(b, count) != out) return false;
        byte[] all = out.toByteArray();
        if (out.size() != all.length || all.length != front.length + (count > 0 ? count : 0)) return false;
        for (int i = 0; i < all.length; i++) if (all[i] != (i < front.length ? front[i] : (byte) b)) return false;
        return true;
    }

    /** T4.2: the size after any number of bytes, whatever the first buffer was. */
    public static boolean counted(int size, int count) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(size);
        out.writeRepeat(7, count);
        return out.size() == count;
    }

    /** Positive control: three bytes into a buffer of one. */
    public static boolean control(int count) throws IOException {
        return repeated(new byte[] {4}, 1, -1, count);
    }

    /** False control: the count is the size, whatever was there. */
    public static boolean forgets(int count) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(1);
        out.write(4);
        out.writeRepeat(9, count);
        return out.size() == count;
    }
}
