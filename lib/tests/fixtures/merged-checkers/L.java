public class L {
    // 1: q changes only at i == 70000; claim "result == 0" is false at q=65536, n=5001
    public static int f2(int q, int n) {
        int i = 0;
        while (i < n) { if (i == 70000) q = q & 0xffff; i++; }
        return (i > 5000 && q == 65536) ? 1 : 0;
    }
    // control for 1: 60000 in place of 70000
    public static int f3(int q, int n) {
        int i = 0;
        while (i < n) { if (i == 60000) q = q & 0xffff; i++; }
        return (i > 5000 && q == 65536) ? 1 : 0;
    }
    // 2: always returns 1 when the first loop ends
    public static int g36(int a, int b, int c) {
        do { } while ((long) a * (long) b == 68988439549L || c > 0);
        int k = 0; while (k < 5000) k++;
        return 1;
    }
    // control for 2: a product decided at once
    public static int g6(int a, int b, int c) {
        do { } while ((long) a * (long) b == 6L || c > 0);
        int k = 0; while (k < 5000) k++;
        return 1;
    }
    // 3: x becomes 1 in the 5000th outer round, through "continue outer" from the inner loop
    public static int f(int n) {
        int x = 0, i = 0;
        outer:
        for (;;) {
            if (i >= n) return x;
            i++;
            int j = 0;
            for (;;) { if (i != 5000 || j != 0) continue outer; j = 1; x = 1; }
        }
    }
    public static void main(String[] a) {
        System.out.println("JVM f2(65536,5001)=" + f2(65536, 5001) + " f3(65536,5001)=" + f3(65536, 5001) + " g36(0,0,0)=" + g36(0, 0, 0) + " g6(0,0,0)=" + g6(0, 0, 0) + " f(5000)=" + f(5000) + " f(4999)=" + f(4999));
    }
}
