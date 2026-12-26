import java.io.IOException;
import org.apache.commons.io.input.BoundedReader;

/**
 * I1, any number of operations. The questions of Study#anyHistory with a script that is cheap to follow: the step's low
 * bit chooses a read or a skip, the rest is the request. The source is the stand-in whose unit at position i is i.
 */
public class History {
    static long next(long script) {
        return (script >>> 7 ^ script << 9) + 0x9E3779B97F4A7C15L;
    }

    /** One operation, answered as the account says and with the source moved as far. */
    static boolean step(BoundedReader in, Positions base, Cursor account, int most, long script) throws IOException {
        if ((script & 1) == 0) {
            if (in.read() != (account.atEnd() ? -1 : (char) account.at)) return false;
            if (!account.atEnd()) account.advance(1);
        } else {
            int k = account.progress(script >>> 1, most);
            if (in.skip(script >>> 1) != k) return false;
            account.advance(k);
        }
        return base.at == account.at;
    }

    /** I1.10: over a source at least as long as the window. */
    public static boolean mixed(int g, int length, int most, int steps, long script) throws IOException {
        Positions base = new Positions(length, most);
        BoundedReader in = new BoundedReader(base, g);
        Cursor account = new Cursor(0, g);
        for (int i = 0; i < steps; i++) {
            script = next(script);
            if (!step(in, base, account, most, script)) return false;
        }
        return true;
    }

    /** I1.11: over a source of any length. Once it has ended, reads go on moving the wrapper's count and nothing else. */
    public static boolean anyLength(int g, int length, int most, int steps, long script) throws IOException {
        Positions base = new Positions(length, most);
        BoundedReader in = new BoundedReader(base, g);
        Cursor account = new Cursor(0, Math.min(g, length));
        for (int i = 0; i < steps; i++) {
            script = next(script);
            if (!step(in, base, account, most, script)) return false;
        }
        return true;
    }

    /** I1.12, a false claim: the account gains one unit at its thousandth step, and agrees with the source until then. */
    public static boolean drifts(int g, int length, int most, int steps, long script) throws IOException {
        Positions base = new Positions(length, most);
        BoundedReader in = new BoundedReader(base, g);
        Cursor account = new Cursor(0, g);
        for (int i = 0; i < steps; i++) {
            script = next(script);
            if (!step(in, base, account, most, script)) return false;
            if (i == 999) account.advance(1);
        }
        return base.at == account.at;
    }
}
