import net.jpountz.xxhash.XXHash32;
import net.jpountz.xxhash.XXHashFactory;

/** Independent process. No Codec or adapter classes on this class path. */
public final class OneShot {
    public static void main(String[] args) {
        XXHash32 h = XXHashFactory.safeInstance().hash32();
        System.out.println(h.getClass().getName() + " " + h.getClass().getProtectionDomain().getCodeSource().getLocation());
        for (int seed : new int[]{0, -1}) {
            for (int n : new int[]{0, 15, 16, 17}) {
                byte[] b = new byte[n];
                for (int i = 0; i < n; ++i) b[i] = (byte)(128 + 73 * i);
                System.out.printf("%d %d %08x%n", seed, n, h.hash(b, 0, n, seed));
            }
        }
    }
}
