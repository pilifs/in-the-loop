import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHashFactory;
import streams.Partitions;

public final class FactoryProfile {
    public static void main(String[] args) {
        long start = System.nanoTime();
        XXHashFactory safe = XXHashFactory.safeInstance();
        long initialized = System.nanoTime();
        for (int seed : new int[]{0, -1}) {
            byte[] prefix = new byte[15];
            for (int i = 0; i < 15; i++) prefix[i] = (byte)(0x80 + 73 * i);
            StreamingXXHash32 receiver = safe.newStreamingHash32(seed);
            int empty = receiver.getValue();
            receiver.update(prefix, 0, prefix.length);
            receiver.reset();
            if (receiver.getValue() != empty) throw new AssertionError("reset alone changed the empty digest");
        }
        long observed = System.nanoTime();
        if (Partitions.history(49152) != 1) throw new AssertionError("warm stripe control");
        long end = System.nanoTime();
        System.out.printf("factoryNanos %d resetControlsNanos %d warmHistoryNanos %d%n",
                initialized-start, observed-initialized, end-observed);
    }
}
