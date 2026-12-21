import org.apache.commons.lang3.StringUtils;

public class Study {
    static boolean high(char c) { return c >= 0xd800 && c <= 0xdbff; }
    static boolean low(char c) { return c >= 0xdc00 && c <= 0xdfff; }
    static boolean legal(String s, String marker, int budget, boolean endpoints) {
        String out = StringUtils.abbreviateMiddle(s,marker,budget);
        int n = s.length(), m = marker.length();
        if (n <= budget || budget < m+2) return endpoints || s.equals(out);
        if (endpoints && (high(s.charAt(0)) ? 2 : 1) + m + (low(s.charAt(n-1)) ? 2 : 1) > budget) return true;
        if (out.length() > budget) return false;
        for (int l = endpoints ? 1 : 0; l <= n; l++) {
            if (l < n && low(s.charAt(l))) continue;
            int k = out.length() - l - m, r = n-k;
            if (k < (endpoints ? 1 : 0) || r < l || (r < n && low(s.charAt(r)))) continue;
            boolean same = true;
            for (int i=0; i<out.length(); i++) {
                char expected = i < l ? s.charAt(i) : i < l+m ? '.' : s.charAt(r+i-l-m);
                if (out.charAt(i) != expected) same = false;
            }
            if (same) return true;
        }
        return false;
    }
    static String text(int n, int a, int b, int c, int d, int e, int f, int g) {
        char[] x = {(char)a,(char)b,(char)c,(char)d,(char)e,(char)f,(char)g};
        // Replace isolated surrogates. Every well-formed input maps to itself.
        for (int i=0; i<n; i++) {
            if (high(x[i]) && i+1<n && low(x[i+1])) i++;
            else if (high(x[i]) || low(x[i])) x[i]='?';
        }
        return new String(x,0,n);
    }
    public static boolean cuts(int n, int m, int budget, int a, int b, int c, int d, int e, int f, int g) {
        return legal(text(n,a,b,c,d,e,f,g), m==1 ? "." : "..", budget, false);
    }
    public static boolean both(int n, int m, int budget, int a, int b, int c, int d, int e, int f, int g) {
        return legal(text(n,a,b,c,d,e,f,g), m==1 ? "." : "..", budget, true);
    }
    public static boolean control(int k) { return StringUtils.abbreviateMiddle("abcde",".",k).equals("ab.e"); }
    public static boolean wrong(int k) {
        return StringUtils.abbreviateMiddle("a\ud83d\ude00bc",".",k).equals("a\ud83d.c");
    }
}
