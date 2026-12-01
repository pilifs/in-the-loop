import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.jsoup.parser.Parser;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if (q == 4) {
            Element a = Jsoup.parse("<a title=\"&copy-\">&copy-</a>").expectFirst("a");
            return a.attr("title") + "|" + a.text();
        }
        return Parser.unescapeEntities(q == 1 ? "&copy-" : q == 2 ? "&copy_" : "&copy=", true);
    }
}
