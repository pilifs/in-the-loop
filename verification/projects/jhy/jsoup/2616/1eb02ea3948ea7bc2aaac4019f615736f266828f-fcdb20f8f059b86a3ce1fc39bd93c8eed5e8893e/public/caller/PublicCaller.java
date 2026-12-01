import org.jsoup.Jsoup;
import org.jsoup.nodes.*;
import java.util.Arrays;

public class PublicCaller {
    static String points(String s) { return Arrays.toString(s.codePoints().toArray()); }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        if (q < 3) return points(Jsoup.parse("<textarea>"+(q==1?"\nA":"A\n")+"</textarea>").expectFirst("textarea").wholeText());
        if (q == 3) {
            Document d=Jsoup.parse("<p>a\0b</p><svg><g>a\0b</g></svg>");
            return points(d.expectFirst("p").wholeText()) + "|" + points(d.expectFirst("g").wholeText());
        }
        Document d=Jsoup.parse("<pre></pre>");
        d.outputSettings().prettyPrint(false);
        Element pre=d.expectFirst("pre");
        if(q==5) pre.appendChild(new TextNode(""));
        pre.appendChild(new TextNode("\nA"));
        String html=pre.outerHtml();
        int lf=0;
        for(int i=5; i<html.length() && html.charAt(i)=='\n'; i++) lf++;
        return pre.childNodeSize()+","+lf+","+points(Jsoup.parse(html).expectFirst("pre").wholeText());
    }
}
