import java.util.StringJoiner;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.nodes.FormElement;
import org.jsoup.parser.Parser;
import org.jsoup.select.Elements;

public class PublicCaller {
    public static String observe(String[] args) {
        switch (args[0]) {
            case "fragment-tree":
                return children(fragment(args[1], args[2]));
            case "fragment-markup":
                Element receiver = fragment(args[1], args[2]);
                receiver.ownerDocument().outputSettings().prettyPrint(false);
                return receiver.html();
            case "live-form":
                return liveForm(Jsoup.parse(args[1]));
            case "document-eof":
            case "nested-eof":
                Parser parser = Parser.htmlParser().setTrackErrors(100);
                Element html = parser.parseInput(args[1], "").expectFirst("html");
                String shape = args[0].equals("nested-eof") ? nestedTree(html) : tree(html);
                return shape + " errors=" + parser.getErrors().size();
            case "document-owners":
                return owners(Jsoup.parse(args[1]).expectFirst("body"));
            case "fragment-owners":
                return owners(fragment(args[1], args[2]));
            default:
                throw new IllegalArgumentException(args[0]);
        }
    }

    private static Element fragment(String tag, String input) {
        Element receiver = Jsoup.parseBodyFragment("<" + tag + "></" + tag + ">").expectFirst(tag);
        return receiver.html(input);
    }

    private static String children(Element parent) {
        StringJoiner siblings = new StringJoiner(",");
        for (int index = 0; index < parent.childrenSize(); index++) {
            siblings.add(tree(parent.child(index)));
        }
        return siblings.toString();
    }

    private static String tree(Element element) {
        String label = element.tagName();
        if (!element.id().isEmpty()) label += "#" + element.id();
        if (element.childrenSize() > 0) label += "(" + children(element) + ")";
        if (element.childNodeSize() != element.childrenSize()) label += "{non-element children}";
        return label;
    }

    private static String ids(Element root, Elements controls) {
        StringJoiner ids = new StringJoiner(",", "[", "]");
        for (Element control : controls) {
            String id = control.id();
            ids.add(root.getElementById(id) == control ? id : id + "{different node}");
        }
        return ids.toString();
    }

    private static String liveForm(Document document) {
        Element html = document.expectFirst("html");
        String shape = tree(html);
        Element table = document.expectFirst("template").expectFirst("table");
        FormElement inTemplate = (FormElement) table.selectFirst("form");
        FormElement live = (FormElement) document.expectFirst("body").child(0);
        Element input = live.child(0);
        String name = input.attr("name");
        String templateControls = inTemplate == null ? "absent" : ids(html, inTemplate.elements());
        Elements liveControls = live.elements();
        String liveIds = ids(html, liveControls);
        if (liveControls.size() == 1 && liveControls.get(0) != input) liveIds += "{different body input}";
        return shape + " name=" + name + " templateControls=" + templateControls + " live=" + liveIds;
    }

    private static String owners(Element root) {
        String shape = children(root);
        FormElement outer = (FormElement) root.expectFirst("form#o");
        String result = shape + " o=" + ids(root, outer.elements());
        FormElement inner = (FormElement) root.selectFirst("form#i");
        if (inner != null) result += " i=" + ids(root, inner.elements());
        return result;
    }

    private static boolean soleChildIs(Element parent, String tag) {
        return parent.childNodeSize() == 1 && parent.childrenSize() == 1 && parent.child(0).tagName().equals(tag);
    }

    private static String nestedTree(Element html) {
        Element cursor = html.expectFirst("head");
        int pairs = 0;
        while (soleChildIs(cursor, "template") && soleChildIs(cursor.child(0), "div")) {
            cursor = cursor.child(0).child(0);
            pairs++;
        }
        String tail = cursor.childNodeSize() == 0 ? "" : " tailNodes=" + cursor.childNodeSize();
        StringJoiner shell = new StringJoiner(",", "[", "]");
        for (int index = 0; index < html.childrenSize(); index++) {
            Element child = html.child(index);
            shell.add(child.tagName().equals("head") ? child.tagName() : tree(child));
        }
        return "pairs=" + pairs + tail + " html=" + shell;
    }

    // The bounded claim walks exactly the requested number of pairs and reads the live document shell.
    public static boolean completesAtEof(int depth) {
        Parser parser = Parser.htmlParser().setTrackErrors(100);
        Element html = parser.parseInput("<template><div>".repeat(depth), "").expectFirst("html");
        if (html.childrenSize() != 2 || !html.child(0).tagName().equals("head")
                || !html.child(1).tagName().equals("body") || html.child(1).childNodeSize() != 0) return false;
        Element cursor = html.child(0);
        for (int pair = 0; pair < depth; pair++) {
            if (!soleChildIs(cursor, "template") || !soleChildIs(cursor.child(0), "div")) return false;
            cursor = cursor.child(0).child(0);
        }
        return cursor.childNodeSize() == 0 && parser.getErrors().size() == depth;
    }

    public static void main(String[] args) {
        System.out.println(completesAtEof(Integer.parseInt(args[0])));
    }
}
