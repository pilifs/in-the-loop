import org.jsoup.Jsoup;
import org.jsoup.nodes.*;
import org.jsoup.select.Elements;
import java.lang.reflect.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Document doc = Jsoup.parse("<main><p id=a></p><p id=b></p></main><aside><i>x</i></aside>");
        Elements targets = doc.select("p");
        Element main = doc.expectFirst("main"), aside = doc.expectFirst("aside"), source = aside.child(0);
        if (q == 3) targets.before("<i>x</i>");
        else {
            try { Elements.class.getMethod(q == 2 ? "after" : "before", Node.class).invoke(targets,source); }
            catch (NoSuchMethodException e) { return "absent"; }
        }
        Element left = main.child(q == 2 ? 1 : 0), right = main.child(q == 2 ? 3 : 2);
        if (q == 4) left.text("y");
        StringBuilder order = new StringBuilder();
        for (Element el : main.children()) order.append(el.id().isEmpty() ? el.text() : el.id());
        boolean independent = left != right && left != source && right != source &&
                left.parent() == main && right.parent() == main && source.parent() == aside;
        return order + "," + source.text() + "," + independent;
    }
}
