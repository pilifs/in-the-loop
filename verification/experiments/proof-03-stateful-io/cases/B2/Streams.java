import it.unimi.dsi.fastutil.io.FastBufferedInputStream;
import java.io.IOException;

/** B2 · fastutil's buffered stream with a buffer of any size, over a source that goes as little ahead as the caller likes. */
public class Streams {
    private static Promise<byte[]> fast(byte[] text, int room, char[] pace) {
        return Promise.of(new FastBufferedInputStream(new Paced.Bytes(text, pace), room), text);
    }

    public static boolean fastEmpties(byte[] text, int room, char[] pace, int p) throws IOException { return fast(text, room, pace).empties(p); }
    public static boolean fastSkips(byte[] text, int room, char[] pace, int p, long n) throws IOException { return fast(text, room, pace).skips(p, n); }
    public static boolean fastSlices(byte[] text, int room, char[] pace, int p, byte[] into, int off, int len, int cell) throws IOException { return fast(text, room, pace).slices(p, into, off, len, cell); }
    public static boolean fastHistory(byte[] text, int room, char[] pace, int steps, int script, long asked) throws IOException { return fast(text, room, pace).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read, over a source that gives one at a time. */
    public static boolean control(int asked) throws IOException { return fast(new byte[] {1, 2, 3, 4}, 3, new char[] {1, 1, 1, 1}).skips(1, asked); }

    /** False on purpose: a skip goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException { return fast(new byte[] {1, 2, 3, 4}, 3, new char[0]).pass(asked) == asked; }
}
