import streams.Partitions;
public final class FalseAfterReturn {
    public static void main(String[] args) {
        int held = Partitions.history(49152);
        if (held != 1) throw new IllegalStateException("control did not return normally");
        throw new AssertionError("post-call false after return " + held);
    }
}
