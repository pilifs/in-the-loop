public class U1 {
    // milliseconds, seconds of a day, and a division of these by 7000: two units (1000, 86400) and cycles of 35
    public static long h(long t) { long s = Math.floorDiv(t, 1000L); long d = Math.floorDiv(s, 86400L); long r = s - d * 86400; return r / 7000; }
    public static void main(String[] x) { System.out.println(h(-1) + " " + h(0) + " " + h(35000000L)); }
}
