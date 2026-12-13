import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.exc.InputCoercionException;
import java.math.BigDecimal;

class DecimalLong {
    public static void main(String[] args) throws Exception {
        for (String text : new String[]{"9007199254740993.0", "9223372036854775808.0"}) {
            String expected;
            try { expected = Long.toString(new BigDecimal(text).longValueExact()); }
            catch (ArithmeticException e) { expected = "overflow"; }
            try (var p = new JsonFactory().createParser(text)) {
                p.nextToken();
                System.out.print(p.getDecimalValue() + " expected " + expected + " got ");
                try { System.out.println(p.getLongValue()); }
                catch (InputCoercionException e) { System.out.println("overflow"); }
            }
        }
    }
}
