import org.apache.commons.text.similarity.DamerauLevenshteinDistance;

public class OverlappingEdits {
    public static void main(String[] args) {
        DamerauLevenshteinDistance distance = new DamerauLevenshteinDistance();
        System.out.println("CA to AC:  " + distance.apply("CA", "AC"));
        System.out.println("AC to ABC: " + distance.apply("AC", "ABC"));
        System.out.println("CA to ABC: " + distance.apply("CA", "ABC"));
    }
}
