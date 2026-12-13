package streams;

/** Keep example 649's package-private implementation unchanged. */
public final class Scalar {
    public static int of(byte[] bytes, int seed) {
        return Scalar32.digest(bytes, 0, bytes.length, seed);
    }
}
