import java.io.FilterReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import org.apache.commons.io.input.BoundedReader;

public class Study {
    static class Capped extends FilterReader {
        Capped(Reader r) { super(r); }
        public long skip(long n) throws IOException { return super.skip(n > 1 ? 1 : n); }
    }
    static boolean global(int g, int p, long r, boolean capped) throws Exception {
        int k = r > g - p ? g - p : (int)r;
        if (capped && k > 1) k = 1;
        for (int trial = 0; trial < 2; trial++) {
            StringReader base = new StringReader("012345");
            BoundedReader in = new BoundedReader(capped ? new Capped(base) : base, g);
            for (int i = 0; i < p; i++) if (in.read() != '0'+i) return false;
            if (in.skip(r) != k) return false;
            if (trial == 0) {
                for (int i = p+k; i < g; i++) if (in.read() != '0'+i) return false;
                if (in.read() != -1) return false;
            } else if (base.read() != (p+k == 6 ? -1 : '0'+p+k)) return false;
        }
        return true;
    }
    public static boolean full(int g, int p, long r) throws Exception { return global(g,p,r,false); }
    public static boolean capped(int g, int p, long r) throws Exception { return global(g,p,r,true); }
    public static boolean marked(int g, int p, int a, long r) throws Exception {
        StringReader left = new StringReader("012345"), right = new StringReader("012345");
        BoundedReader byRead = new BoundedReader(left,g), bySkip = new BoundedReader(right,g);
        for (int i = 0; i < p; i++) if (byRead.read() != i+'0' || bySkip.read() != i+'0') return false;
        byRead.mark(a); bySkip.mark(a);
        int count = 0;
        while (count < g-p && count < r && byRead.read() != -1) count++;
        long actual = bySkip.skip(r);
        int nextLeft = left.read(), nextRight = right.read();
        return actual == count && nextLeft == nextRight;
    }
    public static boolean control(int r) throws Exception { return capped(3,0,r); }
    public static boolean wrong(int r) throws Exception {
        BoundedReader in = new BoundedReader(new Capped(new StringReader("012345")),3);
        return in.skip(r) == 1 && in.read() == -1;
    }
}
