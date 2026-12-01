import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import org.apache.lucene.search.*;

public class PublicCaller {
    public static String observe(String[] args) throws IOException {
        int[][] windows = switch (args[0]) {
            case "1" -> new int[][]{{0,1}, {1,4}};
            case "2" -> new int[][]{{0,3}, {3,4}};
            case "3" -> new int[][]{{0,4}};
            case "4" -> new int[][]{{0,1}, {2,4}};
            default -> throw new IllegalArgumentException(args[0]);
        };
        ScorerSupplier supplier = new ScorerSupplier() {
            public Scorer get(long leadCost) {
                return new ConstantScoreScorer(1f, ScoreMode.COMPLETE, DocIdSetIterator.all(4));
            }
            public long cost() { return 4; }
        };
        BulkScorer scorer = supplier.bulkScorer();
        List<String> calls = new ArrayList<>();
        for (int[] window : windows) {
            List<Integer> ids = new ArrayList<>();
            LeafCollector collector = new LeafCollector() {
                public void setScorer(Scorable s) {}
                public void collect(int doc) { ids.add(doc); }
            };
            int next = scorer.score(collector, null, window[0], window[1]);
            calls.add(ids + "->" + (next == DocIdSetIterator.NO_MORE_DOCS ? "END" : next));
        }
        return String.join("|", calls);
    }
}
