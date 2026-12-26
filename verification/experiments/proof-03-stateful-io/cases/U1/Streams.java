import com.google.common.io.ByteSource;
import com.google.common.io.ByteStreams;
import com.google.common.io.CharSource;
import com.google.common.io.CountingInputStream;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.CharBuffer;

/** U1 · What java.io promises, asked of the streams and readers that Guava's public methods open. */
public class Streams {
    private static Promise<byte[]> limited(byte[] text, int most) {
        return Promise.of(ByteStreams.limit(new ByteArrayInputStream(text), most), text, Math.min(most, text.length));
    }

    /** What it counts is the position, through every mark and reset. */
    private static Promise<byte[]> counting(byte[] text) {
        CountingInputStream counted = new CountingInputStream(new ByteArrayInputStream(text));
        return new Promise.OfBytes(counted, text, text.length) {
            @Override
            boolean told() { return counted.getCount() == at; }
        };
    }

    /** One source after another: the text up to `cut`, and the rest. */
    private static Promise<byte[]> joined(byte[] text, int cut) throws IOException {
        ByteSource all = ByteSource.wrap(text);
        return Promise.of(ByteSource.concat(all.slice(0, cut), all.slice(cut, text.length - cut)).openStream(), text);
    }

    private static Promise<char[]> sequence(char[] text) throws IOException {
        return Promise.of(CharSource.wrap(CharBuffer.wrap(text)).openStream(), text);
    }

    private static Promise<char[]> readers(char[] text, int cut) throws IOException {
        CharSource front = CharSource.wrap(CharBuffer.wrap(text, 0, cut)), rest = CharSource.wrap(CharBuffer.wrap(text, cut, text.length - cut));
        return Promise.of(CharSource.concat(front, rest).openStream(), text);
    }

    public static boolean limitedSkips(byte[] text, int most, int p, long n) throws IOException { return limited(text, most).skips(p, n); }
    public static boolean limitedEmpties(byte[] text, int most, int p) throws IOException { return limited(text, most).empties(p); }
    public static boolean limitedSlices(byte[] text, int most, int p, byte[] into, int off, int len, int cell) throws IOException { return limited(text, most).slices(p, into, off, len, cell); }
    public static boolean limitedResets(byte[] text, int most, int p, int limit, int q, int n) throws IOException { return limited(text, most).resets(p, limit, q, n); }
    public static boolean limitedUnmarked(byte[] text, int most, int p) throws IOException { return limited(text, most).unmarked(p); }
    public static boolean limitedHistory(byte[] text, int most, int steps, int script, long asked) throws IOException { return limited(text, most).history(steps, script, asked); }

    public static boolean countingSkips(byte[] text, int p, long n) throws IOException { return counting(text).skips(p, n); }
    public static boolean countingEmpties(byte[] text, int p) throws IOException { return counting(text).empties(p); }
    public static boolean countingSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return counting(text).slices(p, into, off, len, cell); }
    public static boolean countingResets(byte[] text, int p, int limit, int q, int n) throws IOException { return counting(text).resets(p, limit, q, n); }
    public static boolean countingUnmarked(byte[] text, int p) throws IOException { return counting(text).unmarked(p); }
    public static boolean countingHistory(byte[] text, int steps, int script, long asked) throws IOException { return counting(text).history(steps, script, asked); }

    public static boolean joinedSkips(byte[] text, int cut, int p, long n) throws IOException { return joined(text, cut).skips(p, n); }
    public static boolean joinedEmpties(byte[] text, int cut, int p) throws IOException { return joined(text, cut).empties(p); }
    public static boolean joinedSlices(byte[] text, int cut, int p, byte[] into, int off, int len, int cell) throws IOException { return joined(text, cut).slices(p, into, off, len, cell); }
    public static boolean joinedHistory(byte[] text, int cut, int steps, int script, long asked) throws IOException { return joined(text, cut).history(steps, script, asked); }

    public static boolean sequenceSkips(char[] text, int p, long n) throws IOException { return sequence(text).skips(p, n); }
    public static boolean sequenceEmpties(char[] text, int p) throws IOException { return sequence(text).empties(p); }
    public static boolean sequenceSlices(char[] text, int p, char[] into, int off, int len, int cell) throws IOException { return sequence(text).slices(p, into, off, len, cell); }
    public static boolean sequenceResets(char[] text, int p, int limit, int q, int n) throws IOException { return sequence(text).resets(p, limit, q, n); }
    public static boolean sequenceHistory(char[] text, int steps, int script, long asked) throws IOException { return sequence(text).history(steps, script, asked); }

    public static boolean readersSkips(char[] text, int cut, int p, long n) throws IOException { return readers(text, cut).skips(p, n); }
    public static boolean readersEmpties(char[] text, int cut, int p) throws IOException { return readers(text, cut).empties(p); }
    public static boolean readersSlices(char[] text, int cut, int p, char[] into, int off, int len, int cell) throws IOException { return readers(text, cut).slices(p, into, off, len, cell); }
    public static boolean readersHistory(char[] text, int cut, int steps, int script, long asked) throws IOException { return readers(text, cut).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return limited(new byte[] {1, 2, 3, 4}, 4).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return limited(new byte[] {1, 2, 3, 4}, 4).pass(asked) == asked;
    }
}
