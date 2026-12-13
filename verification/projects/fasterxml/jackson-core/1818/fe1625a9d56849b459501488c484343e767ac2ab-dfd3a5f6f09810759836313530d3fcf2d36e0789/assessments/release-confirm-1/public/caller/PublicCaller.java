import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.exc.InputCoercionException;
import java.math.BigDecimal;
import java.math.BigInteger;

/** Each observation owns one parser and one token. No type inquiry before either floating-point getter. */
public final class PublicCaller {
    static String exact(String text) {
        try {
            return Long.toString(new BigDecimal(text).longValueExact());
        } catch (ArithmeticException overflow) {
            return "overflow";  // all registered literals are integral
        }
    }

    public static String observe(String[] args) throws Exception {
        String order = args[0], text = args[1];
        try (JsonParser p = new JsonFactory().createParser(text)) {
            JsonToken token = p.nextToken();
            if (order.equals("integer")) {
                if (token != JsonToken.VALUE_NUMBER_INT) throw new AssertionError(token);
                String type = p.getNumberType().name();
                boolean rounded = p.getDoubleValue() == new BigInteger(text).doubleValue();
                try {
                    return type + "," + rounded + "," + p.getBigIntegerValue();
                } catch (IllegalStateException e) {
                    return type + "," + rounded + "," + e;
                }
            }
            if (token != JsonToken.VALUE_NUMBER_FLOAT) throw new AssertionError(token);
            if (order.equals("float") || order.equals("double")) {
                float f;
                double d;
                if (order.equals("float")) {
                    f = p.getFloatValue();
                    d = p.getDoubleValue();
                } else {
                    d = p.getDoubleValue();
                    f = p.getFloatValue();
                }
                return (Float.floatToRawIntBits(f) == Float.floatToRawIntBits(Float.parseFloat(text)))
                    + "," + Long.toHexString(Double.doubleToRawLongBits(d));
            }
            String prefix = switch (order) {
                case "decimal" -> (p.getDecimalValue().compareTo(new BigDecimal(text)) == 0) + ",";
                case "direct" -> "";
                default -> throw new IllegalArgumentException(order);
            };
            try {
                return prefix + p.getLongValue();
            } catch (InputCoercionException e) {
                if (e.getTargetType() != Long.TYPE || e.getInputType() != token) throw e;
                return prefix + "overflow";
            }
        }
    }

    public static void main(String[] args) throws Exception {
        for (String text : new String[]{"9007199254740992.0", "9007199254740993.0",
                                        "9223372036854774784.0", "9223372036854775808.0"}) {
            for (String order : new String[]{"decimal", "direct"}) {
                System.out.println(order + "\t" + text + "\t" + exact(text) + "\t" + observe(new String[]{order, text}));
            }
        }
        for (String order : new String[]{"float", "double"}) {
            System.out.println(order + "\t0.1\ttrue," + Long.toHexString(Double.doubleToRawLongBits(Double.parseDouble("0.1")))
                + "\t" + observe(new String[]{order, "0.1"}));
        }
        String integer = "123456789012345678901234567890";
        System.out.println("integer\t" + integer + "\tBIG_INTEGER,true," + integer + "\t" + observe(new String[]{"integer", integer}));
    }
}
