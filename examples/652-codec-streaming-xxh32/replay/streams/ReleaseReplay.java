package streams;

import java.util.Arrays;
import org.apache.commons.codec.digest.XXHash32;

/** Decode cuts independently of Partitions.history. Keep every observation even on a bad final read. */
public final class ReleaseReplay {
    static byte[] frame(int n) {
        byte[] bytes = new byte[n + 2];
        bytes[0] = 85;
        bytes[n + 1] = -86;
        for (int i = 1; i <= n; ++i) bytes[i] = (byte)(128 + (i - 1) * 73);
        return bytes;
    }

    static long scalar(byte[] bytes, int size, int seed) {
        return Integer.toUnsignedLong(Scalar32.digest(bytes, 1, size, seed));
    }

    static void witness(int seed, int n, int split) {
        byte[] prefix = frame(15), input = frame(n);
        XXHash32 hash = new XXHash32(seed);
        hash.update(prefix, 1, 15);
        long first = hash.getValue();
        hash.reset();
        hash.update(input, 1, 0);
        long empty = hash.getValue();
        if (split > 0) hash.update(input, 1, split);
        hash.update(input, 1 + split, n - split);
        long expected = scalar(frame(n), n, seed);
        long observed = hash.getValue(), again = hash.getValue();
        int code = (seed == 0 ? 0 : 131072) + (1 << (n - 1)) + (split == 0 ? 0 : 1 << (split - 1));
        int result = Partitions.history(code);
        if (first != scalar(frame(15), 15, seed) || empty != scalar(frame(n), 0, seed)
                || again != observed || !Arrays.equals(input, frame(n)) || !Arrays.equals(prefix, frame(15))
                || result != (observed == expected ? 1 : -3))
            throw new AssertionError("readback or frame disagreement at " + code);
        StringBuilder hex = new StringBuilder();
        for (int i = 1; i <= n; i++) hex.append(String.format("%02x", input[i] & 255));
        System.out.printf("%d %d %s %s %08x %08x %08x %d%n", code, seed, hex,
                split == 0 ? Integer.toString(n) : split + "+" + (n - split), expected, observed, again, result);
    }

    public static void main(String[] args) {
        if (args.length == 0) {
            System.out.println(XXHash32.class.getProtectionDomain().getCodeSource().getLocation());
            for (int seed : new int[]{0, -1}) {
                witness(seed, 16, 0);
                witness(seed, 16, 15);
                witness(seed, 15, 0);
                witness(seed, 17, 0);
            }
            return;
        }
        int base = 0;
        for (int seed : new int[]{0, -1}) {
            for (int n = 0; n <= 17; n++) {
                int size = 1 << Math.max(0, n - 1), wrong = 0, disagreements = 0;
                byte[] original = frame(n), lead = frame(15);
                long expected = scalar(original, n, seed);
                for (int mask = 0; mask < size; mask++) {
                    byte[] prefix = lead.clone(), input = original.clone();
                    XXHash32 hash = new XXHash32(seed);
                    hash.update(prefix, 1, 15);
                    boolean ok = hash.getValue() == scalar(lead, 15, seed);
                    hash.reset();
                    hash.update(input, 1, 0);
                    ok &= hash.getValue() == scalar(original, 0, seed);
                    int start = 1;
                    for (int end = 1; end <= n; end++) {
                        if (end == n || (mask >>> (end - 1) & 1) == 1) {
                            hash.update(input, start, end - start + 1);
                            start = end + 1;
                        }
                    }
                    ok &= hash.getValue() == expected;
                    ok &= hash.getValue() == expected;
                    ok &= Arrays.equals(original, input) && Arrays.equals(lead, prefix);
                    if (!ok) wrong++;
                    if (ok != (Partitions.history(base + mask) == 1)) disagreements++;
                }
                System.out.printf("{\"seed\":%d,\"length\":%d,\"base\":%d,\"cases\":%d,\"wrong\":%d,"
                        + "\"disagreements\":%d,\"vector\":%b}%n",
                        seed, n, base, size, wrong, disagreements, scalar(frame(0), 0, 0) == 0x02cc5d05L);
                base += size;
            }
        }
    }
}
