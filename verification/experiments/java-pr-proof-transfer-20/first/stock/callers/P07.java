import org.jsoup.Jsoup;
import org.jsoup.parser.ParseSettings;

public final class P07 {
    private static String normalize(boolean second) {
        return ParseSettings.htmlDefault.normalizeTag(second ? "Y-\u00c9" : "X-\u00c9");
    }

    public static void property(boolean second) {
        String actual = normalize(second);
        assert (second ? "y-\u00c9" : "x-\u00c9").equals(actual) : "P07 ASCII folding and retained accent";
    }

    public static void falseControl(boolean second) {
        String actual = normalize(second);
        assert "unrelated".equals(actual) : "P07 false after public normalization";
    }

    public static void main(String[] args) {
        if (args.length != 0) {
            if (args.length != 2 || !("true".equals(args[1]) || "false".equals(args[1]))) {
                throw new IllegalArgumentException("Expected property or falseControl and a Boolean");
            }
            boolean input = Boolean.parseBoolean(args[1]);
            if ("property".equals(args[0])) {
                property(input);
            } else if ("falseControl".equals(args[0])) {
                falseControl(input);
            } else {
                throw new IllegalArgumentException("Expected property or falseControl");
            }
            System.out.println("replayed=" + args[0]);
            return;
        }
        System.out.println("programmatic_x=" + normalize(false));
        System.out.println("programmatic_y=" + normalize(true));
        System.out.println("parsed_tag=" + Jsoup.parse("<X-\u00c9>ok</X-\u00c9>").body().child(0).tagName());
        System.out.println("ascii_programmatic_control=" + ParseSettings.htmlDefault.normalizeTag("X-Z"));
        System.out.println("ascii_parsed_control=" + Jsoup.parse("<X-Z>ok</X-Z>").body().child(0).tagName());
    }
}
