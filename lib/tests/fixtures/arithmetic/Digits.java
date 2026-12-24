/** Numbers written out by a table of digit pairs, as number printers do, and read back by weighing the digits. */
public class Digits {
    static final int[] PAIRS = new int[100], MISPRINT = new int[100];

    static {
        for (int tens = 0; tens < 10; tens++) {
            for (int ones = 0; ones < 10; ones++) {
                int text = ('0' + tens) << 8 | ('0' + ones);
                PAIRS[tens * 10 + ones] = text;
                MISPRINT[tens * 10 + ones] = tens == 7 && ones == 3 ? text + 1 : text;
            }
        }
    }

    static int weigh(int pair) { return ((pair >> 8) - '0') * 10 + (pair & 0xff) - '0'; }

    /** Four pairs of digits, for a number below 10^8, and the long they weigh. */
    static long again(int n, int[] table) {
        int upper = n / 100, top = upper / 100, first = top / 100;
        byte[] text = new byte[8];
        int[] pairs = {first, top - first * 100, upper % 100, n - upper * 100};
        for (int i = 0; i < 4; i++) {
            text[2 * i] = (byte) (table[pairs[i]] >> 8);
            text[2 * i + 1] = (byte) table[pairs[i]];
        }
        long value = 0;
        for (int i = 0; i < 8; i += 2) value = value * 100 + ((text[i] - '0') * 10 + text[i + 1] - '0');
        return value;
    }

    public static boolean printed(int n) { return again(n, PAIRS) == n; }

    public static boolean misprinted(int n) { return again(n, MISPRINT) == n; }

    /** Only the ones of a pair: the number itself while it has one digit. */
    public static boolean ones(int n) { return (PAIRS[n] & 0xff) - '0' == n; }

    /** An int taken down by a billion and put back as a long: the same unless the int wrapped. */
    public static boolean putBack(int n) { return (n - 1_000_000_000) + 1_000_000_000L == n; }

    /** One reciprocal of 1,000 in two halves, whose sum is the product. */
    public static boolean halves(int n) {
        long high = n * (274_877_907L >> 14) << 14, low = n * (274_877_907L & 16383);
        return (int) (high + low >>> 38) == n / 1000;
    }
}
