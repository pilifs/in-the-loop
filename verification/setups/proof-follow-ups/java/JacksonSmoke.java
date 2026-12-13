import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadFeature;
import java.security.CodeSource;

/**
 * Setup smoke of Jackson Core's public parser entry (proof-follow-ups setup, task jackson-releases and jackson-tip).
 *
 * On a fresh {@code new JsonFactory().createParser(text)} it records the version the parser reports, the origin of
 * the parser classes, the features a default parser has enabled, and the readback of the original review's control
 * (Jackson Core #1818 q3: the integer literal 123456789012345678901234567890 read by getNumberType(),
 * getDoubleValue(), then getBigIntegerValue()). It reads none of the brief's new decimal histories (2^53+1,
 * Long.MAX_VALUE+1): those are the proof work's.
 */
public final class JacksonSmoke {
    static String quote(String s) {
        return "\"" + String.valueOf(s).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
    }

    static String origin(Class<?> c) {
        CodeSource s = c.getProtectionDomain().getCodeSource();
        return "{\"class\":\"" + c.getName() + "\",\"location\":\"" + (s == null ? "bootstrap" : s.getLocation()) + "\"}";
    }

    public static void main(String[] args) throws Exception {
        StringBuilder out = new StringBuilder("{");
        JsonFactory f = new JsonFactory();
        String control = "123456789012345678901234567890";
        try (JsonParser p = f.createParser(control)) {
            String token = String.valueOf(p.nextToken());
            String type = String.valueOf(p.getNumberType());
            double d = p.getDoubleValue();
            String big = String.valueOf(p.getBigIntegerValue());
            boolean doubleIsJdk = Double.doubleToRawLongBits(d) == Double.doubleToRawLongBits(new java.math.BigInteger(control).doubleValue());
            out.append("\"control\":{\"input\":").append(quote(control)).append(",\"token\":").append(quote(token))
               .append(",\"numberType\":").append(quote(type)).append(",\"doubleBits\":").append(quote(Long.toHexString(Double.doubleToRawLongBits(d))))
               .append(",\"doubleIsJdkApproximation\":").append(doubleIsJdk).append(",\"bigInteger\":").append(quote(big))
               .append(",\"readback\":").append(quote(type + "," + doubleIsJdk + "," + big)).append("}");
            out.append(",\"version\":").append(quote(String.valueOf(p.version())));
            out.append(",\"origins\":{\"factory\":").append(origin(JsonFactory.class)).append(",\"parser\":").append(origin(p.getClass()))
               .append(",\"parserBase\":").append(origin(Class.forName("com.fasterxml.jackson.core.base.ParserBase"))).append("}");
            out.append(",\"features\":{\"factory\":{");
            boolean first = true;
            for (JsonFactory.Feature x : JsonFactory.Feature.values()) {
                out.append(first ? "" : ",").append(quote(x.name())).append(":").append(f.isEnabled(x));
                first = false;
            }
            out.append("},\"parser\":{");
            first = true;
            for (JsonParser.Feature x : JsonParser.Feature.values()) {
                out.append(first ? "" : ",").append(quote(x.name())).append(":").append(p.isEnabled(x));
                first = false;
            }
            out.append("},\"streamRead\":{");
            first = true;
            for (StreamReadFeature x : StreamReadFeature.values()) {
                out.append(first ? "" : ",").append(quote(x.name())).append(":").append(p.isEnabled(x));
                first = false;
            }
            out.append("}}");
        }
        out.append(",\"java\":").append(quote(System.getProperty("java.runtime.version"))).append("}");
        System.out.println(out);
    }
}
