import it.unimi.dsi.fastutil.io.FastByteArrayInputStream;
import java.io.IOException;

/** L2 · What java.io promises, asked of an input stream of fastutil. Promise reads the caller's own array, whatever its length. */
public class Promised {
    private static Promise<byte[]> array(byte[] text) {
        return Promise.of(new FastByteArrayInputStream(text), text);
    }

    public static boolean arraySkips(byte[] text, int p, long n) throws IOException { return array(text).skips(p, n); }
    public static boolean arrayEmpties(byte[] text, int p) throws IOException { return array(text).empties(p); }
    public static boolean arraySlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return array(text).slices(p, into, off, len, cell); }
    public static boolean arrayResets(byte[] text, int p, int limit, int q, int n) throws IOException { return array(text).resets(p, limit, q, n); }
    public static boolean arrayUnmarked(byte[] text, int p) throws IOException { return array(text).unmarked(p); }
    public static boolean arrayHistory(byte[] text, int steps, int script, long asked) throws IOException { return array(text).history(steps, script, asked); }
}
