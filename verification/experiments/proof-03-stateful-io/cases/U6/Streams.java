import java.io.IOException;
import java.nio.CharBuffer;
import org.apache.commons.io.input.CharSequenceReader;

/** U6 · What java.io promises of a reader, asked of Commons IO's reader of a sequence. U2 asks Groovy's the same. */
public class Streams {
    /** The text up to `cut`. */
    private static Promise<char[]> window(char[] text, int cut) {
        return Promise.of(new CharSequenceReader(CharBuffer.wrap(text), 0, cut), text, cut);
    }

    public static boolean windowSkips(char[] text, int cut, int p, long n) throws IOException { return window(text, cut).skips(p, n); }
    public static boolean windowEmpties(char[] text, int cut, int p) throws IOException { return window(text, cut).empties(p); }
    public static boolean windowSlices(char[] text, int cut, int p, char[] into, int off, int len, int cell) throws IOException { return window(text, cut).slices(p, into, off, len, cell); }
    public static boolean windowResets(char[] text, int cut, int p, int limit, int q, int n) throws IOException { return window(text, cut).resets(p, limit, q, n); }
    public static boolean windowHistory(char[] text, int cut, int steps, int script, long asked) throws IOException { return window(text, cut).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return window(new char[] {1, 2, 3, 4}, 4).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return window(new char[] {1, 2, 3, 4}, 4).pass(asked) == asked;
    }
}
