import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.apache.lucene.search.BulkScorer;
import org.apache.lucene.search.ConstantScoreScorer;
import org.apache.lucene.search.DocIdSetIterator;
import org.apache.lucene.search.LeafCollector;
import org.apache.lucene.search.Scorable;
import org.apache.lucene.search.ScoreMode;
import org.apache.lucene.search.Scorer;
import org.apache.lucene.search.ScorerSupplier;
import org.apache.lucene.util.BitSetIterator;
import org.apache.lucene.util.Bits;
import org.apache.lucene.util.FixedBitSet;

public class PublicCaller {
    private static final int LIMIT = 4;

    private static FixedBitSet bits(int mask) {
        FixedBitSet bits = new FixedBitSet(LIMIT);
        for (int doc = 0; doc < LIMIT; doc++) {
            if ((mask & (1 << doc)) != 0) {
                bits.set(doc);
            }
        }
        return bits;
    }

    private static String position(int doc) {
        return doc == DocIdSetIterator.NO_MORE_DOCS ? "END" : Integer.toString(doc);
    }

    private static class Supplier extends ScorerSupplier {
        final BitSetIterator iterator;
        int requests;

        Supplier(int matches) {
            iterator = new BitSetIterator(bits(matches), Integer.bitCount(matches));
        }

        @Override
        public Scorer get(long leadCost) {
            requests++;
            return new ConstantScoreScorer(1f, ScoreMode.COMPLETE, iterator);
        }

        @Override
        public long cost() {
            return iterator.cost();
        }
    }

    private static String window(BulkScorer scorer, Supplier supplier, Bits accepted, int min, int max)
            throws IOException {
        String before = position(supplier.iterator.docID());
        List<Integer> docs = new ArrayList<>();
        LeafCollector collector = new LeafCollector() {
            public void setScorer(Scorable scorable) {}
            public void collect(int doc) { docs.add(doc); }
        };
        int next = scorer.score(collector, accepted, min, max);
        return before + ":" + docs + ":" + position(next) + ":" + position(supplier.iterator.docID());
    }

    private static String pair(int matches, int live, int a, int b, int c, int d) throws IOException {
        Supplier supplier = new Supplier(matches);
        BulkScorer scorer = supplier.bulkScorer();
        Bits accepted = bits(live);
        String first = window(scorer, supplier, accepted, a, b);
        String second = window(scorer, supplier, accepted, c, d);
        return first + "|" + second + "|gets=" + supplier.requests;
    }

    public static String observe(String[] args) throws IOException {
        String request = args[0];
        if (request.equals("sparse")) {
            return pair(13, 9, 0, 1, 1, 4);
        }
        if (request.equals("control")) {
            Supplier direct = new Supplier(10);
            List<Integer> docs = new ArrayList<>();
            for (int doc = direct.iterator.nextDoc(); doc != DocIdSetIterator.NO_MORE_DOCS; doc = direct.iterator.nextDoc()) {
                docs.add(doc);
            }
            Supplier single = new Supplier(10);
            String all = window(single.bulkScorer(), single, null, 0, LIMIT);
            return "direct=" + docs + "|bulk=" + all + "|gets=" + single.requests;
        }
        if (!request.equals("adjacent") && !request.equals("gap")) {
            throw new IllegalArgumentException(request);
        }
        int histories = 0;
        try (BufferedWriter rows = Files.newBufferedWriter(Path.of("windows.txt"), StandardCharsets.UTF_8)) {
            for (int matches = 0; matches < (1 << LIMIT); matches++) {
                for (int live = 0; live < (1 << LIMIT); live++) {
                    for (int a = 0; a < LIMIT; a++) {
                        for (int b = a + 1; b <= LIMIT; b++) {
                            for (int c = b; c < LIMIT; c++) {
                                if (request.equals("adjacent") != (b == c)) {
                                    continue;
                                }
                                for (int d = c + 1; d <= LIMIT; d++) {
                                    rows.write(matches + "," + live + "," + a + "," + b + "," + c + "," + d + "|");
                                    rows.write(pair(matches, live, a, b, c, d));
                                    rows.write('\n');
                                    histories++;
                                }
                            }
                        }
                    }
                }
            }
        }
        return "histories=" + histories;
    }
}
