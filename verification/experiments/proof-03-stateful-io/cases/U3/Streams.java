import java.io.IOException;
import org.apache.commons.io.channels.ByteArraySeekableByteChannel;
import org.apache.commons.lang3.text.StrBuilder;

/** U3 · What java.io promises of a reader, asked of Commons Lang, and what java.nio.channels promises of a place in a channel, asked of Commons IO. */
public class Streams {
    private static Promise<char[]> builder(char[] text) {
        return Promise.of(new StrBuilder().append(text).asReader(), text);
    }

    private static Placed channel(byte[] text) {
        return new Placed(ByteArraySeekableByteChannel.wrap(text.clone()), text);
    }

    public static boolean builderSkips(char[] text, int p, long n) throws IOException { return builder(text).skips(p, n); }
    public static boolean builderEmpties(char[] text, int p) throws IOException { return builder(text).empties(p); }
    public static boolean builderSlices(char[] text, int p, char[] into, int off, int len, int cell) throws IOException { return builder(text).slices(p, into, off, len, cell); }
    public static boolean builderResets(char[] text, int p, int limit, int q, int n) throws IOException { return builder(text).resets(p, limit, q, n); }
    public static boolean builderHistory(char[] text, int steps, int script, long asked) throws IOException { return builder(text).history(steps, script, asked); }

    public static boolean channelSeeks(byte[] text, long to, int room, int cell) throws IOException { return channel(text).seeks(to, room, cell); }
    public static boolean channelRefuses(byte[] text, int p, long to) throws IOException { return channel(text).refuses(p, to); }
    public static boolean channelCuts(byte[] text, int p, long to) throws IOException { return channel(text).cuts(p, to); }
    public static boolean channelWrites(byte[] text, int p, byte[] piece, int cell) throws IOException { return channel(text).writes(p, piece, cell); }
    public static boolean channelHistory(byte[] text, int steps, int script, int asked) throws IOException { return channel(text).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return builder(new char[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return builder(new char[] {1, 2, 3, 4}).pass(asked) == asked;
    }
}
