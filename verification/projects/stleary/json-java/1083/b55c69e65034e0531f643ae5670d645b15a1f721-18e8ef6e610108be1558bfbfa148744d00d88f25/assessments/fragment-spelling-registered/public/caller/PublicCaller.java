import org.json.JSONPointer;

/** Caller-visible URI fragment strings and plain pointer readbacks. */
public final class PublicCaller {
    private static String fragment(String token) {
        return JSONPointer.builder().append(token).build().toURIFragment();
    }

    public static String observe(String[] args) {
        switch (args[0]) {
            case "slash": return fragment("/");
            case "single-tilde": return fragment("~");
            case "letter": return fragment("a");
            case "root": return JSONPointer.builder().build().toURIFragment();
            case "tilde": return new JSONPointer(fragment("~1")).toString();
            case "space": return fragment("a b");
            case "plus": return new JSONPointer("#/a+b").toString();
            default: throw new IllegalArgumentException(args[0]);
        }
    }

    public static boolean slashSpelling(int selector) {
        if (selector != 0) {
            throw new IllegalArgumentException();
        }
        return "#/%7E1".equals(fragment("/"));
    }

    public static void main(String[] args) {
        System.out.println(slashSpelling(Integer.parseInt(args[0])));
    }
}
