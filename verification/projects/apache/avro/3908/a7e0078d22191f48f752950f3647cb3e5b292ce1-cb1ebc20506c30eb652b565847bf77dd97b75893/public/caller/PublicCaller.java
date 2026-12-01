import java.math.*;
import org.apache.avro.*;
import org.apache.avro.generic.GenericData;

public class PublicCaller {
    static class Marker {}

    public static String observe(String[] args) throws Exception {
        int q = Integer.parseInt(args[0]);
        GenericData model = new GenericData();
        Conversions.DecimalConversion decimal = new Conversions.DecimalConversion();
        model.addLogicalTypeConversion(decimal);
        LogicalType type = LogicalTypes.decimal(8,2);
        String first;
        try {
            Object found = model.getConversionByClass(q == 3 ? Marker.class : (Class) BigDecimal.class, q == 2 ? type : null);
            first = found == null ? "null" : found == decimal ? "same" : "different";
        } catch (NullPointerException e) { first = e.getClass().getSimpleName(); }
        return q == 4 ? (model.getConversionFor(type) == (Object)decimal) + "|" + (model.getConversionFor(null) == null) : first;
    }
}
