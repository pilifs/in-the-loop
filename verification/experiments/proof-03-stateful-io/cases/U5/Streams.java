import it.unimi.dsi.fastutil.io.FastMultiByteArrayInputStream;
import java.io.IOException;

/** U5 · What java.io promises, asked of fastutil's stream over several arrays, and what the library itself promises of a place. */
public class Streams {
    private static Promise<byte[]> slab(byte[] text) {
        return Promise.of(new FastMultiByteArrayInputStream(text), text);
    }

    public static boolean slabSkips(byte[] text, int p, long n) throws IOException { return slab(text).skips(p, n); }
    public static boolean slabEmpties(byte[] text, int p) throws IOException { return slab(text).empties(p); }
    public static boolean slabSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return slab(text).slices(p, into, off, len, cell); }
    public static boolean slabHistory(byte[] text, int steps, int script, long asked) throws IOException { return slab(text).history(steps, script, asked); }

    /** After p reads and a skip the stream is put at any place of the text and goes on from there. */
    public static boolean slabPositions(byte[] text, int p, long n, int to) throws IOException {
        FastMultiByteArrayInputStream in = new FastMultiByteArrayInputStream(text);
        Promise<byte[]> law = Promise.of(in, text);
        if (!law.skips(p, n)) return false;
        in.position(to);
        return in.position() == to && law.from(to);
    }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return slab(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return slab(new byte[] {1, 2, 3, 4}).pass(asked) == asked;
    }
}
