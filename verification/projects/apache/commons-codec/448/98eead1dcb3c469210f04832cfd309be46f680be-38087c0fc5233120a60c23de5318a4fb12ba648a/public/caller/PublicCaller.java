import org.apache.commons.codec.language.MatchRatingApproachEncoder;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        MatchRatingApproachEncoder enc = new MatchRatingApproachEncoder();
        String[] left = {"--","Smith","Smith","--","--"};
        String[] right = {"Smith","--","SMITH",".,","--"};
        String a = left[q-1], b = right[q-1];
        String result;
        try { result = String.valueOf(enc.isEncodeEquals(a, b)); }
        catch (RuntimeException e) { result = e.getClass().getSimpleName(); }
        return q < 4 ? result : result + "|" + enc.encode(a) + "|" + enc.encode(b);
    }
}
