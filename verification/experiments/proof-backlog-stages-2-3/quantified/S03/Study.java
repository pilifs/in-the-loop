import org.apache.commons.io.input.CharSequenceReader;

public class Study {
    static boolean suffix(CharSequenceReader in, String s, int p) throws Exception {
        for (int j = p; j < s.length(); j++) if (in.read() != s.charAt(j)) return false;
        return in.read() == -1;
    }
    public static boolean skip(int n, int p, long r, int a, int b, int c, int d, int e, int f, int g) throws Exception {
        String s = new String(new char[]{(char)a,(char)b,(char)c,(char)d,(char)e,(char)f,(char)g}, 0, n);
        CharSequenceReader in = new CharSequenceReader(s);
        for (int i = 0; i < p; i++) if (in.read() != s.charAt(i)) return false;
        in.mark(0);
        int k = r < n - p ? (int)r : n - p;
        long actual = in.skip(r);
        boolean end = suffix(in, s, p + k);
        in.reset();
        boolean reset = suffix(in, s, p);
        return actual == k && end && reset;
    }
    public static boolean control(int r) throws Exception { return skip(3,2,r,97,98,99,0,0,0,0); }
    public static boolean wrong(int r) throws Exception {
        CharSequenceReader in = new CharSequenceReader("abc");
        in.read(); in.read(); in.mark(0); in.skip(r); in.reset();
        return in.read() == -1;
    }
}
