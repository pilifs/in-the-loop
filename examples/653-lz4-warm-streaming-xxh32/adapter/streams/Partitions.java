package streams;

import java.util.Arrays;
import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHashFactory;

public final class Partitions {
    static byte[] framed(int n) {
        byte[] a = new byte[n + 2];
        a[0] = 0x55;
        a[n + 1] = (byte)0xaa;
        for (int i = 0; i < n; i++) a[i + 1] = (byte)(0x80 + 73 * i);
        return a;
    }

    /** Return 1 only after both digest reads and both input-frame observations. */
    public static int history(int code) {
        if (code < 0 || code >= 262144) throw new IllegalArgumentException("selector");
        int seed = -(code / 131072);
        int local = code % 131072;
        int n = 0;
        for (int v = local; v != 0; v >>>= 1) n++;
        int mask = n == 0 ? 0 : local - (1 << (n - 1));
        byte[] prefix = framed(15), input = framed(n);
        byte[] originalPrefix = prefix.clone(), originalInput = input.clone();
        StreamingXXHash32 hash = XXHashFactory.safeInstance().newStreamingHash32(seed);
        hash.update(prefix, 1, 15);
        if (hash.getValue() != Scalar32.digest(originalPrefix, 1, 15, seed)) return -1;
        hash.reset();
        hash.update(input, 1, 0);
        if (hash.getValue() != Scalar32.digest(originalInput, 1, 0, seed)) return -2;
        int from = 0;
        for (int i = 0; i < n; i++) {
            if (i == n - 1 || (mask & (1 << i)) != 0) {
                hash.update(input, from + 1, i + 1 - from);
                from = i + 1;
            }
        }
        int expected = Scalar32.digest(originalInput, 1, n, seed);
        if (hash.getValue() != expected) return -3;
        if (hash.getValue() != expected) return -4;
        return Arrays.equals(originalInput, input) && Arrays.equals(originalPrefix, prefix) ? 1 : -5;
    }
}
