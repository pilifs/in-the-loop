import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;

public final class P07 {
    public static void main(String[] args) {
        Document parsed = Jsoup.parse("<X-\u00C4>upper</X-\u00C4><x-\u00E4>lower</x-\u00E4>");
        Element body = parsed.body();
        System.out.println("dom_names=" + body.child(0).tagName() + "," + body.child(1).tagName());
        System.out.println("upper_lookup=" + body.getElementsByTag("x-\u00C4").text());
        System.out.println("lower_lookup=" + body.getElementsByTag("x-\u00E4").text());

        Element ordinary = Jsoup.parse("<X-BLUE>blue</X-BLUE>").body();
        System.out.println("control_ascii=" + ordinary.child(0).tagName()
                + "," + ordinary.getElementsByTag("X-BLUE").text());
    }
}
