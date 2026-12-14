import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReferenceArray;

public final class TextProbe {
    public static boolean surrogate(int index) {
        byte[] bytes = {'x', (byte)0xED, (byte)(0xA0 + (index >>> 6)), (byte)(0x80 + (index & 63)), 'y'};
        String text = new String(bytes, 1, 3, StandardCharsets.UTF_8);
        return text.length() == 1 && text.charAt(0) == 0xFFFD && StandardCharsets.UTF_16.name().equals("UTF-16");
    }

    public static boolean form(int n) throws Exception {
        String raw = "a b+c~/";
        String safe = "azAZ09-_.*";
        String escaped = URLEncoder.encode(raw, "UTF-8");
        return n == 0 && escaped.equals("a+b%2Bc%7E%2F")
            && raw.equals(URLDecoder.decode(escaped, "utf-8"))
            && URLEncoder.encode(safe, "UTF-8") == safe && URLDecoder.decode(safe, "UTF-8") == safe
            && safe.replace("~1", "/") == safe && safe.replace("az", "az") != safe
            && "~01~1".replace("~1", "/").replace("~0", "~").equals("~1/")
            && "aaa".replace("aa", "$").equals("$a");
    }

    public static String malformed(int n) throws Exception {
        return URLDecoder.decode("%C3", "UTF-8");
    }

    public static boolean collections(int n) {
        List<String> view = Arrays.asList("x", "x");
        if (view.isEmpty() || !view.iterator().next().equals("x")) return false;
        Set<String> copy = new HashSet<>(view);
        if (!copy.contains("x") || copy.size() != 1) return false;
        ArrayList<String> mutable = new ArrayList<>();
        mutable.add("a");
        Iterator<String> it = mutable.iterator();
        mutable.add("b");
        try { it.next(); return false; } catch (ConcurrentModificationException expected) { }
        try { view.get(2); return false; } catch (IndexOutOfBoundsException expected) { }
        try { Arrays.asList((String[]) null); return false; } catch (NullPointerException expected) { }
        return n == 0;
    }

    public static boolean exchange(int index) {
        AtomicReferenceArray<byte[]> values = new AtomicReferenceArray<>(2);
        byte[] original = new byte[]{42};
        if (values.length() != 2 || values.get(index) != null) return false;
        values.set(index, original);
        if (values.get(1-index) != null || values.getAndSet(index, null) != original || values.get(index) != null)
            return false;
        try { values.getAndSet(2, original); return false; } catch (ArrayIndexOutOfBoundsException expected) { }
        try { new AtomicReferenceArray<Object>(-1); return false; } catch (NegativeArraySizeException expected) { }
        return true;
    }

    public static boolean copied(int n) {
        return new AtomicReferenceArray<String>(new String[]{"x"}).length() == 1;
    }

    public static void main(String[] args) throws Exception {
        for (int index = 0; index < 2048; ++index) {
            if (!surrogate(index)) throw new AssertionError(index);
        }
        if (System.getProperty("java.version").equals("1.8.0_512") && (!form(0) || !collections(0)))
            throw new AssertionError();
        // The VarHandle implementation checked by the engine is specific to 21.0.13.
        // 8u512 uses checkedByteOffset and throws IndexOutOfBoundsException instead.
        if (System.getProperty("java.version").equals("21.0.13") && (!exchange(0) || !exchange(1) || !copied(0)))
            throw new AssertionError();
        System.out.println("2048");
    }
}
