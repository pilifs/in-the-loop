import java.io.FilterReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import org.apache.commons.io.input.BoundedReader;

/** I1 · How far did the underlying reader move? Each predicate is true exactly when the wrapper agrees with the account. */
public class Study {
    static final String TEXT = "012345";

    /** Moves at most one character per skip, as the registered short delegate does. */
    static final class Capped extends FilterReader {
        Capped(Reader r) {
            super(r);
        }

        @Override
        public long skip(long n) throws IOException {
            return super.skip(n > 1 ? 1 : n);
        }
    }

    static int unit(int position) {
        return position < 6 ? '0' + position : -1;
    }

    /** Reads p characters, skips r, then reads back on two fresh twins: what the wrapper still gives, and where the delegate is. */
    static boolean global(int g, int p, long r, boolean capped) throws IOException {
        for (int twin = 0; twin < 2; twin++) {
            StringReader base = new StringReader(TEXT);
            BoundedReader in = new BoundedReader(capped ? new Capped(base) : base, g);
            Cursor account = new Cursor(0, g);
            for (int i = 0; i < p; i++) {
                if (in.read() != unit(account.at)) return false;
                account.advance(1);
            }
            int k = account.progress(r, capped ? 1 : 6);
            if (in.skip(r) != k) return false;
            account.advance(k);
            if (twin == 0) {
                while (!account.atEnd()) {
                    if (in.read() != unit(account.at)) return false;
                    account.advance(1);
                }
                if (in.read() != -1) return false;
            } else if (base.read() != unit(account.at)) return false;
        }
        return true;
    }

    /** I1.4 on a delegate that moves as far as it is asked. */
    public static boolean full(int g, int p, long r) throws IOException {
        return global(g, p, r, false);
    }

    /** I1.4 on a delegate that moves one character per skip. */
    public static boolean capped(int g, int p, long r) throws IOException {
        return global(g, p, r, true);
    }

    /** I1.5: after mark(a), a skip and repeated reads stop at the same place. */
    public static boolean marked(int g, int p, int a, long r) throws IOException {
        StringReader left = new StringReader(TEXT), right = new StringReader(TEXT);
        BoundedReader byRead = new BoundedReader(left, g), bySkip = new BoundedReader(right, g);
        for (int i = 0; i < p; i++) {
            if (byRead.read() != unit(i) || bySkip.read() != unit(i)) return false;
        }
        byRead.mark(a);
        bySkip.mark(a);
        int count = 0;
        while (count < g - p && count < r && byRead.read() != -1) count++;
        return bySkip.skip(r) == count && left.read() == right.read();
    }

    /** I1.6: a step back of k characters, which StringReader allows, leaves the window's end where it was. */
    public static boolean back(int g, int p, int k) throws IOException {
        StringReader base = new StringReader(TEXT);
        BoundedReader in = new BoundedReader(base, g);
        for (int i = 0; i < p; i++) if (in.read() != unit(i)) return false;
        if (in.skip(-k) != -k) return false;
        for (int at = p - k; at < g; at++) if (in.read() != unit(at)) return false;
        return in.read() == -1;
    }

    /** I1.7: two skips of any size over a source of any length, with any most units per call. No loop, no contents. */
    public static boolean anySource(int g, int length, int most, long first, long second) throws IOException {
        Positions base = new Positions(length, most);
        BoundedReader in = new BoundedReader(base, g);
        Cursor account = new Cursor(0, Math.min(g, length));
        int k = account.progress(first, most);
        if (in.skip(first) != k) return false;
        account.advance(k);
        k = account.progress(second, most);
        if (in.skip(second) != k) return false;
        account.advance(k);
        if (base.at != account.at) return false;
        return in.read() == (account.atEnd() ? -1 : (char) account.at);
    }

    /** I1.8: any number of reads and skips in any order. The script's low bit chooses the operation, the rest its size. */
    public static boolean anyHistory(int g, int length, int most, int steps, long script) throws IOException {
        Positions base = new Positions(length, most);
        BoundedReader in = new BoundedReader(base, g);
        Cursor account = new Cursor(0, g);
        for (int i = 0; i < steps; i++) {
            script = script * 6364136223846793005L + 1442695040888963407L;
            if ((script & 1) == 0) {
                if (in.read() != (account.atEnd() ? -1 : (char) account.at)) return false;
                if (!account.atEnd()) account.advance(1);
            } else {
                long r = script >>> 1;
                int k = account.progress(r, most);
                if (in.skip(r) != k) return false;
                account.advance(k);
            }
            if (base.at != account.at) return false;
        }
        return true;
    }

    /** Positive control, I1.2: request 1 on the short delegate at limit 3. */
    public static boolean control(int r) throws IOException {
        return capped(3, 0, r);
    }

    /** False control, I1.3: a wrapper that charges the request ends after one character. */
    public static boolean chargesRequest(int r) throws IOException {
        BoundedReader in = new BoundedReader(new Capped(new StringReader(TEXT)), 3);
        return in.skip(r) == 1 && in.read() == -1;
    }
}
