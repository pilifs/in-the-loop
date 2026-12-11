import tools.jackson.core.util.ByteArrayBuilder;

public final class RejectedSlicePreservesPrefix {
    public static boolean preserves(int prefix) {
        ByteArrayBuilder builder = new ByteArrayBuilder(2);
        builder.write(prefix);
        try {
            builder.write(new byte[] {'b', 'c'}, 0, 3);
        } catch (IndexOutOfBoundsException rejected) {
            int size = builder.size();
            byte[] content = builder.toByteArray();
            return size == 1 && content.length == 1 && content[0] == (byte) prefix;
        }
        return false;
    }

    public static void main(String[] args) {
        System.out.println(preserves(Integer.parseInt(args[0])));
    }
}
