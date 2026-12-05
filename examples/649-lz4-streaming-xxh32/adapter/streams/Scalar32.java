package streams;

/** Scalar XXH32 from the pinned specification. Arithmetic is unsigned modulo 2^32. */
public final class Scalar32 {
    private static final int P1 = 0x9e3779b1, P2 = 0x85ebca77, P3 = 0xc2b2ae3d,
            P4 = 0x27d4eb2f, P5 = 0x165667b1;

    private static int little(byte[] a, int p) {
        return (a[p] & 255) | ((a[p+1] & 255) << 8)
                | ((a[p+2] & 255) << 16) | ((a[p+3] & 255) << 24);
    }

    static int digest(byte[] a, int offset, int length, int seed) {
        int end = offset + length;
        int pos = offset;
        int hash = seed + P5;
        if (length >= 16) {
            int[] lanes = {seed + P1 + P2, seed + P2, seed, seed - P1};
            while (pos <= end - 16) {
                for (int lane = 0; lane < 4; lane++, pos += 4)
                    lanes[lane] = Integer.rotateLeft(lanes[lane] + little(a, pos) * P2, 13) * P1;
            }
            hash = Integer.rotateLeft(lanes[0], 1) + Integer.rotateLeft(lanes[1], 7)
                    + Integer.rotateLeft(lanes[2], 12) + Integer.rotateLeft(lanes[3], 18);
        }
        hash += length;
        for (; pos <= end - 4; pos += 4)
            hash = Integer.rotateLeft(hash + little(a, pos) * P3, 17) * P4;
        for (; pos < end; pos++)
            hash = Integer.rotateLeft(hash + (a[pos] & 255) * P5, 11) * P1;
        hash = (hash ^ (hash >>> 15)) * P2;
        hash = (hash ^ (hash >>> 13)) * P3;
        return hash ^ (hash >>> 16);
    }
}
