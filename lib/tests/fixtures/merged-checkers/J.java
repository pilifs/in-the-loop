import java.nio.charset.Charset;
public class J {
    public static boolean boolIsByte() { Object o = new boolean[1]; return o instanceof byte[]; }
    public static boolean castOk()     { Object o = new boolean[1]; byte[] b = (byte[]) o; return b.length == 1; }
    public static boolean boolIsBool() { Object o = new boolean[1]; return o instanceof boolean[]; }
    public static boolean byteIsBool() { Object o = new byte[1]; return o instanceof boolean[]; }
    public static boolean charsetUtf8() { return Charset.defaultCharset().name().equals("UTF-8"); }
    public static void main(String[] x) {
        String cast; try { cast = "" + castOk(); } catch (ClassCastException e) { cast = "throws ClassCastException"; }
        System.out.println("JVM boolIsByte=" + boolIsByte() + " castOk=" + cast + " boolIsBool=" + boolIsBool() + " byteIsBool=" + byteIsBool() + " charsetUtf8=" + charsetUtf8() + " (" + Charset.defaultCharset() + ")");
    }
}
