import org.apache.lucene.search.similarities.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        BasicStats stats = new BasicStats(q == 4 ? "other" : "f", q == 4 ? 9.0 : 1.0);
        if (q == 4) { stats.setNumberOfDocuments(29); stats.setNumberOfFieldTokens(117); stats.setDocFreq(3); }
        double tfn = q == 1 || q == 4 ? 1e-30 : 1;
        double lambda = q == 3 ? 4 : q == 5 ? Math.nextUp(1.0) : 0.25;
        double score = new DistributionSPL().score(stats,tfn,lambda);
        if (q == 2 || q == 3) return String.valueOf(Math.abs(score - Math.log(q == 2 ? 3.0 : 1.5)) <= 1e-14);
        return Long.toHexString(Double.doubleToRawLongBits(score));
    }
}
