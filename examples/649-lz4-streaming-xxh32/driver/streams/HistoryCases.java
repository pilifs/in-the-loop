package streams;

import net.jpountz.xxhash.StreamingXXHash32;
import net.jpountz.xxhash.XXHashFactory;

public final class HistoryCases {
    public static void main(String[] args) {
        XXHashFactory factory = XXHashFactory.safeInstance();
        StreamingXXHash32 control = factory.newStreamingHash32(0);
        if (control.getValue() != 0x02cc5d05 || Scalar32.digest(new byte[0],0,0,0) != 0x02cc5d05)
            throw new AssertionError("independent empty-input vector");
        System.out.println("selection " + control.getClass().getName() + " " +
                control.getClass().getProtectionDomain().getCodeSource().getLocation());
        int low = args.length == 2 ? Integer.parseInt(args[0]) : 0;
        int high = args.length == 2 ? Integer.parseInt(args[1]) : 262144;
        int failed = 0;
        for (int code = low; code < high; code++) {
            int observed = Partitions.history(code);
            if (observed != 1 && failed++ == 0)
                System.out.println("first failure " + code + " " + observed);
        }
        System.out.println("histories " + (high-low) + " failures " + failed);
    }
}
