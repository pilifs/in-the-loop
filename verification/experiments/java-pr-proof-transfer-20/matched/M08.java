import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.nodes.FormElement;

public final class M08 {
    public static boolean property(int scenario) {
        if (scenario < 0 || scenario > 3) {
            return true; // Outside the registered input domain.
        }
        if (scenario == 3) {
            Document doc = Jsoup.parseBodyFragment("<form><input name=ordinary></form>");
            Element form = doc.body().child(0);
            if (!(form instanceof FormElement) || form.childrenSize() != 1) {
                return false;
            }
            Element input = form.child(0);
            FormElement ordinary = (FormElement) form;
            return "input".equals(input.tagName()) && "ordinary".equals(input.attr("name"))
                    && ordinary.elements().size() == 1 && ordinary.elements().get(0) == input;
        }
        if (scenario == 2) {
            Document doc = Jsoup.parseBodyFragment("<template></template>");
            Element template = doc.expectFirst("template");
            template.html("<form><form>");
            if (template.childrenSize() != 1) {
                return false;
            }
            Element outer = template.child(0);
            return "form".equals(outer.tagName()) && outer.childrenSize() == 1
                    && "form".equals(outer.child(0).tagName());
        }
        Document doc = Jsoup.parse(scenario == 0 ? "<template><template>" : "<template><table>");
        if (doc.childrenSize() != 1) {
            return false;
        }
        Element html = doc.child(0);
        if (!"html".equals(html.tagName()) || html.childrenSize() != 2) {
            return false;
        }
        Element head = html.child(0);
        if (!"head".equals(head.tagName()) || !"body".equals(html.child(1).tagName())
                || head.childrenSize() != 1) {
            return false;
        }
        Element template = head.child(0);
        String innerName = scenario == 0 ? "template" : "table";
        return "template".equals(template.tagName()) && template.childrenSize() == 1
                && innerName.equals(template.child(0).tagName());
    }

    public static void check(int scenario) {
        if (!(scenario >= 0 && scenario <= 3)) {
            return;
        }
        boolean result = property(scenario);
        assert result;
    }

    public static void falseControl(int scenario) {
        if (!(scenario >= 0 && scenario <= 3)) {
            return;
        }
        property(scenario);
        assert false;
    }

    public static void main(String[] args) {
        for (int scenario : new int[] {0, 1, 2, 3}) {
            System.out.println("scenario=" + scenario + " documentOrFragmentStructure=" + property(scenario));
        }
    }
}
