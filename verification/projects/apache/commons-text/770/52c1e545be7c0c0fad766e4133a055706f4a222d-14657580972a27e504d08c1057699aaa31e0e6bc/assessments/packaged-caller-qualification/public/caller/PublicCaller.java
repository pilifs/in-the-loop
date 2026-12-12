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

    public static boolean accentScoreIsZero(int selector) {
        if (selector != 0) {
            throw new IllegalArgumentException("Expected selector zero");
        }
        return new DamerauLevenshteinDistance().apply("é", "é") == 0;
    }

    public static void main(String[] args) {
        System.out.println(accentScoreIsZero(Integer.parseInt(args[0])));
    }

    public static String observe(String[] args) throws ReflectiveOperationException {
        switch (args[0]) {
        case "equal-accent":
            System.out.println("distinct boxes for é: " + (Character.valueOf('é') != Character.valueOf('é')));
            return new DamerauLevenshteinDistance().apply("é", "é").toString();
        case "changed-accent-after-match":
            DamerauLevenshteinDistance distance = new DamerauLevenshteinDistance();
            String left = "é";
            System.out.println("prior equal-accent score: " + distance.apply(left, left));
            return distance.apply(left, "è").toString();
        case "equal-ascii":
            return new DamerauLevenshteinDistance().apply("a", "a").toString();
        case "equal-singleton":
            return new DamerauLevenshteinDistance().apply(new Singleton(), new Singleton()).toString();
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
