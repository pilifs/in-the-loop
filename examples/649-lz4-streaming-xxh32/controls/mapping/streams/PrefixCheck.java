package streams;

/** Independent enumeration for the checked projection of the compiled selector prefix. */
public final class PrefixCheck {
    private static int expectedSeed, expectedSize, expectedMask, visits;

    public static int accept(int code, int seed, int size, int mask) {
        if (code != visits || seed != expectedSeed || size != expectedSize || mask != expectedMask)
            throw new AssertionError("selector " + code + " decoded as " + seed + "/" + size + "/" + mask);
        visits++;
        return 1;
    }

    public static void main(String[] args) {
        int code = 0;
        for (int seed : new int[]{0,-1}) {
            expectedSeed = seed;
            for (int size = 0; size <= 17; size++) {
                expectedSize = size;
                int count = 1 << Math.max(0, size - 1);
                for (int mask = 0; mask < count; mask++) {
                    expectedMask = mask;
                    if (Partitions.history(code++) != 1) throw new AssertionError("prefix observer");
                }
            }
        }
        if (code != 262144 || visits != code) throw new AssertionError("incomplete cover");
        for (int outside : new int[]{-1,262144}) {
            try {
                Partitions.history(outside);
                throw new AssertionError("outside selector returned");
            } catch (IllegalArgumentException expected) { }
        }
        System.out.println("262144 exact seed/length/mask triples; both guard exits retained");
    }
}
