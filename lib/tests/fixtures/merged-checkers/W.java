public class W {
    public static long f(long a, long b, long c, long e) { return (a + b + c + e) * Long.MIN_VALUE / 2; }
    // eight words, each counted 2^62 times: also sums to 2^128 by the reviewer's arithmetic (not run by the reviewer)
    public static long g(long a, long b, long c, long d, long e, long p, long q, long r) { return (a + b + c + d + e + p + q + r) * 4611686018427387904L / 2; }
    public static void main(String[] x) {
        System.out.println("JVM f(3,0,0,0)=" + f(3, 0, 0, 0) + " (claim needs ((a+b+c+e)&3)==1; here it is " + (3 & 3) + ")");
        System.out.println("JVM g(3,0,...)=" + g(3, 0, 0, 0, 0, 0, 0, 0) + " g(1,0,...)=" + g(1, 0, 0, 0, 0, 0, 0, 0) + " g(2,0,...)=" + g(2,0,0,0,0,0,0,0));
    }
}
