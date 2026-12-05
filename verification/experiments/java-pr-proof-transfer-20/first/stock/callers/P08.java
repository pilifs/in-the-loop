import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;

public final class P08 {
    private static final class Fragment {
        int count;
        boolean innerExists;
        boolean innerBelongsToOuter;
    }

    private static Fragment parse(boolean template) {
        String shell = template ? "<template id=host></template>" : "<div id=host></div>";
        Document document = Jsoup.parseBodyFragment(shell);
        Element host = document.getElementById("host");
        host.html("<form id=outer><form id=inner></form></form>");
        Element inner = host.getElementById("inner");
        Element outer = host.getElementById("outer");
        Fragment observed = new Fragment();
        observed.count = host.getElementsByTag("form").size();
        observed.innerExists = inner != null;
        observed.innerBelongsToOuter = inner != null && outer != null && inner.parent() == outer;
        return observed;
    }

    public static void property() {
        Fragment result = parse(true);
        assert result.count == 2 && result.innerBelongsToOuter : "P08 nested template fragment form";
    }

    public static void falseControl() {
        Fragment result = parse(true);
        assert result.count == 7 : "P08 false after fragment parsing";
    }

    private static void print(String label, Fragment result) {
        System.out.println(label + "_count=" + result.count);
        System.out.println(label + "_has_inner=" + result.innerExists);
        System.out.println(label + "_nested=" + result.innerBelongsToOuter);
    }

    public static void main(String[] args) {
        if (args.length != 0) {
            if ("property".equals(args[0])) {
                property();
            } else if ("falseControl".equals(args[0])) {
                falseControl();
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        print("template", parse(true));
        print("ordinary_div_control", parse(false));
    }
}
