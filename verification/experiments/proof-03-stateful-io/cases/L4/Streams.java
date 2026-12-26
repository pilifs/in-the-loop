import java.io.IOException;
import org.springframework.util.FastByteArrayOutputStream;

/** L4 · The law of java.io, asked of the stream that Spring reads its own output back with. */
public class Streams {
    /** Blocks of two bytes, so that a text of four has two. */
    private static Law block(byte[] text) throws IOException {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream(2);
        out.write(text);
        return Law.of(out.getInputStream(), text);
    }

    public static boolean blockSkips(byte[] text, int p, long n) throws IOException { return block(text).skips(p, n); }
    public static boolean blockEmpties(byte[] text, int p) throws IOException { return block(text).empties(p); }

    /** Positive control: a skip of two of four bytes after one was read. */
    public static boolean control(int asked) throws IOException {
        return block(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        FastByteArrayOutputStream out = new FastByteArrayOutputStream(2);
        out.write(new byte[] {1, 2, 3, 4});
        return out.getInputStream().skip(asked) == asked;
    }
}
