import org.apache.commons.codec.digest.MurmurHash3;

public final class CodecCases {
    public static void main(String[] args) {
        byte[] a = {(byte)0xff, 2, 3, (byte)0x80, 5, 6, 7, 8};
        if (MurmurHash3.hash32x86(new byte[0], 0, 0, 0) != 0 ||
                MurmurHash3.hash32x86(a, 0, 1, 0) != 0xfd6cf10d)
            throw new AssertionError("Murmur scalar controls");
        int count = 0, failed = 0;
        for (int seed : new int[]{0, -1, 0x12345678}) {
            for (int n = 0; n <= 8; n++) {
                for (int i = 0; i <= n; i++) {
                    for (int j = i; j <= n; j++) {
                        byte[] word = java.util.Arrays.copyOf(a, n);
                        if (!Incremental.chunks(word, i, j-i, (j-i)/2, seed)) failed++;
                        if (!Incremental.resetThree(word, i, j, seed)) failed++;
                        count += 2;
                    }
                }
            }
        }
        System.out.println("histories " + count + " failures " + failed);
    }
}
