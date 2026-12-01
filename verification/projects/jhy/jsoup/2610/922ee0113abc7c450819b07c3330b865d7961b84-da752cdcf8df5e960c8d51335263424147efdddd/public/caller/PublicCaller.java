import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        String pair = "<article id=a></article><div><span></span></div>";
        Document doc = Jsoup.parse(q == 2 ? "<div><span></span></div><article id=a></article>" :
                q == 4 ? pair + pair.replace("id=a","id=b") : pair);
        if (q == 4) return doc.select("article:has(> missing, + div span)").eachAttr("id") + "|" +
                doc.select("article:has(+ div span, > missing)").eachAttr("id");
        return doc.select(q == 3 ? "article:has(+ div)" : "article:has(+ div span)").eachAttr("id").toString();
    }
}
