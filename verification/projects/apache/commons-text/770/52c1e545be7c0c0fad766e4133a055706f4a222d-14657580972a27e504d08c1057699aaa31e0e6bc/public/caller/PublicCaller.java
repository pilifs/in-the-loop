import org.apache.commons.text.similarity.DamerauLevenshteinDistance;
import org.apache.commons.text.similarity.PackagedDistanceCases;
import org.apache.commons.text.similarity.SimilarityInput;

public final class PublicCaller {
    private static final class Singleton implements SimilarityInput<String> {
        private final String token = new String("tile");

        public String at(int index) {
            if (index != 0) {
                throw new IndexOutOfBoundsException(index);
            }
            return token;
        }

        public int length() {
            return 1;
        }
    }

    private static int singletonScore() {
        return new DamerauLevenshteinDistance().apply(new Singleton(), new Singleton());
    }

    public static boolean equalSingleton(int selector) {
        if (selector != 0) {
            throw new IllegalArgumentException("Expected selector zero");
        }
        return singletonScore() == 0;
    }

    public static void main(String[] args) {
        System.out.println(equalSingleton(Integer.parseInt(args[0])));
    }

    private static boolean distinctBoxes(char value) {
        return Character.valueOf(value) != Character.valueOf(value);
    }

    public static String observe(String[] args) throws ReflectiveOperationException {
        switch (args[0]) {
        case "cjk-swap":
            System.out.println("distinct boxes: 你=" + distinctBoxes('你') + ", 好=" + distinctBoxes('好'));
            return new DamerauLevenshteinDistance(1).apply("你好", "好你").toString();
        case "cjk-equal-after-swap":
            DamerauLevenshteinDistance limited = new DamerauLevenshteinDistance(1);
            String left = "你好";
            System.out.println("prior swap=" + limited.apply(left, "好你"));
            return limited.apply(left, "你好").toString();
        case "ascii-swap":
            return new DamerauLevenshteinDistance(1).apply("ab", "ba").toString();
        case "equal-singleton":
            return Integer.toString(singletonScore());
        case "overlapping-edits":
            return new DamerauLevenshteinDistance().apply("CA", "ABC").toString();
        case "non-ascii-limited-rows":
            return PackagedDistanceCases.nonAsciiLimitedRows();
        case "original-first-rows":
            return PackagedDistanceCases.originalFirstRows();
        case "ascii-substitution":
            return new DamerauLevenshteinDistance().apply("a", "b").toString();
        default:
            throw new IllegalArgumentException(args[0]);
        }
    }
}
