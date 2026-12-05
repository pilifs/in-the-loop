import org.apache.commons.codec.digest.MurmurHash3;

public final class CodecWitness {
    public static void main(String[] args) {
        byte[] a = {(byte)0x80, 2, 3, 4};
        MurmurHash3.IncrementalHash32x86 h = new MurmurHash3.IncrementalHash32x86();
        h.start(~7); h.add(a, 0, 1); h.start(7);
        h.add(a, 0, 1); h.add(a, 1, 3);
        int expected = MurmurHash3.hash32x86(a, 0, a.length, 7);
        System.out.printf("digest %08x reference %08x chunks %s reset %s%n", h.end(), expected,
                Incremental.chunks(a, 0, 4, 1, 7), Incremental.resetThree(a, 1, 4, 7));
    }
}
