import org.jsoup.Jsoup;
import org.jsoup.nodes.*;

public class PublicCaller {
    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if (q == 4) {
            Element math = Jsoup.parse("<math><mi definitionurl=u>x</mi></math>").expectFirst("math");
            Element a = math.child(0), b = Jsoup.parse(math.outerHtml()).expectFirst("mi");
            return a.attributes().asList().get(0).getKey() + "=" + a.attributes().asList().get(0).getValue() + "," +
                   b.attributes().asList().get(0).getKey() + "=" + b.attributes().asList().get(0).getValue();
        }
        String parent = q == 3 ? "div" : "svg";
        String l = "<lineargradient viewbox=1></lineargradient>", r = "<radialgradient></radialgradient>";
        Element root = Jsoup.parse("<"+parent+">"+(q==2?r+l:l+r)+"</"+parent+">").expectFirst(parent);
        return root.child(0).tagName() + "," + root.child(1).tagName() + "," + root.child(q == 2 ? 1 : 0).attributes().asList().get(0).getKey();
    }
}
