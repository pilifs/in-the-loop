package streams;

import org.apache.commons.codec.digest.XXHash32;

/**
 * Setup smoke for Commons Codec's streaming XXH32 (proof-follow-ups setup, step codec-xxh32).
 *
 * Launches the released {@code org.apache.commons.codec.digest.XXHash32(int)} on the official empty-input vector,
 * on lengths 15 and 17 (one stripe and one byte) at seeds 0 and -1, and after a reset, and compares each
 * {@code getValue()} with the unsigned value of example 649's independent scalar ({@code streams.Scalar32}). It
 * deliberately leaves out a total of exactly 16 bytes: that boundary is the proof work's witness, not setup's.
 * Prints one JSON line: the checks, the observed values and the class origins.
 */
public final class CodecXxh32Smoke {
    private static final StringBuilder CHECKS = new StringBuilder();
    private static final StringBuilder OBSERVED = new StringBuilder();

    static byte[] payload(int n) {
        byte[] b = new byte[n];
        for (int i = 0; i < n; i++) b[i] = (byte) ((0x80 + 73 * i) & 255);
        return b;
    }

    static String hex(long v) {
        return String.format("%08x", v);
    }

    static void check(String name, boolean ok) {
        CHECKS.append(CHECKS.length() == 0 ? "" : ",").append('"').append(name).append("\":").append(ok);
    }

    static void observe(String name, long codec, long scalar) {
        OBSERVED.append(OBSERVED.length() == 0 ? "" : ",").append('"').append(name).append("\":{\"codec\":\"")
                .append(hex(codec)).append("\",\"scalar\":\"").append(hex(scalar)).append("\"}");
    }

    static String origin(Class<?> c) {
        java.security.CodeSource s = c.getProtectionDomain().getCodeSource();
        return "{\"class\":\"" + c.getName() + "\",\"location\":\"" + (s == null ? "bootstrap" : s.getLocation()) + "\"}";
    }

    public static void main(String[] args) {
        byte[] empty = new byte[0];
        long official = 0x02CC5D05L;
        check("scalar-empty-seed0-is-official-vector", Integer.toUnsignedLong(Scalar32.digest(empty, 0, 0, 0)) == official);
        XXHash32 h = new XXHash32(0);
        long v = h.getValue();
        observe("empty-seed0", v, Integer.toUnsignedLong(Scalar32.digest(empty, 0, 0, 0)));
        check("codec-empty-seed0-is-official-vector", v == official);
        for (int seed : new int[] {0, -1}) {
            long emptyScalar = Integer.toUnsignedLong(Scalar32.digest(empty, 0, 0, seed));
            for (int n : new int[] {15, 17}) {
                byte[] p = payload(n);
                long scalar = Integer.toUnsignedLong(Scalar32.digest(p, 0, n, seed));
                XXHash32 x = new XXHash32(seed);
                x.update(p, 0, n);
                long first = x.getValue();
                long second = x.getValue();
                String name = "len" + n + "-seed" + seed;
                observe(name, first, scalar);
                check(name + "-equals-unsigned-scalar", first == scalar);
                check(name + "-second-read-unchanged", second == first);
                x.reset();
                long afterReset = x.getValue();
                observe(name + "-after-reset", afterReset, emptyScalar);
                check(name + "-reset-gives-empty-digest", afterReset == emptyScalar);
            }
        }
        System.out.println("{\"checks\":{" + CHECKS + "},\"observed\":{" + OBSERVED + "},\"origins\":{\"subject\":"
                + origin(XXHash32.class) + ",\"scalar\":" + origin(Scalar32.class) + ",\"smoke\":" + origin(CodecXxh32Smoke.class)
                + "},\"payload\":\"byte i = (0x80 + 73*i) mod 256\",\"java\":\"" + System.getProperty("java.runtime.version") + "\"}");
    }
}
