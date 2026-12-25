package claims;

public final class LongWitness {
    public static int a1(int[] arr) { return arr.length > 70000 ? 1 : 0; }

    public static void main(String[] args) {
        if (a1(new int[70000]) != 0 || a1(new int[70001]) != 1) throw new AssertionError();
    }
}
