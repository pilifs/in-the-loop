import java.io.ByteArrayInputStream;
import java.io.IOException;
import org.apache.commons.compress.utils.SeekableInMemoryByteChannel;
import org.apache.hc.core5.http.impl.io.ContentLengthInputStream;
import org.apache.hc.core5.http.impl.io.SessionInputBufferImpl;

/** U4 · What java.io promises, asked of HttpCore's message of a stated length, and what java.nio.channels promises of a place, asked of Commons Compress. */
public class Streams {
    /** The first `most` bytes are the message. Its buffer is two bytes long, so that a text of four refills it. */
    private static Promise<byte[]> content(byte[] text, int most) {
        return Promise.of(new ContentLengthInputStream(new SessionInputBufferImpl(2), new ByteArrayInputStream(text), most), text, most);
    }

    private static Placed channel(byte[] text) {
        return new Placed(new SeekableInMemoryByteChannel(text.clone()), text);
    }

    public static boolean contentSkips(byte[] text, int most, int p, long n) throws IOException { return content(text, most).skips(p, n); }
    public static boolean contentEmpties(byte[] text, int most, int p) throws IOException { return content(text, most).empties(p); }
    public static boolean contentSlices(byte[] text, int most, int p, byte[] into, int off, int len, int cell) throws IOException { return content(text, most).slices(p, into, off, len, cell); }
    public static boolean contentHistory(byte[] text, int most, int steps, int script, long asked) throws IOException { return content(text, most).history(steps, script, asked); }

    public static boolean channelSeeks(byte[] text, long to, int room, int cell) throws IOException { return channel(text).seeks(to, room, cell); }
    public static boolean channelRefuses(byte[] text, int p, long to) throws IOException { return channel(text).refuses(p, to); }
    public static boolean channelCuts(byte[] text, int p, long to) throws IOException { return channel(text).cuts(p, to); }
    public static boolean channelWrites(byte[] text, int p, byte[] piece, int cell) throws IOException { return channel(text).writes(p, piece, cell); }
    public static boolean channelHistory(byte[] text, int steps, int script, int asked) throws IOException { return channel(text).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return content(new byte[] {1, 2, 3, 4}, 4).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return content(new byte[] {1, 2, 3, 4}, 4).pass(asked) == asked;
    }
}
