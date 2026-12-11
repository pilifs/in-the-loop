import tools.jackson.core.util.ByteArrayBuilder;

public final class EmptyBuilderRejectsNegativeLength {
    public static boolean rejects(int offset) {
        ByteArrayBuilder builder = new ByteArrayBuilder(2);
        boolean rejected = false;
        try {
            builder.write(new byte[] {'b', 'c'}, offset, -1);
        } catch (IndexOutOfBoundsException expected) {
            rejected = true;
        }
        int size = builder.size();
        byte[] content = builder.toByteArray();
        return rejected && size == 0 && content.length == 0;
    }

    public static void main(String[] args) {
        System.out.println(rejects(Integer.parseInt(args[0])));
    }
}
