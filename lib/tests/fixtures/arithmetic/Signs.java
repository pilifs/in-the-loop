/** What takes a sign, or keeps a NaN. */
public final class Signs {
    static double nan() { return Double.longBitsToDouble(0xfff8000000000001L); }
    static boolean minus() { return Math.copySign(1.0, nan()) < 0; }
    static boolean plus() { return Math.copySign(1.0, nan()) > 0; }
    static boolean one() { return Math.abs(Math.copySign(1.0, nan())) == 1; }
    static boolean strict() { return StrictMath.copySign(1.0, nan()) == 1; }
    static boolean kept(double x) { return x == x || Double.isNaN(Math.signum(x)) && Double.isNaN(Math.rint(x)) && Double.isNaN(Math.copySign(x, 1)); }
}
