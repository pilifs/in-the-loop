/** The multiplication by a reciprocal on its own, with the mutants that must fail and the forms that must gain nothing. */
public class Reciprocal {
    /** The formula of divBy1000, compiled here so that each pin and each mutant is one expression away. */
    public static boolean exact(int n) { return (int) (n * 274_877_907L >>> 38) == n / 1000; }

    public static boolean shiftTooSmall(int n) { return (int) (n * 274_877_907L >>> 37) == n / 1000; }
    public static boolean shiftTooLarge(int n) { return (int) (n * 274_877_907L >>> 39) == n / 1000; }

    /** Rounded down instead of up: 1000 itself then divides to 0. */
    public static boolean multiplierTooSmall(int n) { return (int) (n * 274_877_906L >>> 38) == n / 1000; }

    /** Exact up to 81,919. At 81,920 the 32-bit product overflows and the quotient is wrong. */
    public static boolean shortRange(int n) { return (n * 52_429 >>> 19) == n / 10; }

    /**
     * The same number as exact, with the multiplier split in two. No product by a reciprocal is left to recognize,
     * so a rule about one gives no advantage here.
     */
    public static boolean splitMultiplier(int n) {
        long high = n * (274_877_907L >> 14) << 14, low = n * (274_877_907L & 16383);
        return (int) (high + low >>> 38) == n / 1000;
    }
}
