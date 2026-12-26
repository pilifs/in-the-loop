import com.ctc.wstx.io.MergedReader;
import com.fasterxml.jackson.core.io.MergedStream;
import com.fasterxml.jackson.databind.util.ByteBufferBackedInputStream;
import io.netty.util.internal.BoundedInputStream;
import java.io.ByteArrayInputStream;
import java.io.CharArrayReader;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import org.codehaus.groovy.util.CharSequenceReader;
import org.eclipse.jetty.io.ByteBufferInputStream;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;

/** U2 · What java.io promises, asked of streams and readers of six libraries that Spring's web module is built against. */
public class Streams {
    /** Jackson's stream over a buffer. */
    private static Promise<byte[]> backed(byte[] text) {
        return Promise.of(new ByteBufferBackedInputStream(ByteBuffer.wrap(text)), text);
    }

    /** Jackson's stream over what was read ahead, the text up to `cut`, and the stream it came from. */
    private static Promise<byte[]> merged(byte[] text, int cut) {
        return Promise.of(new MergedStream(null, new ByteArrayInputStream(text, cut, text.length - cut), text, 0, cut), text);
    }

    /** Jetty's stream over a buffer. */
    private static Promise<byte[]> wrapped(byte[] text) {
        return Promise.of(new ByteBufferInputStream(ByteBuffer.wrap(text)), text);
    }

    /** Woodstox's reader over what was read ahead, the text up to `cut`, and the reader it came from. */
    private static Promise<char[]> unread(char[] text, int cut) {
        return Promise.of(new MergedReader(null, new CharArrayReader(text, cut, text.length - cut), text, 0, cut), text);
    }

    /** Groovy's reader of a sequence. */
    private static Promise<char[]> letters(char[] text) {
        return Promise.of(new CharSequenceReader(CharBuffer.wrap(text)), text);
    }

    /** Spring's stream over a data buffer. */
    private static Promise<byte[]> data(byte[] text) {
        return Promise.of(DefaultDataBufferFactory.sharedInstance.wrap(text).asInputStream(), text);
    }

    /** Netty's stream that gives up behind `most` bytes, over a text that is no longer than that. */
    private static Promise<byte[]> capped(byte[] text, int most) {
        return Promise.of(new BoundedInputStream(new ByteArrayInputStream(text), most), text);
    }

    public static boolean backedSkips(byte[] text, int p, long n) throws IOException { return backed(text).skips(p, n); }
    public static boolean backedEmpties(byte[] text, int p) throws IOException { return backed(text).empties(p); }
    public static boolean backedSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return backed(text).slices(p, into, off, len, cell); }
    public static boolean backedHistory(byte[] text, int steps, int script, long asked) throws IOException { return backed(text).history(steps, script, asked); }

    public static boolean mergedSkips(byte[] text, int cut, int p, long n) throws IOException { return merged(text, cut).skips(p, n); }
    public static boolean mergedEmpties(byte[] text, int cut, int p) throws IOException { return merged(text, cut).empties(p); }
    public static boolean mergedSlices(byte[] text, int cut, int p, byte[] into, int off, int len, int cell) throws IOException { return merged(text, cut).slices(p, into, off, len, cell); }
    public static boolean mergedHistory(byte[] text, int cut, int steps, int script, long asked) throws IOException { return merged(text, cut).history(steps, script, asked); }
    public static boolean mergedSteady(byte[] text, int cut, int p) throws IOException { return merged(text, cut).steady(p); }

    public static boolean wrappedSkips(byte[] text, int p, long n) throws IOException { return wrapped(text).skips(p, n); }
    public static boolean wrappedEmpties(byte[] text, int p) throws IOException { return wrapped(text).empties(p); }
    public static boolean wrappedSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return wrapped(text).slices(p, into, off, len, cell); }
    public static boolean wrappedHistory(byte[] text, int steps, int script, long asked) throws IOException { return wrapped(text).history(steps, script, asked); }

    public static boolean unreadSkips(char[] text, int cut, int p, long n) throws IOException { return unread(text, cut).skips(p, n); }
    public static boolean unreadEmpties(char[] text, int cut, int p) throws IOException { return unread(text, cut).empties(p); }
    public static boolean unreadSlices(char[] text, int cut, int p, char[] into, int off, int len, int cell) throws IOException { return unread(text, cut).slices(p, into, off, len, cell); }
    public static boolean unreadHistory(char[] text, int cut, int steps, int script, long asked) throws IOException { return unread(text, cut).history(steps, script, asked); }

    public static boolean lettersSkips(char[] text, int p, long n) throws IOException { return letters(text).skips(p, n); }
    public static boolean lettersEmpties(char[] text, int p) throws IOException { return letters(text).empties(p); }
    public static boolean lettersSlices(char[] text, int p, char[] into, int off, int len, int cell) throws IOException { return letters(text).slices(p, into, off, len, cell); }
    public static boolean lettersResets(char[] text, int p, int limit, int q, int n) throws IOException { return letters(text).resets(p, limit, q, n); }
    public static boolean lettersHistory(char[] text, int steps, int script, long asked) throws IOException { return letters(text).history(steps, script, asked); }

    public static boolean dataSkips(byte[] text, int p, long n) throws IOException { return data(text).skips(p, n); }
    public static boolean dataEmpties(byte[] text, int p) throws IOException { return data(text).empties(p); }
    public static boolean dataSlices(byte[] text, int p, byte[] into, int off, int len, int cell) throws IOException { return data(text).slices(p, into, off, len, cell); }
    public static boolean dataResets(byte[] text, int p, int limit, int q, int n) throws IOException { return data(text).resets(p, limit, q, n); }
    public static boolean dataUnmarked(byte[] text, int p) throws IOException { return data(text).unmarked(p); }
    public static boolean dataHistory(byte[] text, int steps, int script, long asked) throws IOException { return data(text).history(steps, script, asked); }

    public static boolean cappedSkips(byte[] text, int most, int p, long n) throws IOException { return capped(text, most).skips(p, n); }
    public static boolean cappedEmpties(byte[] text, int most, int p) throws IOException { return capped(text, most).empties(p); }
    public static boolean cappedSlices(byte[] text, int most, int p, byte[] into, int off, int len, int cell) throws IOException { return capped(text, most).slices(p, into, off, len, cell); }
    public static boolean cappedResets(byte[] text, int most, int p, int limit, int q, int n) throws IOException { return capped(text, most).resets(p, limit, q, n); }
    public static boolean cappedUnmarked(byte[] text, int most, int p) throws IOException { return capped(text, most).unmarked(p); }
    public static boolean cappedHistory(byte[] text, int most, int steps, int script, long asked) throws IOException { return capped(text, most).history(steps, script, asked); }

    /** Positive control: a skip of two of four units after one was read. */
    public static boolean control(int asked) throws IOException {
        return backed(new byte[] {1, 2, 3, 4}).skips(1, asked);
    }

    /** False control: a skip that goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException {
        return backed(new byte[] {1, 2, 3, 4}).pass(asked) == asked;
    }
}
