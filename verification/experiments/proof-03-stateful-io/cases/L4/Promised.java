import java.io.IOException;
import org.springframework.util.FastByteArrayOutputStream;

/** L4 · What java.io promises, asked of the stream that Spring reads its own output back with. Promise reads the caller's own array. */
public class Promised {
    private static Promise<byte[]> block(byte[] text) throws IOException {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream(2);
        out.write(text);
        return Promise.of(out.getInputStream(), text);
    }

    public static boolean blockSkips(byte[] text, int p, long n) throws IOException { return block(text).skips(p, n); }
    public static boolean blockEmpties(byte[] text, int p) throws IOException { return block(text).empties(p); }
    public static boolean blockSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return block(text).slices(p, into, off, len, cell); }
    public static boolean blockHistory(byte[] text, int steps, int script, long asked) throws IOException { return block(text).history(steps, script, asked); }
}
