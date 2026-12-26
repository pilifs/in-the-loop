import java.util.Base64;
public class F1 {
    public static int b64loop(int n) {
        if (n < 30 || n > 60) return 0;
        byte[] a = new byte[66];
        for (int i = 0; i < n; i++) a[i] = (byte) 0xFF;
        String s = Base64.getEncoder().encodeToString(a);
        return s.charAt(24) == 'A' ? 1 : 0;
    }
    public static int b64(int n, int i) {
        if (n < 0 || n > 1000000 || i < 0 || i >= 66) return 1;
        int[] big = new int[n];
        byte[] a = new byte[66];
        a[i] = (byte) 0xFF;
        String s = Base64.getEncoder().encodeToString(a);
        int other = 0;
        for (int k = 0; k < 8; k++) if (s.charAt(k) != 'A') other++;
        return other == 0 && big.length == n ? 1 : 0;
    }
    public static int mem(int x) { return Runtime.getRuntime().maxMemory() >= 2097152L ? 1 : 0; }
    public static void main(String[] x) {
        int ones = 0; for (int n = 30; n <= 60; n++) ones += b64loop(n);
        System.out.println("JVM b64loop: results equal to 1 for n in 30..60: " + ones + " of 31");
        System.out.println("JVM b64(100,0)=" + b64(100, 0) + " b64(100,5)=" + b64(100, 5));
        System.out.println("JVM mem=" + mem(0) + " maxMemory=" + Runtime.getRuntime().maxMemory());
    }
}
