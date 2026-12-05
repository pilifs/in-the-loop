import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.nodes.FormElement;

public final class P08 {
    public static void main(String[] args) {
        String html = "<template><table><form id=inside></table></template><input id=outside name=postal>";
        Document parsed = Jsoup.parse(html);
        Element result = parsed.selectFirst("template table form#inside");
        System.out.println("template_form=" + (result == null ? "absent" : result.getClass().getSimpleName()));
        System.out.println("associated_controls=" + (result instanceof FormElement
                ? ((FormElement) result).elements().eachAttr("name").toString() : "no-form"));
        System.out.println("outside_input=" + parsed.select("body > input#outside").size());

        FormElement ordinary = (FormElement) Jsoup.parse("<form><input name=local></form>").selectFirst("form");
        System.out.println("control_form=" + ordinary.elements().eachAttr("name"));
    }
}
