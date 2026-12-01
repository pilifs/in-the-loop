import com.google.gson.*;
import com.google.gson.stream.*;
import java.io.*;
import java.math.*;

public class PublicCaller {
    static final TypeAdapter<Number> ADAPTER = new TypeAdapter<Number>() {
        public void write(JsonWriter w, Number n) throws IOException { w.setStrictness(Strictness.STRICT); w.value(n); }
        public Number read(JsonReader r) throws IOException { return new BigDecimal(r.nextString()); }
    };
    static class Custom extends Number {
        public String toString() { return "1e400"; }
        public double doubleValue() { return Double.POSITIVE_INFINITY; }
        public float floatValue() { return Float.POSITIVE_INFINITY; }
        public int intValue() { return 0; }
        public long longValue() { return 0; }
    }

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        Number n = q == 3 ? Double.valueOf(Double.POSITIVE_INFINITY) :
                q == 4 ? BigInteger.TEN.pow(400) : q == 5 ? new Custom() : new BigDecimal(q == 1 ? "1E400" : "1E308");
        String tree;
        try {
            JsonPrimitive p = ADAPTER.toJsonTree(n).getAsJsonPrimitive();
            tree = p.isNumber() + "," + (p.getAsBigDecimal().compareTo(new BigDecimal(n.toString())) == 0);
            if (q <= 2) tree += "," + p.getAsString();
        } catch (IllegalArgumentException e) { tree = "rejected"; }
        if (q < 4) return tree;
        StringWriter out = new StringWriter();
        JsonWriter writer = new JsonWriter(out);
        ADAPTER.write(writer, n);
        writer.close();
        return tree + "," + (new BigDecimal(out.toString()).toBigIntegerExact().equals(BigInteger.TEN.pow(400)));
    }
}
