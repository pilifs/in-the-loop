import org.jsoup.Jsoup;
import org.jsoup.nodes.Attribute;
import org.jsoup.nodes.Element;
import org.jsoup.parser.ParseSettings;

public final class M07 {
    public static boolean property(int scenario) {
        if (scenario < 0 || scenario > 3) {
            return true; // Outside the registered input domain.
        }
        if (scenario == 2 || scenario == 3) {
            ParseSettings settings = scenario == 2 ? ParseSettings.htmlDefault : ParseSettings.preserveCase;
            String name = " X-Q" + (char) 11 + " ";
            String expected = (scenario == 2 ? "x-q" : "X-Q") + (char) 11;
            return expected.equals(settings.normalizeTag(name));
        }
        boolean mixed = scenario == 0;
        String fragment = mixed ? "<X-Ä DATA-Ä='one' data-ä='two'>ok</X-Ä>"
                                : "<X-A DATA-A='one'>ok</X-A>";
        Element body = Jsoup.parseBodyFragment(fragment).body();
        if (body.childrenSize() != 1) {
            return false;
        }
        Element node = body.child(0);
        if (!mixed) {
            return "x-a".equals(node.tagName()) && "ok".equals(node.text())
                    && "one".equals(node.attr("data-a")) && node.attributes().size() == 1;
        }
        int uppercaseKeyCount = 0;
        int lowercaseKeyCount = 0;
        for (Attribute attribute : node.attributes()) {
            if ("data-Ä".equals(attribute.getKey())) {
                uppercaseKeyCount++;
            }
            if ("data-ä".equals(attribute.getKey())) {
                lowercaseKeyCount++;
            }
        }
        return "x-Ä".equals(node.tagName()) && "ok".equals(node.text())
                && node.attributes().size() == 2 && uppercaseKeyCount == 1 && lowercaseKeyCount == 1
                && "one".equals(node.attr("DATA-Ä")) && "two".equals(node.attr("data-ä"));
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
            System.out.println("scenario=" + scenario + " nameAndValuesMatch=" + property(scenario));
        }
    }
}
