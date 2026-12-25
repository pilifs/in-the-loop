package lo;

/** Small false assertions. main checks the witnesses without using the checker's interpreter. */
public final class Limits {
    private Limits() {}

    public static void wrap(int n) {
        int p = Integer.MAX_VALUE - 5;
        long q = p;
        for (int i = 0; i < n; i++) { p++; q++; }
        if (p != q) throw new AssertionError();
    }

    public static void reopen(int n) {
        int p = 0, returned = 0;
        for (int i = 0; i < n; i++) {
            if (p < 5) { p++; returned++; }
            else if (i == 6) p--;
        }
        if (p != 5 && p != returned) throw new AssertionError();
    }

    public static void distance(int n) {
        int start = 0, end = 3;
        for (int i = 0; i < n; i++) {
            end++;
            start += i == 5 ? 2 : 1;
        }
        if (end - start != 3) throw new AssertionError();
    }

    public static void order(int n) {
        int p = 0, limit = 6;
        for (int i = 0; i < n && p < limit; i++) p++;
        if (p >= limit) throw new AssertionError();
    }

    public static void overlap(byte[] a) {
        if (a == null || a.length < 7) return;
        a[0] = 1;
        a[1] = 2;
        System.arraycopy(a, 0, a, 1, a.length - 1);
        if (a[2] != 1) throw new AssertionError();
    }

    public static void overwrite(byte[] a) {
        if (a == null || a.length < 7) return;
        byte[] b = new byte[a.length];
        for (int i = 0; i < a.length; i++) {
            b[i] = a[i];
            if (i == 6) b[1]++;
        }
        if (b[1] != a[1]) throw new AssertionError();
    }

    public static void replace(int n) {
        int[] a = new int[1], original = a;
        for (int i = 0; i < n; i++) {
            if (i == 5) a = new int[1];
            a[0]++;
        }
        if (a[0] != original[0]) throw new AssertionError();
    }

    static final class Key extends ThreadLocal<Object> {
        int count;
        protected Object initialValue() { return this; }
    }

    public static void unset(int n) {
        Key key = new Key();
        if ((n & 1) == 0) key.set(null);
        for (int i = 0; i < n; i++) key.count++;
        if (key.count > 5 && key.get() != null) throw new AssertionError();
    }

    public static void main(String[] args) throws Exception {
        for (String name : new String[]{"wrap", "reopen", "distance", "order", "overlap", "overwrite", "replace", "unset"}) {
            boolean array = name.equals("overlap") || name.equals("overwrite");
            var m = Limits.class.getMethod(name, array ? byte[].class : int.class);
            m.invoke(null, array ? new byte[6] : 4);
            try {
                m.invoke(null, array ? new byte[7] : name.equals("reopen") || name.equals("unset") ? 7 : 6);
                throw new AssertionError(name + " did not fail");
            } catch (java.lang.reflect.InvocationTargetException e) {
                if (!(e.getCause() instanceof AssertionError)) throw e;
                System.out.println(name);
            }
        }
    }
}
