public class ArrayOps {
    public static int first(int[] a, int v) { return find(a,v,0,a.length); }
    private static int find(int[] a,int v,int from,int to) {
        for (int i=from; i<to; i++) if (a[i]==v) return i;
        return -1;
    }
    public static int wide(long[] a, long v) { return seek(a,v,0,a.length); }
    private static int seek(long[] a,long v,int from,int to) {
        for (int i=from; i<to; i++) if (a[i]==v) return i;
        return -1;
    }
    public static void fill(int[] a,int from,int to,int v) {
        for (int i=from; i<to; i++) a[i]=v;
    }
}
