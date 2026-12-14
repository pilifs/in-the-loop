import org.springframework.core.annotation.AnnotationAttributes;

public class PublicCaller {
    public static String observe(String[] args) {
        var attributes = new AnnotationAttributes();
        int[] primitive = args[0].equals("2") ? new int[]{7, 2} : new int[]{2, 7};
        Object codes = args[0].equals("3") ? new Integer[]{2, 7} : primitive;
        attributes.put("codes", codes);
        attributes.put("tag", "ok");
        String first = attributes.toString();
        if (codes instanceof Integer[]) {
            return "first=" + first;
        }
        // The identity string is meaningful only for this array on this JVM.
        String identity = String.valueOf(primitive);
        String byIdentity = "{codes=" + identity + ", tag=ok}";
        String byValue = "{codes=[" + primitive[0] + ", " + primitive[1] + "], tag=ok}";
        String check = "identityText=" + first.equals(byIdentity) + " elementText=" + first.equals(byValue);
        String raw = " I(v)=" + identity + " first=" + first;
        if (!args[0].equals("4")) {
            return check + raw;
        }
        primitive[1] = 9;
        Object stored = attributes.get("codes");
        String second = attributes.toString();
        return check + " sameObject=" + (stored == primitive) + " firstElement=" + primitive[0]
                + " sameText=" + first.equals(second) + " updated=" + second.equals("{codes=[2, 9], tag=ok}")
                + raw + " second=" + second;
    }
}
