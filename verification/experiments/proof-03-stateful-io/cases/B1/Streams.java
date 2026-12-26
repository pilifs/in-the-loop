import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.PushbackInputStream;
import java.io.PushbackReader;
import org.apache.commons.io.input.UnsynchronizedBufferedInputStream;
import org.apache.commons.io.input.UnsynchronizedBufferedReader;
import org.apache.commons.io.input.buffer.CircularBufferInputStream;

/**
 * B1 · Buffered streams with a buffer of any size, over a source that goes as little ahead as the caller likes. Those of the JDK and of
 * Commons IO that earlier questions asked with a buffer of two units, and the JDK's two pushback streams, which none had asked about.
 */
public class Streams {
    private static Promise<byte[]> jdk(byte[] text, int room, char[] pace) {
        return Promise.of(new BufferedInputStream(new Paced.Bytes(text, pace), room), text);
    }

    private static Promise<char[]> lines(char[] text, int room, char[] pace) {
        return Promise.of(new BufferedReader(new Paced.Chars(text, pace), room), text);
    }

    private static Promise<byte[]> bytes(byte[] text, int room, char[] pace) throws IOException {
        return Promise.of(new UnsynchronizedBufferedInputStream.Builder().setInputStream(new Paced.Bytes(text, pace)).setBufferSize(room).get(), text);
    }

    private static Promise<char[]> chars(char[] text, int room, char[] pace) {
        return Promise.of(new UnsynchronizedBufferedReader(new Paced.Chars(text, pace), room), text);
    }

    private static Promise<byte[]> ring(byte[] text, int room, char[] pace) {
        return Promise.of(new CircularBufferInputStream(new Paced.Bytes(text, pace), room), text);
    }

    /** A stream that gave p units and took the last k of them back in one piece, and what it promises from there on. */
    private static Promise<byte[]> pushed(byte[] text, int room, char[] pace, int p, int k) throws IOException {
        PushbackInputStream in = new PushbackInputStream(new Paced.Bytes(text, pace), room);
        for (int i = 0; i < p; i++) in.read();
        in.unread(text, p - k, k);
        Promise<byte[]> law = Promise.of(in, text);
        law.at = p - k;
        return law;
    }

    private static Promise<char[]> letters(char[] text, int room, char[] pace, int p, int k) throws IOException {
        PushbackReader in = new PushbackReader(new Paced.Chars(text, pace), room);
        for (int i = 0; i < p; i++) in.read();
        in.unread(text, p - k, k);
        Promise<char[]> law = Promise.of(in, text);
        law.at = p - k;
        return law;
    }

    public static boolean jdkEmpties(byte[] text, int room, char[] pace, int p) throws IOException { return jdk(text, room, pace).empties(p); }
    public static boolean jdkSkips(byte[] text, int room, char[] pace, int p, long n) throws IOException { return jdk(text, room, pace).skips(p, n); }
    public static boolean jdkSlices(byte[] text, int room, char[] pace, int p, byte[] into, int off, int len, int cell) throws IOException { return jdk(text, room, pace).slices(p, into, off, len, cell); }
    public static boolean jdkHistory(byte[] text, int room, char[] pace, int steps, int script, long asked) throws IOException { return jdk(text, room, pace).history(steps, script, asked); }

    public static boolean linesEmpties(char[] text, int room, char[] pace, int p) throws IOException { return lines(text, room, pace).empties(p); }
    public static boolean linesSkips(char[] text, int room, char[] pace, int p, long n) throws IOException { return lines(text, room, pace).skips(p, n); }
    public static boolean linesSlices(char[] text, int room, char[] pace, int p, char[] into, int off, int len, int cell) throws IOException { return lines(text, room, pace).slices(p, into, off, len, cell); }
    public static boolean linesHistory(char[] text, int room, char[] pace, int steps, int script, long asked) throws IOException { return lines(text, room, pace).history(steps, script, asked); }

