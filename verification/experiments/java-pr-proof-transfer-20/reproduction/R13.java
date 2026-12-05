import org.apache.commons.lang3.StringUtils;

public final class R13 {
    private static final String TEXT = "abcdefghijklmnop";
    private static final int WIDTH = 10;
    private static final String HEAD = "abcdefg...";
    private static final String TAIL = "...jklmnop";
    private static final int LAST_WRAPPED_OFFSET = Integer.MIN_VALUE + 16;

    public static void main(String[] args) {
        if (args.length < 1 || args.length > 2 || !(args[0].equals("merge") || args[0].equals("parent"))) {
            throw new IllegalArgumentException("R13 merge|parent [bounded|all]");
        }
        boolean parent = args[0].equals("parent");
        String mode = args.length == 2 ? args[1] : "bounded";
        if (!(mode.equals("bounded") || mode.equals("all"))) {
            throw new IllegalArgumentException("unknown mode " + mode);
        }

        int[] probes = {Integer.MIN_VALUE, Integer.MIN_VALUE + 1, LAST_WRAPPED_OFFSET,
                        LAST_WRAPPED_OFFSET + 1, -17, -1, 0};
        for (int offset : probes) {
            String result = check(offset, parent);
            System.out.println("R13 witness offset=" + offset + " value=" + result);
        }
        String shortResult = StringUtils.abbreviate("edge", Integer.MIN_VALUE, WIDTH);
        if (!"edge".equals(shortResult)) {
            throw new AssertionError("short-string control returned " + shortResult);
        }
        System.out.println("R13 bounded side=" + args[0] + " offsets=7 short=" + shortResult);

        if (mode.equals("all")) {
            long heads = 0;
            long tails = 0;
            for (int offset = Integer.MIN_VALUE; offset <= 0; offset++) {
                if (HEAD.equals(check(offset, parent))) {
                    heads++;
                } else {
                    tails++;
                }
            }
            if (heads + tails != 2147483649L || tails != (parent ? 17 : 0)) {
                throw new AssertionError("unexpected totals " + heads + " " + tails);
            }
            System.out.println("R13 all side=" + args[0] + " offsets=" + (heads + tails)
                    + " prefix=" + heads + " suffix=" + tails);
        }
    }

    private static String check(int offset, boolean parent) {
        String result = StringUtils.abbreviate(TEXT, offset, WIDTH);
        String expected = parent && offset <= LAST_WRAPPED_OFFSET ? TAIL : HEAD;
        if (!expected.equals(result)) {
            throw new AssertionError("offset " + offset + " expected [" + expected + "] observed [" + result + "]");
        }
        return result;
    }
}