    public static boolean bytesEmpties(byte[] text, int room, char[] pace, int p) throws IOException { return bytes(text, room, pace).empties(p); }
    public static boolean bytesSkips(byte[] text, int room, char[] pace, int p, long n) throws IOException { return bytes(text, room, pace).skips(p, n); }
    public static boolean bytesSlices(byte[] text, int room, char[] pace, int p, byte[] into, int off, int len, int cell) throws IOException { return bytes(text, room, pace).slices(p, into, off, len, cell); }
    public static boolean bytesHistory(byte[] text, int room, char[] pace, int steps, int script, long asked) throws IOException { return bytes(text, room, pace).history(steps, script, asked); }

    public static boolean charsEmpties(char[] text, int room, char[] pace, int p) throws IOException { return chars(text, room, pace).empties(p); }
    public static boolean charsSkips(char[] text, int room, char[] pace, int p, long n) throws IOException { return chars(text, room, pace).skips(p, n); }
    public static boolean charsSlices(char[] text, int room, char[] pace, int p, char[] into, int off, int len, int cell) throws IOException { return chars(text, room, pace).slices(p, into, off, len, cell); }

    public static boolean ringEmpties(byte[] text, int room, char[] pace, int p) throws IOException { return ring(text, room, pace).empties(p); }
    public static boolean ringSkips(byte[] text, int room, char[] pace, int p, long n) throws IOException { return ring(text, room, pace).skips(p, n); }

    public static boolean pushedEmpties(byte[] text, int room, char[] pace, int p, int k, int q) throws IOException { return pushed(text, room, pace, p, k).empties(q); }
    public static boolean pushedSkips(byte[] text, int room, char[] pace, int p, int k, int q, long n) throws IOException { return pushed(text, room, pace, p, k).skips(q, n); }
    public static boolean pushedSlices(byte[] text, int room, char[] pace, int p, int k, int q, byte[] into, int off, int len, int cell) throws IOException { return pushed(text, room, pace, p, k).slices(q, into, off, len, cell); }

    /** Everything from there on, up to the end. */
    public static boolean pushedReturns(byte[] text, int room, char[] pace, int p, int k) throws IOException { return pushed(text, room, pace, p, k).from(p - k); }

    /** The same where the units go back one by one. */
    public static boolean pushedReturnsSingly(byte[] text, int room, char[] pace, int p, int k) throws IOException {
        PushbackInputStream in = new PushbackInputStream(new Paced.Bytes(text, pace), room);
        for (int i = 0; i < p; i++) in.read();
        for (int i = p; i > p - k; i--) in.unread(text[i - 1]);
        return Promise.of(in, text).from(p - k);
    }

    public static boolean lettersEmpties(char[] text, int room, char[] pace, int p, int k, int q) throws IOException { return letters(text, room, pace, p, k).empties(q); }
    public static boolean lettersSkips(char[] text, int room, char[] pace, int p, int k, int q, long n) throws IOException { return letters(text, room, pace, p, k).skips(q, n); }
    public static boolean lettersSlices(char[] text, int room, char[] pace, int p, int k, int q, char[] into, int off, int len, int cell) throws IOException { return letters(text, room, pace, p, k).slices(q, into, off, len, cell); }

    /** Everything from there on, up to the end. */
    public static boolean lettersReturns(char[] text, int room, char[] pace, int p, int k) throws IOException { return letters(text, room, pace, p, k).from(p - k); }

    /** The same where the units go back one by one. */
    public static boolean lettersReturnsSingly(char[] text, int room, char[] pace, int p, int k) throws IOException {
        PushbackReader in = new PushbackReader(new Paced.Chars(text, pace), room);
        for (int i = 0; i < p; i++) in.read();
        for (int i = p; i > p - k; i--) in.unread(text[i - 1]);
        return Promise.of(in, text).from(p - k);
    }

    /** Positive control: a skip of two of four units after one was read, over a source that gives one at a time. */
    public static boolean control(int asked) throws IOException { return bytes(new byte[] {1, 2, 3, 4}, 3, new char[] {1, 1, 1, 1}).skips(1, asked); }

    /** False on purpose: a skip goes as far as it is asked to. */
    public static boolean goesAllTheWay(int asked) throws IOException { return bytes(new byte[] {1, 2, 3, 4}, 3, new char[0]).pass(asked) == asked; }
}
